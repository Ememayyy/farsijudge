#!/usr/bin/env python3
"""HTTP smoke test the published GitHub Pages shell and its primary assets."""
from __future__ import annotations

import os
import re
import sys
import time
from urllib.error import URLError, HTTPError
from urllib.parse import urljoin
from urllib.request import HTTPRedirectHandler, Request, build_opener

base_url = os.environ.get("PAGES_URL", "").strip()
if not base_url:
    raise SystemExit("PAGES_URL is not configured.")
# GitHub's deployment output may use HTTP; test the canonical HTTPS origin.
if base_url.startswith("http://"):
    base_url = "https://" + base_url[len("http://"):]
if not base_url.endswith("/"):
    base_url += "/"

class RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, new_url):
        return None

opener = build_opener(RejectRedirects())

def get(url: str) -> tuple[int, bytes, str | None]:
    request = Request(url, headers={"User-Agent": "Code-Axe-Pages-Smoke/1.0"})
    try:
        with opener.open(request, timeout=25) as response:
            return response.status, response.read(), None
    except HTTPError as exc:
        return exc.code, exc.read(), exc.headers.get("Location")

last_error: Exception | None = None
html = b""
for attempt in range(1, 13):
    try:
        status, html, location = get(base_url)
        if status == 200 and html:
            break
        suffix = f" (redirect Location: {location})" if location else ""
        last_error = RuntimeError(f"unexpected HTTP status {status}{suffix}")
    except (URLError, HTTPError, TimeoutError) as exc:
        last_error = exc
    if attempt < 12:
        time.sleep(5)
else:
    raise SystemExit(f"GitHub Pages did not return HTTP 200: {last_error}")

source = html.decode("utf-8", errors="replace")
if "fj-logo.svg" not in source:
    raise SystemExit("Published homepage does not reference fj-logo.svg.")
if "code-axe-root-home-redirect" not in source or "window.location.replace" not in source:
    raise SystemExit("Published homepage is missing the root-to-home redirect.")
if "farsijudge-logo.webp" in source:
    raise SystemExit("Published homepage still references the removed WebP favicon.")

refs = re.findall(r"""(?:src|href)=["']([^"']+)["']""", source, flags=re.IGNORECASE)
assets = []
for ref in refs:
    if ref.startswith(("http://", "https://", "data:", "#")):
        continue
    absolute = urljoin(base_url, ref)
    if re.search(r"\.(?:js|css|svg)(?:\?|$)", absolute, flags=re.IGNORECASE):
        assets.append(absolute)

required_extensions = {".js", ".css", ".svg"}
found_extensions = {os.path.splitext(url.split("?", 1)[0])[1].lower() for url in assets}
if not required_extensions.issubset(found_extensions):
    raise SystemExit(f"Homepage is missing required JS/CSS/SVG asset references: {found_extensions}")

for asset_url in dict.fromkeys(assets):
    status, data, location = get(asset_url)
    if status != 200 or not data:
        suffix = f" (redirect Location: {location})" if location else ""
        raise SystemExit(f"Published asset failed: HTTP {status} {asset_url}{suffix}")

for route in ("home", "contests", "contests/1"):
    route_url = urljoin(base_url, route)
    route_status, route_html, location = get(route_url)
    route_source = route_html.decode("utf-8", errors="replace")
    if route_status not in (200, 404):
        suffix = f" (redirect Location: {location})" if location else ""
        raise SystemExit(f"Unexpected HTTP status {route_status} for SPA route {route_url}{suffix}")
    if "fj-logo.svg" not in route_source or not re.search(r"<script[^>]+src=", route_source, flags=re.IGNORECASE):
        raise SystemExit(f"GitHub Pages did not serve the FarsiJudge app shell for SPA route {route_url} (HTTP {route_status}).")

print(f"PASS: old GitHub Pages HTTPS URL served directly without redirects; homepage, {len(set(assets))} JS/CSS/SVG assets, and SPA route fallbacks are healthy.")
