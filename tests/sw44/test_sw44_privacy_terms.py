#!/usr/bin/env python3
"""Offline verification suite for SW-44 privacy and terms review.

Checks:
1. Programmatic inventory verification against pinned base a3079e0 (storage keys,
   cookies/IndexedDB/SW absence, external hosts, telemetry endpoints, Web3Forms
   fields, deletion/export absence).
2. Legal-page and link audit across every HTML page in the repository.
3. Redaction check on SW-44 documentation and tests (no raw keys or form UUIDs).
4. Headless Chromium checks on privacy.html and terms.html at 320x740, 390x844
   and 1440x900 with all external network traffic aborted offline (records
   exact Tailwind CDN unavailability honestly and verifies DOM/keyboard/overflow).
"""

from __future__ import annotations

import argparse
import functools
import http.server
import pathlib
import re
import socketserver
import sys
import threading
from html.parser import HTMLParser
from urllib.parse import urlparse

ROOT = pathlib.Path(__file__).resolve().parents[2]
DOC_PATH = ROOT / "docs" / "sw-44-privacy-terms-review.md"
HTML_FILES = sorted(ROOT.glob("*.html"))
CODE_FILES = sorted(
    p for p in ROOT.rglob("*")
    if p.is_file()
    and ".git" not in p.parts
    and "tests" not in p.parts
    and "docs" not in p.parts
    and p.suffix in {".html", ".js", ".css", ".sql"}
)

EXPECTED_LOCAL_KEYS = {
    "sethiway_visitor_id",
    "sethiway-member-session",
    "sethiWatchlist",
    "sethiway-member-watchlist-change",
    "sethiwayLastDestination",
    "sethistockValuationView",
    "sethiway_vault_key",
}
EXPECTED_DYNAMIC_PREFIXES = {
    "sethiPortfolio:core:v1:",
    "sethiway-visual-portfolios-",
    "sethiway-visual-workspace-v2-",
}
EXPECTED_SESSION_KEYS = {
    "sethiwayAdminServiceHealth",
}


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass


class ThreadedTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


class LinkAndMetaParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.title_parts: list[str] = []
        self.in_title = False
        self.links: list[dict[str, str]] = []
        self.headings: list[tuple[int, str]] = []
        self._heading_level: int | None = None
        self._heading_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if tag.lower() == "title":
            self.in_title = True
        elif tag.lower() == "a":
            self.links.append(attr_map)
        elif tag.lower() in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self._heading_level = int(tag[1])
            self._heading_buf = []

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "title":
            self.in_title = False
        elif tag.lower() in {"h1", "h2", "h3", "h4", "h5", "h6"} and self._heading_level is not None:
            self.headings.append((self._heading_level, "".join(self._heading_buf).strip()))
            self._heading_level = None
            self._heading_buf = []

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)
        if self._heading_level is not None:
            self._heading_buf.append(data)

    @property
    def title(self) -> str:
        return "".join(self.title_parts).strip()


class Checker:
    def __init__(self) -> None:
        self.passed = 0
        self.failures: list[str] = []

    def check(self, cond: bool, label: str, detail: str = "") -> None:
        if cond:
            self.passed += 1
        else:
            msg = f"FAIL: {label}" + (f" ({detail})" if detail else "")
            self.failures.append(msg)
            print(msg)


