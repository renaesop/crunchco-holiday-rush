"""Small cases for the Dec 11 candy replenishment calculation."""
from datetime import date
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from reserve import Order
from restock import CANDY, analyze


def order(uid, day, packs):
    return Order(date(2026, 12, day), date(2026, 12, 1), uid, 100, 1,
                 {"box": 1, **({CANDY: packs} if packs else {})})


class RestockTests(unittest.TestCase):
    def setUp(self):
        self.queue = [order("a", 13, 1), order("b", 15, 2),
                      order("c", 16, 1), order("d", 16, 1), order("e", 17, 0)]
        self.lots = {CANDY: [("2027-01-03", "c1", 1), ("2027-01-04", "c2", 2)],
                     "box": [("2027-01-05", "b1", 5)]}

    def plan(self, target, hold="", day=14):
        return analyze(self.queue, self.lots, [100, 10, 10, 10], date(2026, 12, day), hold, target)

    def test_swaps_and_lower_target(self):
        r = self.plan(4)
        self.assertEqual((r["date_priority"], r["order_limit"]), (3, 4))
        self.assertEqual((r["extra_if_replanned"], r["extra_keep_bookings"]), (0, 1))
        self.assertEqual(self.plan(1)["extra_keep_bookings"], 0)
        self.assertEqual(self.plan(5)["extra_if_replanned"], 2)

    def test_held_lot_and_waiting_prefix(self):
        r = self.plan(4, "c2", 15)
        self.assertEqual((r["fixed_filled"], r["fixed_waiting"]), (1, 1))
        self.assertEqual((r["extra_if_replanned"], r["extra_keep_bookings"]), (2, 2))
        self.assertIsNone(self.plan(5, "c2", 15)["extra_if_replanned"])

    def test_unspent_packs(self):
        self.queue = self.queue[:2]
        self.assertEqual(self.plan(2, "c1")["extra_keep_bookings"], 1)

    def test_invalid_hold_and_another_shortage(self):
        with self.assertRaisesRegex(ValueError, "held lot"):
            self.plan(4, "missing")
        self.lots["box"] = [("2027-01-05", "b1", 4)]
        with self.assertRaisesRegex(ValueError, "Another component"):
            self.plan(4)
