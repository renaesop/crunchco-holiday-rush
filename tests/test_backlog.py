"""Receipt boundaries and failure modes for the Rill drill-down."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "bi")]
from backlog import rows
from refresh import verify

DAY = "2026-12-11"


def line(uid="L1", due=DAY):
    return "PO1", "A", due, uid, "PART001", "Cane", 10, "Each"


def leg(status, qty, actual, number="1"):
    return "L1", status, actual, qty, "Each", number, "CAR002", DAY


class Backlog(unittest.TestCase):
    def test_split_receipts_and_stale_eta(self):
        legs = [leg("Delivered", 3, DAY), leg("Delivered", 2, "2026-12-10", "2"),
                leg("Delivered", 5, "2026-12-12", "3"), leg("Shipped", 5, None, "4")]
        first, second = rows(DAY, [line(), line("L2", "2026-12-09")], legs, {"PART001": 14})
        self.assertEqual((first["missing"], first["shipments"], first["urgency"]),
                         (5, "4", "Due today"))
        self.assertEqual((second["missing"], second["days"], second["target"]),
                         (10, 2, "PART001 · 14 needed"))

    def test_surplus_stays_on_its_line(self):
        short, = rows(DAY, [line(), line("L2"), line("L3", "2026-12-12")],
                      [leg("Delivered", 15, DAY)], {})
        self.assertEqual((short["line_id"], short["missing"]), ("L2", 10))

    def test_inconsistent_units_and_duplicate_lines(self):
        for lines in [[line()[:-1] + ("Box",)], [line(), line()]]:
            with self.assertRaises(ValueError):
                list(rows(DAY, lines, [], {}))

    def test_two_lines_are_one_call_and_stale_output_fails(self):
        pivots = {"asOf": DAY, "Supplier reliability": [["A", 1, 0, 0]],
                  "Outcome by supplier": [["A", "Open shortage", 1]],
                  "Order outcomes": [["Open shortage", 1]], "Outdoor humidity": []}
        body = "".join("RUSH-LINE:" + json.dumps(r) + "\n"
                       for r in rows(DAY, [line(), line("L2")], [], {}))
        complete = body + "RUSH-COUNT:2"
        self.assertEqual(2, len(verify(complete, pivots)))
        for invalid in [body, body + "RUSH-COUNT:1", complete.replace("L2", "L1"),
                        complete.replace(DAY, "2026-12-10"), complete.replace('"A"', '"B"')]:
            with self.assertRaises(ValueError):
                verify(invalid, pivots)


if __name__ == "__main__":
    unittest.main()