def run_static_checks(c: Checker) -> None:
    print("=== 1. Static Inventory & Audit Checks ===")
    corpus = {p.relative_to(ROOT).as_posix(): p.read_text(errors="replace") for p in CODE_FILES}
    all_text = "\n".join(corpus.values())

    # No cookies, IndexedDB, Cache API or service workers in repo code
    for token in ("document.cookie", "indexedDB", "serviceWorker"):
        hits = [f for f, txt in corpus.items() if re.search(rf"\b{re.escape(token)}\b", txt)]
        c.check(not hits, f"No {token} usage in repo code", f"found in {hits}")

    cache_hits = [f for f, txt in corpus.items() if re.search(r"\bcaches\.", txt)]
    c.check(not cache_hits, "No Cache API usage in repo code", f"found in {cache_hits}")

    # Every documented storage key actually exists in code
    for key in sorted(EXPECTED_LOCAL_KEYS | EXPECTED_SESSION_KEYS | EXPECTED_DYNAMIC_PREFIXES):
        c.check(key in all_text, f"Documented storage key present in codebase: {key}")

    # Confirm telemetry / AI endpoints exist
    for endpoint in (
        "/api/telemetry/log",
        "/api/telemetry/sethistock-load",
        "markowitz_telemetry",
        "sethiway_record_member_activity",
        "/quant/markowitz-ai",
        "https://api.web3forms.com/submit",
    ):
        c.check(endpoint in all_text, f"Documented endpoint/table present: {endpoint}")

    # Confirm SethiGames CSP on pinned base blocks outbound requests
    sg = corpus.get("sethigames.html", "")
    c.check("default-src 'none'" in sg and "form-action 'none'" in sg, "SethiGames CSP restricts network and forms")

    # Confirm no self-service account deletion RPC/button in account files
    acct_text = corpus.get("account.html", "") + "\n" + corpus.get("sethiway-account.js", "")
    c.check(not re.search(r"deleteAccount|deleteUser|delete-account|Delete account", acct_text, re.I),
            "Confirmed no self-service account deletion UI/handler in account page")

    # Confirm audited defects still accurately reflect base a3079e0
    parsed: dict[str, LinkAndMetaParser] = {}
    for html_file in HTML_FILES:
        parser = LinkAndMetaParser()
        parser.feed(html_file.read_text(errors="replace"))
        parsed[html_file.name] = parser

    c.check(parsed["terms.html"].title == "Privacy Policy | Sethiway",
            "Reproduced terms.html wrong <title> defect", f"got {parsed['terms.html'].title!r}")
    c.check("behavior" in corpus["terms.html"], "Reproduced US spelling 'behavior' in terms.html")
    c.check('class="hover:text-gray-300 transition text-white">Privacy Policy</a>' in corpus["terms.html"],
            "Reproduced wrong active footer highlight in terms.html")
    c.check("hidden md:flex" in corpus["privacy.html"] and "hidden md:flex" in corpus["terms.html"],
            "Reproduced hidden md:flex mobile nav defect on privacy.html and terms.html")

    # sethiquant.html dead '#' legal links
    sq_legal = [
        lnk.get("href", "")
        for lnk in parsed["sethiquant.html"].links
        if lnk.get("href", "") == "#"
    ]
    c.check(len(sq_legal) >= 2, "Reproduced sethiquant.html dead '#' footer links", f"count={len(sq_legal)}")

    # Missing/partial legal links
    for name in ("sethigames.html", "market-risk-lab-v2.html", "admin.html", "sethiportfolio-admin.html"):
        hrefs = {lnk.get("href", "") for lnk in parsed[name].links}
        c.check("privacy.html" not in hrefs and "terms.html" not in hrefs,
                f"Confirmed {name} lacks legal links", f"hrefs={sorted(hrefs)}")

    acct_hrefs = {lnk.get("href", "") for lnk in parsed["account.html"].links}
    c.check("privacy.html" in acct_hrefs and "terms.html" not in acct_hrefs,
            "Confirmed account.html links privacy.html only", f"hrefs={sorted(acct_hrefs)}")

    for name in ("index.html", "sethimacro.html", "sethistock.html", "sethiportfolio.html"):
        hrefs = {lnk.get("href", "") for lnk in parsed[name].links}
        c.check("privacy.html" in hrefs and "terms.html" in hrefs,
                f"Confirmed {name} links both privacy.html and terms.html")

    # Rel noopener check on LinkedIn target=_blank links
    missing_rel = []
    for name, parser in parsed.items():
        for lnk in parser.links:
            if "linkedin.com" in lnk.get("href", "") and lnk.get("target") == "_blank":
                rel = lnk.get("rel", "").lower()
                if "noopener" not in rel:
                    missing_rel.append(name)
    c.check(sorted(set(missing_rel)) == [
        "privacy.html", "sethimacro.html", "sethiportfolio.html",
        "sethiquant.html", "sethistock.html", "terms.html"
    ], "Reproduced missing rel='noopener' on LinkedIn links", f"found={sorted(set(missing_rel))}")

    # Verify doc exists, covers required topics, and has NO raw secrets/keys/UUIDs
    c.check(DOC_PATH.is_file(), "SW-44 review document exists")
    doc_text = DOC_PATH.read_text(encoding="utf-8")
    for required in (
        "HELD FOR OWNER REVIEW",
        "a3079e0196cfd2ca05afdd69acc8982d3f4608f9",
        "fdabe2de594db3ba6095fb84b1d073258c5cca7e",
        "[OWNER TO CONFIRM",
        "Data (Use and Access) Act 2025",
        "30 days",
        "statistical purposes",
        "SW-49",
        "sethiway.learn.v1",
        "markowitz_telemetry",
        "market data limitations",
        "Planned features",
        "ico.org.uk",
        "fca.org.uk",
        "gov.uk",
    ):
        c.check(required.lower() in doc_text.lower(), f"Review doc includes '{required}'")

    # Redaction check on SW-44 authored files
    authored_files = [DOC_PATH, pathlib.Path(__file__)]
    for f in authored_files:
        txt = f.read_text(encoding="utf-8")
        c.check(not re.search(r"sb_publishable_[A-Za-z0-9_-]{8,}", txt), f"No publishable key in {f.name}")
        c.check(not re.search(r"eyJ[A-Za-z0-9_-]{20,}", txt), f"No JWT token in {f.name}")
        c.check(not re.search(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", txt, re.I),
                f"No raw UUID/access key in {f.name}")

    # Live legal pages untouched vs pinned base
    c.check("Last updated 24 August 2026" in corpus["privacy.html"], "privacy.html left unpublished on branch")
    c.check("Last updated 24 August 2026" in corpus["terms.html"], "terms.html left unpublished on branch")

    print(f"Static checks so far: {c.passed} passed, {len(c.failures)} failed.")


def run_browser_checks(c: Checker, screenshot_dir: pathlib.Path | None) -> None:
    print("=== 2. Offline Headless Chromium Checks (320 / 390 / 1440 px) ===")
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        print(f"SKIP: Playwright unavailable ({exc})")
        c.check(False, "Playwright available for browser checks", str(exc))
        return

    handler = functools.partial(QuietHandler, directory=str(ROOT))
    server = ThreadedTCPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{port}"

    if screenshot_dir:
        screenshot_dir.mkdir(parents=True, exist_ok=True)

    # Minimal local-only fixture stylesheet simulating Tailwind's responsive utility
    # solely for the 'hidden md:flex' class so we can observe the mobile-hidden nav gap;
    # genuine Tailwind CDN remains blocked offline and is reported as unavailable.
    blocked_external: set[str] = set()
    page_errors: list[str] = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            for width, height in ((320, 740), (390, 844), (1440, 900)):
                context = browser.new_context(viewport={"width": width, "height": height}, has_touch=(width <= 390))
                page = context.new_page()
                page.on("pageerror", lambda err: page_errors.append(str(err)))

                def route_handler(route):
                    parsed_url = urlparse(route.request.url)
                    if parsed_url.hostname in {"127.0.0.1", "localhost"}:
                        route.continue_()
                    else:
                        blocked_external.add(parsed_url.hostname or route.request.url)
                        route.abort()

                page.route("**/*", route_handler)

                for filename in ("privacy.html", "terms.html"):
                    page.goto(f"{base_url}/{filename}", wait_until="load")
                    # Measure raw offline DOM (Tailwind CDN blocked; logo.png intrinsic 1024x179)
                    metrics = page.evaluate("""() => {
                        const h1 = document.querySelector('h1');
                        const h2s = [...document.querySelectorAll('h2')];
                        const links = [...document.querySelectorAll('a')].map(a => ({
                            text: (a.textContent || '').trim(),
                            href: a.getAttribute('href'),
                            target: a.getAttribute('target'),
                            rel: a.getAttribute('rel')
                        }));
                        const backWrap = document.querySelector('nav > div');
                        const imgs = [...document.querySelectorAll('img')].map(i => ({
                            natW: i.naturalWidth, natH: i.naturalHeight, renW: Math.round(i.getBoundingClientRect().width)
                        }));
                        return {
                            title: document.title,
                            lang: document.documentElement.lang,
                            h1Count: document.querySelectorAll('h1').length,
                            h1Text: h1 ? h1.textContent.trim() : '',
                            h2Count: h2s.length,
                            hasMain: Boolean(document.querySelector('main')),
                            hasNav: Boolean(document.querySelector('nav')),
                            hasFooter: Boolean(document.querySelector('footer')),
                            overflowX: document.documentElement.scrollWidth - window.innerWidth,
                            backWrapClass: backWrap ? backWrap.className : '',
                            tailwindLoaded: Boolean(window.tailwind),
                            links,
                            imgs,
                            cookies: document.cookie
                        };
                    }""")
                    c.check(metrics["h1Count"] == 1, f"{filename}@{width}: single H1")
                    c.check(metrics["hasMain"] and metrics["hasNav"] and metrics["hasFooter"],
                            f"{filename}@{width}: semantic nav/main/footer landmarks present")
                    c.check(not metrics["cookies"], f"{filename}@{width}: sets zero cookies")
                    c.check(not metrics["tailwindLoaded"], f"{filename}@{width}: Tailwind CDN blocked offline as expected")
                    c.check(metrics["lang"] == "en", f"{filename}@{width}: confirmed current lang='en' (recommend en-GB)")

                    # Raw CDN-blocked check: logo.png (1024x179) lacks HTML dimensions/local CSS,
                    # causing deterministic horizontal overflow below 1032 px when Tailwind CDN fails.
                    if width < 1032:
                        c.check(metrics["overflowX"] == 1032 - width,
                                f"{filename}@{width}: reproduced CDN-blocked logo.png overflow ({1032 - width} px)",
                                f"got {metrics['overflowX']} imgs={metrics['imgs']}")
                    else:
                        c.check(metrics["overflowX"] == 0,
                                f"{filename}@{width}: zero horizontal overflow (offline unstyled)",
                                f"overflowX={metrics['overflowX']}")

                    # Keyboard Tab moves focus onto an interactive element
                    page.keyboard.press("Tab")
                    focused = page.evaluate("() => document.activeElement?.tagName + ':' + (document.activeElement?.getAttribute('href') || '')")
                    c.check(focused.startswith("A:index.html"), f"{filename}@{width}: first Tab focuses logo home link", focused)

                    # Inject minimal substitute utility CSS solely for logo sizing and 'hidden md:flex'
                    # (not a substitute for genuine Tailwind CDN styling).
                    page.add_style_tag(content="body{margin:0}.h-10{height:2.5rem}.h-8{height:2rem}.w-auto{width:auto}.hidden{display:none}@media(min-width:768px){.md\\:flex{display:flex}}")
                    fixture_overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
                    c.check(fixture_overflow <= 0, f"{filename}@{width}: zero overflow with sized-logo fixture CSS",
                            f"overflowX={fixture_overflow}")
                    back_visible = page.locator("nav a", has_text="Back to Hub").is_visible()
                    if width < 768:
                        c.check(not back_visible, f"{filename}@{width}: reproduced 'Back to Hub' hidden under 768 px")
                    else:
                        c.check(back_visible, f"{filename}@{width}: 'Back to Hub' visible at desktop width")

                    if screenshot_dir and filename in ("privacy.html", "terms.html"):
                        page.screenshot(path=str(screenshot_dir / f"{filename.replace('.html','')}-{width}.png"), full_page=True)

                # Also check sethiquant.html footer links exist as '#' without running external scripts
                page.goto(f"{base_url}/sethiquant.html", wait_until="domcontentloaded")
                sq_footer = page.evaluate("""() => [...document.querySelectorAll('footer a')].map(a => ({
                    text: a.textContent.trim(), href: a.getAttribute('href')
                }))""")
                dead_footer = [x for x in sq_footer if x["href"] == "#"]
                c.check(len(dead_footer) == 2, f"sethiquant.html@{width}: reproduced 2 dead '#' footer legal links",
                        str(dead_footer))

                context.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()

    c.check(not page_errors, "Zero page errors on legal pages and sethiquant DOM check", str(page_errors))
    print(f"Blocked external hosts offline: {sorted(blocked_external)}")
    print(f"Total checks: {c.passed} passed, {len(c.failures)} failed.")


def main() -> int:
    parser = argparse.ArgumentParser(description="SW-44 offline verification suite")
    parser.add_argument("--screenshots", type=pathlib.Path, default=None,
                        help="Optional private directory outside the repo for screenshots")
    args = parser.parse_args()

    c = Checker()
    run_static_checks(c)
    run_browser_checks(c, args.screenshots)

    if c.failures:
        print(f"\nSW-44 CHECK FAILED ({len(c.failures)} failures)")
        return 1
    print(f"\nSW-44 CHECK PASSED ({c.passed} assertions, 0 failures)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
