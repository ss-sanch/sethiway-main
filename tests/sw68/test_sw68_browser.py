#!/usr/bin/env python3
"""Offline Playwright verification for SW-68 public footer copyright year updates."""

from __future__ import annotations

import argparse
import json
import mimetypes
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]
ORIGIN = "https://offline.test"

PUBLIC_FOOTER_PAGES = [
    "index.html",
    "privacy.html",
    "terms.html",
    "sethimacro.html",
    "sethiportfolio.html",
    "sethiquant.html",
    "sethistock.html",
]

SCENARIOS = [
    {
        "label": "dec31_2026_uk_tokyo_browser",
        "iso_utc": "2026-12-31T23:59:59Z",
        "browser_tz": "Asia/Tokyo",
        "expected_year": "2026",
    },
    {
        "label": "jan01_2027_uk_newyork_browser",
        "iso_utc": "2027-01-01T00:00:00Z",
        "browser_tz": "America/New_York",
        "expected_year": "2027",
    },
    {
        "label": "dec31_2026_uk_london",
        "iso_utc": "2026-12-31T23:59:59Z",
        "browser_tz": "Europe/London",
        "expected_year": "2026",
    },
    {
        "label": "jan01_2027_uk_london",
        "iso_utc": "2027-01-01T00:00:00Z",
        "browser_tz": "Europe/London",
        "expected_year": "2027",
    },
]

VIEWPORTS = [
    {"width": 320, "height": 700},
    {"width": 390, "height": 844},
    {"width": 1440, "height": 900},
]

STUB_TAILWIND_JS = """
(() => {
  const style = document.createElement('style');
  style.setAttribute('data-offline-stub', 'tailwind');
  style.textContent = `
    footer { box-sizing: border-box; width: 100%; font-family: system-ui, sans-serif; }
    footer.bg-gray-900 { background: #111827; color: #ffffff; }
    footer.bg-white { background: #ffffff; color: #111827; border-top: 1px solid #e5e7eb; }
    footer .max-w-\\\\[1600px\\\\] { max-width: 1600px; margin: 0 auto; display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px; padding: 16px 24px; }
    footer img { max-height: 32px; width: auto; }
    footer p { margin: 0; font-size: 12px; }
    footer a { color: inherit; }
  `;
  document.head.appendChild(style);
})();
"""

STUB_PLOTLY_JS = "window.Plotly = { newPlot() {}, react() {}, purge() {}, Plots: { resize() {} } };"
STUB_SUPABASE_JS = """
window.supabase = {
  createClient() {
    return {
      auth: {
        getSession: async () => ({ data: { session: null }, error: null }),
        onAuthStateChange: () => ({ data: { subscription: { unsubscribe() {} } } }),
      },
      from: () => ({ select: async () => ({ data: [], error: null }) }),
      rpc: async () => ({ data: null, error: null }),
    };
  },
};
"""
STUB_MEMBERS_JS = """
window.sethiwayMembers = {
  configured: false,
  getSession: async () => null,
  getUser: async () => null,
  onChange: () => () => {},
  renderHeader() {},
};
"""


