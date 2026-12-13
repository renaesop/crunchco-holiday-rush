"""Independently compare every stored lot and both shelf-life pivots to the CSV."""
import argparse
import csv
from datetime import date, timedelta
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from quickstart import verify_stock
from reference import shelf_life

QUERY = """set st=$system.SQL.Execute("SELECT LotUid,Component,ShelfBand,Packs FROM Rush.StockFact ORDER BY LotUid")
while st.%Next() { write !,"LOT:",st.%GetData(1),"|",st.%GetData(2),"|",st.%GetData(3),"|",st.%GetData(4),! }
do ##class(Rush.ReceivingBI).Print()
halt
"""


def compare(path, log):
    today = date(2026, 12, 11)
    limit = today + timedelta(weeks=3)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        inventory = list(csv.DictReader(stream))
    wanted = {}
    edge = []
    for row in inventory:
        units = Decimal(row["Quantity"])
        if row["LocationId"] != "LOC-WARE-001" or units <= 0:
            continue
        uid = row["id"]
        if uid in wanted:
            raise ValueError(f"Duplicate source lot {uid}")
        expiry = date.fromisoformat(row["ExpirationDate"][:10])
        label = "Ship 22+ days" if expiry > limit else "Expired" if expiry < today else "Hold 0-21 days"
        wanted[uid] = row["ProductId"], label, units
        if expiry in (limit, limit + timedelta(days=1)):
            edge.append(dict(item=row["ProductId"], date=expiry.isoformat(), packs=int(units), band=label))
    found = {}
    for line in log.splitlines():
        if line.startswith("LOT:"):
            uid, part, label, qty = line[4:].split("|")
            if uid in found:
                raise ValueError(f"Duplicate IRIS lot {uid}")
            found[uid] = part, label, Decimal(qty)
    mismatch = [key for key in wanted.keys() | found.keys() if wanted.get(key) != found.get(key)]
    if mismatch:
        raise ValueError(f"{len(mismatch)} lots differ, including {min(mismatch)}")
    ref = shelf_life(inventory, today)
    message = verify_stock(log, {"asOf": today.isoformat(), "shelfLife": ref})
    return dict(asOf=today.isoformat(), inventorySHA256=hashlib.sha256(path.read_bytes()).hexdigest(),
                sourceRows=len(inventory), matchedLots=len(found), items=len(ref["byItem"]),
                cutoffExamples=edge, result=message)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("container", help="Running local contest container")
    args = parser.parse_args()
    result = subprocess.run(["docker", "exec", "-i", args.container, "iris", "session", "IRIS", "-U", "SC"],
                            input=QUERY, text=True, stdout=subprocess.PIPE, check=True, timeout=60)
    print(json.dumps(compare(args.dataset / "productInventory.csv", result.stdout), indent=2))
