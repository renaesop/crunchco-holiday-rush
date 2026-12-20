"""Print a reservation comparison and export two read-only, alternative pick lists."""
import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

# IRIS run_path does not add the script directory to the module path.
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
try:
    from reserve import (CUTOFF, POLICY, PROTECT, SITE, SNAPSHOT, capacity, compare,
                         csv_lots, orders, picks, safe_lots, totals)
finally:
    sys.path.pop(0)


def native_lots():
    import iris
    return safe_lots(iris.sql.exec("""
        SELECT productId, uid, quantity, %ODBCOUT(expirationDate)
        FROM SC_Data.ProductInventory
        WHERE siteLocationId=? AND quantity>0 AND UPPER(quantityUom)='EACH'
          AND expirationDate IS NOT NULL""", SITE))


def shortage(queue, lots):
    needed = Counter()
    for order in queue:
        needed.update(order.needs)
    return dict(sorted((needed - Counter(capacity(lots))).items()))


def export(inbox, lots, directory):
    directory.mkdir(exist_ok=True, parents=True)
    weights = json.loads(POLICY.read_text())
    queue = [o for o in inbox if o.due <= CUTOFF]
    first, proposed, changed = compare(queue, lots, weights)
    base = {o.uid for o in first}
    next_ids = {o.uid for o in proposed}
    both = base | next_ids
    union = [o for o in queue if o.uid in both]
    # Displaced orders appear first on the supervisor's call sheet.
    names = {(True, False): "Defer", (False, True): "Add", (False, False): "Wait",
             (True, True): "Keep"}
    decisions = []
    for o in queue:
        action = names[o.uid in base, o.uid in next_ids]
        decisions.append(dict(action=action, order=o.uid, due=o.due.isoformat(),
                              baskets=o.baskets, cents=o.cents, protected=o.due <= PROTECT,
                              candy=o.needs.get("PART001", 0)))
    decisions.sort(key=lambda r: list(names.values()).index(r["action"]))
    eligible = [o for o in queue if o.due <= PROTECT]
    summary = dict(snapshot=SNAPSHOT.isoformat(), through=CUTOFF.isoformat(),
                   protectThrough=PROTECT.isoformat(), considered=len(queue), open=len(inbox),
                   protected=len(eligible), protectedCovered=sum(o.uid in base for o in eligible),
                   weights=weights, changed=changed, newlyCovered=len(next_ids - base),
                   deferred=len(base - next_ids), extraToAvoidDeferrals=shortage(union, lots),
                   extraToCoverAll=shortage(queue, lots))
    with (directory / "decisions.csv").open("w", newline="") as f:
        out = csv.DictWriter(f, fieldnames=["action", "order", "due", "baskets", "cents", "protected", "candy"])
        out.writeheader()
        out.writerows(decisions)
    for name, plan in (("priority", first), ("proposal", proposed)):
        count, baskets, cents = totals(plan)
        lines = list(picks(plan, lots))
        summary[name] = dict(orders=count, baskets=baskets, cents=cents, picks=len(lines))
        with (directory / (name + ".csv")).open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["order", "part", "lot", "quantity", "expires"])
            writer.writerows(lines)
    (directory / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    template = (HERE / "wave.html").read_text(encoding="utf-8")
    # Optional ship-date forecast for integral SCO lots. Never round a receipt
    # into stock. Keep the original snapshot picks available independently.
    forecast = None
    if all(q == int(q) for group in lots.values() for _, _, q in group):
        forecast = dict(
            orders=[dict(id=o.uid, day=o.due.day, baskets=o.baskets, cents=o.cents,
                         needs=o.needs, booked=o.uid in base) for o in sorted(queue)],
            lots={p: [[e, uid, int(q)] for e, uid, q in group] for p, group in lots.items()},
            stock=capacity(lots), day=PROTECT.day)
    solver = (HERE / "receipts.js").read_text(encoding="utf-8")
    template = template.replace("/*SOLVER*/", solver)
    payload = json.dumps([summary, decisions, forecast], separators=(",", ":")).replace("<", r"\u003c")
    (directory / "index.html").write_text(template.replace("/*DATA*/", payload), encoding="utf-8")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(export(orders(args.dataset, "Open"), csv_lots(args.dataset), args.output), indent=2))
elif __name__ == "<run_path>":
    summary = export(orders(Path("/tmp/rush-input"), "Open"), native_lots(), Path("/tmp/rush-wave"))
    print(json.dumps(summary))
