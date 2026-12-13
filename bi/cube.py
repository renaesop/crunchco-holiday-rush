"""Read the receiving pivots from the local SC namespace or the recorded run."""
from datetime import date, datetime
from pathlib import Path
import json
import math
import re
import subprocess

EXAMPLE = Path(__file__).resolve().parents[1] / "verification" / "receiving-bi.json"
MEASURES = {"On time in full": "On time", "Late complete": "Late", "Open shortage": "Short"}
BY_SHORT = "Open shortages"
BY_RATE = "Lowest on-time rate"


def read(container):
    if not container:
        return json.loads(EXAMPLE.read_text(encoding="utf-8"))
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", container):
        raise ValueError("Set IRIS_CONTAINER to one local container ID or name.")
    result = subprocess.run(
        ["docker", "exec", "-i", container, "iris", "session", "IRIS", "-U", "SC"],
        input="do ##class(Rush.ReceivingBI).Print()\nhalt\n",
        timeout=45, capture_output=True, check=True, text=True,
    )
    matches = [line[8:] for line in result.stdout.splitlines() if line.startswith("RUSH-BI:")]
    if len(matches) != 1:
        raise ValueError("No unique IRIS BI result. Check the installation.")
    return json.loads(matches[0])


def count(n):
    if type(n) is not int or n < 0:
        raise ValueError("Invalid order count.")
    return n


def reconcile(data):
    """Require the cross-tab and both saved supplier pivots to agree before ranking."""
    date.fromisoformat(data["asOf"])
    vendors = {}
    for name, due, on_time, rate in data["Supplier reliability"]:
        if not name or name in vendors or not count(due) or count(on_time) > due:
            raise ValueError("Invalid row in Supplier reliability.")
        if not math.isclose(rate, 100 * on_time / due, abs_tol=0.005):
            raise ValueError("The cube's OTIF rate disagrees with its counts.")
        vendors[name] = {"Supplier": name, "Due": due, "OTIF %": rate,
                         "On time": 0, "Late": 0, "Short": 0}

    seen = set()
    for name, outcome, qty in data["Outcome by supplier"]:
        if (name, outcome) in seen:
            raise ValueError("Duplicate cell in the drill-down.")
        seen.add((name, outcome))
        vendors[name][MEASURES[outcome]] = count(qty)
    for name, due, on_time, _ in data["Supplier reliability"]:
        row = vendors[name]
        if on_time != row["On time"] or due != sum(row[k] for k in MEASURES.values()):
            raise ValueError("The drill-down disagrees with Supplier reliability.")
    totals = {}
    for outcome, qty in data["Order outcomes"]:
        key = MEASURES[outcome]
        if key in totals:
            raise ValueError("Duplicate outcome total.")
        totals[key] = count(qty)
    if not vendors or any(sum(row[k] for row in vendors.values()) != totals.get(k, 0)
                          for k in MEASURES.values()):
        raise ValueError("The drill-down disagrees with Order outcomes.")
    weather = {}
    for stamp, humidity in data["Outdoor humidity"]:
        datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ")
        if stamp in weather or not 0 <= humidity <= 100:
            raise ValueError("Invalid humidity observation.")
        weather[stamp] = humidity
    return list(vendors.values()), sorted(weather.items())


def rank(rows, mode):
    if mode == BY_SHORT:
        return sorted(rows, key=lambda r: (-r["Short"], r["OTIF %"], r["Supplier"]))
    return sorted(rows, key=lambda r: (r["OTIF %"], -r["Short"], r["Supplier"]))
