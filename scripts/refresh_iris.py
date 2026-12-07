"""Build item-complete supplier facts from native SCO tables inside namespace SC."""
from collections import defaultdict
from datetime import date
from decimal import Decimal
import os
import iris

as_of = date.fromisoformat(os.environ.get("RUSH_AS_OF", "2026-12-11"))
# Use ODBC-formatted dates independent of the ObjectScript locale.
supplier_names = dict(iris.sql.exec("SELECT uid, name FROM SC_Data.Supplier"))
orders = iris.sql.exec("""
    SELECT o.uid, o.supplierId, %ODBCOUT(o.requestedDeliveryDate), l.uid, l.quantity
    FROM SC_Data.PurchaseOrder o JOIN SC_Data.PurchaseOrderLine l ON l.purchaseOrderId=o.uid
    WHERE o.requestedDeliveryDate<DATEADD(day,1,CAST(? AS DATE))""", as_of.isoformat())
ordered = defaultdict(list)
for order, supplier, due_date, line, quantity in orders:
    ordered[(order, supplier, str(due_date)[:10])].append((line, Decimal(str(quantity))))

receipts = defaultdict(list)
delivered = iris.sql.exec("""
    SELECT l.purchaseOrderLineId, %ODBCOUT(s.actualTimeOfArrival), l.quantityShipped
    FROM SC_Data.SupplyShipmentLine l JOIN SC_Data.SupplyShipment s ON s.uid=l.supplyShipmentId
    WHERE s.status='Delivered' AND s.actualTimeOfArrival<DATEADD(day,1,CAST(? AS DATE))""",
    as_of.isoformat())
for line, stamp, quantity in delivered:
    receipts[line].append((str(stamp)[:10], Decimal(str(quantity))))

for (order, supplier, due), items in ordered.items():
    timely = all(sum(q for arrival, q in receipts[line] if arrival <= due) >= needed for line, needed in items)
    complete = all(sum(q for _, q in receipts[line]) >= needed for line, needed in items)
    outcome = "On time in full" if timely else "Late complete" if complete else "Open shortage"
    iris.sql.exec("""INSERT OR UPDATE INTO Rush.OrderFact (SnapshotDay,OrderUid,Supplier,SupplierName,Outcome,Timely)
                     VALUES (CAST(? AS DATE),?,?,?,?,?)""", as_of.isoformat(), order, supplier, supplier_names[supplier], outcome, int(timely))
print(f"{len(ordered)} native purchase-order facts loaded for {as_of}")
