#!/usr/bin/env python3
"""Render critical guest routes in Chromium across desktop, tablet and phone widths."""
from __future__ import annotations

import json
import os
from urllib.parse import urljoin

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, sync_playwright

base_url = os.environ.get("PAGES_URL", "").strip()
if not base_url:
    raise SystemExit("PAGES_URL is not configured.")
if base_url.startswith("http://"):
    base_url = "https://" + base_url[len("http://"):]
if not base_url.endswith("/"):
    base_url += "/"

viewports = (360, 375, 390, 430, 768, 1024, 1280, 1440, 1920)
routes = ("home", "contests", "problems", "posts", "login", "status", "submissions")
render_results: list[dict[str, object]] = []
page_errors: list[str] = []
console_errors: list[str] = []
failed_requests: list[str] = []
bad_responses: list[str] = []
failures: list[str] = []
offline_result: dict[str, object] = {}

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    for width in viewports:
        page = browser.new_page(
            viewport={"width": width, "height": 900},
            device_scale_factor=1,
            is_mobile=width <= 760,
            has_touch=width <= 760,
            service_workers="block",
        )
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda exc: page_errors.append(str(exc)))
        page.on("requestfailed", lambda req: failed_requests.append(f"{req.method} {req.url}: {req.failure}"))
        page.on("response", lambda res: bad_responses.append(f"HTTP {res.status} {res.url}") if res.status >= 400 else None)

        for route in routes:
            target = urljoin(base_url, route)
            try:
                response = page.goto(target, wait_until="domcontentloaded", timeout=60000)
            except Exception as exc:
                failures.append(f"{width}px / {route}: navigation failed: {exc}")
                continue
            try:
                page.wait_for_function(
                    "() => { const root = document.querySelector('#root') || document.querySelector('#app'); return !!root && root.childElementCount > 0 && (root.innerText || '').trim().length > 0; }",
                    timeout=15000,
                )
            except PlaywrightTimeoutError:
                pass
            page.wait_for_timeout(450)

            details = page.evaluate("""() => {
              const root = document.querySelector('#root') || document.querySelector('#app');
              const body = document.body;
              const html = document.documentElement;
              const viewport = window.innerWidth;
              return {
                title: document.title,
                url: location.href,
                readyState: document.readyState,
                viewportWidth: viewport,
                documentWidth: html?.scrollWidth ?? -1,
                bodyWidth: body?.scrollWidth ?? -1,
                rootWidth: root?.scrollWidth ?? -1,
                rootFound: !!root,
                rootChildren: root?.childElementCount ?? -1,
                rootTextLength: (root?.innerText || '').trim().length,
                viewportMeta: document.querySelector('meta[name="viewport"]')?.content || '',
                mobileMenuVisible: (() => {
                  const node = document.querySelector('.fj-global-menu-button');
                  return !!node && getComputedStyle(node).display !== 'none' && node.getBoundingClientRect().width > 0;
                })()
              };
            }""")

            render_results.append({
                "width": width,
                "route": route,
                "http_status": response.status if response else None,
                **details,
            })

            if not response or response.status not in (200, 404):
                failures.append(f"{width}px / {route}: unexpected HTTP status {response.status if response else 'no response'}")
            if not details["rootFound"] or details["rootChildren"] == 0 or details["rootTextLength"] < 20:
                failures.append(f"{width}px / {route}: React application did not render visible content")
            if details["documentWidth"] > width + 1 or details["bodyWidth"] > width + 1:
                failures.append(
                    f"{width}px / {route}: horizontal page overflow (document={details['documentWidth']}, body={details['bodyWidth']}, viewport={width})"
                )
            if "width=device-width" not in details["viewportMeta"]:
                failures.append(f"{width}px / {route}: responsive viewport metadata is missing")

            if route == "home" and width <= 950:
                menu_button = page.locator(".fj-global-menu-button")
                if not menu_button.is_visible():
                    failures.append(f"{width}px: guest mobile navigation button is not visible")
                else:
                    menu_button.click()
                    drawer = page.locator(".fj-global-mobile-drawer")
                    try:
                        drawer.wait_for(state="visible", timeout=3000)
                    except PlaywrightTimeoutError:
                        failures.append(f"{width}px: mobile navigation drawer did not open")
                    if drawer.is_visible():
                        contest_link = drawer.locator("button").filter(has_text="مسابقات").first
                        if contest_link.count() == 0:
                            failures.append(f"{width}px: contest destination is missing from the mobile drawer")
                        else:
                            contest_link.click()
                            page.wait_for_timeout(250)
                            if page.locator(".fj-global-mobile-layer").count() != 0:
                                failures.append(f"{width}px: mobile drawer did not close after navigation")
                            if route == "home":
                                menu_button.click()
                                try:
                                    drawer.wait_for(state="visible", timeout=3000)
                                except PlaywrightTimeoutError:
                                    failures.append(f"{width}px: mobile navigation drawer did not reopen")
                                if drawer.is_visible():
                                    problems_link = drawer.locator("button").filter(has_text="بانک مسائل").first
                                    if problems_link.count() == 0:
                                        failures.append(f"{width}px: problem-bank destination is missing from the mobile drawer")
                                    else:
                                        problems_link.click()
                                        page.wait_for_timeout(250)
                                        if page.locator(".fj-global-mobile-layer").count() != 0:
                                            failures.append(f"{width}px: drawer did not close after opening the problem bank")
                                        if "/problems" not in page.url:
                                            failures.append(f"{width}px: problem-bank navigation did not update the route")

        page.close()
    offline_context = browser.new_context(
        viewport={"width": 390, "height": 844},
        device_scale_factor=1,
        is_mobile=True,
        has_touch=True,
        service_workers="allow",
    )
    offline_page = offline_context.new_page()
    offline_page.on("pageerror", lambda exc: page_errors.append("offline PWA: " + str(exc)))
    try:
        initial = offline_page.goto(base_url, wait_until="domcontentloaded", timeout=60000)
        if not initial or initial.status != 200:
            failures.append("PWA offline check: the initial online shell did not load with HTTP 200.")
        offline_page.wait_for_function(
            "() => { const root = document.querySelector('#root') || document.querySelector('#app'); return !!root && root.childElementCount > 0; }",
            timeout=20000,
        )
        offline_page.evaluate("() => navigator.serviceWorker.ready.then(() => true)")
        offline_page.wait_for_function("() => !!navigator.serviceWorker?.controller", timeout=30000)
        offline_result = offline_page.evaluate("""async () => {
          const registrations = await navigator.serviceWorker.getRegistrations();
          const names = await caches.keys();
          const cache = await caches.open('code-axe-shell-v2');
          const urls = (await cache.keys()).map(request => new URL(request.url).pathname);
          return {
            controlled: !!navigator.serviceWorker.controller,
            activeRegistration: registrations.some(registration => !!registration.active),
            appShellCached: urls.includes(new URL('./', location.href).pathname),
            javascriptCached: urls.some(path => path.endsWith('.js')),
            stylesheetCached: urls.some(path => path.endsWith('.css')),
            cachedAssetCount: urls.length,
            cacheNames: names
          };
        }""")
        if not offline_result.get("controlled") or not offline_result.get("activeRegistration"):
            failures.append("PWA offline check: the page is not controlled by an active Code Axe service worker.")

        # Exercise the active Service Worker against GitHub Pages deep links.
        # The web server's 404.html is a valid SPA shell, but SW should return
        # the cached/root app shell with HTTP 200 after receiving that 404.
        if offline_result.get("controlled") and offline_result.get("activeRegistration"):
            for route in ("status", "submissions"):
                try:
                    route_response = offline_page.goto(urljoin(base_url, route), wait_until="domcontentloaded", timeout=20000)
                    offline_page.wait_for_function(
                        "() => { const root = document.querySelector('#root') || document.querySelector('#app'); return !!root && root.childElementCount > 0 && (root.innerText || '').trim().length > 0; }",
                        timeout=15000,
                    )
                    offline_result[f"online_{route}_navigation_status"] = route_response.status if route_response else None
                    if not route_response or route_response.status != 200:
                        failures.append(f"Service Worker deep-link check: online /{route} navigation did not return HTTP 200.")
                except Exception as exc:
                    failures.append(f"Service Worker deep-link check: /{route} navigation failed: {exc}")
        for field in ("appShellCached", "javascriptCached", "stylesheetCached"):
            if not offline_result.get(field):
                failures.append(f"PWA offline check: required app-shell cache item is missing ({field}).")

        offline_context.set_offline(True)
        try:
            offline_response = offline_page.goto(urljoin(base_url, "contests"), wait_until="domcontentloaded", timeout=20000)
            offline_page.wait_for_function(
                "() => { const root = document.querySelector('#root') || document.querySelector('#app'); return !!root && root.childElementCount > 0 && (root.innerText || '').trim().length > 0; }",
                timeout=15000,
            )
            offline_result["offline_navigation_status"] = offline_response.status if offline_response else None
            offline_result["offline_rendered_text_length"] = offline_page.locator("#root, #app").first.inner_text().strip().__len__()
            if offline_response and offline_response.status != 200:
                failures.append(f"PWA offline check: cached navigation returned HTTP {offline_response.status}.")
            if int(offline_result.get("offline_rendered_text_length", 0)) < 20:
                failures.append("PWA offline check: the app shell did not render after network disconnection.")
        except Exception as exc:
            failures.append(f"PWA offline check: cached navigation failed while offline: {exc}")
    except Exception as exc:
        failures.append(f"PWA offline check could not complete: {exc}")
    finally:
        offline_context.close()

    browser.close()
    browser.close()

print("RESPONSIVE_BROWSER_DIAGNOSTICS:")
print(json.dumps({
    "tested_viewports": list(viewports),
    "tested_routes": list(routes),
    "render_count": len(render_results),
    "results": render_results,
    "page_errors": page_errors[:40],
    "console_errors": console_errors[:40],
    "failed_requests": failed_requests[:40],
    "bad_responses": bad_responses[:40],
    "failures": failures,
    "offline_pwa": offline_result,
}, ensure_ascii=False, indent=2))

if page_errors:
    failures.append("Chromium reported uncaught JavaScript errors.")
if failures:
    raise SystemExit("Browser render and responsive checks failed; inspect RESPONSIVE_BROWSER_DIAGNOSTICS.")

print(f"PASS: Chromium rendered {len(render_results)} route/viewport combinations, exercised mobile navigation and reopened the cached app shell while offline.")
