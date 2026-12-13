"""Run with runpy in SC. Emit one row per short line, including its shipment trail."""
from collections import defaultdict
from datetime import date
from decimal import Decimal
import json
from pathlib import Path
import runpy
import tempfile


def rows(as_of, lines, shipments, needs):
    seen = set()
    received = defaultdict(Decimal)
    transit = defaultdict(list)
    for line, status, actual, qty, unit, shipment, carrier, eta in shipments:
        if str(unit).upper() != "EACH" or Decimal(str(qty)) < 0:
            raise ValueError("Expected nonnegative shipment quantities in Each.")
        if status == "Delivered" and actual and str(actual)[:10] <= as_of:
            received[line] += Decimal(str(qty))
        elif status == "Shipped":
            transit[line].append((shipment, carrier, str(eta)[:10] if eta else None))

    for order, supplier, due, line, part, product, qty, unit in lines:
        if line in seen or str(unit).upper() != "EACH" or Decimal(str(qty)) < 0:
            raise ValueError("Expected unique order lines and nonnegative quantities in Each.")
        seen.add(line)
        due = str(due)[:10]
        days = (date.fromisoformat(as_of) - date.fromisoformat(due)).days
        gap = Decimal(str(qty)) - received[line]
        if days < 0 or gap <= 0:
            continue
        if gap != int(gap):
            raise ValueError("Fractional pack shortage.")
        legs = sorted(transit[line])
        target = f"{part} · {needs[part]} needed" if part in needs else "Other components"
        yield dict(as_of=as_of, target=target, supplier=supplier, po=order, line_id=line,
                   product=f"{part} · {product}", due=due, days=days,
                   urgency="Past due" if days else "Due today", missing=int(gap),
                   carrier=", ".join(sorted({x[1] or "Unknown" for x in legs})) or "No open shipment",
                   shipments=", ".join(x[0] for x in legs) or "No open shipment",
                   eta=", ".join(x[2] or "Unknown" for x in legs) or "No open shipment")


def extract():
    import iris
    as_of = str(next(iter(iris.sql.exec(
        "SELECT %ODBCOUT(MAX(SnapshotDay)) FROM Rush.OrderFact")))[0])[:10]
    date.fromisoformat(as_of)
    lines = iris.sql.exec("""
        SELECT o.uid, v.name, %ODBCOUT(o.requestedDeliveryDate), l.uid, l.productId,
               p.name, l.quantity, l.unitOfMeasure
        FROM SC_Data.PurchaseOrder o
        JOIN SC_Data.PurchaseOrderLine l ON l.purchaseOrderId=o.uid
        JOIN SC_Data.Supplier v ON v.uid=o.supplierId
        JOIN SC_Data.Product p ON p.uid=l.productId
        WHERE o.requestedDeliveryDate<DATEADD(day,1,CAST(? AS DATE))
        ORDER BY o.uid,l.uid""", as_of)
    shipments = iris.sql.exec("""
        SELECT l.purchaseOrderLineId, s.status, %ODBCOUT(s.actualTimeOfArrival),
               l.quantityShipped, l.unitOfMeasure, s.uid, s.carrierId,
               %ODBCOUT(s.estimatedTimeOfArrival)
        FROM SC_Data.SupplyShipmentLine l JOIN SC_Data.SupplyShipment s
        ON s.uid=l.supplyShipmentId WHERE s.status IN ('Delivered','Shipped')""")
    # Compare with both booking plans on fresh native stock. Discard temporary pick lists.
    wave = runpy.run_path(str(Path(__file__).with_name("wave.py")), run_name="rush_wave")
    with tempfile.TemporaryDirectory() as tmp:
        plan = wave["export"](wave["orders"](Path("/tmp/rush-input"), "Open"),
                              wave["native_lots"](), Path(tmp))
    if plan["snapshot"] != as_of:
        raise ValueError("Reservation and receiving snapshots differ.")
    result = list(rows(as_of, lines, shipments, plan["extraToAvoidDeferrals"]))
    expected = set(uid for uid, in iris.sql.exec("""
        SELECT OrderUid FROM Rush.OrderFact
        WHERE SnapshotDay=CAST(? AS DATE) AND Outcome='Open shortage'""", as_of))
    if {r["po"] for r in result} != expected:
        raise ValueError("Open orders disagree with the installed IRIS receiving snapshot.")
    for item in result:
        print("RUSH-LINE:" + json.dumps(item))
    print("RUSH-COUNT:" + str(len(result)))


if __name__ in ("<run_path>", "__main__"):
    extract()
