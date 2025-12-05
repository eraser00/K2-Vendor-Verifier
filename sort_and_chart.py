#!/usr/bin/env python3
"""
Scan a project directory, sort files by size, and render an HTML bar chart.

Usage:
    python sort_and_chart.py --root . --top 50 --output file_sizes.html
"""

from __future__ import annotations

import argparse
import html
import os
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


DEFAULT_SKIP_DIRS = {
    ".git",
    ".hg",
    ".svn",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    ".mypy_cache",
    ".ruff_cache",
    ".pytest_cache",
}


@dataclass
class FileEntry:
    relative_path: Path
    absolute_path: Path
    size: int


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Sort project files by size and render an HTML bar chart.",
    )
    parser.add_argument(
        "--root",
        default=".",
        help="Root directory to scan (default: current directory).",
    )
    parser.add_argument(
        "--output",
        default="file_sizes.html",
        help="Path to the HTML file to write (default: file_sizes.html).",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=50,
        help="Number of largest files to display (default: 50, 0 = all).",
    )
    parser.add_argument(
        "--min-size",
        type=int,
        default=0,
        help="Minimum file size in bytes to include (default: 0).",
    )
    parser.add_argument(
        "--include-hidden",
        action="store_true",
        help="Include files and directories that start with a dot.",
    )
    parser.add_argument(
        "--skip-dir",
        action="append",
        default=[],
        metavar="NAME",
        help="Additional directory names to skip (can be provided multiple times).",
    )
    return parser.parse_args()


def should_skip_dir(dirname: str, include_hidden: bool, extra_skips: set[str]) -> bool:
    if dirname in DEFAULT_SKIP_DIRS or dirname in extra_skips:
        return True
    if not include_hidden and dirname.startswith("."):
        return True
    return False


def is_hidden_path(path: Path) -> bool:
    return any(part.startswith(".") for part in path.parts)


def format_size(num_bytes: int) -> str:
    units = ["B", "KB", "MB", "GB", "TB"]
    size = float(num_bytes)
    for unit in units:
        if size < 1024 or unit == units[-1]:
            return f"{size:.2f} {unit}"
        size /= 1024
    return f"{size:.2f} TB"


def walk_files(
    root: Path,
    *,
    include_hidden: bool,
    min_size: int,
    extra_skips: set[str],
) -> tuple[list[FileEntry], int, int]:
    entries: list[FileEntry] = []
    total_files = 0
    total_bytes = 0

    for dirpath, dirnames, filenames in os.walk(root):
        dirpath_path = Path(dirpath)
        dirnames[:] = [
            d
            for d in dirnames
            if not should_skip_dir(d, include_hidden, extra_skips)
        ]

        for filename in filenames:
            if not include_hidden and filename.startswith("."):
                continue
            absolute_path = dirpath_path / filename
            try:
                stat = absolute_path.stat()
            except OSError as exc:
                print(f"Skipping {absolute_path}: {exc}", file=sys.stderr)
                continue

            if not absolute_path.is_file():
                continue

            size = stat.st_size
            if size < min_size:
                continue

            relative_path = absolute_path.relative_to(root)
            if not include_hidden and is_hidden_path(relative_path):
                continue

            total_files += 1
            total_bytes += size
            entries.append(
                FileEntry(
                    relative_path=relative_path,
                    absolute_path=absolute_path,
                    size=size,
                )
            )

    return entries, total_files, total_bytes


def generate_bar_markup(entries: Iterable[FileEntry]) -> str:
    entries = list(entries)
    if not entries:
        return "<p>No files matched the criteria.</p>"

    max_size = max(entry.size for entry in entries) or 1
    lines = ["<div class=\"bar-chart\">"]
    for entry in entries:
        width_pct = (entry.size / max_size) * 100
        lines.append(
            (
                "<div class=\"bar\">"
                "<div class=\"bar-meta\">"
                f"<span class=\"file-path\">{html.escape(str(entry.relative_path))}</span>"
                f"<span class=\"size\">{format_size(entry.size)}</span>"
                "</div>"
                "<div class=\"bar-track\">"
                f"<div class=\"bar-fill\" style=\"width:{width_pct:.4f}%;\"></div>"
                "</div>"
                "</div>"
            )
        )
    lines.append("</div>")
    return "\n".join(lines)


