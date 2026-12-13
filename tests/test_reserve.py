import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from reserve import Order, PROTECT, SNAPSHOT, cents, compare, fifo, picks, safe_lots, validate


def order(uid, needs, value=100, due=date(2026, 12, 20)):
    return Order(due, SNAPSHOT, uid, value, 1, needs)


class ReservationTests(unittest.TestCase):
    def test_day_21_and_tied_expiry(self):
        lots = safe_lots([("a", "bad", 8, "2027-01-01 23:59:59"),
                          ("a", "z", 2, "2027-01-02 00:00:00"),
                          ("a", "b", 1, "2027-01-02 00:00:00")])
        picks_for_two = list(picks([order("x", {"a": 2})], lots))
        self.assertEqual([(p[2], p[3]) for p in picks_for_two], [("b", "1"), ("z", "1")])
        self.assertEqual(len(lots["a"]), 2)

    def test_no_partial_debit(self):
        stock = {"a": 2}
        a, b = order("a", {"a": 2, "missing": 1}), order("b", {"a": 2})
        self.assertEqual(fifo([a, b], stock), [b])

    def test_lower_value_or_locked_orders_keep_priority(self):
        lots = safe_lots([("a", "x", 2, "2027-01-10")])
        for due, value in [(PROTECT, 100), (date(2026, 12, 20), 500)]:
            items = [order("a", {"a": 2}, value, due), order("b", {"a": 1}), order("c", {"a": 1})]
            a, b, changed = compare(items[::-1], lots, [100, 0, 0, 0])
            self.assertFalse(changed)
            self.assertEqual(a, b)
            self.assertEqual(a, [items[0]])

    def test_no_executable_candidate_or_negative_weight(self):
        for value in (None, "print(1)", [False, 0, 0, 0], [1, -1, 0, 0], [1, 0, 0, 101]):
            self.assertRaises(ValueError, validate, value)

    def test_currency(self):
        self.assertEqual(cents("124.97999999999999"), 12498)
        self.assertRaises(ValueError, cents, "2.345")
