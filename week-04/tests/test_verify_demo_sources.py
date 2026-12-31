"""Regression: distinguish archive PNG bytes, actual demo bytes and Git evidence."""
import base64
import contextlib
import importlib.util
import io
import json
import pathlib
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("verify_demo_sources", pathlib.Path(__file__).resolve().parents[1] / "scripts/verify_demo_sources.py")
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)


class Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name)
        self.comparison = self.root / v.COMPARISON
        self.comparison.mkdir(parents=True)
        self.week = self.root / "week-04"
        (self.week / "data").mkdir(parents=True)
        self.csv = b"case,value\nt3,1\n"
        self.png = b"\x89PNG\r\n\x1a\nsource"
        self.source = {"images": {key: v.PREFIX + base64.b64encode(self.png).decode() for key in v.IMAGES.values()}}
        self.manifest = {name: v.sha(self.csv) for name in v.CSV_NAMES}
        self.manifest.update({name: v.sha(self.png) for name in v.IMAGES})
        for name in v.CSV_NAMES:
            (self.comparison / name).write_bytes(self.csv)
        for name in v.IMAGES:
            (self.comparison / name).write_bytes(self.png)
        self.write_demo()
        (self.week / "data/source-sha256.json").write_text(json.dumps(self.manifest))

    def write_demo(self):
        (self.week / "demo.html").write_text("const SOURCE=" + json.dumps(self.source) + ";")

    def check(self, expected, commit_bytes=None):
        output = io.StringIO()
        with patch.object(v, "git_blob", return_value=commit_bytes), contextlib.redirect_stdout(output):
            self.assertEqual(v.verify(self.root), expected, output.getvalue())
        return output.getvalue()

    def test_original_hashes(self):
        self.assertIn("PASS:", self.check(True))

    def test_archive_diff_but_repo_is_approved(self):
        approved = b"\x89PNG\r\n\x1a\napproved-commit"
        for name in v.IMAGES:
            (self.comparison / name).write_bytes(approved)
        output = self.check(True, approved)
        self.assertEqual(output.count("NOTE REPO PNG:"), 3)

    def test_repo_image_tamper(self):
        (self.comparison / next(iter(v.IMAGES))).write_bytes(b"tampered")
        self.assertIn("MISMATCH REPO PNG", self.check(False, b"approved"))

    def test_csv_tamper(self):
        (self.comparison / v.CSV_NAMES[0]).write_bytes(b"bad CSV")
        self.assertIn("MISMATCH variability.csv", self.check(False))

    def test_demo_image_tamper(self):
        self.source["images"]["cpu"] = v.PREFIX + base64.b64encode(b"\x89PNG\r\n\x1a\nchanged").decode()
        self.write_demo()
        self.assertIn("MISMATCH DEMO PNG", self.check(False))

    def test_missing_repo_file(self):
        (self.comparison / next(iter(v.IMAGES))).unlink()
        self.assertIn("MISSING REPO PNG", self.check(False))

    def test_missing_git_commit_for_mismatched_repo(self):
        (self.comparison / next(iter(v.IMAGES))).write_bytes(b"another image")
        self.assertIn("MISMATCH REPO PNG", self.check(False))

if __name__ == "__main__":
    unittest.main()
