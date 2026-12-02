#!/usr/bin/env python3
"""Open the deployed SPA in Chromium and verify that the React app actually renders."""
from __future__ import annotations

import json
import os
import sys
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, sync_playwright

base_url = os.environ.get("PAGES_URL", "").strip()
if not base_url:
    raise SystemExit("PAGES_URL is not configured.")
if base_url.startswith("http://"):
    base_url = "https://" + base_url[len("http://"):]

console_errors: list[str] = []
page_errors: list[str] = []
failed_requests: list[str] = []
bad_responses: list[str] = []

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1440, "height": 1000}, service_workers="block")
    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
    page.on("pageerror", lambda exc: page_errors.append(str(exc)))
    page.on("requestfailed", lambda req: failed_requests.append(f"{req.method} {req.url}: {req.failure}"))
    page.on("response", lambda res: bad_responses.append(f"HTTP {res.status} {res.url}") if res.status >= 400 else None)

    response = page.goto(base_url, wait_until="domcontentloaded", timeout=60000)
    try:
        page.wait_for_load_state("networkidle", timeout=45000)
    except PlaywrightTimeoutError:
        pass
    page.wait_for_timeout(6000)

    details = page.evaluate("""() => {
      const root = document.querySelector('#root') || document.querySelector('#app');
      return {
        title: document.title,
        url: location.href,
        status: document.readyState,
        bodyText: (document.body?.innerText || '').trim().slice(0, 2500),
        rootFound: !!root,
        rootChildren: root?.childElementCount ?? -1,
        rootText: (root?.innerText || '').trim().slice(0, 2000),
        rootHtml: (root?.innerHTML || '').slice(0, 2500),
        scriptUrls: [...document.scripts].map(x => x.src).filter(Boolean),
        resourceCount: performance.getEntriesByType('resource').length
      };
    }""")
    print("BROWSER_RENDER_DIAGNOSTICS:")
    print(json.dumps({
        "http_status": response.status if response else None,
        "details": details,
        "page_errors": page_errors[:20],
        "console_errors": console_errors[:30],
        "failed_requests": failed_requests[:30],
        "bad_responses": bad_responses[:30],
    }, ensure_ascii=False, indent=2))

    browser.close()

body_text = details.get("bodyText", "")
root_text = details.get("rootText", "")
if not response or response.status != 200:
    raise SystemExit(f"Browser received an unexpected response: {response.status if response else 'no response'}")
if not details.get("rootFound"):
    raise SystemExit("React app root (#root or #app) is missing from the rendered page.")
if details.get("rootChildren", 0) == 0 or len((root_text or body_text).strip()) < 20:
    raise SystemExit("The app shell loaded but the application did not render visible content.")
if page_errors:
    raise SystemExit("The browser reported uncaught JavaScript errors; inspect BROWSER_RENDER_DIAGNOSTICS.")
if any("HTTP 404 https://code-axe.ir/home" in item for item in bad_responses):
    raise SystemExit("The homepage performed a full-page navigation to /home and received a GitHub Pages 404.")
print("PASS: Chromium loaded the Code Axe application and rendered visible content.")
