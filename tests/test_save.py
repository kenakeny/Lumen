"""Unit tests for systems.save (high-score persistence).

Run from the repo root:  python -m unittest
"""
import json
import os
import tempfile
import unittest

from systems.save import load_high_score, save_high_score


class TestSave(unittest.TestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        os.remove(self.path)   # start each test with no save file

    def tearDown(self):
        if os.path.exists(self.path):
            os.remove(self.path)

    def test_missing_file_loads_zero(self):
        self.assertEqual(load_high_score(self.path), 0)

    def test_save_then_load_round_trip(self):
        save_high_score(120, self.path)
        self.assertEqual(load_high_score(self.path), 120)

    def test_lower_score_does_not_overwrite_best(self):
        save_high_score(200, self.path)
        result = save_high_score(50, self.path)
        self.assertEqual(result, 200)
        self.assertEqual(load_high_score(self.path), 200)

    def test_higher_score_updates_best(self):
        save_high_score(100, self.path)
        result = save_high_score(300, self.path)
        self.assertEqual(result, 300)
        self.assertEqual(load_high_score(self.path), 300)

    def test_corrupt_file_loads_zero(self):
        with open(self.path, "w", encoding="utf-8") as f:
            f.write("{not valid json!!")
        self.assertEqual(load_high_score(self.path), 0)

    def test_wrong_type_loads_zero(self):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump({"high_score": "not a number"}, f)
        self.assertEqual(load_high_score(self.path), 0)

    def test_non_dict_json_loads_zero(self):
        for payload in ([], None, 42, "hello"):
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(payload, f)
            self.assertEqual(load_high_score(self.path), 0)

    def test_save_over_corrupt_file_recovers(self):
        with open(self.path, "w", encoding="utf-8") as f:
            f.write("garbage")
        self.assertEqual(save_high_score(75, self.path), 75)
        self.assertEqual(load_high_score(self.path), 75)


if __name__ == "__main__":
    unittest.main()
