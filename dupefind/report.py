"""Render a duplicate scan as text, JSON or a single-file HTML dashboard."""

from __future__ import annotations

import datetime as dt
import html
import json
from typing import List, Optional, Sequence

from . import __version__
from .scan import DuplicateGroup, ScanResult, human_bytes


def render_text(result: ScanResult, top: int = 10) -> str:
    lines: List[str] = [f"Codifyre AI dupefind {__version__}"]
    lines.append("Scanned: " + ", ".join(result.roots))
    lines.append(
        f"Files:   {result.files_scanned:,} ({human_bytes(result.bytes_scanned)}), "
        f"{result.hashed:,} hashed"
    )
    if not result.groups:
        lines.append("")
        lines.append("No duplicates found.")
        return "\n".join(lines)

    lines.append(
        f"Found:   {len(result.groups)} duplicate group(s), {result.duplicate_files} files, "
        f"{human_bytes(result.wasted_bytes)} recoverable"
    )
    lines.append("")
    for index, group in enumerate(result.groups[:top], start=1):
        lines.append(
            f"{index}. {group.count} copies of {human_bytes(group.size)} "
            f"({human_bytes(group.wasted)} recoverable)"
        )
        keep = group.keep_first()
        for info in group.files:
            marker = "keep  " if info.path == keep.path else "  "
            lines.append(f"   {marker}{info.path}")
    if len(result.groups) > top:
        lines.append(f"   ... and {len(result.groups) - top} more group(s)")
    if result.errors:
        lines.append("")
        lines.append(f"Skipped {len(result.errors)} path(s) that could not be read.")
    return "\n".join(lines)


