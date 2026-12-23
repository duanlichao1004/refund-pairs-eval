import copy
import csv
import json
import random
import tempfile
import unittest
from pathlib import Path

import refund_eval as r


class EvaluationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = r.load()

    def test_all_reference_outputs(self):
        for key, case in self.cases.items():
            with self.subTest(order=key):
                self.assertTrue(r.accepts(case, r.solve(case)))

    def test_one_change_per_pair(self):
        seen = set()
        for i in range(0, 144, 2):
            a, b = (self.cases[f"DEMO-{j:03}"] for j in (i, i + 1))
            x = copy.deepcopy(b)
            amount, request, success, key = x["refunds"]["r0"]
            self.assertIn(key, b["lines"])
            x["refunds"]["r0"] = (amount, request, success, None)
            self.assertEqual(a, x)
            for case in (a, b):
                seen.add(json.dumps(case, sort_keys=True))
            self.assertLessEqual(set(r.oracle(b).values()), set(r.oracle(a).values()))
        self.assertEqual(len(seen), 144)

    def test_conflict_is_not_zero(self):
        c = {"lines": {"a": (3000, 540)}, "refunds": {"r": (5000, 600, 620, None)}}
        self.assertTrue(r.accepts(c, {"state": "conflict"}))
        self.assertFalse(r.accepts(c, {"state": "exact", "minimum": 0, "maximum": 0}))

    def test_boundary_event_is_excluded(self):
        c = {"lines": {"a": (3000, 600)}, "refunds": {"r": (3000, 600, 620, None)}}
        self.assertEqual(r.solve(c), {"state": "exact", "minimum": 0, "maximum": 0})

    def test_reusing_one_line_is_impossible(self):
        c = {"lines": {"a": (3000, 660)}, "refunds": {
            "r1": (3000, 590, 600, None), "r2": (3000, 605, 710, None)}}
        self.assertEqual(r.solve(c), {"state": "conflict"})

    def test_many_assignments_can_agree(self):
        c = {"lines": {"a": (3000, 660), "b": (3000, 670)},
             "refunds": {"r": (3000, 600, 620, None)}}
        self.assertEqual(len(r.oracle(c)), 2)
        self.assertEqual(r.solve(c), {"state": "exact", "minimum": 3000, "maximum": 3000})

    def test_alternative_valid_witness(self):
        c = self.cases["DEMO-018"]
        ans = r.solve(c)
        ans["low_witness"]["r0"] = "b"
        self.assertTrue(r.accepts(c, ans))
        ans["high_witness"]["r0"] = "b"
        self.assertFalse(r.accepts(c, ans))

    def test_missing_evidence_and_invalid_types(self):
        c = self.cases["DEMO-018"]
        for item in (None, [], {}, {"state": "ambiguous", "minimum": 0, "maximum": 3000},
                     dict(r.solve(c), minimum=False), dict(r.solve(c), high_witness={"r0": []})):
            self.assertFalse(r.accepts(c, item))

    def test_submission_keys(self):
        with self.assertRaises(ValueError):
            r.score(self.cases, {"unknown": {}})
        with self.assertRaises(ValueError):
            json.loads('{"x":1,"x":2}', object_pairs_hook=r.unique_keys)

    def test_missing_counts_against_pair(self):
        pred = {k: r.solve(v) for k, v in self.cases.items()}
        del pred["DEMO-018"]
        scores = r.score(self.cases, pred)
        self.assertEqual((scores["pairs_passed"], scores["missing"]), (71, 1))

    def test_export_order_invariance(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("orders.csv", "refunds.csv"):
                with (r.DATA / name).open(encoding="utf-8-sig", newline="") as f:
                    header, *rows = csv.reader(f)
                with (Path(tmp) / name).open("w", encoding="utf-8", newline="") as f:
                    csv.writer(f).writerows(row[::-1] for row in [header, *rows[::-1]])
            self.assertEqual(r.load(Path(tmp)), self.cases)

    def test_full_replay(self):
        actual = r.audit(self.cases)
        self.assertEqual(actual, json.loads((r.DATA.parent / "results.json").read_text()))
        self.assertEqual(actual["state_or_bounds_changed"], 75)
        self.assertEqual(actual["wrong_clock"]["pairs_passed"], 27)
        self.assertEqual(actual["states"], {"conflict": 45, "ambiguous": 28, "exact": 71})

    def test_seeded_differential(self):
        rng = random.Random(7351)
        for _ in range(500):
            lines = {str(i): (rng.choice([10, 20]), rng.randrange(4))
                     for i in range(rng.randint(1, 5))}
            refunds = {str(i): (rng.choice([10, 20]), rng.randrange(4), 5,
                                rng.choice([None, None, *lines]))
                       for i in range(rng.randint(0, 4))}
            case = {"lines": lines, "refunds": refunds}
            self.assertTrue(r.accepts(case, r.solve(case)))


if __name__ == "__main__":
    unittest.main()
