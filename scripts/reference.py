"""Independent snapshot checks for CrunchCo's warehouse decisions."""
import argparse
import csv
import json
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path


def load(directory, name):
    with (directory / f"{name}.csv").open(encoding="utf-8-sig", newline="") as rows:
        return list(csv.DictReader(rows))


def shelf_life(rows, as_of):
    """Reconcile lot counts and pack quantities directly from the organizer CSV."""
    bands = {name: [0, 0] for name in ("Expired", "Hold 0-21 days", "Ship 22+ days")}
    items = {}
    for row in rows:
        if row["LocationId"] != "LOC-WARE-001":
            continue
        quantity = Decimal(row["Quantity"])
        if quantity <= 0:
            continue
        if row["UoM"] != "Each" or int(quantity) != quantity:
            raise ValueError(f"Expected whole packs in lot {row['id']}")
        days = (date.fromisoformat(row["ExpirationDate"][:10]) - as_of).days
        band = "Expired" if days < 0 else "Hold 0-21 days" if days <= 21 else "Ship 22+ days"
        bands[band][0] += 1
        bands[band][1] += int(quantity)
        items.setdefault(row["ProductId"], [0, 0, 0])[list(bands).index(band)] += int(quantity)
    return {"bands": bands, "byItem": items}


def warehouse_brief(directory, as_of):
    suppliers = {row["ID"]: row["Name"] for row in load(directory, "suppliers")}
    products = {row["ID"]: row["Name"] for row in load(directory, "products")}
    orders = {row["ID"]: row for row in load(directory, "purchaseOrders")}
    shipments = {row["ID"]: row for row in load(directory, "supplyShipments")}
    lines = defaultdict(list)
    for row in load(directory, "purchaseOrderLines"):
        lines[row["OrderId"]].append((row["ID"], Decimal(row["Quantity"])))
    received = defaultdict(list)
    for row in load(directory, "supplyShipmentLines"):
        header = shipments[row["ShipmentId"]]
        if header["Status"] == "Delivered" and header["DeliveryDate"]:
            delivery = date.fromisoformat(header["DeliveryDate"][:10])
            if delivery <= as_of:
                received[row["OrderLineId"]].append((delivery, Decimal(row["Quantity"])))
    kpis = {key: dict(name=name, due=0, onTimeInFull=0, lateCompleted=0, openShort=0)
            for key, name in suppliers.items()}
    for key, order in orders.items():
        deadline = date.fromisoformat(order["RequestedDeliveryDate"][:10])
        if deadline > as_of or not lines[key]:
            continue
        kpi = kpis[order["SupplierId"]]
        kpi["due"] += 1
        timely = all(sum(q for day, q in received[line] if day <= deadline) >= qty
                     for line, qty in lines[key])
        complete = all(sum(q for _, q in received[line]) >= qty for line, qty in lines[key])
        kpi["onTimeInFull" if timely else "lateCompleted" if complete else "openShort"] += 1
    for kpi in kpis.values():
        kpi["percent"] = round(100 * kpi["onTimeInFull"] / kpi["due"], 2) if kpi["due"] else None
    first = {}
    risk = []
    cutoff = as_of + timedelta(days=21)
    inventory = load(directory, "productInventory")
    for row in inventory:
        if row["LocationId"] != "LOC-WARE-001" or Decimal(row["Quantity"]) <= 0:
            continue
        expiry = date.fromisoformat(row["ExpirationDate"][:10])
        item = row["ProductId"]
        lot = dict(id=row["id"], product=item, name=products[item], quantity=row["Quantity"],
                   expires=row["ExpirationDate"], location=row["LocationId"])
        if expiry <= cutoff:
            lot["reason"] = "expired" if expiry < as_of else "below shipping shelf life"
            risk.append(lot)
        elif item not in first or (lot["expires"], lot["id"]) < (first[item]["expires"], first[item]["id"]):
            first[item] = lot
    return dict(asOf=as_of.isoformat(), excludeThrough=cutoff.isoformat(), suppliers=kpis,
                firstUsableLot=first, unavailableLots=sorted(risk, key=lambda lot:(lot["expires"],lot["id"])),
                shelfLife=shelf_life(inventory, as_of))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--as-of", type=date.fromisoformat, default=date(2026, 12, 11))
    args = parser.parse_args()
    print(json.dumps(warehouse_brief(args.directory, args.as_of), ensure_ascii=False, indent=2))
