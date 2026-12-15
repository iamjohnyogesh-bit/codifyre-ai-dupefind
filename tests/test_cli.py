"""End-to-end tests for the command line interface."""

import contextlib
import io
import json
import os
import tempfile
import unittest

from dupefind.cli import main, parse_size


class SizeTests(unittest.TestCase):
    def test_plain_bytes(self):
        self.assertEqual(parse_size("512"), 512)

    def test_suffixes(self):
        self.assertEqual(parse_size("1KB"), 1024)
        self.assertEqual(parse_size("10MB"), 10 * 1024 ** 2)
        self.assertEqual(parse_size("2G"), 2 * 1024 ** 3)
        self.assertEqual(parse_size("1.5KB"), 1536)

    def test_bad_values(self):
        for value in ("", "KB", "abc"):
            with self.assertRaises(ValueError):
                parse_size(value)


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name
        self.write("photos/beach.jpg", b"jpegdata" * 100)
        self.write("backup/beach.jpg", b"jpegdata" * 100)
        self.write("docs/receipt.txt", b"receipt\n" * 10)
        self.write("backup/receipt.txt", b"receipt\n" * 10)
        self.write("docs/unique.md", b"# notes\n")

    def write(self, relative, content):
        path = os.path.join(self.root, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        mode = "wb" if isinstance(content, bytes) else "w"
        with open(path, mode) as handle:
            handle.write(content)
        return path

    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_text_report(self):
        code, out, err = self.run_cli([self.root])
        self.assertEqual(code, 0, err)
        self.assertIn("Codifyre AI dupefind", out)
        self.assertIn("2 duplicate group(s)", out)

    def test_json_report(self):
        code, out, err = self.run_cli([self.root, "--json"])
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload["duplicate_groups"], 2)
        self.assertEqual(payload["files_scanned"], 5)

    def test_html_report(self):
        target = os.path.join(self.root, "out", "report.html")
        os.makedirs(os.path.dirname(target))
        code, out, err = self.run_cli([self.root, "--html", target])
        self.assertEqual(code, 0, err)
        self.assertIn("HTML dashboard written", out)
        with open(target, encoding="utf-8") as handle:
            page = handle.read()
        self.assertIn("<!DOCTYPE html>", page)
        self.assertIn("Codifyre AI", page)

    def test_min_size_filters_small_files(self):
        # beach.jpg is 800 bytes, receipt.txt is 80 bytes.
        code, out, err = self.run_cli([self.root, "--json", "--min-size", "500"])
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload["duplicate_groups"], 1)
        self.assertEqual(payload["groups"][0]["size"], 800)

    def test_exclude(self):
        code, out, err = self.run_cli([self.root, "--json", "--exclude", "*.txt"])
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload["duplicate_groups"], 1)
        self.assertIn("beach.jpg", payload["groups"][0]["files"][0])

    def test_quiet(self):
        code, out, err = self.run_cli([self.root, "--quiet"])
        self.assertEqual(code, 0)
        self.assertEqual(out, "")

    def test_missing_path(self):
        code, out, err = self.run_cli([os.path.join(self.root, "nope")])
        self.assertEqual(code, 2)
        self.assertIn("error:", err)

    def test_bad_min_size(self):
        code, out, err = self.run_cli([self.root, "--min-size", "banana"])
        self.assertEqual(code, 2)
        self.assertIn("--min-size", err)

    def test_bad_top(self):
        code, out, err = self.run_cli([self.root, "--top", "0"])
        self.assertEqual(code, 2)
        self.assertIn("--top", err)

    def test_version_flag(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            with self.assertRaises(SystemExit) as caught:
                main(["--version"])
        self.assertEqual(caught.exception.code, 0)
        self.assertIn("dupefind 1.0.0", out.getvalue())


if __name__ == "__main__":
    unittest.main()
