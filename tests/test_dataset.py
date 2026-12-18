"""Sanity tests for the 392-town table. Standard library only.

    python3 -m unittest discover -s tests -v
"""
import csv
import json
import os
import subprocess
import sys
import unittest
from datetime import datetime

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
CSV = os.path.join(ROOT, "data", "eclipse_2027_392_towns.csv")
JSON = os.path.join(ROOT, "data", "eclipse_2027_392_towns.json")
LOOKUP = os.path.join(ROOT, "scripts", "lookup_town.py")


def rows():
    with open(CSV, newline="", encoding="utf-8") as fh:
        return {r["slug"]: r for r in csv.DictReader(fh)}


class Dataset(unittest.TestCase):
    def test_counts(self):
        r = list(rows().values())
        self.assertEqual(len(r), 392)
        self.assertEqual(sum(x["eclipse_type"] == "total" for x in r), 259)
        self.assertEqual(sum(x["eclipse_type"] == "partial" for x in r), 133)
        self.assertEqual(len({x["country"] for x in r}), 103)

    def test_json_matches_csv(self):
        with open(JSON, encoding="utf-8") as fh:
            j = json.load(fh)
        self.assertEqual(j["meta"]["count"], 392)
        self.assertEqual({t["slug"] for t in j["towns"]}, set(rows()))

    def test_anchor_values(self):
        r = rows()
        self.assertEqual(r["luxor"]["totality_formatted"], "6m 20s")
        self.assertEqual(r["girga"]["totality_formatted"], "6m 23s")
        self.assertEqual(r["tarifa"]["totality_formatted"], "4m 38s")
        self.assertEqual(r["malaga"]["totality_formatted"], "1m 51s")
        self.assertEqual(r["seville"]["obscuration_pct"], "98.4")
        self.assertEqual(r["aswan"]["obscuration_pct"], "99.8")

    def test_totality_is_c3_minus_c2(self):
        fmt = "%H:%M:%S"
        for s, x in rows().items():
            if x["eclipse_type"] == "total":
                d = (datetime.strptime(x["c3_utc"], fmt) - datetime.strptime(x["c2_utc"], fmt)).seconds
                self.assertEqual(d, int(x["totality_seconds"]), s)
            else:
                self.assertEqual(x["totality_seconds"], "0", s)
                self.assertEqual(x["c2_utc"], "", s)

    def test_urls(self):
        for s, x in rows().items():
            self.assertEqual(x["url"], f"https://pithandplate.com/2027-solar-eclipse/{s}/")


class Lookup(unittest.TestCase):
    def run_cli(self, *a):
        return subprocess.run([sys.executable, "-I", LOOKUP, *a], capture_output=True, text=True)

    def test_filter(self):
        p = self.run_cli("--min-totality", "240", "--max-cloud", "25", "--format", "csv")
        self.assertEqual(p.returncode, 0, p.stderr)
        for x in csv.DictReader(p.stdout.splitlines()):
            self.assertGreaterEqual(int(x["totality_seconds"]), 240)
            self.assertLessEqual(int(x["aug_cloud_cover_pct"]), 25)

    def test_accent_insensitive(self):
        p = self.run_cli("malaga", "--format", "json")
        self.assertIn("Málaga", json.loads(p.stdout)[0]["name"])

    def test_no_match(self):
        self.assertEqual(self.run_cli("zzzz-nowhere").returncode, 1)


if __name__ == "__main__":
    unittest.main()
