"""Check the saved IRIS BI pivots against the independent raw CSV calculation."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bi"))
from cube import BY_RATE, BY_SHORT, rank, read, reconcile


class Receiving(unittest.TestCase):
    def setUp(self):
        self.data = read("")

    def test_all_vendor_counts(self):
        rows, weather = reconcile(self.data)
        raw = json.loads((ROOT / "verification/reference-20261211.json").read_text())
        self.assertEqual(self.data["asOf"], raw["asOf"])
        expected = {v["name"]: v for v in raw["suppliers"].values()}
        self.assertEqual(set(expected), {v["Supplier"] for v in rows})
        for row in rows:
            ref = expected[row["Supplier"]]
            self.assertEqual((row["Due"], row["On time"], row["Late"], row["Short"]),
                             (ref["due"], ref["onTimeInFull"], ref["lateCompleted"], ref["openShort"]))
            self.assertAlmostEqual(row["OTIF %"], ref["percent"], places=2)
        observation = json.loads((ROOT / "verification/native-http.json").read_text())["weatherObservation"]
        self.assertEqual(weather, [(observation["stamp"], observation["humidity"])])

    def test_two_work_queues(self):
        rows, _ = reconcile(self.data)
        queue = rank(rows, BY_SHORT)
        self.assertEqual([(row["Supplier"], row["Short"]) for row in queue[:2]],
                         [("Cocoa Ridge Chocolatiers", 8), ("Harvest Hollow Nut Co.", 8)])
        self.assertEqual(rank(rows, BY_RATE)[0]["Supplier"], "Prairie Crunch Snacks")

    def test_mismatched_cubes(self):
        for key in ("Order outcomes", "Outcome by supplier", "Supplier reliability"):
            data = read("")
            data[key][0][-1] += 1
            with self.subTest(key=key), self.assertRaises(ValueError):
                reconcile(data)

    def test_duplicate_cell(self):
        cells = self.data["Outcome by supplier"]
        cells.append(cells[0])
        with self.assertRaises(ValueError):
            reconcile(self.data)

    def test_invalid_observation(self):
        self.data["Outdoor humidity"][0][1] = 101
        with self.assertRaises(ValueError):
            reconcile(self.data)

    def test_no_silent_fallback(self):
        with patch("cube.subprocess.run", side_effect=FileNotFoundError):
            with self.assertRaises(FileNotFoundError):
                read("offline-container")

    def test_missing_zero_cells(self):
        rows, weather = reconcile({"asOf": "2026-12-11", "Outdoor humidity": [],
            "Supplier reliability": [["A", 9, 9, 100]],
            "Outcome by supplier": [["A", "On time in full", 9]],
            "Order outcomes": [["On time in full", 9]]})
        self.assertEqual((rows[0]["Short"], rows[0]["Late"], weather), (0, 0, []))


if __name__ == "__main__":
    unittest.main()
