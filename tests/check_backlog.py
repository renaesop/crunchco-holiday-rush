"""Cross-check the December contest extract independently against the original CSVs."""
from collections import Counter
from decimal import Decimal
from pathlib import Path
import csv
import json
import sys


def check(dataset, extract):
    def load(name):
        with (dataset / (name + ".csv")).open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    snapshot = "2026-12-11"
    shipments = {s["ID"] for s in load("supplyShipments")
                 if s["Status"] == "Delivered" and s["DeliveryDate"]
                 and s["DeliveryDate"][:10] <= snapshot}
    received = Counter()
    for row in load("supplyShipmentLines"):
        if row["ShipmentId"] in shipments:
            received[row["OrderLineId"]] += Decimal(row["Quantity"])
    orders = {o["ID"]: o for o in load("purchaseOrders") if o["RequestedDeliveryDate"] <= snapshot}
    vendors = {v["ID"]: v["Name"] for v in load("suppliers")}
    expected = {}
    for line in load("purchaseOrderLines"):
        order = orders.get(line["OrderId"])
        gap = Decimal(line["Quantity"]) - received[line["ID"]]
        if order and gap > 0:
            expected[line["ID"]] = (order["ID"], vendors[order["SupplierId"]], line["ProductId"],
                                    order["RequestedDeliveryDate"], gap)
    with extract.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    actual = {r["line_id"]: (r["po"], r["supplier"], r["product"].split(" · ")[0],
                             r["due"], Decimal(r["missing"])) for r in rows}
    if len(rows) != len(actual) or actual != expected or not rows:
        raise ValueError("Mismatch between native SCO and organizer purchase order lines.")
    needs = json.loads((Path(__file__).resolve().parents[1] / "verification/wave.json").read_text())
    focus = [r for r in rows if r["target"] != "Other components"]
    if (needs["extraToAvoidDeferrals"] != {"PART001": 14} or
            any(r["target"] != "PART001 · 14 needed" for r in focus) or
            {r["line_id"] for r in focus} != {k for k,v in expected.items() if v[2] == "PART001"}):
        raise ValueError("The filter does not match the recorded all-bookings requirement.")
    result = {}
    for label, group in (("all", rows), ("target", focus),
                         ("targetPastDue", [r for r in focus if r["due"] < snapshot])):
        result[label] = dict(lines=len(group), orders=len({r["po"] for r in group}),
                             units=sum(int(r["missing"]) for r in group),
                             overdue=sum(int(r["missing"]) for r in group if r["due"] < snapshot))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    check(Path(sys.argv[1]), Path(sys.argv[2]))
