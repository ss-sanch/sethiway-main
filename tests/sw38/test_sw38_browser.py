#!/usr/bin/env python3
"""Offline Playwright Chromium verification for SW-38 tool title and menu accents."""

import argparse
import functools
import http.server
import json
import os
import shutil
import socketserver
import subprocess
import tempfile
import threading
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = Path(__file__).resolve().parent / "results"
VIEWPORTS = [(320, 740), (390, 844), (1440, 900)]

EXPECTED_RGB = {
    "macro": "rgb(200, 30, 30)",
    "stock": "rgb(0, 122, 97)",
    "stock_art": "rgb(0, 135, 108)",
    "portfolio": "rgb(154, 91, 0)",
    "quant": "rgb(37, 99, 235)",
    "games": "rgb(124, 58, 237)",
    "games_on_dark": "rgb(196, 181, 253)",
    "games_dot_on_dark": "rgb(167, 139, 250)",
    "ink_hub": "rgb(16, 29, 49)",
    "ink_title": "rgb(16, 25, 40)",
    "blue_primary": "rgb(37, 99, 235)",
    "games_blue": "rgb(36, 94, 232)",
}

TAILWIND_STUB_CSS = """
.hidden { display: none !important; }
.flex { display: flex; }
.flex-col { flex-direction: column; }
.flex-grow { flex-grow: 1; }
.grid { display: grid; }
.items-center { align-items: center; }
.justify-center { justify-content: center; }
.min-h-screen { min-height: 100vh; }
.w-full { width: 100%; }
.max-w-md { max-width: 28rem; }
.mx-auto { margin-left: auto; margin-right: auto; }
.pt-5 { padding-top: 1.25rem; }
.px-4 { padding-left: 1rem; padding-right: 1rem; }
.pb-20 { padding-bottom: 5rem; }
.bg-gray-50 { background-color: #f9fafb; }
.bg-blue-600 { background-color: #2563eb; }
.bg-blue-50 { background-color: #eff6ff; }
.text-gray-900 { color: #111827; }
.text-white { color: #ffffff; }
.font-sans { font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif; }
.space-y-4 > * + * { margin-top: 1rem; }
"""

PLOTLY_STUB_JS = "window.Plotly = { newPlot: () => Promise.resolve(), react: () => Promise.resolve(), relayout: () => Promise.resolve(), Plots: { resize: () => {} } };"
SUPABASE_STUB_JS = "window.supabase = { createClient: () => ({ auth: { getSession: () => Promise.resolve({ data: { session: null } }), onAuthStateChange: () => ({ data: { subscription: { unsubscribe: () => {} } } }) } }) };"


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def start_server(directory: Path):
    handler = functools.partial(QuietHandler, directory=str(directory))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    httpd.allow_reuse_address = True
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, port


def make_site_dir(mode: str, base_sha: str | None) -> tuple[Path, Path | None]:
    if mode == "verify":
        return ROOT, None
    tmp = Path(tempfile.mkdtemp(prefix="sw38_baseline_"))
    archive = subprocess.Popen(["git", "archive", "--format=tar", base_sha], cwd=ROOT, stdout=subprocess.PIPE)
    subprocess.run(["tar", "-xf", "-", "-C", str(tmp)], stdin=archive.stdout, check=True)
    archive.wait()
    if archive.returncode != 0:
        raise RuntimeError(f"git archive failed for {base_sha}")
    return tmp, tmp


def setup_offline_routes(page, local_port: int, external_log: list[str]):
    def handle(route):
        url = route.request.url
        parsed = urlparse(url)
        if parsed.hostname == "127.0.0.1" and parsed.port == local_port:
            route.continue_()
            return
        if parsed.hostname == "cdn.tailwindcss.com":
            route.fulfill(status=200, content_type="text/css", body=TAILWIND_STUB_CSS)
            return
        if parsed.hostname == "cdn.plot.ly":
            route.fulfill(status=200, content_type="application/javascript", body=PLOTLY_STUB_JS)
            return
        if parsed.hostname == "cdn.jsdelivr.net" and "supabase" in url:
            route.fulfill(status=200, content_type="application/javascript", body=SUPABASE_STUB_JS)
            return
        external_log.append(url)
        route.abort()

    page.route("**/*", handle)


