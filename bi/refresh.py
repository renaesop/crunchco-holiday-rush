"""Refresh the local Rill extract only after an entire, reconciled SCO export."""
from collections import Counter
import csv
import json
import os
from pathlib import Path
import subprocess
import tempfile

from cube import read, reconcile


def verify(output, pivots):
    data = [json.loads(s[len("RUSH-LINE:"):]) for s in output.splitlines()
            if s.startswith("RUSH-LINE:")]
    end = [s for s in output.splitlines() if s.startswith("RUSH-COUNT:")]
    if end != [f"RUSH-COUNT:{len(data)}"] or not data:
        raise ValueError("Missing or incomplete backlog. No extract written.")
    if len({r["line_id"] for r in data}) != len(data):
        raise ValueError("Duplicate order line.")
    orders = {}
    for row in data:
        if (row["as_of"] != pivots["asOf"] or row["missing"] <= 0
                or orders.setdefault(row["po"], row["supplier"]) != row["supplier"]):
            raise ValueError("Inconsistent snapshot, quantity or supplier.")
    vendors, _ = reconcile(pivots)
    if Counter(orders.values()) != Counter({v["Supplier"]: v["Short"] for v in vendors if v["Short"]}):
        raise ValueError("Order counts disagree with the IRIS BI supplier pivot.")
    return data


if __name__ == "__main__":
    container = os.environ.get("IRIS_CONTAINER")
    if not container:
        raise SystemExit("Set IRIS_CONTAINER to an installed SCO container.")
    pivots = read(container)
    session = subprocess.run(
        ["docker", "exec", "-i", container, "iris", "session", "IRIS", "-U", "SC"],
        input='do ##class(%SYS.Python).Import("runpy")."run_path"("/tmp/holiday-rush/scripts/backlog.py")\nhalt\n',
        text=True, capture_output=True, check=True, timeout=90)
    data = verify(session.stdout, pivots)
    dest = Path(__file__).resolve().parent / "rill" / "backlog.csv"
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        file = Path(tmp) / dest.name
        with file.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(data)
        os.replace(file, dest)
    print(f"{pivots['asOf']} • {len(data)} short lines across {len({r['po'] for r in data})} orders → {dest}")
