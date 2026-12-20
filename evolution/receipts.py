"""OpenEvolve benchmark for adding orders after priority bookings are frozen."""
import os
import sys
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluator import score
from reserve import capacity, choose, csv_lots, fifo, orders, prepare, totals


def after_booking(queue, stock, incoming):
    left = stock.copy()
    booked = fifo(sorted(queue), left)
    ids = {o.uid for o in booked}
    left["PART001"] = left.get("PART001", 0) + incoming
    return prepare([o for o in queue if o.uid not in ids], left, 0)


@lru_cache(maxsize=1)
def cases():
    root = Path(os.environ["RUSH_DATASET"])
    stock = capacity(csv_lots(root))
    groups = defaultdict(list)
    for order in orders(root, "Closed"):
        groups[order.due].append(order)
    tests = []
    for group in groups.values():
        if len(group) < 100:
            continue
        for packs in (5, 10, 25, 50):
            problem = after_booking(group, stock, packs)
            baseline = totals(choose(problem, [0, 0, 0, 0]))
            if baseline[0]:
                tests.append((problem, baseline))
    if not tests:
        raise ValueError("No feasible training additions")
    return tests


def evaluate(program_path):
    return score(program_path, cases)
