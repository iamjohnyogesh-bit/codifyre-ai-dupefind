# Codifyre AI dupefind

**Find the files you have three copies of, and how much space they cost.**

`dupefind` walks the directories you give it, groups files by content, and reports
the groups with the space you would get back by keeping one copy. It never
deletes or moves anything: it prints a list you can act on.

No dependencies. Python 3.9+ and the standard library.

---

## Why this exists

Disk fills up with the same file under different names: `beach.jpg`,
`beach copy.jpg`, and the one in the backup folder. Name-based tools miss those,
and content-based tools are usually slow because they hash everything.

`dupefind` hashes only what could possibly be a duplicate. Two files with
different sizes can never be identical, so it groups by size first and hashes only
the files that share a size. On a normal folder that is a small fraction of the
tree, which is why the scan stays quick.

## Quickstart

```bash
git clone https://github.com/iamjohnyogesh-bit/codifyre-ai-dupefind.git
cd codifyre-ai-dupefind

# scan two folders and print the biggest groups
python3 -m dupefind ~/Downloads ~/Pictures

# ignore anything under 1 MB and write a dashboard
python3 -m dupefind ~/Downloads ~/Pictures --min-size 1MB --html report.html
```

Optional: `pip install -e .` gives you a `dupefind` console script.

## What the output looks like

Real output from a small demo tree with one photo copied three times and a
receipt copied twice:

```text
Codifyre AI dupefind 1.0.0
Scanned: /tmp/demo22
Files:   9 (714.7 KB), 7 hashed
Found:   2 duplicate group(s), 5 files, 469.2 KB recoverable

1. 3 copies of 234.4 KB (468.8 KB recoverable)
     /tmp/demo22/backup/beach copy.jpg
     /tmp/demo22/docs/beach.jpg
   keep  /tmp/demo22/photos/beach.jpg
2. 2 copies of 420 B (420 B recoverable)
     /tmp/demo22/backup/receipt.txt
   keep  /tmp/demo22/docs/receipt.txt
```

## Options

| flag | meaning |
| --- | --- |
| `paths...` | files or directories to scan |
| `--min-size 1B` | ignore files smaller than this (`500`, `1KB`, `10MB`, `2G`) |
| `--exclude PATTERN` | extra name or glob to skip, repeatable (`--exclude '*.log'`) |
| `--follow-links` | follow symbolic links (off by default, which avoids loops) |
| `--top N` | groups to print in the text output (default 10) |
| `--json` | machine-readable result |
| `--html FILE` | write a self-contained HTML dashboard |
| `--quiet` | print nothing on success |

Exit codes: `0` the scan ran (duplicates or not), `2` no path could be read or an
argument was invalid.

## The HTML dashboard

`--html report.html` writes one self-contained file: cards for files scanned,
duplicate groups, space recoverable and how many files were hashed, then one card
per duplicate group with the copies listed and the copy worth keeping tagged. Dark
by default with a light toggle remembered in `localStorage` inside a `try/catch`.
No CDN, no fonts, no build step, so it opens offline.

## What counts as a duplicate

Same size **and** the same SHA-256 of the contents. Nothing else: not the name,
not the modified time, not a partial read. Two files with identical bytes but
different names are duplicates, which is the whole point.

The copy marked `keep` is the oldest one (then the shortest path), which is
usually the original rather than a later copy.

Skipped by default: `.git`, `node_modules`, `__pycache__`, `.venv`, `venv`,
`.DS_Store`. Symlinks are skipped unless you pass `--follow-links`.

## Project layout

```text
dupefind/
  __init__.py     version
  __main__.py     python -m dupefind
  cli.py          arguments, size parsing, exit codes
  scan.py         walking, size grouping, hashing, duplicate groups
  report.py       text, JSON and the HTML dashboard
tests/
  test_scan.py    walking, excludes, digests, grouping, totals
  test_report.py  text, JSON and HTML output
  test_cli.py     end-to-end CLI behaviour and size parsing
```

## Tests

44 unit and end-to-end tests on the standard library `unittest`:

```bash
python3 -m unittest discover -s tests -t . -v
```

## License

MIT. Copyright (c) 2026 Yogesh Ramasubbu. See [LICENSE](LICENSE).

---

Built by [Codifyre AI](https://github.com/iamjohnyogesh-bit).