def run_checks(mode: str, executable_path: str, base_sha: str, screenshot_dir: Path | None):
    site_dir, cleanup_dir = make_site_dir(mode, base_sha)
    httpd, port = start_server(site_dir)
    base_url = f"http://127.0.0.1:{port}"
    checks = []
    measurements = {"mode": mode, "base_sha": base_sha if mode == "baseline" else "working-tree", "hub": {}, "tools": {}}

    def record(name: str, ok: bool, detail: str):
        checks.append({"name": name, "ok": ok, "detail": detail})

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=executable_path, headless=True)

            # 1. Hub (index.html) — 100% real repository CSS
            for width, height in VIEWPORTS:
                context = browser.new_context(viewport={"width": width, "height": height})
                page = context.new_page()
                external_log = []
                console_errors = []
                page_errors = []
                page.on("pageerror", lambda e: page_errors.append(str(e)))
                page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
                setup_offline_routes(page, port, external_log)

                page.goto(f"{base_url}/index.html", wait_until="domcontentloaded")
                page.wait_for_timeout(150)

                hub_data = page.evaluate("""() => {
                    const out = { cards: {}, games: {}, examples: {}, header: {} };
                    for (const tool of ['macro', 'stock', 'portfolio', 'quant']) {
                        const card = document.querySelector('.tool-' + tool);
                        const h3 = card?.querySelector('h3');
                        const span = h3?.querySelector('span');
                        const art = card?.querySelector('.tool-art');
                        const link = card?.querySelector(':scope > a');
                        out.cards[tool] = {
                            h3Text: h3?.textContent,
                            h3Color: h3 ? getComputedStyle(h3).color : null,
                            spanColor: span ? getComputedStyle(span).color : null,
                            artColor: art ? getComputedStyle(art).color : null,
                            linkText: link?.textContent,
                            h3Height: h3 ? Math.round(h3.getBoundingClientRect().height * 10) / 10 : null,
                        };
                    }
                    const gameTitle = document.querySelector('#game-title');
                    const wordmark = gameTitle?.querySelector('.game-wordmark');
                    const accent = gameTitle?.querySelector('.game-brand-accent');
                    const badge = gameTitle?.querySelector('.game-badge');
                    const emblemStroke = document.querySelector('.game-emblem path:nth-of-type(1)')?.getAttribute('stroke');
                    const sethiNode = wordmark?.firstChild;
                    let wordmarkGap = null;
                    if (sethiNode && accent) {
                        const r1 = document.createRange();
                        r1.selectNodeContents(sethiNode);
                        const rect1 = r1.getBoundingClientRect();
                        const rect2 = accent.getBoundingClientRect();
                        wordmarkGap = Math.round((rect2.left - rect1.right) * 10) / 10;
                    }
                    out.games = {
                        titleText: gameTitle?.textContent?.replace(/\\s+/g, ' ').trim(),
                        accentColor: accent ? getComputedStyle(accent).color : null,
                        badgeColor: badge ? getComputedStyle(badge).color : null,
                        badgeBorder: badge ? getComputedStyle(badge).borderTopWidth : null,
                        emblemStroke,
                        wordmarkGap,
                    };
                    for (const a of document.querySelectorAll('#recently-added a')) {
                        const p = a.querySelector('p');
                        out.examples[a.getAttribute('href')] = {
                            label: p?.textContent,
                            color: p ? getComputedStyle(p).color : null,
                        };
                    }
                    const submitBtn = document.querySelector('#stock-launcher > [type=submit]');
                    out.primaryBtnBg = submitBtn ? getComputedStyle(submitBtn).backgroundColor : null;
                    const desktopGames = document.querySelector('.site-header__sections .games-link');
                    out.header.desktopDot = desktopGames ? getComputedStyle(desktopGames, '::after').backgroundColor : null;
                    out.overflowX = document.documentElement.scrollWidth - window.innerWidth;
                    out.headerHeight = document.querySelector('.site-header')?.getBoundingClientRect().height || 0;
                    return out;
                }""")

                # Check mobile menu Games dot on narrow widths
                if width < 1024:
                    page.locator("button[popovertarget='site-header-menu']").click()
                    page.wait_for_timeout(80)
                    mobile_games = page.evaluate("""() => {
                        const el = document.querySelector('#site-header-menu .games-link');
                        return {
                            dot: el ? getComputedStyle(el, '::after').backgroundColor : null,
                            text: el?.textContent?.trim(),
                        };
                    }""")
                    hub_data["header"]["mobileGames"] = mobile_games
                    page.locator("button[popovertarget='site-header-menu']").click()

                # Test command palette across all 5 tools at 1440 and 390
                palette_data = None
                if width in (390, 1440):
                    trigger = page.locator("#command-palette-trigger")
                    trigger.click()
                    page.wait_for_timeout(80)
                    if screenshot_dir and mode == "verify" and width == 1440:
                        page.locator("#command-palette-input").fill("sethi")
                        page.wait_for_timeout(50)
                        page.screenshot(path=str(screenshot_dir / "hub_palette_1440.png"), full_page=False)
                    palette_entries = {}
                    for q in ["macro", "stock", "portfolio", "quant", "games"]:
                        page.locator("#command-palette-input").fill(q)
                        page.wait_for_timeout(40)
                        palette_entries[q] = page.evaluate("""(q) => {
                            const buttons = [...document.querySelectorAll('#command-palette-results button')];
                            const hit = buttons.find(b => b.querySelector('span:first-child')?.textContent.toLowerCase() === q);
                            const badge = hit?.querySelector('span:first-child');
                            return badge ? {
                                text: badge.textContent,
                                dataTool: badge.dataset.tool || null,
                                color: getComputedStyle(badge).color,
                                scrollWidth: badge.scrollWidth,
                                clientWidth: badge.clientWidth,
                                height: Math.round(badge.getBoundingClientRect().height * 10) / 10,
                            } : null;
                        }""", q)
                    page.keyboard.press("ArrowDown")
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(40)
                    focus_back = page.evaluate("() => document.activeElement?.id === 'command-palette-trigger'")
                    palette_data = {"entries": palette_entries, "focusReturned": focus_back}
                    hub_data["palette"] = palette_data

                measurements["hub"][str(width)] = hub_data

                if screenshot_dir and mode == "verify" and width in (390, 1440):
                    page.screenshot(path=str(screenshot_dir / f"hub_{width}.png"), full_page=False)
                    # Capture Games banner too
                    page.locator(".game-feature").scroll_into_view_if_needed()
                    page.wait_for_timeout(80)
                    page.screenshot(path=str(screenshot_dir / f"hub_games_{width}.png"), full_page=False)

                if mode == "verify":
                    record(
                        f"hub@{width}: card titles and art match SW-38 palette",
                        (
                            hub_data["cards"]["macro"]["spanColor"] == EXPECTED_RGB["macro"]
                            and hub_data["cards"]["macro"]["artColor"] == EXPECTED_RGB["macro"]
                            and hub_data["cards"]["stock"]["spanColor"] == EXPECTED_RGB["stock"]
                            and hub_data["cards"]["stock"]["artColor"] == EXPECTED_RGB["stock_art"]
                            and hub_data["cards"]["portfolio"]["spanColor"] == EXPECTED_RGB["portfolio"]
                            and hub_data["cards"]["portfolio"]["artColor"] == EXPECTED_RGB["portfolio"]
                            and hub_data["cards"]["quant"]["spanColor"] == EXPECTED_RGB["quant"]
                            and hub_data["cards"]["quant"]["artColor"] == EXPECTED_RGB["quant"]
                        ),
                        json.dumps({k: {"span": v["spanColor"], "art": v["artColor"]} for k, v in hub_data["cards"].items()}),
                    )
                    record(
                        f"hub@{width}: Games banner violet accent, intact badge and zero wordmark gap",
                        (
                            hub_data["games"]["accentColor"] == EXPECTED_RGB["games_on_dark"]
                            and hub_data["games"]["emblemStroke"] == "#a78bfa"
                            and hub_data["games"]["wordmarkGap"] is not None
                            and abs(hub_data["games"]["wordmarkGap"]) <= 2.0
                            and hub_data["games"]["badgeBorder"] == "1px"
                        ),
                        json.dumps(hub_data["games"]),
                    )
                    record(
                        f"hub@{width}: Try an example labels match tool accents",
                        (
                            hub_data["examples"]["sethistock.html?ticker=MSFT"]["color"] == EXPECTED_RGB["stock"]
                            and hub_data["examples"]["sethiportfolio.html#attribution"]["color"] == EXPECTED_RGB["portfolio"]
                            and hub_data["examples"]["sethiquant.html#section-var"]["color"] == EXPECTED_RGB["quant"]
                        ),
                        json.dumps(hub_data["examples"]),
                    )
                    record(
                        f"hub@{width}: primary CTA stays blue and Games dot is violet",
                        (
                            hub_data["primaryBtnBg"] == EXPECTED_RGB["blue_primary"]
                            and hub_data["header"]["desktopDot"] == EXPECTED_RGB["games_dot_on_dark"]
                            and (width >= 1024 or hub_data["header"]["mobileGames"]["dot"] == EXPECTED_RGB["games"])
                        ),
                        json.dumps({"primaryBtnBg": hub_data["primaryBtnBg"], "header": hub_data["header"]}),
                    )
                    record(
                        f"hub@{width}: zero horizontal overflow and zero page/console errors",
                        hub_data["overflowX"] <= 0 and not page_errors and not console_errors,
                        f"overflowX={hub_data['overflowX']}, pageErrors={len(page_errors)}, consoleErrors={len(console_errors)}",
                    )
                    if palette_data:
                        pe = palette_data["entries"]
                        record(
                            f"hub@{width}: command palette shows all 5 tool accents without clipping and restores focus",
                            (
                                pe["macro"]["color"] == EXPECTED_RGB["macro"]
                                and pe["stock"]["color"] == EXPECTED_RGB["stock"]
                                and pe["portfolio"]["color"] == EXPECTED_RGB["portfolio"]
                                and pe["quant"]["color"] == EXPECTED_RGB["quant"]
                                and pe["games"]["color"] == EXPECTED_RGB["games"]
                                and pe["portfolio"]["scrollWidth"] <= pe["portfolio"]["clientWidth"]
                                and pe["portfolio"]["height"] <= 22
                                and palette_data["focusReturned"]
                            ),
                            json.dumps(palette_data),
                        )

                context.close()

            # Load baseline overflow measurements so stub-CSS Tailwind pages compare against pinned base
            baseline_path = RESULTS_DIR / "baseline-browser.json"
            baseline_data = json.loads(baseline_path.read_text(encoding="utf-8"))["measurements"] if baseline_path.exists() else None

            # 2. Tool pages (SethiGames uses 100% real CSS; other 4 use offline Tailwind/Plotly/Supabase stubs)
            tool_specs = [
                ("sethimacro.html", "macro", EXPECTED_RGB["macro"], ["stock", "portfolio", "quant", "games"], True),
                ("sethistock.html", "stock", EXPECTED_RGB["stock"], ["macro", "portfolio", "quant", "games"], True),
                ("sethiportfolio.html", "portfolio", EXPECTED_RGB["portfolio"], ["macro", "stock", "quant", "games"], True),
                ("sethiquant.html", "quant", EXPECTED_RGB["quant"], ["macro", "stock", "portfolio", "games"], True),
                ("sethigames.html", "games", EXPECTED_RGB["games"], ["macro", "stock", "portfolio", "quant"], False),
            ]
            for filename, page_tool, expected_title_rgb, menu_tools, uses_stubs in tool_specs:
                measurements["tools"][page_tool] = {}
                for width, height in VIEWPORTS:
                    context = browser.new_context(viewport={"width": width, "height": height})
                    page = context.new_page()
                    external_log = []
                    console_errors = []
                    page_errors = []
                    page.on("pageerror", lambda e: page_errors.append(str(e)))
                    page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
                    setup_offline_routes(page, port, external_log)

                    page.goto(f"{base_url}/{filename}", wait_until="domcontentloaded")
                    page.wait_for_timeout(120)

                    menu_btn = page.locator("button[popovertarget='site-header-menu']")
                    menu_btn.click()
                    page.wait_for_timeout(80)

                    # Trigger genuine keyboard :focus-visible on the first visible .site-header__tool-link
                    first_tool_href = f"sethi{menu_tools[0]}.html"
                    menu_btn.focus()
                    focused_tool_href = None
                    for _ in range(12):
                        page.keyboard.press("Tab")
                        cur = page.evaluate("() => document.activeElement?.classList?.contains('site-header__tool-link') ? document.activeElement.getAttribute('href') : null")
                        if cur:
                            focused_tool_href = cur
                            break
                    page.wait_for_timeout(40)

                    if screenshot_dir and mode == "verify" and width in (390, 1440) and page_tool in ("games", "stock", "macro"):
                        page.screenshot(path=str(screenshot_dir / f"{page_tool}_{width}.png"), full_page=False)

                    data = page.evaluate("""(args) => {
                        const { pageTool, focusedHref } = args;
                        const h1 = pageTool === 'stock'
                            ? document.querySelector('.stock-toolbar h1')
                            : document.querySelector('.tool-title h1');
                        const span = h1?.querySelector('span');
                        let titleGap = null;
                        if (h1 && span && h1.firstChild) {
                            const r = document.createRange();
                            r.selectNodeContents(h1.firstChild);
                            titleGap = Math.round((span.getBoundingClientRect().left - r.getBoundingClientRect().right) * 10) / 10;
                        }
                        const menuItems = {};
                        for (const a of document.querySelectorAll('#site-header-menu .site-header__tool-link')) {
                            const href = a.getAttribute('href') || '';
                            const key = href.replace('sethi', '').replace('.html', '');
                            const s = a.querySelector('span');
                            menuItems[key] = {
                                text: a.textContent.trim(),
                                linkColor: getComputedStyle(a).color,
                                spanColor: s ? getComputedStyle(s).color : null,
                                boxShadow: getComputedStyle(a).boxShadow,
                                focused: href === focusedHref,
                            };
                        }
                        const result = {
                            h1Text: h1?.textContent?.trim(),
                            h1Color: h1 ? getComputedStyle(h1).color : null,
                            spanColor: span ? getComputedStyle(span).color : null,
                            titleGap,
                            focusedToolHref: focusedHref,
                            menuItems,
                            overflowX: document.documentElement.scrollWidth - window.innerWidth,
                            headerHeight: document.querySelector('.site-header')?.getBoundingClientRect().height || 0,
                        };
                        if (pageTool === 'stock') {
                            const btn = document.querySelector('#search-btn');
                            result.searchBtnBg = btn ? getComputedStyle(btn).backgroundColor : null;
                        }
                        if (pageTool === 'macro') {
                            const status = document.querySelector('#macro-data-status');
                            result.statusColor = status ? getComputedStyle(status).color : null;
                        }
                        if (pageTool === 'games') {
                            const primary = document.querySelector('button.primary');
                            const labelBlue = document.querySelector('.label.blue');
                            const rootStyle = getComputedStyle(document.documentElement);
                            result.primaryBtnBgDisabled = primary ? getComputedStyle(primary).backgroundColor : null;
                            result.labelBlueColor = labelBlue ? getComputedStyle(labelBlue).color : null;
                            result.upToken = rootStyle.getPropertyValue('--up').trim();
                            result.downToken = rootStyle.getPropertyValue('--down').trim();
                        }
                        return result;
                    }""", {"pageTool": page_tool, "focusedHref": focused_tool_href})

                    if page_tool == "games":
                        # Close popover, select a weight, verify enabled primary CTA stays Market Replay blue
                        page.keyboard.press("Escape")
                        page.wait_for_timeout(40)
                        page.locator(".weights button").first.click()
                        page.wait_for_timeout(40)
                        data["primaryBtnBgEnabled"] = page.evaluate("() => getComputedStyle(document.querySelector('button.primary')).backgroundColor")

                    measurements["tools"][page_tool][str(width)] = data

                    if mode == "verify":
                        record(
                            f"{filename}@{width}: title accent matches {page_tool}",
                            (
                                data["spanColor"] == expected_title_rgb
                                and data["titleGap"] is not None
                                and abs(data["titleGap"]) <= 2.0
                            ),
                            json.dumps({"h1Text": data["h1Text"], "spanColor": data["spanColor"], "titleGap": data["titleGap"]}),
                        )
                        menu_ok = True
                        for mt in menu_tools:
                            item = data["menuItems"].get(mt)
                            if not item or item["text"] != f"Sethi{mt.capitalize()}" or item["spanColor"] != EXPECTED_RGB[mt]:
                                menu_ok = False
                        focused_key = (focused_tool_href or "").replace("sethi", "").replace(".html", "")
                        focused_item = data["menuItems"].get(focused_key, {})
                        focus_stripe_ok = bool(focused_key) and "inset" in focused_item.get("boxShadow", "") and focused_item.get("linkColor") == EXPECTED_RGB.get(focused_key)
                        record(
                            f"{filename}@{width}: Tools menu displays two-tone accents and keyboard focus stripe",
                            menu_ok and focus_stripe_ok,
                            json.dumps({"focused": focused_key, "focusedItem": focused_item, "all": {k: v["spanColor"] for k, v in data["menuItems"].items()}}),
                        )
                        if page_tool == "stock":
                            record(
                                f"{filename}@{width}: search primary button stays blue",
                                data["searchBtnBg"] == EXPECTED_RGB["blue_primary"],
                                f"searchBtnBg={data['searchBtnBg']}",
                            )
                        if page_tool == "macro":
                            record(
                                f"{filename}@{width}: macro-data-status is not recoloured red",
                                data["statusColor"] != EXPECTED_RGB["macro"],
                                f"statusColor={data['statusColor']}",
                            )
                        if page_tool == "games":
                            record(
                                f"{filename}@{width}: Games enabled primary button stays blue and up/down tokens preserved",
                                (
                                    data["primaryBtnBgEnabled"] == EXPECTED_RGB["games_blue"]
                                    and data["upToken"] == "#007553"
                                    and data["downToken"] == "#b33342"
                                ),
                                json.dumps({
                                    "primaryBtnBgEnabled": data["primaryBtnBgEnabled"],
                                    "primaryBtnBgDisabled": data["primaryBtnBgDisabled"],
                                    "up": data["upToken"],
                                    "down": data["downToken"],
                                }),
                            )
                            record(
                                f"{filename}@{width}: real CSS has zero overflow and zero CSP/console/page errors",
                                data["overflowX"] <= 0 and not page_errors and not console_errors,
                                f"overflowX={data['overflowX']}, pageErrors={page_errors}, consoleErrors={console_errors}",
                            )
                        else:
                            base_overflow = baseline_data["tools"][page_tool][str(width)]["overflowX"] if baseline_data else None
                            base_header_h = baseline_data["tools"][page_tool][str(width)]["headerHeight"] if baseline_data else None
                            no_regression = base_overflow is not None and data["overflowX"] <= base_overflow and data["headerHeight"] == base_header_h
                            record(
                                f"{filename}@{width}: no overflow or header-height regression vs baseline (stub CSS)",
                                no_regression,
                                f"overflowX={data['overflowX']} (baseline={base_overflow}), headerHeight={data['headerHeight']} (baseline={base_header_h}), usesStubs={uses_stubs}, stubErrors=page:{len(page_errors)}/console:{len(console_errors)}",
                            )

                    context.close()

            browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()
        if cleanup_dir and cleanup_dir.exists():
            shutil.rmtree(cleanup_dir, ignore_errors=True)

    return checks, measurements


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["baseline", "verify"], default="verify")
    parser.add_argument("--base-sha", default="a3079e0196cfd2ca05afdd69acc8982d3f4608f9")
    parser.add_argument("--executable-path", default="/usr/bin/google-chrome")
    parser.add_argument("--screenshot-dir", default=None)
    args = parser.parse_args()

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    screenshot_dir = Path(args.screenshot_dir) if args.screenshot_dir else None
    if screenshot_dir:
        screenshot_dir.mkdir(parents=True, exist_ok=True)

    checks, measurements = run_checks(args.mode, args.executable_path, args.base_sha, screenshot_dir)
    out_file = RESULTS_DIR / f"{args.mode}-browser.json"
    out_file.write_text(json.dumps({"checks": checks, "measurements": measurements}, indent=2), encoding="utf-8")

    if args.mode == "verify":
        passed = sum(1 for c in checks if c["ok"])
        failed = len(checks) - passed
        for c in checks:
            print(f"{'PASS' if c['ok'] else 'FAIL'} | {c['name']} — {c['detail']}")
        print(f"\nSummary ({args.mode}): {passed}/{len(checks)} PASS, {failed} FAIL")
        raise SystemExit(1 if failed else 0)
    else:
        print(f"Baseline measurements recorded to {out_file}")


if __name__ == "__main__":
    main()
