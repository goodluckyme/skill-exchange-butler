import unittest

from src.classify import classify
from src.diff import diff, diff3, hashed_inventory
from src.report import baseline_hash, drift, make_baseline
from src.sanitize import is_clean, scan


class TestButler(unittest.TestCase):
    def test_diff(self):
        d = diff({"a", "b"}, {"b", "c"})
        self.assertEqual(d["only_a"], ["a"])
        self.assertEqual(d["only_b"], ["c"])

    def test_sanitize_blocks_key(self):
        self.assertFalse(is_clean("key sk-1234567890abcdef1234"))
        self.assertTrue(is_clean("plain instructions"))

    def test_classify(self):
        self.assertEqual(classify("x", "", {"x"})[0], "skip")
        self.assertEqual(classify("vip-thing", "", set())[0], "review-only")
        self.assertEqual(classify("notes", "", set())[0], "as-is")


if __name__ == "__main__":
    unittest.main()


class Test163Suggestions(unittest.TestCase):
    def test_tri_state_diff(self):
        d = diff3({"a": "1", "b": "2", "c": "3"}, {"a": "1", "b": "9", "d": "4"})
        self.assertEqual(d["identical"], ["a"])
        self.assertEqual(d["diverged"], ["b"])
        self.assertEqual(d["only_a"], ["c"]); self.assertEqual(d["only_b"], ["d"])

    def test_baseline_timestamp_and_hash(self):
        snap = make_baseline({"a": "1", "b": "2"})
        self.assertIn("T", snap["generated_at"]); self.assertEqual(snap["count"], 2)
        self.assertEqual(snap["library_hash"], baseline_hash({"b": "2", "a": "1"}))

    def test_drift_pauses_exchange(self):
        snap = make_baseline({"a": "1"})
        dr = drift(snap, {"a": "9", "b": "2"})
        self.assertFalse(dr["hash_match"])
        self.assertEqual(dr["added"], ["b"]); self.assertEqual(dr["changed"], ["a"])
        self.assertTrue(drift(snap, {"a": "1"})["hash_match"])
