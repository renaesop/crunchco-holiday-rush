"""Exercise the date boundary and catch inaccurate dashboard output without Docker."""
from copy import deepcopy
import csv
from datetime import date
import json
from pathlib import Path
import sys
import tempfile
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from check_stock import compare
from quickstart import verify_stock
from reference import shelf_life


def lot(expiry, quantity, site="LOC-WARE-001", unit="Each"):
    return dict(ProductId="PART001", LocationId=site, Quantity=quantity, UoM=unit,
                ExpirationDate=expiry + " 23:59:59", id="case-" + expiry)


class ShelfLife(unittest.TestCase):
    def setUp(self):
        self.expected = json.loads((ROOT / "verification/reference-20261211.json").read_text())
        self.pivots = json.loads((ROOT / "verification/receiving-bi.json").read_text())

    def check(self, data):
        return verify_stock("SC>\nRUSH-BI:" + json.dumps(data) + "\nSC>", self.expected)

    def test_exclude_through_twenty_first_day(self):
        rows = [lot("2026-12-10", 1), lot("2026-12-11", 2), lot("2027-01-01", 4),
                lot("2027-01-02", 8), lot("2027-01-03", 0), lot("2027-01-02", 32, "OFFSITE")]
        result = shelf_life(rows, date(2026, 12, 11))
        self.assertEqual(result["byItem"], {"PART001": [1, 6, 8]})
        self.assertEqual(result["bands"], {"Expired": [1, 1], "Hold 0-21 days": [2, 6],
                                         "Ship 22+ days": [1, 8]})

    def test_reject_incompatible_pack_counts(self):
        for row in [lot("2027-01-03", "2.1"), lot("2027-01-03", "4", unit="kg")]:
            with self.assertRaises(ValueError):
                shelf_life([row], date(2026, 12, 11))

    def test_lot_identity_even_when_totals_match(self):
        rows = [lot("2027-01-02", 10), lot("2027-01-03", 20)]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "lots.csv"
            with path.open("w", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            a = "LOT:case-2027-01-02|PART001|Ship 22+ days|"
            b = "LOT:case-2027-01-03|PART001|Ship 22+ days|"
            with self.assertRaisesRegex(ValueError, "2 lots differ"):
                compare(path, a + "20\n" + b + "10")
            with self.assertRaisesRegex(ValueError, "Duplicate IRIS lot"):
                compare(path, a + "10\n" + a + "20")

    def test_saved_pivots_match_the_snapshot(self):
        self.pivots["Packs by item"].reverse()
        self.assertIn("53123 of 122783", self.check(self.pivots))

    def test_summary_fails_for_wrong_lot_count_quantity_or_share(self):
        for field in [1, 2, 3]:
            data = deepcopy(self.pivots)
            data["Shelf life"][0][field] += 1
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.check(data)

    def test_same_total_wrong_item(self):
        first, second = self.pivots["Packs by item"][:2]
        first[-1], second[-1] = second[-1], first[-1]
        with self.assertRaisesRegex(ValueError, "by item"):
            self.check(self.pivots)

    def test_missing_and_duplicate_pivots(self):
        for name in ("Shelf life", "Packs by item"):
            for extra in (False, True):
                data = deepcopy(self.pivots)
                if extra:
                    data[name].append(data[name][0])
                else:
                    del data[name]
                with self.subTest(name=name, extra=extra), self.assertRaises(ValueError):
                    self.check(data)
        with self.assertRaises(ValueError):
            verify_stock("No IRIS result", self.expected)

    def test_dashboard_links_and_grid(self):
        source = (ROOT / "src/Rush/WarehouseDashboard.cls").read_text()
        root = ElementTree.fromstring(source[source.index("<items>"):source.index("</items>") + 8])
        ns = "{http://www.intersystems.com/deepsee/library}"
        pivots = {p.get("folderName") + "/" + p.get("name") + ".pivot" for p in root.findall(ns+"pivot")}
        dash = root.find(ns+"dashboard")
        cells = set()
        widgets = dash.findall(ns+"widget")
        self.assertEqual({w.get("name") for w in widgets}, {"Stock", "Humidity", "OpenOrders", "Suppliers"})
        for w in widgets:
            self.assertIn(w.get("dataSource"), pivots)
            row, col, h, width = (int(w.get(k)) for k in ("homeRowL", "homeColL", "rowSpanL", "colSpanL"))
            for i in range(row, row+h):
                for j in range(col, col+width):
                    self.assertTrue(0 <= i < int(dash.get("gridRows")) and 0 <= j < int(dash.get("gridCols")))
                    self.assertNotIn((i, j), cells)
                    cells.add((i, j))