def render_html(
    entries: list[FileEntry],
    *,
    root: Path,
    total_files: int,
    total_bytes: int,
    min_size: int,
) -> str:
    generated_at = datetime.now(timezone.utc).astimezone().strftime(
        "%Y-%m-%d %H:%M:%S %Z"
    )
    bar_markup = generate_bar_markup(entries)
    table_rows = "".join(
        f"<tr><td>{idx + 1}</td>"
        f"<td>{html.escape(str(entry.relative_path))}</td>"
        f"<td>{entry.size}</td>"
        f"<td>{format_size(entry.size)}</td></tr>"
        for idx, entry in enumerate(entries)
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>Project Files by Size</title>
  <style>
    :root {{
      color-scheme: light dark;
      font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }}
    body {{
      margin: 2rem auto;
      padding: 0 1rem;
      max-width: 960px;
      line-height: 1.6;
    }}
    h1 {{
      margin-bottom: 0.25rem;
    }}
    .summary {{
      margin-bottom: 1.5rem;
      font-size: 0.95rem;
      color: #777;
    }}
    .bar-chart {{
      display: flex;
      flex-direction: column;
      gap: 0.75rem;
      margin-bottom: 2rem;
    }}
    .bar-meta {{
      display: flex;
      justify-content: space-between;
      gap: 1rem;
      font-size: 0.9rem;
    }}
    .file-path {{
      font-family: "SFMono-Regular", Consolas, monospace;
      overflow-wrap: anywhere;
    }}
    .bar-track {{
      height: 18px;
      background: rgba(125, 125, 125, 0.2);
      border-radius: 100px;
      overflow: hidden;
      margin-top: 0.3rem;
    }}
    .bar-fill {{
      height: 100%;
      border-radius: inherit;
      background: linear-gradient(90deg, #0070f3, #00c6ff);
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 0.9rem;
    }}
    th, td {{
      border-bottom: 1px solid rgba(125, 125, 125, 0.2);
      padding: 0.5rem 0.25rem;
      text-align: left;
    }}
    th {{
      text-transform: uppercase;
      font-size: 0.75rem;
      letter-spacing: 0.05em;
    }}
  </style>
</head>
<body>
  <h1>Project Files by Size</h1>
  <p class="summary">
    Root: <strong>{html.escape(str(root))}</strong><br />
    Generated at: {generated_at}<br />
    Files scanned: {total_files:,} | Total size: {format_size(total_bytes)} | Minimum size: {min_size} bytes<br />
    Displaying {len(entries)} largest files
  </p>
  {bar_markup}
  <table>
    <thead>
      <tr>
        <th>#</th>
        <th>File</th>
        <th>Bytes</th>
        <th>Readable Size</th>
      </tr>
    </thead>
    <tbody>
      {table_rows}
    </tbody>
  </table>
</body>
</html>
"""


def main() -> None:
    args = parse_args()
    root = Path(args.root).expanduser().resolve()
    if not root.is_dir():
        raise SystemExit(f"Root path {root} is not a directory.")

    extra_skips = {name for name in args.skip_dir}

    entries, total_files, total_bytes = walk_files(
        root,
        include_hidden=args.include_hidden,
        min_size=args.min_size,
        extra_skips=extra_skips,
    )

    entries.sort(key=lambda entry: entry.size, reverse=True)
    if args.top > 0:
        entries = entries[: args.top]

    html_output = render_html(
        entries,
        root=root,
        total_files=total_files,
        total_bytes=total_bytes,
        min_size=args.min_size,
    )

    output_path = Path(args.output).expanduser().resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html_output, encoding="utf-8")

    print(f"Wrote {len(entries)} rows to {output_path}")


if __name__ == "__main__":
    main()
