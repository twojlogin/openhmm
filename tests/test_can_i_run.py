#!/usr/bin/env python3
import json
import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "src", "core"))
import sys_reader as sr


class TestCanIRun(unittest.TestCase):
    def load_profiles(self):
        with open(os.path.join(ROOT, "src", "data", "profiles.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_profiles_file_valid(self):
        d = self.load_profiles()
        self.assertIn("profiles", d)
        self.assertGreaterEqual(len(d["profiles"]), 3)

    def test_profile_shape(self):
        for p in self.load_profiles()["profiles"]:
            self.assertIn("id", p)
            self.assertIn("name", p)
            self.assertIn("requirements", p)

    def test_match_profile_green(self):
        hw = {"cpu": {"model": "Intel i7", "cores": 8, "threads": 16},
              "memory": {"MemTotal": 16 * 1024 * 1024},
              "gpu": [{"name": "Intel UHD Graphics"}],
              "storage": [{"size": "512G"}]}
        profile = {"id": "t", "name": "t", "requirements": {"cpu": {"min_cores": 4}, "ram_gib": {"min": 8, "recommended": 16}, "gpu": {"keywords_any": ["intel"]}, "disk_gib": {"min": 20}}}
        r = sr.match_profile(hw, profile)
        self.assertEqual(r["overall"], "green")
        self.assertEqual(r["checks"]["cpu"]["status"], "green")

    def test_match_profile_red_ram(self):
        hw = {"cpu": {"model": "Intel i5", "cores": 4, "threads": 8},
              "memory": {"MemTotal": 4 * 1024 * 1024},
              "gpu": [{"name": "Intel UHD"}],
              "storage": [{"size": "256G"}]}
        profile = {"id": "t", "name": "t", "requirements": {"ram_gib": {"min": 16}}}
        r = sr.match_profile(hw, profile)
        self.assertEqual(r["checks"]["ram"]["status"], "red")
        self.assertEqual(r["overall"], "red")


if __name__ == "__main__":
    unittest.main()
