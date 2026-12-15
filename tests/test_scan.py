"""Tests for walking, hashing and grouping duplicate files."""

import os
import tempfile
import unittest

from dupefind.scan import (
    DuplicateGroup,
    FileInfo,
    file_digest,
    find_duplicates,
    human_bytes,
    scan,
    walk_files,
)


class TreeCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name

    def write(self, relative, content):
        path = os.path.join(self.root, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        mode = "wb" if isinstance(content, bytes) else "w"
        with open(path, mode) as handle:
            handle.write(content)
        return path


class HumanBytesTests(unittest.TestCase):
    def test_values(self):
        self.assertEqual(human_bytes(0), "0 B")
        self.assertEqual(human_bytes(999), "999 B")
        self.assertEqual(human_bytes(1024), "1.0 KB")
        self.assertEqual(human_bytes(1536), "1.5 KB")
        self.assertEqual(human_bytes(5 * 1024 * 1024), "5.0 MB")
        self.assertEqual(human_bytes(3 * 1024 ** 3), "3.0 GB")


class WalkTests(TreeCase):
    def test_collects_files(self):
        self.write("a.txt", "a")
        self.write("sub/b.txt", "b")
        files, errors = walk_files([self.root])
        self.assertEqual(len(files), 2)
        self.assertEqual(errors, [])

    def test_single_file_root(self):
        path = self.write("a.txt", "a")
        files, errors = walk_files([path])
        self.assertEqual([info.path for info in files], [path])

    def test_default_excludes(self):
        self.write("keep.txt", "a")
        self.write(".git/config", "b")
        self.write("node_modules/pkg/index.js", "c")
        files, _ = walk_files([self.root])
        self.assertEqual([os.path.basename(info.path) for info in files], ["keep.txt"])

    def test_custom_exclude_pattern(self):
        self.write("keep.txt", "a")
        self.write("skip.log", "b")
        files, _ = walk_files([self.root], excludes=["*.log"])
        self.assertEqual([os.path.basename(info.path) for info in files], ["keep.txt"])

    def test_missing_path_is_reported(self):
        files, errors = walk_files([os.path.join(self.root, "nope")])
        self.assertEqual(files, [])
        self.assertEqual(len(errors), 1)


class DigestTests(TreeCase):
    def test_same_content_same_digest(self):
        a = self.write("a.txt", "hello")
        b = self.write("b.txt", "hello")
        self.assertEqual(file_digest(a), file_digest(b))

    def test_different_content_different_digest(self):
        a = self.write("a.txt", "hello")
        b = self.write("b.txt", "hello!")
        self.assertNotEqual(file_digest(a), file_digest(b))

    def test_unreadable_file_returns_none(self):
        self.assertIsNone(file_digest(os.path.join(self.root, "missing.txt")))


class GroupingTests(TreeCase):
    def test_identical_files_grouped(self):
        self.write("one/a.bin", b"x" * 100)
        self.write("two/a.bin", b"x" * 100)
        result = scan([self.root])
        self.assertEqual(len(result.groups), 1)
        self.assertEqual(result.groups[0].count, 2)
        self.assertEqual(result.wasted_bytes, 100)

    def test_same_size_different_content_not_grouped(self):
        self.write("a.bin", b"A" * 500)
        self.write("b.bin", b"B" * 500)
        result = scan([self.root])
        self.assertEqual(result.groups, [])

    def test_unique_sizes_are_not_hashed(self):
        self.write("a.bin", b"a" * 10)
        self.write("b.bin", b"b" * 20)
        self.write("c.bin", b"c" * 10)
        self.write("d.bin", b"c" * 10)
        result = scan([self.root])
        self.assertEqual(result.hashed, 3)  # only the three 10-byte files
        self.assertEqual(len(result.groups), 1)

    def test_min_size_filter(self):
        self.write("small/a.txt", "tiny")
        self.write("small/b.txt", "tiny")
        self.write("big/a.bin", b"y" * 4096)
        self.write("big/b.bin", b"y" * 4096)
        result = scan([self.root], min_size=1024)
        self.assertEqual(len(result.groups), 1)
        self.assertEqual(result.groups[0].size, 4096)

    def test_groups_sorted_by_wasted_space(self):
        self.write("a/x.bin", b"1" * 10)
        self.write("b/x.bin", b"1" * 10)
        self.write("a/y.bin", b"2" * 5000)
        self.write("b/y.bin", b"2" * 5000)
        result = scan([self.root])
        self.assertEqual(result.groups[0].size, 5000)

    def test_totals(self):
        self.write("a.bin", b"z" * 100)
        self.write("b.bin", b"z" * 100)
        self.write("c.bin", b"z" * 100)
        result = scan([self.root])
        self.assertEqual(result.files_scanned, 3)
        self.assertEqual(result.bytes_scanned, 300)
        self.assertEqual(result.duplicate_files, 3)
        self.assertEqual(result.wasted_bytes, 200)

    def test_no_duplicates(self):
        self.write("a.bin", b"a")
        self.write("b.bin", b"bb")
        result = scan([self.root])
        self.assertFalse(result.has_duplicates)
        self.assertEqual(result.wasted_bytes, 0)

    def test_keep_first_prefers_oldest(self):
        first = self.write("a.bin", b"same")
        second = self.write("b.bin", b"same")
        os.utime(first, (1000, 1000))
        os.utime(second, (2000, 2000))
        result = scan([self.root])
        self.assertEqual(result.groups[0].keep_first().path, first)

    def test_group_dataclass(self):
        info = [FileInfo("/a", 10, 1.0), FileInfo("/b", 10, 2.0)]
        group = DuplicateGroup(digest="d", size=10, files=info)
        self.assertEqual(group.count, 2)
        self.assertEqual(group.wasted, 10)

    def test_find_duplicates_directly(self):
        a = self.write("a.bin", b"q" * 50)
        b = self.write("b.bin", b"q" * 50)
        groups, hashed, errors = find_duplicates([FileInfo(a, 50, 1.0), FileInfo(b, 50, 2.0)])
        self.assertEqual(len(groups), 1)
        self.assertEqual(hashed, 2)
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
