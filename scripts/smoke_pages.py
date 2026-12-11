#!/usr/bin/env python3
"""HTTP smoke test the published GitHub Pages shell and its primary assets."""
from __future__ import annotations

import os
import re
import sys
import time
from urllib.error import URLError, HTTPError
from http.client import IncompleteRead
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
from urllib.parse import urlsplit
if urlsplit(base_url).hostname != "code-axe.ir":
    raise SystemExit(f"Unexpected custom-domain Pages host: {base_url}")

class RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, new_url):
        return None

opener = build_opener(RejectRedirects())

def get(url: str) -> tuple[int, bytes, str | None]:
    request = Request(url, headers={"User-Agent": "Code-Axe-Pages-Smoke/1.0", "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"})
    try:
        with opener.open(request, timeout=25) as response:
            return response.status, response.read(), None
    except HTTPError as exc:
        try:
            body = exc.read()
        except IncompleteRead as read_error:
            body = read_error.partial or b""
        return exc.code, body, exc.headers.get("Location")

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
if "code-axe-favicon.svg" not in source:
    raise SystemExit("Published homepage does not reference the current Code Axe favicon.")
if "code-axe-root-home-redirect" not in source or "window.history.replaceState" not in source:
    raise SystemExit("Published homepage is missing the root-to-home history route.")
if "code-axe-legacy-worker-cleanup" not in source:
    raise SystemExit("Published homepage is missing the one-time stale-worker cleanup.")
if re.search(r'<meta[^>]+http-equiv=["\']refresh["\'][^>]+code-axe\.ir', source, flags=re.I):
    raise SystemExit("Published homepage contains an HTTP refresh to code-axe.ir.")
if "code-axe-root-home-redirect" not in source or "window.history.replaceState" not in source:
    raise SystemExit("Published homepage is missing the root-to-home history route.")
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
    asset_text = data.decode("utf-8", errors="replace")
    if re.search(r'(?:window\.)?location(?:\.href)?\s*(?:=|\.replace\s*\(|\.assign\s*\()[^;]{0,240}code-axe\.ir', asset_text, flags=re.I):
        raise SystemExit(f"Published asset contains a browser redirect to code-axe.ir: {asset_url}")

for route in ("home", "contests", "contests/1", "status", "submissions"):
    route_url = urljoin(base_url, route)
    route_status, route_html, location = 0, b"", None
    route_source = ""
    for attempt in range(1, 6):
        route_status, route_html, location = get(route_url)
        route_source = route_html.decode("utf-8", errors="replace")
        if route_status in (200, 404) and "code-axe-favicon.svg" in route_source and re.search(r"<script[^>]+src=", route_source, flags=re.IGNORECASE):
            break
        if attempt < 5:
            time.sleep(3)
    if route_status not in (200, 404):
        suffix = f" (redirect Location: {location})" if location else ""
        raise SystemExit(f"Unexpected HTTP status {route_status} for SPA route {route_url}{suffix}")
    if "code-axe-favicon.svg" not in route_source or not re.search(r"<script[^>]+src=", route_source, flags=re.IGNORECASE):
        raise SystemExit(f"GitHub Pages did not serve the FarsiJudge app shell for SPA route {route_url} after 5 attempts (HTTP {route_status}).")

print(f"PASS: GET {base_url} returned HTTP {status} with no Location redirect; custom domain, Code Axe favicon, Home routing, legacy-worker cleanup, {len(set(assets))} assets and SPA routes are healthy.")
