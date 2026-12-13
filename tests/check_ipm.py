"""Exercise the released IPM archive on an isolated SCO instance and compare to CSV."""
import argparse
import csv
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import time
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMAGE = "containers.intersystems.com/intersystems/supplychainorchestrator-community:2026.1-1.7.3"
ARCHIVE = ROOT / "ipm/crunchco-lots-1.0.0.tgz"
INSTALLER = "dd992e92e0958c5cbcb304d7cb73abece561a1b35e76bf1e83746e5fdc070908"
INVENTORY = "18791bc28acfb60d9817953a66834a31b1417be0d794702c0a09ca5274315104"
SNAPSHOT = date(2026, 12, 11)
WAREHOUSE = "LOC-WARE-001"


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def docker(*args, stdin=None):
    proc = subprocess.run(["docker", *args], text=True, input=stdin, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, timeout=150)
    if proc.returncode:
        raise RuntimeError(proc.stdout[-1500:])
    return proc.stdout


def session(cid, namespace, code, *required):
    log = docker("exec", "-i", cid, "iris", "session", "IRIS", "-U", namespace,
                 stdin=code + "\nhalt\n")
    log = re.sub(r"\x1b\[[0-9;]*m", "", log)
    if any(word not in log for word in required) or "ERROR" in log or "FAILED" in log:
        raise RuntimeError(log[-1800:])
    return log


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def cases(products, stock):
    for product in products:
        yield product, WAREHOUSE, SNAPSHOT
    for item in stock:
        expiry = date.fromisoformat(item["ExpirationDate"][:10])
        for delta in (21, 22):
            yield item["ProductId"], WAREHOUSE, expiry - timedelta(days=delta)
    yield "PART004", "NO-SUCH-SITE", SNAPSHOT
    yield "NO-SUCH-PRODUCT", WAREHOUSE, SNAPSHOT


def reference(stock, product, site, ship_day):
    # Calendar days, irrespective of the stored hour of expiry.
    options = [row for row in stock
               if row["ProductId"] == product and row["LocationId"] == site
               and Decimal(row["Quantity"]) > 0
               and (date.fromisoformat(row["ExpirationDate"][:10]) - ship_day).days > 21]
    lot = None
    if options:
        x = min(options, key=lambda r: (r["ExpirationDate"], r["id"]))
        lot = dict(id=x["id"], quantity=Decimal(x["Quantity"]), expires=x["ExpirationDate"])
    return dict(product=product, site=site, asOf=ship_day.isoformat(),
                excludeThrough=(ship_day + timedelta(days=21)).isoformat(), lot=lot)


def query(cid, requests):
    lines = []
    for product, site, day in requests:
        if not all(re.fullmatch(r"[A-Z0-9-]+", x) for x in (product, site)):
            raise ValueError("Unexpected product or site identifier")
        lines.append(f'write "RESULT=",##class(Rush.Lots).Next("{product}","{site}",'
                     f'$zdateh("{day}",3)).%ToJSON(),!')
    log = session(cid, "SC", "\n".join(lines), "RESULT=")
    rows = [json.loads(line[7:], parse_float=Decimal)
            for line in log.splitlines() if line.startswith("RESULT=")]
    if len(rows) != len(requests):
        raise RuntimeError(f"{len(rows)} responses to {len(requests)} queries. {log[-450:]}")
    return rows


def check(cid, dataset, installer, staged):
    for path, target in [(installer, "ipm.xml"), (ARCHIVE, ARCHIVE.name),
                         (ROOT / "scripts/load_iris.py", "load_iris.py"), (staged, "rush-input")]:
        docker("cp", str(path), f"{cid}:/tmp/{target}")
    exists = 'write "Lots=",##class(%Dictionary.ClassDefinition).%ExistsId("Rush.Lots"),!'
    session(cid, "SC", exists, "Lots=0")
    session(cid, "%SYS", """set sc=$system.OBJ.Load("/tmp/ipm.xml","ck")
if sc'=1 do $system.Status.DisplayError(sc) zhalt 1
zpm "enable -map -ns SC"
zpm "version"
""", "0.10.11", "SC>")
    log = session(cid, "SC", f'zpm "load /tmp/{ARCHIVE.name}"\nzpm "list"\n{exists}',
                  "Activate SUCCESS", "Lots=1")
    if not re.search(r"crunchco-lots\s+1\.0\.0\b", log):
        raise RuntimeError(log[-1200:])
    session(cid, "SC", 'do ##class(%SYS.Python).Import("runpy")."run_path"("/tmp/load_iris.py")',
            "ProductInventory: 120 source keys verified", "SupplyShipmentLine: 2786 source keys verified")
    stock = read(dataset / "productInventory.csv")
    products = [p["ID"] for p in read(dataset / "products.csv")]
    requests = list(dict.fromkeys(cases(products, stock)))
    answers = query(cid, requests)
    for key, actual in zip(requests, answers):
        wanted = reference(stock, *key)
        if wanted != actual:
            raise ValueError(f"{key}: {actual} expected {wanted}")
    boundary = [row for row in answers if row["product"] == "PART004"
                and row["site"] == WAREHOUSE and row["asOf"] in ("2026-12-10", "2026-12-11")]
    if len(boundary) != 2 or len(set(products)) != 24:
        raise ValueError("Expected the pinned contest snapshot")
    return dict(image=IMAGE, architecture=docker("inspect", "--format", "{{.Architecture}}", IMAGE).strip(),
                ipm="0.10.11", installerSHA256=INSTALLER, namespace="SC", module="crunchco-lots",
                version="1.0.0", archiveSHA256=digest(ARCHIVE), inventorySHA256=INVENTORY,
                freshContainer=True, classBefore=False, classAfter=True, lots=len(stock),
                snapshotProducts=len(products), snapshotPickable=sum(
                    r["lot"] is not None for r in answers[:len(products)]),
                distinctQueries=len(requests), matched=len(answers), missingSiteAndProductChecked=True,
                remainingDaysTestedPerLot=[21, 22], boundary=sorted(boundary, key=lambda r: r["asOf"]))


def run(dataset, installer):
    if digest(installer) != INSTALLER or digest(dataset / "productInventory.csv") != INVENTORY:
        raise ValueError("Use the pinned IPM installer and contest inventory described in README.md")
    with tempfile.TemporaryDirectory() as tmp:
        staged = Path(tmp) / "stage"
        subprocess.run([sys.executable, str(ROOT / "scripts/stage.py"), str(dataset), str(staged)],
                       check=True)
        cid = docker("run", "--detach", "--pull=never", "--network=none", IMAGE).splitlines()[-1]
        if not re.fullmatch("[a-f0-9]{64}", cid):
            raise RuntimeError(f"Expected Docker to return a container ID, got {cid!r}")
        try:
            for _ in range(90):
                if "Interoperability System Startup Complete" in docker("logs", cid):
                    return check(cid, dataset, installer, staged)
                time.sleep(2)
            raise TimeoutError("SCO did not finish starting")
        finally:
            try:
                docker("stop", "-t", "45", cid)
            finally:
                docker("rm", "-fv", cid)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("installer", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.dataset, args.installer), indent=2))