def make_route_handler(page_name: str):
    def handle(route):
        url = route.request.url
        parsed = urlparse(url)
        if url.startswith(f"{ORIGIN}/"):
            rel = parsed.path.lstrip("/") or page_name
            target = (REPO_ROOT / rel).resolve()
            if not str(target).startswith(str(REPO_ROOT)) or not target.is_file():
                route.abort()
                return
            if rel == "sethiway-members.js":
                route.fulfill(
                    status=200,
                    content_type="application/javascript",
                    body=STUB_MEMBERS_JS,
                )
                return
            mime, _ = mimetypes.guess_type(str(target))
            route.fulfill(path=str(target), content_type=mime or "application/octet-stream")
            return

        if "cdn.tailwindcss.com" in url:
            route.fulfill(status=200, content_type="application/javascript", body=STUB_TAILWIND_JS)
        elif "cdn.plot.ly" in url:
            route.fulfill(status=200, content_type="application/javascript", body=STUB_PLOTLY_JS)
        elif "supabase" in url and "cdn.jsdelivr.net" in url:
            route.fulfill(status=200, content_type="application/javascript", body=STUB_SUPABASE_JS)
        elif "fonts.googleapis.com" in url:
            route.fulfill(status=200, content_type="text/css", body="")
        elif "fonts.gstatic.com" in url:
            route.fulfill(status=204, body=b"")
        else:
            route.abort()

    return handle


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--executable-path", default="/opt/ms-playwright/chromium-1255/chrome-linux64/chrome")
    parser.add_argument("--screenshots", default="")
    parser.add_argument("--json-out", default="")
    args = parser.parse_args()

    shots_dir = Path(args.screenshots) if args.screenshots else None
    if shots_dir:
        shots_dir.mkdir(parents=True, exist_ok=True)

    checks = []
    unexpected_footer_errors = []

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=args.executable_path, args=["--no-sandbox"])
        try:
            for scenario in SCENARIOS:
                context = browser.new_context(
                    timezone_id=scenario["browser_tz"],
                    color_scheme="light",
                    viewport={"width": 1440, "height": 900},
                )
                try:
                    for page_name in PUBLIC_FOOTER_PAGES:
                        page = context.new_page()
                        page.set_default_timeout(5000)
                        page_errors = []
                        page.on("pageerror", lambda err, store=page_errors: store.append(str(err)))
                        page.route("**/*", make_route_handler(page_name))
                        page.clock.install(time=scenario["iso_utc"])
                        page.goto(f"{ORIGIN}/{page_name}", wait_until="domcontentloaded")
                        page.wait_for_function("document.querySelectorAll('footer [data-footer-year]').length === 1")

                        footer_info = page.evaluate(
                            """() => {
                                const footer = document.querySelector('footer');
                                const yearNode = footer.querySelector('[data-footer-year]');
                                const copyrightP = yearNode.closest('p');
                                const imgs = [...footer.querySelectorAll('img')].map(img => img.getAttribute('alt') || '');
                                const links = [...footer.querySelectorAll('a')].map(a => a.textContent.trim());
                                return {
                                    yearText: yearNode.textContent.trim(),
                                    copyrightText: copyrightP.textContent.replace(/\\s+/g, ' ').trim(),
                                    footerText: footer.textContent,
                                    imgAlts: imgs,
                                    linkTexts: links,
                                    bodyText: document.body.textContent,
                                };
                            }"""
                        )

                        expected = scenario["expected_year"]
                        assert footer_info["yearText"] == expected, (
                            scenario["label"], page_name, footer_info["yearText"], expected
                        )
                        assert f"© {expected} SethiWay." in footer_info["copyrightText"], (
                            scenario["label"], page_name, footer_info["copyrightText"]
                        )
                        assert "Sethiway" not in footer_info["footerText"], (
                            scenario["label"], page_name, "lowercase Sethiway in footer text"
                        )
                        assert all("Sethiway" not in alt for alt in footer_info["imgAlts"]), (
                            scenario["label"], page_name, footer_info["imgAlts"]
                        )

                        if page_name == "index.html":
                            assert "FY2025" in footer_info["bodyText"]
                            assert page.locator('[aria-label="Financial years 2016 to 2025"]').count() == 1
                        if page_name in ("privacy.html", "terms.html"):
                            assert "Last updated 24 August 2026" in footer_info["bodyText"]

                        footer_js_errors = [e for e in page_errors if "footer-year" in e]
                        if footer_js_errors:
                            unexpected_footer_errors.append((scenario["label"], page_name, footer_js_errors))

                        viewport_results = []
                        if scenario["label"] in ("dec31_2026_uk_tokyo_browser", "jan01_2027_uk_newyork_browser"):
                            for vp in VIEWPORTS:
                                page.set_viewport_size(vp)
                                page.wait_for_timeout(40)
                                metrics = page.evaluate(
                                    """() => {
                                        const footer = document.querySelector('footer');
                                        const p = footer.querySelector('[data-footer-year]').closest('p');
                                        const fr = footer.getBoundingClientRect();
                                        const pr = p.getBoundingClientRect();
                                        return {
                                            footerScrollOverflow: Math.max(0, Math.round(footer.scrollWidth - footer.clientWidth)),
                                            copyrightRightClip: Math.max(0, Math.round(pr.right - window.innerWidth)),
                                            footerRightClip: Math.max(0, Math.round(fr.right - window.innerWidth)),
                                            copyrightHeight: Math.round(pr.height),
                                        };
                                    }"""
                                )
                                assert metrics["footerScrollOverflow"] <= 1, (scenario["label"], page_name, vp, metrics)
                                assert metrics["copyrightRightClip"] <= 1, (scenario["label"], page_name, vp, metrics)
                                viewport_results.append({"width": vp["width"], **metrics})

                                if shots_dir and page_name in ("index.html", "privacy.html", "sethistock.html") and vp["width"] in (320, 390, 1440):
                                    if scenario["label"] == "jan01_2027_uk_newyork_browser":
                                        footer_el = page.locator("footer")
                                        footer_el.scroll_into_view_if_needed()
                                        page.screenshot(
                                            path=str(shots_dir / f"{page_name.replace('.html','')}_2027_{vp['width']}.png"),
                                            full_page=False,
                                        )

                            first_link = page.locator("footer a").first
                            first_link.focus()
                            assert page.evaluate("() => document.activeElement && !!document.activeElement.closest('footer a')"), (
                                scenario["label"], page_name, "footer link not keyboard focusable"
                            )

                        checks.append({
                            "scenario": scenario["label"],
                            "browser_tz": scenario["browser_tz"],
                            "page": page_name,
                            "expected_year": expected,
                            "observed_year": footer_info["yearText"],
                            "copyright": footer_info["copyrightText"],
                            "img_alts": footer_info["imgAlts"],
                            "page_errors_total": len(page_errors),
                            "footer_js_errors": len(footer_js_errors),
                            "viewports": viewport_results,
                            "status": "PASS",
                        })
                        page.close()
                finally:
                    context.close()
        finally:
            browser.close()

    assert not unexpected_footer_errors, f"Unexpected footer-year.js errors: {unexpected_footer_errors}"

    summary = {
        "total_checks": len(checks),
        "passed": len(checks),
        "failed": 0,
        "offline_substitutes": [
            "cdn.tailwindcss.com (minimal footer CSS stub)",
            "cdn.plot.ly (no-op stub)",
            "cdn.jsdelivr.net supabase (no-op stub)",
            "sethiway-members.js (unauthenticated stub)",
            "fonts.googleapis.com / fonts.gstatic.com (empty stub)",
        ],
        "checks": checks,
    }

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    print(f"SUMMARY: {summary['passed']}/{summary['total_checks']} browser checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
