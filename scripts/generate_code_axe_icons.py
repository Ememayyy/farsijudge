#!/usr/bin/env python3
"""Generate and wire the Code Axe PWA icon family in source and build output."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import cairosvg
from PIL import Image

ROOT = Path("farsijudge")
PUBLIC = ROOT / "public"
DIST = ROOT / "dist"
APP_BG = "#0B1B24"
ICON_VERSION = "20261202b"


def make_icons(target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    app_svg = PUBLIC / "code-axe-app.svg"
    if not app_svg.is_file():
        raise SystemExit(f"Missing app icon source: {app_svg}")
    logo_svg = PUBLIC / "fj-logo.svg"
    if not logo_svg.is_file():
        raise SystemExit(f"Missing primary Code Axe logo: {logo_svg}")
    # Separate path deliberately busts stale browser favicon caches.
    (target / "code-axe-favicon.svg").write_bytes(logo_svg.read_bytes())
    outputs = {
        "code-axe-icon-192.png": 192,
        "code-axe-icon-512.png": 512,
        "code-axe-icon-maskable-512.png": 512,
        "apple-touch-icon.png": 180,
        "favicon-32.png": 32,
    }
    svg_bytes = app_svg.read_bytes()
    for filename, size in outputs.items():
        cairosvg.svg2png(bytestring=svg_bytes, write_to=str(target / filename), output_width=size, output_height=size)
    with Image.open(target / "code-axe-icon-512.png") as source:
        image = source.convert("RGBA")
        image.save(target / "favicon.ico", format="ICO", sizes=[(16, 16), (32, 32), (48, 48)])


def update_manifest(path: Path) -> None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return
    data["name"] = "Code Axe"
    data["short_name"] = "Code Axe"
    data["description"] = "رقابت، تمرین و پیشرفت در Code Axe."
    data["theme_color"] = APP_BG
    data["background_color"] = APP_BG
    data["icons"] = [
        {"src": f"./code-axe-icon-192.png?v={ICON_VERSION}", "sizes": "192x192", "type": "image/png", "purpose": "any"},
        {"src": f"./code-axe-icon-512.png?v={ICON_VERSION}", "sizes": "512x512", "type": "image/png", "purpose": "any"},
        {"src": f"./code-axe-icon-maskable-512.png?v={ICON_VERSION}", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
    ]
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def update_html(path: Path) -> None:
    try:
        html = path.read_text(encoding="utf-8")
    except OSError:
        return
    if "</head>" not in html:
        return
    html = re.sub(r"""<link\b(?=[^>]*rel=["'](?:apple-touch-icon|shortcut icon|icon)["'])[^>]*>""", "", html, flags=re.I)
    html = re.sub(r"""<meta\b(?=[^>]*name=["']theme-color["'])[^>]*>""", "", html, flags=re.I)
    html = re.sub(r"<title>[\s\S]*?</title>", "<title>Code Axe | رقابت، تمرین، پیشرفت</title>", html, count=1, flags=re.I)
    additions = (
        f'  <link rel="icon" type="image/svg+xml" href="./code-axe-favicon.svg?v={ICON_VERSION}" />\n'
        f'  <link rel="shortcut icon" href="./favicon.ico?v={ICON_VERSION}" />\n'
        f'  <link rel="apple-touch-icon" href="./apple-touch-icon.png?v={ICON_VERSION}" />\n'
        f'  <meta name="theme-color" content="{APP_BG}" />\n'
    )
    html = html.replace("</head>", additions + "</head>", 1)
    path.write_text(html, encoding="utf-8")


def main() -> None:
    if not (PUBLIC / "fj-logo.svg").is_file():
        raise SystemExit("The primary Code Axe SVG logo is missing from public/fj-logo.svg")
    post_build = "--post-build" in sys.argv
    make_icons(PUBLIC)
    if post_build and DIST.exists():
        make_icons(DIST)

    manifests = [PUBLIC / "manifest.webmanifest", PUBLIC / "manifest.json"]
    if post_build:
        manifests += [DIST / "manifest.webmanifest", DIST / "manifest.json"]
    for manifest in manifests:
        if manifest.is_file():
            update_manifest(manifest)

    if post_build and not (DIST / "manifest.webmanifest").is_file() and (PUBLIC / "manifest.webmanifest").is_file():
        (DIST / "manifest.webmanifest").write_bytes((PUBLIC / "manifest.webmanifest").read_bytes())

    update_html(ROOT / "index.html")
    if post_build:
        update_html(DIST / "index.html")
    print("Code Axe logo, versioned title favicon, Apple touch icon and PWA icon set generated.")


if __name__ == "__main__":
    main()
