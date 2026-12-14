"""Audit the restock CSV and live policy using the original sales lines and a 0/1 DP."""
import argparse
from collections import Counter
from datetime import date
import json
from math import inf
from pathlib import Path
import sys

from check_wave import read, snapshot

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import reserve


def minimum_costs(candidates, required):
    """Least candy needed for exactly n whole orders, without using the greedy rule."""
    costs = [0]
    for uid in candidates:
        quantity = required[uid]["PART001"]
        costs.append(inf)
        for n in range(len(costs) - 1, 0, -1):
            costs[n] = min(costs[n], costs[n - 1] + quantity)
    return costs


def check(data, report):
    headers, required, _, _, stock, lots = snapshot(data)
    assert set(required) == set(headers)
    assert set(sum(required.values(), Counter()) - stock) <= {"PART001"}
    sequence = sorted(headers, key=lambda i: (headers[i]["CommittedShipDate"], headers[i]["PlacedDate"], i))
    candy_lots = {uid for uid, (part, _, _) in lots.items() if part == "PART001"}
    expected = {(f"2026-12-{day}", uid) for day in [14, 15, 16] for uid in candy_lots | {"none"}}
    assert len(expected) == 24

    # Collect the planner's actual decisions. Only the independent CSV data above
    # is used to compute the limits, demand, fixed orders and the stock balance.
    queue = [o for o in reserve.orders(data, "Open") if o.due <= reserve.CUTOFF]
    bins = reserve.csv_lots(data)
    weights = json.loads(reserve.POLICY.read_text())
    rows = read(report)
    for row in rows:
        day, hold = row["protect_through"], row["held_lot"]
        expected.remove((day, hold))
        available = stock.copy()
        if hold != "none":
            available["PART001"] -= lots[hold][2]
        locked = {i for i in headers if headers[i]["CommittedShipDate"] <= day}
        balance = available.copy()
        baseline = set()
        for i in sequence:
            if not (required[i] - balance):
                balance.subtract(required[i])
                baseline.add(i)
        fixed = baseline & locked
        future = headers.keys() - locked
        left = available["PART001"] - sum(required[i]["PART001"] for i in fixed)
        costs = minimum_costs(future, required)
        ceiling = len(fixed) + max(n for n, cost in enumerate(costs) if cost <= left)
        assert int(row["fixed_filled"]) == len(fixed)
        assert int(row["fixed_waiting"]) == len(locked - fixed)
        assert int(row["packs_left"]) == left
        assert int(row["later_without_candy"]) == sum(required[i]["PART001"] == 0 for i in future)
        assert int(row["date_priority"]) == len(baseline)
        assert int(row["order_limit"]) == ceiling

        allowed = dict(bins, PART001=[lot for lot in bins["PART001"] if lot[1] != hold])
        normal, proposal, _ = reserve.compare(queue, allowed, weights, date.fromisoformat(day))
        assert {o.uid for o in normal} == baseline
        chosen = {o.uid for o in proposal}
        assert chosen <= headers.keys() and (chosen & locked) == fixed
        assert not (sum((required[i] for i in chosen), Counter()) - available)
        assert int(row["policy"]) == len(proposal) == len(chosen) == ceiling

        if hold != "none" and day == "2026-12-14":
            # The supplier can bring ten packs if Sam moves the two displaced bookings.
            assert len(baseline - chosen) == 2 and len(chosen) == 79
            affordable = [i for i in future - chosen if required[i]["PART001"] == 1]
            assert len(affordable) >= 10

        target = int(row["target"])
        assert target >= 1
        keep_costs = minimum_costs(future - baseline, required)
        for key, candidates, budget, booked in [
            ("extra_if_replanned", costs, left, len(fixed)),
            ("extra_keep_bookings", keep_costs, balance["PART001"], len(baseline)),
        ]:
            n = max(0, target - booked)
            if n >= len(candidates):
                assert row[key] == "unreachable"
            else:
                packs = int(row[key])
                assert packs >= 0 and candidates[n] <= budget + packs
                if packs:
                    assert candidates[n] > budget + packs - 1
    assert not expected
    print("Verified 24 order limits, locked decisions, actual policy allocations and 48 restock thresholds.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O to enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("report", type=Path, nargs="?", default=ROOT / "verification/restock.csv")
    args = parser.parse_args()
    check(args.dataset, args.report)
