"""Build the public, offline-capable decision tool from the pinned training warehouse."""
import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "scripts"))
import reserve


def calls_from_sco(path):
    expected = json.loads((ROOT / "verification/backlog.json").read_text())
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected["extractSHA256"]:
        raise ValueError("Expected the verified Dec 11 SCO export")
    with path.open(newline="", encoding="utf-8") as f:
        calls = [{k: r[k] for k in ("supplier", "po", "shipments", "carrier", "missing", "due", "eta")}
                 for r in csv.DictReader(f) if r["product"].startswith("PART001 ")]
    return sorted(calls, key=lambda r: (r["due"], r["po"]))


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
    # Array position is the exact (committed date, placement date, full ID) tie-break.
    return dict(orders=[dict(id=o.uid, day=o.due.day, cents=o.cents, baskets=o.baskets,
                             needs=dict(sorted(o.needs.items()))) for o in queue],
                lots={p: [[e, uid, int(q)] for e, uid, q in lots[p]] for p in sorted(lots)},
                parts={r["ID"]: r["Name"] for r in reserve.rows(data, "products") if r["ID"] in lots},
                weights=weights, calls=calls)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--extract", type=Path, help="Optional verified bi/rill/backlog.csv")
    args = parser.parse_args()
    payload = json.dumps(make(args.dataset, args.extract), separators=(",", ":")).replace("<", r"\u003c")
    layout = (HERE / "layout.html").read_text(encoding="utf-8")
    code = (HERE / "planner.js").read_text(encoding="utf-8")
    notices = "\n".join((ROOT / x).read_text(encoding="utf-8") for x in ["LICENSE", "THIRD-PARTY-NOTICES.md"])
    import html
    page = layout.replace("/*CODE*/", code).replace("/*DATA*/", payload).replace("<!--NOTICES-->", html.escape(notices))
    (HERE / "index.html").write_text(page, encoding="utf-8")
