"""Plan one warehouse pickup day in Embedded Python. No stock is written."""
import csv
from collections import defaultdict
from datetime import date, time, timedelta
from decimal import Decimal
from pathlib import Path

import iris


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        yield from csv.DictReader(source)


def plan(day, site):
    kits = defaultdict(dict)
    for row in read_csv(Path("/tmp/rush-input/BOM.csv")):
        basket, part, qty = row["ProductId"], row["ItemId"], int(row["Quantity"])
        if (row["Is Alternate"] != "NO" or row["Parent Item Id"] or
                row["Unit of Measure"] != "EACH" or part in kits[basket] or qty <= 0):
            raise ValueError(f"Expected a flat bill with unique parts: {basket}/{part}")
        kits[basket][part] = qty

    requests = sorted(read_csv(Path(__file__).with_name("pickups.csv")),
                      key=lambda r: (time.fromisoformat(r["pickup"]), r["order"]))
    if len({r["order"] for r in requests}) != len(requests):
        raise ValueError("Duplicate pickup order")

    # The first safe instant is midnight on day 22. Consume earliest expiry first.
    first_safe = day + timedelta(days=22)
    stock = defaultdict(dict)
    rows = iris.sql.exec("""
        SELECT productId, uid, quantity
        FROM SC_Data.ProductInventory
        WHERE siteLocationId=? AND quantity>0 AND UPPER(quantityUom)='EACH'
          AND expirationDate >= CAST(? AS TIMESTAMP)
        ORDER BY expirationDate, uid""", site, f"{first_safe} 00:00:00")
    for part, lot, units in rows:
        stock[part][lot] = Decimal(str(units))

    print(f"{site} | {day} | exclude through {first_safe - timedelta(days=1)}")
    packed = held = 0
    for row in requests:
        basket, units = row["basket"], int(row["units"])
        if basket not in kits or units <= 0:
            raise ValueError(f"Invalid pickup: {row['order']}")
        required = {part: n * units for part, n in kits[basket].items()}
        label = f"{row['pickup']} {row['order']} {units} x {basket}"
        missing = []
        for part, need in required.items():
            deficit = need - sum(stock[part].values())
            if deficit > 0:
                missing.append(f"{part} x {deficit:g}")
        if missing:
            # Check the entire basket before allocating even its first component.
            print(label, "HOLD | short", ", ".join(missing))
            held += units
            continue
        print(label, "PACK")
        packed += units
        for part, need in required.items():
            for lot, available in stock[part].items():
                take = min(need, available)
                if take:
                    print(f"  {part} {lot} x {take:g}")
                    stock[part][lot] -= take
                    need -= take
                if not need:
                    break
    print(f"PACK {packed} baskets | HOLD {held} baskets")


plan(date(2026, 12, 11), "LOC-WARE-001")
