"""Coverage for the deterministic mock generator + full pipeline.

Boundaries pinned here: same-name never overwritten (identical and
diverged alike), sanitize-held beats review-only, incremental re-run
moves nothing, duplicates merge before counting.
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from src.butler import run_pipeline
from src.classify import classify
from src.diff import inventory
from src.mockgen import generate
from src.report import delta_report
from src.sanitize import is_clean, scan

ROOT = Path(__file__).resolve().parent.parent
MOCK_NAME = re.compile(r"^mock-[a-z]+(-[a-z]+)*-\d{3}$")


class TestMockGen(unittest.TestCase):
    def test_deterministic_same_seed(self):
        self.assertEqual(generate(seed=42), generate(seed=42))

    def test_different_seed_differs(self):
        self.assertNotEqual(set(generate(seed=42)["a"]),
                            set(generate(seed=7)["a"]))

    def test_realistic_scale_and_shape(self):
        m = generate()
        self.assertEqual((len(m["a"]), len(m["b"])), (240, 320))
        self.assertEqual(len(set(m["a"]) & set(m["b"])), 170)
        self.assertEqual(len(set(m["a"]) - set(m["b"])), 70)
        self.assertEqual(len(set(m["b"]) - set(m["a"])), 150)
        self.assertEqual(len(m["planted"]["leaky"]), 6)
        self.assertEqual(len(m["planted"]["review"]), 18)

    def test_all_names_are_synthetic_mock(self):
        m = generate()
        for name in list(m["a"]) + list(m["b"]):
            self.assertRegex(name, MOCK_NAME)

    def test_planted_leaky_blocked_rest_clean(self):
        m = generate()
        for name in m["planted"]["leaky"]:
            self.assertFalse(is_clean(m["b"][name]), name)
        leaky = set(m["planted"]["leaky"])
        for name, text in m["b"].items():
            if name not in leaky:
                self.assertTrue(is_clean(text), name)

    def test_invalid_sizes_rejected(self):
        with self.assertRaises(ValueError):
            generate(only_b=10, leaky=6, review=18)
        with self.assertRaises(ValueError):
            generate(common=10, diverged=11)

    def test_gen_mock_cli_and_materialize(self):
        out = subprocess.run(
            [sys.executable, "tools/gen_mock.py", "--seed", "42"],
            cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertIn("A=240 B=320", out.stdout)
        with tempfile.TemporaryDirectory() as td:
            subprocess.run(
                [sys.executable, "tools/gen_mock.py", "--out", td,
                 "--common", "3", "--diverged", "1", "--only-a", "2",
                 "--only-b", "4", "--leaky", "1", "--review", "1"],
                cwd=ROOT, capture_output=True, text=True, check=True)
            self.assertEqual(len(inventory(Path(td) / "lib-a")), 5)
            self.assertEqual(len(inventory(Path(td) / "lib-b")), 7)
            self.assertTrue((Path(td) / "manifest.json").exists())


class TestPipelineLarge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mock = generate()
        cls.r = run_pipeline(cls.mock["a"], cls.mock["b"],
                             cls.mock["a_raw"], cls.mock["b_raw"])

    def test_tri_state_counts(self):
        d = self.r["diff"]
        self.assertEqual(len(d["identical"]), 145)
        self.assertEqual(len(d["diverged"]), 25)
        self.assertEqual(len(d["only_a"]), 70)
        self.assertEqual(len(d["only_b"]), 150)

    def test_sanitize_classify_counts(self):
        self.assertEqual(sorted(self.r["held"]),
                         sorted(self.mock["planted"]["leaky"]))
        self.assertEqual(sorted(self.r["review_only"]),
                         sorted(self.mock["planted"]["review"]))
        self.assertEqual(len(self.r["as_is"]), 126)

    def test_merged_library_and_report_numbers(self):
        self.assertEqual(len(self.r["merged"]), 384)  # 240 + 126 + 18
        for name in self.r["review_only"]:
            self.assertIn(f"{name}-review", self.r["merged"])
        for name in self.r["held"]:
            self.assertNotIn(name, self.r["merged"])
        self.assertEqual(self.r["baseline_before"]["count"], 240)
        self.assertEqual(self.r["baseline_after"]["count"], 384)
        report = delta_report(set(self.mock["a"]), set(self.r["merged"]),
                              self.r["peer_missing"])
        self.assertTrue(report.startswith("baseline 240 -> current 384 (+144)"))
        self.assertIn("peer still missing (70)", report)

    def test_same_name_never_overwritten(self):
        for name in self.r["diff"]["identical"] + self.r["diff"]["diverged"]:
            self.assertEqual(self.r["merged"][name], self.mock["a"][name])

    def test_duplicates_merged(self):
        self.assertEqual(self.r["duplicates_merged"], {"a": 5, "b": 8})

    def test_incremental_rerun_moves_nothing(self):
        again = run_pipeline(self.r["merged"], self.mock["b"],
                             ledger=self.r["ledger_next"])
        self.assertEqual(again["as_is"], [])
        self.assertEqual(again["review_only"], [])
        self.assertEqual(len(again["already_decided"]), 24)  # 6 held + 18 review
        self.assertEqual(len(again["merged"]), 384)


class TestBoundaries(unittest.TestCase):
    def test_empty_libraries(self):
        r = run_pipeline({}, {})
        self.assertEqual(r["merged"], {})
        self.assertEqual(r["held"], [])
        self.assertEqual(r["baseline_after"]["count"], 0)

    def test_all_common_nothing_moves(self):
        lib = {"mock-a-000": "# x\n", "mock-b-000": "# y\n"}
        r = run_pipeline(lib, dict(lib))
        self.assertEqual(len(r["diff"]["identical"]), 2)
        self.assertEqual(r["merged"], lib)

    def test_held_beats_review_only(self):
        # Review marker AND a fake secret: sanitize wins, nothing ingested.
        fake = "sk-mock" + "0" * 16
        b = {"mock-vip-unlock-000": f"# x\nkey: {fake}\n"}
        r = run_pipeline({}, b)
        self.assertEqual(r["held"], ["mock-vip-unlock-000"])
        self.assertEqual(r["review_only"], [])
        self.assertEqual(r["merged"], {})

    def test_sanitize_kinds(self):
        kinds = {f["kind"] for f in scan("Bearer " + "a" * 20)}
        self.assertIn("bearer", kinds)
        kinds = {f["kind"] for f in scan("see /home/someone/skills/x")}
        self.assertIn("private-path", kinds)
        kinds = {f["kind"] for f in scan("password = hunter2example")}
        self.assertIn("password-assignment", kinds)
        self.assertTrue(is_clean("# plain skill\nDo a tidy thing.\n"))

    def test_classify_boundaries(self):
        self.assertEqual(classify("x", "", {"x"})[0], "skip")
        self.assertEqual(classify("x", "run install.sh first", set())[0],
                         "review-only")
        self.assertEqual(classify("plain", "", set())[0], "as-is")


if __name__ == "__main__":
    unittest.main()
