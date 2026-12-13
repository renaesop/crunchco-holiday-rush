"""Launch a fresh SCO review project and check business results in namespace SC."""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ["docker", "compose", "-p", "crunchco-review", "-f", str(ROOT / "compose.yaml")]
READY = "Interoperability System Startup Complete"
CHECK = """set orders=##class(%SQL.Statement).%ExecDirect(,"SELECT Supplier, COUNT(*), SUM(Timely) FROM Rush.OrderFact GROUP BY Supplier")
while orders.%Next() { write !,"SUPPLIER|",orders.%GetData(1),"|",orders.%GetData(2),"|",orders.%GetData(3),! }
write !,"LOT|",##class(Rush.Lots).Next("PART001","LOC-WARE-001",$zdateh("2026-12-11",3)).%ToJSON(),!
set obs=##class(%SQL.Statement).%ExecDirect(,"SELECT Site, Stamp, Humidity FROM Rush.WeatherReading")
while obs.%Next() { write !,"WEATHER|",obs.%GetData(1),"|",obs.%GetData(2),"|",obs.%GetData(3),! }
do ##class(Rush.ReceivingBI).Print()
halt
"""


def output(*args, stdin=None):
    return subprocess.check_output(args, text=True, input=stdin, timeout=60).strip()


def wait_ready(cid, seconds=360):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        state = output("docker", "inspect", "-f", "{{.State.Status}}", cid)
        if state not in ("running", "created"):
            raise RuntimeError(f"SCO entered state {state}. Check docker logs {cid}")
        log = subprocess.check_output(["docker", "logs", cid], stderr=subprocess.STDOUT,
                                      text=True, errors="replace", timeout=30)
        if READY in log:
            return
        time.sleep(2)
    raise RuntimeError(f"SCO did not finish startup in {seconds}s. Check docker logs {cid}")


def verify_stock(log, expected):
    """Check the saved pivots themselves so a working API cannot mask a broken cube."""
    matches = [line[8:] for line in log.splitlines() if line.startswith("RUSH-BI:")]
    if len(matches) != 1:
        raise ValueError("Expected one warehouse pivot result from IRIS")
    actual = json.loads(matches[0])
    bands = expected["shelfLife"]["bands"]
    total = sum(packs for _, packs in bands.values())
    if actual.get("asOf") != expected["asOf"]:
        raise ValueError("The warehouse pivots use another date")
    summary = actual.get("Shelf life", [])
    if len(summary) != len(bands) or {r[0] for r in summary} != bands.keys():
        raise ValueError("Missing or duplicate shelf-life band")
    for band, lots, packs, pct in summary:
        if ([lots, packs] != bands[band] or
                not math.isclose(pct, 100 * packs / total, abs_tol=0.00001)):
            raise ValueError(f"Lot count, quantity or share disagrees for {band}")
    detail = actual.get("Packs by item", [])
    wanted = expected["shelfLife"]["byItem"]
    if len(detail) != len(wanted) or {r[0]: r[1:] for r in detail} != wanted:
        raise ValueError("Shelf-life split by item differs from the official CSV")
    return f"{bands['Ship 22+ days'][1]} of {total} packs clear the shelf-life check."


def verify(log, expected, weather):
    """Check the installed order facts, FEFO method and weather service together."""
    rows = [line.split("|") for line in log.splitlines()]
    widths = {"LOT": 2, "WEATHER": 4, "SUPPLIER": 4}
    for row in rows:
        if row[0] in widths and len(row) != widths[row[0]]:
            raise ValueError(f"Incomplete {row[0]} result from SC")
    suppliers = sorted((r[1], int(r[2]), int(r[3])) for r in rows if r[0] == "SUPPLIER")
    wanted = sorted((k, v["due"], v["onTimeInFull"]) for k, v in expected["suppliers"].items())
    if suppliers != wanted:
        raise ValueError(f"Supplier facts differ from the contest snapshot: {suppliers}")
    lots = [json.loads(r[1]) for r in rows if r[0] == "LOT"]
    candy = expected["firstUsableLot"]["PART001"]
    if (len(lots) != 1 or not isinstance(lots[0], dict) or
        lots[0].get("excludeThrough") != expected["excludeThrough"] or
        lots[0].get("lot") != dict(id=candy["id"], quantity=int(candy["quantity"]), expires=candy["expires"])
    ):
        raise ValueError(f"Unexpected PART001 lot or shelf-life cutoff: {lots}")
    readings = [(r[1], r[2], float(r[3])) for r in rows if r[0] == "WEATHER"]
    if readings != [(weather["site"], weather["stamp"], weather["humidity"])]:
        raise ValueError(f"Staged weather observation was not reproduced: {readings}")
    return (f"{len(suppliers)} suppliers, {sum(r[2] for r in suppliers)} of "
            f"{sum(r[1] for r in suppliers)} orders on time in full. "
            f"PART001: lot {candy['id']} ({candy['quantity']} packs). "
            f"Outdoor humidity: {weather['humidity']}% at {weather['stamp']}.")


def start(dataset, live):
    for program in ["docker", "bash"] + ([] if dataset else ["git"]):
        if not shutil.which(program):
            raise RuntimeError(f"{program} is required")
    if dataset and not (dataset / "productInventory.csv").is_file():
        raise ValueError("Point --dataset to the organizer's dataset directory.")
    if output(*COMPOSE, "ps", "--all", "--quiet"):
        raise RuntimeError("The crunchco-review project already has containers. "
                           "Leaving them untouched. Run docker compose -p crunchco-review ps -a.")
    reference = json.loads((ROOT / "verification/reference-20261211.json").read_text())
    with tempfile.TemporaryDirectory() as tmp:
        obs = Path(tmp) / "weather.json"
        if live:
            from weather import observation
            weather = observation()
        else:
            weather = json.loads((ROOT / "verification/native-http.json").read_text())["weatherObservation"]
        obs.write_text(json.dumps(weather))
        print("Weather:", "live feed" if live else "recorded observation", weather["stamp"], flush=True)
        subprocess.run([*COMPOSE, "up", "-d", "--no-recreate", "sco"], check=True)
        cid = output(*COMPOSE, "ps", "-aq", "sco")
        if not cid or len(cid.split()) != 1:
            raise RuntimeError("Expected exactly one review container.")
        print("Review container:", cid, flush=True)
        print("Waiting for InterSystems production startup...", flush=True)
        wait_ready(cid)
        command = ["bash", str(ROOT / "scripts/install.sh")]
        if dataset:
            command.append(str(dataset.resolve()))
        env = dict(os.environ, IRIS_CONTAINER=cid, RUSH_WEATHER_JSON=str(obs))
        subprocess.run(command, env=env, check=True, cwd=ROOT)
        log = output("docker", "exec", "-i", cid, "iris", "session", "IRIS", "-U", "SC", stdin=CHECK)
        print(verify(log, reference, weather))
        print(verify_stock(log, reference))
        print("Open http://localhost:52773/csp/sys/%25CSP.Portal.Home.zen")
        print("SC > Analytics > User Portal > Holiday Rush > Monday receiving")
        print("For the remaining examples: export IRIS_CONTAINER=" + cid)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, help="Local dataset folder from the pinned organizer revision")
    parser.add_argument("--live-weather", action="store_true", help="Use a current Open-Meteo reading")
    args = parser.parse_args()
    try:
        start(args.dataset, args.live_weather)
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
        sys.exit(f"Quick start stopped: {exc}")
