"""Build the public, offline-capable decision tool from the pinned training warehouse."""
import argparse
import csv
import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "scripts"))
import reserve
import reference


def calls_from_sco(path):
    expected = json.loads((ROOT / "verification/backlog.json").read_text())
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected["extractSHA256"]:
        raise ValueError("Expected the verified Dec 11 SCO export")
    with path.open(newline="", encoding="utf-8") as f:
        calls = [{k: r[k] for k in ("supplier", "po", "shipments", "carrier", "missing", "due", "eta")}
                 for r in csv.DictReader(f) if r["product"].startswith("PART001 ")]
    return sorted(calls, key=lambda r: (r["due"], r["po"]))


def evidence(data):
    """Keep the browser's read-only drill-downs tied to the checked SCO outputs."""
    def snapshot(name):
        return json.loads((ROOT / "verification" / (name + ".json")).read_text())

    native = snapshot("native-http")
    brief = reference.warehouse_brief(data, reserve.SNAPSHOT)
    if brief != snapshot("reference-20261211"):
        raise ValueError("Reference snapshot changed")
    suppliers = brief["suppliers"]
    for item in native["supplierKpi"]["values"]:
        result = suppliers[item["label"]]
        if item["details"] != {"baseValue": result["due"], "rawValue": result["onTimeInFull"]}:
            raise ValueError("Supplier totals differ from native KPI")
    queue = ROOT / "demo/shortages.csv"
    if hashlib.sha256(queue.read_bytes()).hexdigest() != snapshot("backlog")["extractSHA256"]:
        raise ValueError("Unexpected receiving export")
    with queue.open(encoding="utf-8", newline="") as f:
        followup = list(csv.DictReader(f))
    carriers = {r["ID"]: r["Name"] for r in reserve.rows(data, "carriers")}
    # This frozen export has one delivery trail per PO. Never collapse split
    # shipments into a call to an arbitrary carrier if the input changes.
    trails = {}
    for row in followup:
        path = tuple(row[k] for k in ("supplier", "due", "shipments", "carrier", "eta"))
        if row["as_of"] != reserve.SNAPSHOT.isoformat() or trails.setdefault(row["po"], path) != path:
            raise ValueError("Expected one Dec 11 delivery trail per short PO")
        shipment, carrier, eta = path[-3:]
        if (shipment, carrier, eta) != ("No open shipment",) * 3:
            if carrier not in carriers or "," in shipment or not eta.startswith("2026-12-"):
                raise ValueError("Review shipment trails before grouping calls")
    for row in suppliers.values():
        if len({x["po"] for x in followup if x["supplier"] == row["name"]}) != row["openShort"]:
            raise ValueError("Missing order count disagrees with SCO")
    inventory = data / "productInventory.csv"
    if hashlib.sha256(inventory.read_bytes()).hexdigest() != snapshot("ipm")["inventorySHA256"]:
        raise ValueError("Unexpected inventory")
    bins = {row["ID"]: [] for row in reserve.rows(data, "products")}
    for row in reserve.rows(data, "productInventory"):
        if row["LocationId"] == "LOC-WARE-001":
            units = Decimal(row["Quantity"])
            if units != int(units):
                raise ValueError("Lot quantity is not a whole number")
            bins[row["ProductId"]].append([row["ExpirationDate"], row["id"], int(units)])
    return dict(suppliers=list(suppliers.values()), followup=followup, carriers=carriers,
                inventory={k: sorted(v) for k, v in bins.items()},
                names={row["ID"]: row["Name"] for row in reserve.rows(data, "products")},
                cookies=sorted(r["ID"] for r in reserve.rows(data, "products")
                               if r["Category"] == "Cookies" and r["Type"] == "Part"),
                weather=native["weatherObservation"], replay=snapshot("alerts")["actions"])


def make(data, extract=None):
    saved = HERE / "calls.json"
    if extract:
        calls = calls_from_sco(extract)
        if saved.exists() and calls != json.loads(saved.read_text()):
            raise ValueError("Receiving trace has changed")
        saved.write_text(json.dumps(calls, indent=2) + "\n")
    calls = json.loads(saved.read_text())
    if len(calls) != 2 or sum(int(c["missing"]) for c in calls) != 650:
        raise ValueError("Unexpected receiving trace")
    queue = [o for o in reserve.orders(data, "Open") if o.due <= reserve.CUTOFF]
    lots = reserve.csv_lots(data)
    if any(q != int(q) for group in lots.values() for _, _, q in group):
        raise ValueError("This case expects whole units")
    weights = reserve.validate(json.loads(reserve.POLICY.read_text()))
    ref = json.loads((ROOT / "verification/wave.json").read_text())
    a, b, _ = reserve.compare(queue, lots, weights)
    for plan, key in [(a, "priority"), (b, "proposal")]:
        if reserve.totals(plan) != tuple(ref[key][k] for k in ("orders", "baskets", "cents")):
            raise ValueError("Reference plan mismatch")
    if len(queue) != ref["considered"] or len(lots["PART001"]) != 7 or ref["weights"] != weights:
        raise ValueError("Use the pinned contest snapshot and policy")
    customers = {}
    for row in reserve.rows(data, "customers"):
        if row["ID"] in customers or not row["Name"].strip():
            raise ValueError("Expected one name per customer ID")
        customers[row["ID"]] = row["Name"]
    accounts = {r["ID"]: r["CustomerId"] for r in reserve.rows(data, "salesOrders") if r["Status"] == "Open"}
    used = {accounts[o.uid] for o in queue}
    # Array position is the exact (committed date, placement date, full ID) tie-break.
    return dict(customers={k: customers[k] for k in sorted(used)},
                orders=[dict(id=o.uid, customer=accounts[o.uid], day=o.due.day, cents=o.cents, baskets=o.baskets,
                             needs=dict(sorted(o.needs.items()))) for o in queue],
                lots={p: [[e, uid, int(q)] for e, uid, q in lots[p]] for p in sorted(lots)},
                parts={r["ID"]: r["Name"] for r in reserve.rows(data, "products") if r["ID"] in lots},
                weights=weights, calls=calls, checks=evidence(data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--extract", type=Path, help="Optional verified bi/rill/backlog.csv")
    args = parser.parse_args()
    payload = json.dumps(make(args.dataset, args.extract), separators=(",", ":")).replace("<", r"\u003c")
    layout = (HERE / "layout.html").read_text(encoding="utf-8")
    code = (HERE / "planner.js").read_text(encoding="utf-8")
    code += (ROOT / "scripts/receipts.js").read_text(encoding="utf-8")
    code += (HERE / "checks.js").read_text(encoding="utf-8")
    notices = "\n".join((ROOT / x).read_text(encoding="utf-8") for x in ["LICENSE", "THIRD-PARTY-NOTICES.md"])
    import html
    page = layout.replace("/*CODE*/", code).replace("/*DATA*/", payload).replace("<!--NOTICES-->", html.escape(notices))
    (HERE / "index.html").write_text(page, encoding="utf-8")
