"""Tests for the text, JSON and HTML output."""

import datetime as dt
import json
import os
import tempfile
import unittest

from dupefind.report import build_report, render_json, render_text
from dupefind.scan import DuplicateGroup, FileInfo, ScanResult


def sample_result():
    files = [
        FileInfo("/photos/beach.jpg", 240_000, 1000.0),
        FileInfo("/backup/beach copy.jpg", 240_000, 2000.0),
        FileInfo("/docs/receipt.txt", 420, 1000.0),
        FileInfo("/backup/receipt.txt", 420, 2000.0),
    ]
    return ScanResult(
        roots=["/photos", "/backup"],
        files_scanned=9,
        bytes_scanned=714_700,
        hashed=7,
        groups=[
            DuplicateGroup(digest="a" * 64, size=240_000, files=files[:2]),
            DuplicateGroup(digest="b" * 64, size=420, files=files[2:]),
        ],
    )


class TextTests(unittest.TestCase):
    def setUp(self):
        self.result = sample_result()

    def test_header_and_totals(self):
        text = render_text(self.result)
        self.assertIn("Codifyre AI dupefind", text)
        self.assertIn("Files:   9", text)
        self.assertIn("2 duplicate group(s)", text)

    def test_groups_listed_with_keep_marker(self):
        text = render_text(self.result)
        self.assertIn("/photos/beach.jpg", text)
        self.assertIn("keep  /photos/beach.jpg", text)

    def test_top_limit(self):
        text = render_text(self.result, top=1)
        self.assertIn("1 more group", text)

    def test_no_duplicates(self):
        empty = ScanResult(roots=["/x"], files_scanned=2)
        self.assertIn("No duplicates found.", render_text(empty))


class JsonTests(unittest.TestCase):
    def test_shape(self):
        payload = json.loads(render_json(sample_result()))
        self.assertEqual(payload["duplicate_groups"], 2)
        self.assertEqual(payload["wasted_bytes"], 240_000 + 420)
        self.assertEqual(payload["groups"][0]["count"], 2)
        self.assertIn("keep", payload["groups"][0])
        self.assertEqual(len(payload["groups"][0]["files"]), 2)

    def test_empty(self):
        payload = json.loads(render_json(ScanResult(roots=["/x"])))
        self.assertEqual(payload["groups"], [])
        self.assertEqual(payload["wasted_human"], "0 B")


class HtmlTests(unittest.TestCase):
    def setUp(self):
        self.page = build_report(sample_result(), generated_at=dt.datetime(2026, 12, 15, 9, 30))

    def test_shell_and_branding(self):
        self.assertTrue(self.page.startswith("<!DOCTYPE html>"))
        self.assertIn("Codifyre AI", self.page)
        self.assertIn("MIT licensed", self.page)
        self.assertIn("2026-12-15 09:30", self.page)

    def test_theme_toggle(self):
        self.assertIn('id="theme-toggle"', self.page)
        self.assertIn("localStorage", self.page)
        self.assertNotIn('<body class="light"', self.page)

    def test_no_external_assets(self):
        for marker in ("<link", 'src="http', "@import"):
            self.assertNotIn(marker, self.page)

    def test_groups_and_keep_tag(self):
        self.assertIn("/photos/beach.jpg", self.page)
        self.assertIn('tag keep', self.page)

    def test_escapes_paths(self):
        result = ScanResult(
            roots=["/x"],
            files_scanned=2,
            groups=[
                DuplicateGroup(
                    digest="c" * 64,
                    size=10,
                    files=[FileInfo("/x/<script>.bin", 10, 1.0), FileInfo("/x/b.bin", 10, 2.0)],
                )
            ],
        )
        page = build_report(result)
        self.assertNotIn("<script>.bin", page)
        self.assertIn("&lt;script&gt;.bin", page)

    def test_empty_report(self):
        page = build_report(ScanResult(roots=["/x"], files_scanned=3))
        self.assertIn("No duplicates found.", page)


if __name__ == "__main__":
    unittest.main()
