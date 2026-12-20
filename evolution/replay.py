"""Replay both OpenEvolve searches without a model, network or optimizer."""
import json
import os
from math import isclose
from pathlib import Path
from tempfile import TemporaryDirectory

import evaluator
import receipts
from reserve import POLICY, CUTOFF, capacity, choose, csv_lots, fifo, orders, totals

here = Path(__file__).resolve().parent


def replay(name, experiment, expected_cases):
    run = json.loads((here.parent / "verification" / name).read_text())
    if len(experiment.cases()) != expected_cases or experiment.evaluate(here / "seed.json")["combined_score"] != run["baseline"]:
        raise SystemExit("Unexpected dataset or baseline")
    if [t["iteration"] for t in run["trials"]] != list(range(1, 25)):
        raise SystemExit("Missing trial")
    scores = {}
    with TemporaryDirectory() as work:
        candidate = Path(work) / "proposal.json"
        for t in run["trials"]:
            if "skip" in t:
                continue
            candidate.write_text(t["weights"])
            metrics = experiment.evaluate(candidate)
            score = metrics["combined_score"]
            if not isclose(score, t["score"], abs_tol=1e-12):
                raise SystemExit("Score mismatch in trial " + str(t["iteration"]))
            scores[t["iteration"]] = score
            if t["iteration"] == run["selectedIteration"]:
                if json.loads(t["weights"]) != run["weights"] or any(
                    not isclose(value, run["metrics"][key], abs_tol=1e-12) for key, value in metrics.items()
                ):
                    raise SystemExit("Selected weights or metrics differ")
    if scores[run["selectedIteration"]] != max(scores.values()):
        raise SystemExit("Unexpected selection")
    print(f"{name}: {len(scores)} scores verified, {len(run['trials'])-len(scores)} unchanged proposals skipped.")
    print(f"Best policy {run['weights']} scores {max(scores.values()):.6f} across {expected_cases} closed-order replays.")
    return run["weights"]


if __name__ == "__main__":
    if replay("evolution.json", evaluator, 39) != json.loads(POLICY.read_text()):
        raise SystemExit("Shipped policy differs from the winning candidate")
    benchmark = replay("receipt-search.json", receipts, 52)
    data = Path(os.environ["RUSH_DATASET"])
    queue = [o for o in orders(data, "Open") if o.due <= CUTOFF]
    stock = capacity(csv_lots(data))
    booked = fifo(queue, stock.copy())
    additions = choose(receipts.after_booking(queue, stock, 7), benchmark)
    if totals(booked + additions) != (89, 182, 908318):
        raise SystemExit("Seven-pack receipt benchmark changed")
    print("Open orders with seven extra packs, immediate packing benchmark:", totals(booked + additions))
