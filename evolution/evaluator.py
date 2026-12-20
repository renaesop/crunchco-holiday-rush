"""Fit weights only on closed-order replays. Candidate files are data, never executed."""
import json
import os
import sys
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from reserve import capacity, choose, csv_lots, orders, prepare, totals, validate


@lru_cache(maxsize=1)
def cases():
    root = Path(os.environ["RUSH_DATASET"])
    stock = capacity(csv_lots(root))
    groups = defaultdict(list)
    for o in orders(root, "Closed"):
        groups[o.due].append(o)
    tests = []
    for group in groups.values():
        if len(group) < 100:
            continue
        # Preserve the earliest quarter. Use the open-order priority policy on
        # historical baskets, with different pressure on the inventory pool.
        for percent in (60, 100, 140):
            available = {p: n * percent // 100 for p, n in stock.items()}
            problem = prepare(group, available, len(group) // 4)
            tests.append((problem, totals(choose(problem, [0, 0, 0, 0]))))
    if not tests:
        raise ValueError("No training groups")
    return tests


def score(program_path, scenarios):
    try:
        weights = validate(json.loads(Path(program_path).read_text()))
    except (ValueError, TypeError):
        return {"combined_score": 0.0, "orders": 0.0, "baskets": 0.0, "value": 0.0}
    tests = scenarios()
    sums = [0., 0., 0.]
    for case, baseline in tests:
        result = totals(choose(case, weights))
        for i, (a, b) in enumerate(zip(result, baseline)):
            sums[i] += a / b
    n, q, usd = [s / len(tests) for s in sums]
    return dict(combined_score=0.5*n + 0.3*q + 0.2*usd, orders=n, baskets=q, value=usd)


def evaluate(program_path):
    return score(program_path, cases)