def render_json(result: ScanResult) -> str:
    payload = {
        "roots": list(result.roots),
        "files_scanned": result.files_scanned,
        "bytes_scanned": result.bytes_scanned,
        "hashed": result.hashed,
        "duplicate_groups": len(result.groups),
        "duplicate_files": result.duplicate_files,
        "wasted_bytes": result.wasted_bytes,
        "wasted_human": human_bytes(result.wasted_bytes),
        "groups": [
            {
                "digest": group.digest,
                "size": group.size,
                "count": group.count,
                "wasted": group.wasted,
                "keep": group.keep_first().path,
                "files": [info.path for info in group.files],
            }
            for group in result.groups
        ],
        "errors": list(result.errors),
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


_CSS = """
:root{--bg:#0d1117;--panel:#161b22;--panel2:#1c2129;--border:#30363d;--text:#e6edf3;--muted:#8b949e;
--accent:#2f81f7;--ok:#3fb950;--warn:#d29922;--bad:#f85149;--shadow:0 1px 0 rgba(255,255,255,0.03);}
body.light{--bg:#f6f8fa;--panel:#fff;--panel2:#f0f3f6;--border:#d0d7de;--text:#1f2328;--muted:#59636e;
--accent:#0969da;--ok:#1a7f37;--warn:#9a6700;--bad:#cf222e;--shadow:0 1px 3px rgba(31,35,40,0.06);}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;font-size:15px;line-height:1.5}
.wrap{max-width:1100px;margin:0 auto;padding:0 20px 56px}
.topbar{display:flex;align-items:center;gap:14px;padding:18px 0 16px;border-bottom:1px solid var(--border);margin-bottom:24px}
.brand{display:flex;align-items:center;gap:10px}
.logo{width:32px;height:32px;border-radius:8px;background:linear-gradient(135deg,#2f81f7,#8250df);color:#fff;font-weight:700;display:flex;align-items:center;justify-content:center}
.brand-name{font-weight:650}.brand-sub{color:var(--muted);font-size:13px}
.spacer{flex:1}
.toggle{border:1px solid var(--border);background:var(--panel);color:var(--text);border-radius:8px;padding:7px 12px;font-size:13px;cursor:pointer;font-family:inherit}
.toggle:hover{border-color:var(--accent);color:var(--accent)}
h1{font-size:22px;margin:0 0 4px;font-weight:650}
.sub{color:var(--muted);font-size:13px;margin:0 0 20px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:26px}
.card{background:var(--panel);border:1px solid var(--border);border-radius:10px;padding:14px 16px;box-shadow:var(--shadow)}
.card .k{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:0.06em}
.card .v{font-size:23px;font-weight:650;margin-top:4px}
.card .n{color:var(--muted);font-size:12px}
section{margin-bottom:28px}
section>h2{font-size:16px;margin:0 0 12px;font-weight:650}
.group{background:var(--panel);border:1px solid var(--border);border-radius:10px;margin-bottom:12px;overflow:hidden;box-shadow:var(--shadow)}
.group header{display:flex;align-items:center;gap:12px;padding:12px 14px;background:var(--panel2);border-bottom:1px solid var(--border)}
.group header .size{font-weight:650}
.group header .waste{color:var(--warn);font-size:13px}
.group header .count{color:var(--muted);font-size:13px}
.files{padding:6px 0}
.file{display:flex;gap:10px;padding:6px 14px;font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:12.5px}
.file .tag{flex:0 0 auto;font-family:inherit;font-size:11px;font-weight:600;text-transform:uppercase;padding:1px 7px;border-radius:999px}
.tag.keep{background:rgba(63,185,80,0.16);color:var(--ok)}
.tag.dup{background:rgba(248,81,73,0.14);color:var(--bad)}
.file .path{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.empty{padding:18px;color:var(--muted)}
footer{color:var(--muted);font-size:12.5px;border-top:1px solid var(--border);padding-top:16px}
"""

_JS = """
(function(){var KEY='codifyre-dupefind-theme';var btn=document.getElementById('theme-toggle');
try{if(window.localStorage.getItem(KEY)==='light'){document.body.classList.add('light');}}catch(e){}
function label(){btn.textContent=document.body.classList.contains('light')?'Dark mode':'Light mode';}
label();
btn.addEventListener('click',function(){var light=document.body.classList.toggle('light');
try{window.localStorage.setItem(KEY,light?'light':'dark');}catch(e){}label();});})();
"""


def _esc(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def build_report(result: ScanResult, generated_at: Optional[dt.datetime] = None, top: int = 50) -> str:
    """Self-contained HTML dashboard, dark by default with a light toggle."""
    stamp = generated_at or dt.datetime.now()
    cards = [
        ("Files scanned", f"{result.files_scanned:,}", human_bytes(result.bytes_scanned)),
        ("Duplicate groups", f"{len(result.groups):,}", f"{result.duplicate_files} files involved"),
        ("Recoverable", human_bytes(result.wasted_bytes), "keeping one copy of each"),
        ("Hashed", f"{result.hashed:,}", "same-size files only"),
    ]
    card_html = "".join(
        f'<div class="card"><div class="k">{_esc(k)}</div><div class="v">{_esc(v)}</div><div class="n">{_esc(n)}</div></div>'
        for k, v, n in cards
    )

    if result.groups:
        blocks: List[str] = []
        for group in result.groups[:top]:
            keep = group.keep_first()
            files = "".join(
                f'<div class="file"><span class="tag {"keep" if info.path == keep.path else "dup"}">'
                f'{"keep" if info.path == keep.path else "dup"}</span>'
                f'<span class="path">{_esc(info.path)}</span></div>'
                for info in group.files
            )
            blocks.append(
                '<div class="group">'
                f'<header><span class="size">{_esc(human_bytes(group.size))}</span>'
                f'<span class="count">{group.count} copies</span>'
                f'<span class="waste">{_esc(human_bytes(group.wasted))} recoverable</span></header>'
                f'<div class="files">{files}</div></div>'
            )
        groups_html = "".join(blocks)
        if len(result.groups) > top:
            groups_html += f'<div class="empty">... and {len(result.groups) - top} more group(s).</div>'
    else:
        groups_html = '<div class="panel empty">No duplicates found.</div>'

    head = (
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        "<title>dupefind - duplicate files</title>\n<style>" + _CSS + "</style>\n</head>\n<body>\n"
    )
    body = (
        '<div class="wrap">'
        '<div class="topbar"><div class="brand"><div class="logo">C</div>'
        '<div><div class="brand-name">Codifyre AI</div>'
        f'<div class="brand-sub">dupefind {_esc(__version__)}</div></div></div>'
        '<div class="spacer"></div>'
        '<button class="toggle" id="theme-toggle" type="button">Light mode</button></div>'
        "<h1>Duplicate files</h1>"
        f'<p class="sub">{_esc(", ".join(result.roots))} &middot; generated '
        f"{_esc(stamp.strftime('%Y-%m-%d %H:%M'))}</p>"
        f'<div class="grid">{card_html}</div>'
        f"<section><h2>Duplicate groups</h2>{groups_html}</section>"
        "<footer>Built by Codifyre AI &middot; dupefind " + _esc(__version__)
        + " &middot; MIT licensed &middot; read-only: nothing is deleted or moved.</footer>"
        "</div>"
    )
    return head + body + "\n<script>" + _JS + "</script>\n</body>\n</html>\n"
