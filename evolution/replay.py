"""Replay every scored OpenEvolve candidate without a model, network or optimizer."""
import json
from math import isclose
from pathlib import Path
from tempfile import TemporaryDirectory

from evaluator import cases, evaluate
from reserve import POLICY

here = Path(__file__).resolve().parent
run = json.loads((here.parent / "verification/evolution.json").read_text())
best = json.loads(POLICY.read_text())
if len(cases()) != 39 or evaluate(here / "seed.json")["combined_score"] != run["baseline"]:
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
        score = evaluate(candidate)["combined_score"]
        if not isclose(score, t["score"], abs_tol=1e-12):
            raise SystemExit("Score mismatch in trial " + str(t["iteration"]))
        scores[t["iteration"]] = score
        if t["iteration"] == run["selectedIteration"] and json.loads(t["weights"]) != best:
            raise SystemExit("Shipped policy differs from the winning candidate")
if scores[run["selectedIteration"]] != max(scores.values()) or best != run["weights"]:
    raise SystemExit("Unexpected selection")
for key, value in evaluate(POLICY).items():
    if not isclose(value, run["metrics"][key], abs_tol=1e-12):
        raise SystemExit("Unexpected metric " + key)
print(f"{len(scores)} scores verified, {len(run['trials'])-len(scores)} unchanged proposals skipped.")
print(f"Best policy {best} scores {max(scores.values()):.6f} across {len(cases())} closed-order replays.")
