"""Minimum fresh PART001 packs to reach a given order count at the Dec 11 snapshot."""
import argparse
import csv
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import reserve

CANDY = "PART001"
FIELDS = ("protect_through", "held_lot", "fixed_filled", "fixed_waiting",
          "packs_left", "later_without_candy", "date_priority", "policy",
          "order_limit", "target", "extra_if_replanned", "extra_keep_bookings")


def extra(costs, wanted, available):
    """Sorted per-order costs. None means even unlimited candy cannot suffice."""
    if wanted <= 0:
        return 0
    if wanted > len(costs):
        return None
    return max(0, sum(costs[:wanted]) - available)


def analyze(queue, lots, weights, day, hold, target):
    bins = [row for row in lots[CANDY] if row[1] != hold]
    if hold and len(bins) != len(lots[CANDY]) - 1:
        raise ValueError("Unknown or ambiguous held lot")
    usable = dict(lots, **{CANDY: bins})
    stock = reserve.capacity(usable)
    # The one-component calculation is exact only when every other component
    # could cover the full queue, even before we exclude the waiting prefix.
    demand = Counter()
    for order in queue:
        demand.update(order.needs)
    if set(demand - Counter(stock)) - {CANDY}:
        raise ValueError("Another component is short. Recompute with full order constraints.")
    base, proposed, _ = reserve.compare(queue, usable, weights, day)
    fixed = [o for o in base if o.due <= day]
    late = [o for o in queue if o.due > day]
    booked = {o.uid for o in base}

    def packs(order):
        return order.needs.get(CANDY, 0)

    left = stock[CANDY] - sum(map(packs, fixed))
    spare = stock[CANDY] - sum(map(packs, base))
    if min(left, spare) < 0:
        raise ValueError("Bookings exceed physical stock")
    costs = sorted(map(packs, late))
    waiting = sorted(packs(o) for o in late if o.uid not in booked)
    used, limit = 0, len(fixed)
    for cost in costs:
        if used + cost > left:
            break
        used += cost
        limit += 1
    return dict(zip(FIELDS, (
        day.isoformat(), hold or "none", len(fixed), len(queue) - len(late) - len(fixed),
        left, costs.count(0), len(base), len(proposed), limit, target,
        extra(costs, target - len(fixed), left),
        extra(waiting, target - len(base), spare),
    )))


def results(data, target):
    queue = [o for o in reserve.orders(data, "Open") if o.due <= reserve.CUTOFF]
    lots = reserve.csv_lots(data)
    weights = json.loads(reserve.POLICY.read_text())
    for day in (14, 15, 16):
        for held in [""] + [uid for _, uid, _ in lots[CANDY]]:
            yield analyze(queue, lots, weights, date(2026, 12, day), held, target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--target", type=int, default=89, help="minimum complete orders")
    args = parser.parse_args()
    if args.target < 1:
        parser.error("target must be positive")
    output = csv.DictWriter(sys.stdout, fieldnames=FIELDS, lineterminator="\n")
    output.writeheader()
    for result in results(args.dataset, args.target):
        output.writerow({k: "unreachable" if v is None else v for k, v in result.items()})
