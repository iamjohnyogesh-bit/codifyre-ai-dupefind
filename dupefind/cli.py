"""Command line entry point for dupefind."""

from __future__ import annotations

import argparse
import sys
from typing import List, Optional, Sequence

from . import __version__
from .report import build_report, render_json, render_text
from .scan import human_bytes, scan

PROG = "dupefind"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROG,
        description="Find duplicate files by content and show how much space they waste. Read-only.",
        epilog="Example: dupefind ~/Downloads ~/Pictures --min-size 100KB --html report.html",
    )
    parser.add_argument("--version", action="version", version=f"{PROG} {__version__}")
    parser.add_argument("paths", nargs="+", help="files or directories to scan")
    parser.add_argument(
        "--min-size",
        default="1B",
        help="ignore files smaller than this, e.g. 1KB or 10MB (default 1B)",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="PATTERN",
        help="extra name or glob to skip; repeatable (e.g. --exclude '*.log')",
    )
    parser.add_argument("--follow-links", action="store_true", help="follow symbolic links")
    parser.add_argument("--top", type=int, default=10, help="groups to print in text output (default 10)")
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    parser.add_argument("--html", dest="html_path", default=None, help="write a self-contained HTML dashboard")
    parser.add_argument("--quiet", action="store_true", help="print nothing on success")
    return parser


def parse_size(value: str) -> int:
    """Parse 1KB / 10MB / 512 into bytes."""
    text = value.strip().upper().replace(" ", "")
    if not text:
        raise ValueError("empty size")
    units = {"B": 1, "K": 1024, "KB": 1024, "M": 1024 ** 2, "MB": 1024 ** 2,
             "G": 1024 ** 3, "GB": 1024 ** 3, "T": 1024 ** 4, "TB": 1024 ** 4}
    for suffix in ("TB", "GB", "MB", "KB", "T", "G", "M", "K", "B"):
        if text.endswith(suffix):
            number = text[: -len(suffix)]
            if not number:
                raise ValueError(f"no number in {value!r}")
            return int(float(number) * units[suffix])
    return int(float(text))


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(sys.argv[1:] if argv is None else argv))

    try:
        min_size = parse_size(args.min_size)
    except ValueError as error:
        print(f"error: bad --min-size: {error}", file=sys.stderr)
        return 2
    if min_size < 0:
        print("error: --min-size cannot be negative", file=sys.stderr)
        return 2
    if args.top < 1:
        print("error: --top must be at least 1", file=sys.stderr)
        return 2

    result = scan(
        args.paths,
        min_size=min_size,
        excludes=args.exclude,
        follow_symlinks=args.follow_links,
    )

    if args.json:
        print(render_json(result))
    elif not args.quiet:
        print(render_text(result, top=args.top))
        if args.html_path:
            print(f"\nHTML dashboard written to {args.html_path}")

    if args.html_path:
        page = build_report(result)
        try:
            with open(args.html_path, "w", encoding="utf-8") as handle:
                handle.write(page)
        except OSError as error:
            print(f"error: cannot write {args.html_path}: {error}", file=sys.stderr)
            return 2

    if not result.files_scanned and result.errors:
        for message in result.errors[:5]:
            print(f"error: {message}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
