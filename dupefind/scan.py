"""Find duplicate files: size first, then a content hash, then group them."""

from __future__ import annotations

import fnmatch
import hashlib
import os
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

DEFAULT_EXCLUDES = (".git", "node_modules", "__pycache__", ".venv", "venv", ".DS_Store")
CHUNK_SIZE = 1024 * 1024


@dataclass
class FileInfo:
    """One regular file the scan kept."""

    path: str
    size: int
    mtime: float


@dataclass
class DuplicateGroup:
    """Files whose contents are identical."""

    digest: str
    size: int
    files: List[FileInfo]

    @property
    def count(self) -> int:
        return len(self.files)

    @property
    def wasted(self) -> int:
        """Bytes that would be freed by keeping one copy."""
        return self.size * (self.count - 1)

    def keep_first(self) -> FileInfo:
        """The copy we would suggest keeping: oldest, then shortest path."""
        return sorted(self.files, key=lambda item: (item.mtime, len(item.path), item.path))[0]


@dataclass
class ScanResult:
    """Everything the scan found."""

    roots: List[str]
    files_scanned: int = 0
    bytes_scanned: int = 0
    groups: List[DuplicateGroup] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    hashed: int = 0

    @property
    def duplicate_files(self) -> int:
        return sum(group.count for group in self.groups)

    @property
    def wasted_bytes(self) -> int:
        return sum(group.wasted for group in self.groups)

    @property
    def has_duplicates(self) -> bool:
        return bool(self.groups)


def human_bytes(value: float) -> str:
    """Format a byte count the way a person reads it."""
    units = ("B", "KB", "MB", "GB", "TB", "PB")
    size = float(value)
    for unit in units:
        if size < 1024 or unit == units[-1]:
            if unit == "B":
                return f"{int(size)} B"
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} PB"  # pragma: no cover - unreachable


def _is_excluded(path: str, name: str, patterns: Sequence[str]) -> bool:
    for pattern in patterns:
        if fnmatch.fnmatch(name, pattern) or fnmatch.fnmatch(path, pattern):
            return True
    return False


def walk_files(
    roots: Sequence[str],
    excludes: Sequence[str] = (),
    follow_symlinks: bool = False,
) -> Tuple[List[FileInfo], List[str]]:
    """Collect regular files under every root, skipping excluded names."""
    patterns = tuple(DEFAULT_EXCLUDES) + tuple(excludes)
    files: List[FileInfo] = []
    errors: List[str] = []
    seen_paths = set()

    for root in roots:
        if os.path.isfile(root):
            try:
                stat = os.stat(root)
            except OSError as error:
                errors.append(f"{root}: {error}")
                continue
            files.append(FileInfo(root, stat.st_size, stat.st_mtime))
            continue
        if not os.path.isdir(root):
            errors.append(f"{root}: not a file or directory")
            continue
        for directory, dirnames, filenames in os.walk(root, followlinks=follow_symlinks):
            dirnames[:] = [name for name in dirnames if not _is_excluded(os.path.join(directory, name), name, patterns)]
            for name in filenames:
                path = os.path.join(directory, name)
                if _is_excluded(path, name, patterns):
                    continue
                if os.path.islink(path) and not follow_symlinks:
                    continue
                try:
                    stat = os.stat(path)
                except OSError as error:
                    errors.append(f"{path}: {error}")
                    continue
                if not os.path.isfile(path):
                    continue
                if path in seen_paths:
                    continue
                seen_paths.add(path)
                files.append(FileInfo(path, stat.st_size, stat.st_mtime))
    return files, errors


def file_digest(path: str) -> Optional[str]:
    """SHA-256 of a file, or None when it cannot be read."""
    digest = hashlib.sha256()
    try:
        with open(path, "rb") as handle:
            while True:
                chunk = handle.read(CHUNK_SIZE)
                if not chunk:
                    break
                digest.update(chunk)
    except OSError:
        return None
    return digest.hexdigest()


def find_duplicates(
    files: Sequence[FileInfo],
    min_size: int = 1,
) -> Tuple[List[DuplicateGroup], int, List[str]]:
    """Group identical files. Returns (groups, hashed_count, errors).

    Only files that share a size are hashed, which is what keeps a big scan fast:
    a unique size can never be a duplicate.
    """
    by_size: Dict[int, List[FileInfo]] = {}
    for info in files:
        if info.size < max(1, min_size):
            continue
        by_size.setdefault(info.size, []).append(info)

    groups: List[DuplicateGroup] = []
    errors: List[str] = []
    hashed = 0
    for size, candidates in by_size.items():
        if len(candidates) < 2:
            continue
        by_digest: Dict[str, List[FileInfo]] = {}
        for info in candidates:
            digest = file_digest(info.path)
            hashed += 1
            if digest is None:
                errors.append(f"{info.path}: cannot read")
                continue
            by_digest.setdefault(digest, []).append(info)
        for digest, matches in by_digest.items():
            if len(matches) > 1:
                groups.append(DuplicateGroup(digest=digest, size=size, files=sorted(matches, key=lambda item: item.path)))

    groups.sort(key=lambda group: (-group.wasted, -group.size, group.files[0].path))
    return groups, hashed, errors


def scan(
    roots: Sequence[str],
    min_size: int = 1,
    excludes: Sequence[str] = (),
    follow_symlinks: bool = False,
) -> ScanResult:
    """Walk the roots and find duplicate groups."""
    files, errors = walk_files(roots, excludes=excludes, follow_symlinks=follow_symlinks)
    groups, hashed, hash_errors = find_duplicates(files, min_size=min_size)
    result = ScanResult(
        roots=list(roots),
        files_scanned=len(files),
        bytes_scanned=sum(info.size for info in files),
        groups=groups,
        errors=errors + hash_errors,
        hashed=hashed,
    )
    return result
