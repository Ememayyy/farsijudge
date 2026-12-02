#!/usr/bin/env python3
"""Normalize the versioned Code Axe favicon after Vite's HTML transforms."""
from __future__ import annotations

import re
from pathlib import Path

root = Path("farsijudge")
asset = root / "dist" / "code-axe-favicon.svg"
if not asset.is_file():
    raise SystemExit(f"Required Code Axe favicon asset is missing: {asset}")

targets = [root / "index.html", root / "dist" / "index.html"]
for path in targets:
    if not path.is_file():
        continue
    html = path.read_text(encoding="utf-8")
    html = re.sub(r"""<link\b(?=[^>]*rel=["'](?:icon|shortcut icon|apple-touch-icon)["'])[^>]*>""", "", html, flags=re.I)
    additions = (
        '  <link rel="icon" type="image/svg+xml" href="./code-axe-favicon.svg?v=20261202b" />\n'
        '  <link rel="shortcut icon" href="./favicon.ico?v=20261202b" />\n'
        '  <link rel="apple-touch-icon" href="./apple-touch-icon.png?v=20261202b" />\n'
    )
    html = html.replace("</head>", additions + "</head>", 1)
    if "farsijudge-logo.webp" in html or "code-axe-favicon.svg" not in html:
        raise SystemExit(f"Failed to normalize Code Axe favicon in {path}")
    path.write_text(html, encoding="utf-8")
    print(f"Code Axe favicon OK: {path}")

if not (root / "dist" / "index.html").is_file():
    raise SystemExit("Built index.html is missing.")
