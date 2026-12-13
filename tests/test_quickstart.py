"""Exercise the SCO quick start without a Docker daemon."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import quickstart as q


class QuickStart(unittest.TestCase):
    def setUp(self):
        self.ref = json.loads((ROOT / "verification/reference-20261211.json").read_text())
        self.obs = json.loads((ROOT / "verification/native-http.json").read_text())["weatherObservation"]
        self.lines = ["SUPPLIER|{}|{}|{}".format(code, row["due"], row["onTimeInFull"])
                      for code, row in self.ref["suppliers"].items()]
        lot = self.ref["firstUsableLot"]["PART001"]
        self.lines.append("LOT|" + json.dumps({
            "excludeThrough": self.ref["excludeThrough"],
            "lot": {"id": lot["id"], "quantity": int(lot["quantity"]), "expires": lot["expires"]},
        }))
        self.lines.append("WEATHER|{site}|{stamp}|{humidity}".format(**self.obs))

    def check(self):
        return q.verify("\r\n".join(["SC>", *self.lines, "SC>"]), self.ref, self.obs)

    def test_reordered_facts(self):
        self.lines.reverse()
        self.assertIn("1006 of 1267", self.check())

    def test_same_total_wrong_suppliers(self):
        for i, delta in enumerate([1, -1]):
            left, count = self.lines[i].rsplit("|", 1)
            self.lines[i] = f"{left}|{int(count) + delta}"
        with self.assertRaisesRegex(ValueError, "Supplier"):
            self.check()

    def test_wrong_lot_or_date(self):
        valid = self.lines[-2]
        for key in ("excludeThrough", "id", "quantity", "expires"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "PART001"):
                self.lines[-2] = valid.replace(f'"{key}"', '"missing"')
                self.check()

    def test_weather_requires_one_matching_reading(self):
        valid = self.lines.pop()
        for readings in ([], [valid, valid], ["WEATHER|"], [valid.replace(self.obs["stamp"], "stale")]):
            with self.subTest(readings=readings), self.assertRaises(ValueError):
                q.verify("\n".join(self.lines + readings), self.ref, self.obs)

    def test_dont_reinstall_over_stopped_project(self):
        with patch.object(q.shutil, "which", return_value="present"), \
                patch.object(q, "output", return_value="existing") as query, \
                patch.object(q.subprocess, "run") as run:
            with self.assertRaisesRegex(RuntimeError, "already has containers"):
                q.start(None, False)
            query.assert_called_once_with(*q.COMPOSE, "ps", "--all", "--quiet")
            run.assert_not_called()

    def test_missing_dataset(self):
        with patch.object(q.shutil, "which", return_value="present"), patch.object(q, "output") as query:
            with self.assertRaisesRegex(ValueError, "dataset"):
                q.start(ROOT / "tests", False)
            query.assert_not_called()

    def test_stopped_container(self):
        with patch.object(q, "output", return_value="exited"), self.assertRaisesRegex(RuntimeError, "exited"):
            q.wait_ready("cid")

    def test_startup_timeout(self):
        with self.assertRaisesRegex(RuntimeError, "did not finish"):
            q.wait_ready("cid", seconds=0)

    def test_wait_for_production(self):
        with patch.object(q, "output", return_value="running"), \
                patch.object(q.subprocess, "check_output", side_effect=["IRIS", q.READY]), \
                patch.object(q.time, "sleep") as sleep:
            q.wait_ready("cid")
            sleep.assert_called_once_with(2)


if __name__ == "__main__":
    unittest.main()
