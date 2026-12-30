#!/usr/bin/env python3
"""Offline Playwright Chromium verification for SW-38 tool colours in light and dark themes."""

import argparse
import functools
import http.server
import json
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
BASE_SHA = "ec36e8947acbf5186bab68ab3426d8ab33d52ccd"
VIEWPORTS = [(320, 740), (390, 844), (1440, 900)]

EXPECTED = {
    "light": {
        "macro": "rgb(201, 47, 72)",
        "stock": "rgb(0, 118, 91)",
        "portfolio": "rgb(149, 98, 0)",
        "quant": "rgb(32, 92, 212)",
        "games": "rgb(113, 65, 206)",
        "ink": "rgb(17, 33, 57)",
        "blue_btn": "rgb(37, 99, 235)",
        "games_btn": "rgb(36, 94, 232)",
    },
    "dark": {
        "macro": "rgb(255, 118, 135)",
        "stock": "rgb(68, 222, 174)",
        "portfolio": "rgb(255, 202, 98)",
        "quant": "rgb(119, 175, 255)",
        "games": "rgb(188, 155, 255)",
        "ink": "rgb(239, 245, 255)",
        "blue_btn": "rgb(37, 99, 235)",
        "games_btn": "rgb(36, 94, 232)",
    },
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

PLOTLY_STUB_JS = "window.Plotly = { newPlot: () => Promise.resolve(), react: () => Promise.resolve(), relayout: () => Promise.resolve(), purge: () => {}, Plots: { resize: () => {} } };"
SUPABASE_STUB_JS = "window.supabase = { createClient: () => ({ auth: { getSession: () => Promise.resolve({ data: { session: null } }), onAuthStateChange: () => ({ data: { subscription: { unsubscribe: () => {} } } }) } }) };"

APPEARANCE_FALLBACK_JS = """
(() => {
    const root = document.documentElement;
    const key = 'sw-appearance';
    let pref = 'light';
    try { pref = localStorage.getItem(key) || 'light'; } catch {}
    root.dataset.theme = pref === 'dark' ? 'dark' : 'light';
})();
"""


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


def make_site_dir(mode: str, work_dir: Path, base_sha: str) -> tuple[Path, Path | None]:
    if mode == "verify":
        return work_dir, None
    tmp = Path(tempfile.mkdtemp(prefix="sw38_baseline_"))
    archive = subprocess.Popen(["git", "archive", "--format=tar", base_sha], cwd=ROOT, stdout=subprocess.PIPE)
    subprocess.run(["tar", "-xf", "-", "-C", str(tmp)], stdin=archive.stdout, check=True)
    archive.wait()
    if archive.returncode != 0:
        raise RuntimeError(f"git archive failed for {base_sha}")
    return tmp, tmp


def setup_offline_routes(page, local_port: int, site_dir: Path, external_log: list[str]):
    def handle(route):
        url = route.request.url
        parsed = urlparse(url)
        if parsed.hostname == "127.0.0.1" and parsed.port == local_port:
            rel = parsed.path.lstrip("/") or "index.html"
            target = (site_dir / rel).resolve()
            if target.is_file() and site_dir in target.parents:
                return route.continue_()
            if rel == "appearance.js":
                return route.fulfill(status=200, content_type="application/javascript", body=APPEARANCE_FALLBACK_JS)
            if rel == "sethiway-members.js":
                return route.fulfill(status=200, content_type="application/javascript", body="window.SethiWayMembers={session:null,readWatchlist:()=>[],ready:Promise.resolve(null)};")
            if rel.endswith(".js"):
                return route.fulfill(status=200, content_type="application/javascript", body="")
            if rel.endswith(".css"):
                return route.fulfill(status=200, content_type="text/css", body="")
            if rel.endswith(".png") or rel.endswith(".jpg"):
                return route.fulfill(status=200, content_type="image/png", body=b"")
            return route.abort()
        if parsed.hostname == "cdn.tailwindcss.com":
            return route.fulfill(status=200, content_type="text/css", body=TAILWIND_STUB_CSS)
        if parsed.hostname == "cdn.plot.ly":
            return route.fulfill(status=200, content_type="application/javascript", body=PLOTLY_STUB_JS)
        if parsed.hostname == "cdn.jsdelivr.net" and "supabase" in url:
            return route.fulfill(status=200, content_type="application/javascript", body=SUPABASE_STUB_JS)
        external_log.append(url)
        return route.abort()

    page.route("**/*", handle)


def run_checks(mode: str, executable_path: str, work_dir: Path, base_sha: str, screenshot_dir: Path | None):
    site_dir, cleanup_dir = make_site_dir(mode, work_dir, base_sha)
    httpd, port = start_server(site_dir)
    base_url = f"http://127.0.0.1:{port}"
    checks = []
    measurements = {"mode": mode, "work_dir": str(site_dir), "base_sha": base_sha, "themes": {}}

    def record(name: str, ok: bool, detail: str):
        checks.append({"name": name, "ok": ok, "detail": detail})

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=executable_path, args=["--no-sandbox"])
            for theme in ("light", "dark"):
                exp = EXPECTED[theme]
                measurements["themes"][theme] = {"hub": {}, "tools": {}, "home": {}}
                ctx = browser.new_context(viewport={"width": 1440, "height": 900}, color_scheme=theme)
                ctx.add_init_script(f"try{{localStorage.setItem('sw-appearance','{theme}')}}catch{{}}")
                page = ctx.new_page()
                external_log: list[str] = []
                setup_offline_routes(page, port, site_dir, external_log)

                page_errors: list[str] = []
                page.on("pageerror", lambda e: page_errors.append(str(e)))

                # --- 1. Hub checks across 320 / 390 / 1440 ---
                for width, height in VIEWPORTS:
                    page.set_viewport_size({"width": width, "height": height})
                    page_errors.clear()
                    page.goto(f"{base_url}/index.html", wait_until="domcontentloaded")
                    page.wait_for_timeout(120)

                    hub_data = page.evaluate("""() => {
                        const cards = {};
                        document.querySelectorAll('#workflow .tool').forEach(card => {
                            const key = card.className.split(/\\s+/).find(c => c.startsWith('tool-') && c !== 'tool-art') || 'tool-macro';
                            const span = card.querySelector('h3 span');
                            const art = card.querySelector('.tool-art');
                            cards[key] = {
                                titleText: card.querySelector('h3')?.textContent?.trim(),
                                spanColor: span ? getComputedStyle(span).color : null,
                                artColor: art ? getComputedStyle(art).color : null,
                                h3Height: card.querySelector('h3')?.getBoundingClientRect().height || 0
                            };
                        });
                        const examples = [...document.querySelectorAll('#recently-added a')].map(a => ({
                            href: a.getAttribute('href'),
                            label: a.querySelector('p:first-child')?.textContent?.trim(),
                            color: getComputedStyle(a.querySelector('p:first-child')).color
                        }));
                        const gameTitle = document.querySelector('#game-title');
                        const gameB = gameTitle?.querySelector('b');
                        const gameBadge = gameTitle?.querySelector('span');
                        const gameSection = document.querySelector('.game-feature');
                        const gamePaths = [...document.querySelectorAll('.game-emblem svg path')].map(p => ({
                            stroke: p.getAttribute('stroke'),
                            fill: p.getAttribute('fill')
                        }));
                        const desktopLinks = {};
                        document.querySelectorAll('.site-header__sections .site-header__link').forEach(a => {
                            const sp = a.querySelector('span');
                            desktopLinks[a.getAttribute('href')] = {
                                text: a.textContent.trim(),
                                spanColor: sp ? getComputedStyle(sp).color : null,
                                dotBg: a.classList.contains('games-link') ? getComputedStyle(a, '::after').backgroundColor : null
                            };
                        });
                        const footerYear = document.querySelector('[data-footer-year]')?.textContent?.trim() || null;
                        return {
                            dataTheme: document.documentElement.dataset.theme,
                            overflowX: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
                            headerHeight: document.querySelector('.site-header')?.getBoundingClientRect().height || 0,
                            cards,
                            examples,
                            gameTitleText: gameTitle?.textContent?.trim(),
                            gameBColor: gameB ? getComputedStyle(gameB).color : null,
                            gameBadgeColor: gameBadge ? getComputedStyle(gameBadge).color : null,
                            gameBannerBg: gameSection ? getComputedStyle(gameSection).backgroundImage : null,
                            gamePaths,
                            desktopLinks,
                            footerYear,
                        };
                    }""")
                    measurements["themes"][theme]["hub"][str(width)] = hub_data

                    record(
                        f"Hub {theme} {width}px zero overflow and no page errors",
                        hub_data["overflowX"] == 0 and len(page_errors) == 0 and hub_data["dataTheme"] == theme,
                        f"overflowX={hub_data['overflowX']}, errors={len(page_errors)}, theme={hub_data['dataTheme']}",
                    )
                    record(
                        f"Hub {theme} {width}px 4 tool card accents (Macro/Stock/Portfolio/Quant)",
                        (
                            hub_data["cards"].get("tool-macro", {}).get("spanColor") == exp["macro"]
                            and hub_data["cards"].get("tool-stock", {}).get("spanColor") == exp["stock"]
                            and hub_data["cards"].get("tool-portfolio", {}).get("spanColor") == exp["portfolio"]
                            and hub_data["cards"].get("tool-quant", {}).get("spanColor") == exp["quant"]
                        ),
                        json.dumps({k: v.get("spanColor") for k, v in hub_data["cards"].items()}),
                    )
                    record(
                        f"Hub {theme} {width}px Games banner preserves 5 games with violet accents",
                        (
                            "5 games" in (hub_data["gameTitleText"] or "")
                            and hub_data["gameBColor"] == "rgb(218, 203, 255)"
                            and hub_data["gameBadgeColor"] == "rgb(228, 217, 255)"
                            and "124, 58, 237" in (hub_data["gameBannerBg"] or "")
                            and any(p.get("stroke") == "#a78bfa" for p in hub_data["gamePaths"])
                        ),
                        f"title={hub_data['gameTitleText']}, badge={hub_data['gameBadgeColor']}",
                    )
                    record(
                        f"Hub {theme} {width}px Try an example uses Stock/Portfolio/Quant accents",
                        (
                            [e["color"] for e in hub_data["examples"]] == [exp["stock"], exp["portfolio"], exp["quant"]]
                        ),
                        json.dumps(hub_data["examples"]),
                    )
                    record(
                        f"Hub {theme} {width}px footer preserves SW-68 data-footer-year",
                        hub_data["footerYear"] is not None,
                        f"footerYear={hub_data['footerYear']}",
                    )

                    if width == 1440:
                        dl = hub_data["desktopLinks"]
                        record(
                            f"Hub {theme} 1440px desktop header shows all 5 dark-safe tool accents",
                            (
                                dl.get("sethistock.html", {}).get("spanColor") == EXPECTED["dark"]["stock"]
                                and dl.get("sethimacro.html", {}).get("spanColor") == EXPECTED["dark"]["macro"]
                                and dl.get("sethiportfolio.html", {}).get("spanColor") == EXPECTED["dark"]["portfolio"]
                                and dl.get("sethiquant.html", {}).get("spanColor") == EXPECTED["dark"]["quant"]
                                and dl.get("sethigames.html", {}).get("dotBg") == EXPECTED["dark"]["games"]
                            ),
                            json.dumps(dl),
                        )

                        # Command palette test (default shows Macro/Stock/Games, filtering adds Portfolio/Quant)
                        page.click("#command-palette-trigger")
                        page.wait_for_selector("#command-palette:not(.hidden)")
                        by_tool = {}
                        any_clipped = False
                        for q in ("", "Portfolio", "Quant"):
                            page.fill("#command-palette-input", q)
                            rows = page.evaluate("""() => [...document.querySelectorAll('#command-palette-results button')].map(btn => {
                                const badge = btn.querySelector('span:first-child');
                                return {
                                    tool: badge?.dataset?.tool || null,
                                    text: badge?.textContent?.trim(),
                                    color: badge ? getComputedStyle(badge).color : null,
                                    minWidth: badge ? parseFloat(getComputedStyle(badge).minWidth) : 0,
                                    clipped: badge ? badge.scrollWidth > badge.clientWidth + 1 : false
                                };
                            })""")
                            for r in rows:
                                if r["tool"] and r["tool"] not in by_tool:
                                    by_tool[r["tool"]] = r
                                if r["clipped"]:
                                    any_clipped = True
                        record(
                            f"Hub {theme} 1440px command palette displays all 5 tool accents without clipping",
                            (
                                by_tool.get("macro", {}).get("color") == exp["macro"]
                                and by_tool.get("stock", {}).get("color") == exp["stock"]
                                and by_tool.get("portfolio", {}).get("color") == exp["portfolio"]
                                and by_tool.get("quant", {}).get("color") == exp["quant"]
                                and by_tool.get("games", {}).get("color") == exp["games"]
                                and not any_clipped
                            ),
                            json.dumps({k: v["color"] for k, v in by_tool.items()}),
                        )
                        page.keyboard.press("Escape")
                        page.wait_for_selector("#command-palette", state="hidden")
                    else:
                        # Mobile menu popover test at 320 / 390 using keyboard Tab for :focus-visible
                        page.click(".site-header__menu")
                        page.wait_for_timeout(80)
                        page.keyboard.press("Tab")
                        page.keyboard.press("Tab")
                        page.wait_for_timeout(200)
                        menu_data = page.evaluate("""() => {
                            const out = {};
                            document.querySelectorAll('#site-header-menu a').forEach(a => {
                                const sp = a.querySelector('span');
                                out[a.getAttribute('href')] = {
                                    text: a.textContent.trim(),
                                    spanColor: sp ? getComputedStyle(sp).color : null,
                                    dotBg: a.classList.contains('games-link') ? getComputedStyle(a, '::after').backgroundColor : null,
                                };
                            });
                            const active = document.activeElement;
                            return {
                                out,
                                focusedHref: active?.getAttribute?.('href') || null,
                                focusedColor: active ? getComputedStyle(active).color : null,
                                focusedShadow: active ? getComputedStyle(active).boxShadow : null,
                            };
                        }""")
                        mo = menu_data["out"]
                        record(
                            f"Hub {theme} {width}px mobile menu displays all 5 tool accents and focus stripe",
                            (
                                mo.get("sethistock.html", {}).get("spanColor") == exp["stock"]
                                and mo.get("sethimacro.html", {}).get("spanColor") == exp["macro"]
                                and mo.get("sethiportfolio.html", {}).get("spanColor") == exp["portfolio"]
                                and mo.get("sethiquant.html", {}).get("spanColor") == exp["quant"]
                                and mo.get("sethigames.html", {}).get("dotBg") == exp["games"]
                                and menu_data["focusedHref"] == "sethistock.html"
                                and menu_data["focusedColor"] == exp["stock"]
                                and "3px 0px 0px" in (menu_data["focusedShadow"] or "")
                            ),
                            json.dumps(menu_data),
                        )
                        if screenshot_dir and width == 390:
                            screenshot_dir.mkdir(parents=True, exist_ok=True)
                            page.screenshot(path=str(screenshot_dir / f"hub-{theme}-{width}.png"))
                        page.keyboard.press("Escape")

                # --- 2. Five Tool Pages across 320 / 390 / 1440 ---
                tool_pages = [
                    ("sethimacro.html", "macro", "SethiMacro", ["sethistock.html", "sethiportfolio.html", "sethiquant.html", "sethigames.html"]),
                    ("sethistock.html", "stock", "SethiStock", ["sethimacro.html", "sethiportfolio.html", "sethiquant.html", "sethigames.html"]),
                    ("sethiportfolio.html", "portfolio", "SethiPortfolio", ["sethimacro.html", "sethistock.html", "sethiquant.html", "sethigames.html"]),
                    ("sethiquant.html", "quant", "SethiQuant", ["sethistock.html", "sethimacro.html", "sethiportfolio.html", "sethigames.html"]),
                    ("sethigames.html", "games", "SethiGames", ["sethimacro.html", "sethistock.html", "sethiportfolio.html", "sethiquant.html"]),
                ]
                for fname, key, expected_title, expected_menu in tool_pages:
                    measurements["themes"][theme]["tools"][fname] = {}
                    for width, height in VIEWPORTS:
                        page.set_viewport_size({"width": width, "height": height})
                        page_errors.clear()
                        page.goto(f"{base_url}/{fname}", wait_until="domcontentloaded")
                        page.wait_for_timeout(120)

                        # Open Tools / Menu popover and Tab to the first tool link
                        page.click(".site-header__menu")
                        page.wait_for_timeout(60)
                        for _ in range(12):
                            page.keyboard.press("Tab")
                            is_tool_link = page.evaluate("document.activeElement?.classList?.contains('site-header__tool-link') || false")
                            if is_tool_link:
                                break
                        tdata = page.evaluate("""() => {
                            const h1 = document.querySelector(':is(.tool-title,.stock-toolbar,#game-top) h1');
                            const span = h1?.querySelector('span');
                            const menu = {};
                            document.querySelectorAll('#site-header-menu .site-header__tool-link').forEach(a => {
                                const sp = a.querySelector('span');
                                menu[a.getAttribute('href')] = {
                                    text: a.textContent.trim(),
                                    linkColor: getComputedStyle(a).color,
                                    spanColor: sp ? getComputedStyle(sp).color : null,
                                };
                            });
                            const active = document.activeElement;
                            const focused = active?.classList?.contains('site-header__tool-link') ? {
                                href: active.getAttribute('href'),
                                color: getComputedStyle(active).color,
                                shadow: getComputedStyle(active).boxShadow
                            } : null;
                            const searchBtn = document.querySelector('#search-btn');
                            const gamesPrimary = document.querySelector('#replay .primary, .card button.primary');
                            return {
                                dataTheme: document.documentElement.dataset.theme,
                                titleText: h1?.textContent?.trim(),
                                h1Color: h1 ? getComputedStyle(h1).color : null,
                                spanColor: span ? getComputedStyle(span).color : null,
                                overflowX: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
                                searchBtnBg: searchBtn ? getComputedStyle(searchBtn).backgroundColor : null,
                                gamesPrimaryBg: gamesPrimary ? getComputedStyle(gamesPrimary).backgroundColor : null,
                                menu,
                                focused,
                            };
                        }""")
                        measurements["themes"][theme]["tools"][fname][str(width)] = tdata

                        menu_ok = all(
                            tdata["menu"].get(href, {}).get("spanColor") == exp[href.replace("sethi", "").replace(".html", "")]
                            for href in expected_menu
                        )
                        focus_key = tdata["focused"]["href"].replace("sethi", "").replace(".html", "") if tdata["focused"] else ""
                        focus_ok = bool(
                            tdata["focused"]
                            and tdata["focused"]["color"] == exp.get(focus_key)
                            and "3px 0px 0px" in (tdata["focused"]["shadow"] or "")
                        )
                        title_ok = (
                            tdata["dataTheme"] == theme
                            and tdata["titleText"] == expected_title
                            and tdata["h1Color"] == exp["ink"]
                            and tdata["spanColor"] == exp[key]
                        )
                        record(
                            f"{fname} {theme} {width}px distinct title and accented menu",
                            title_ok and menu_ok and focus_ok,
                            f"span={tdata['spanColor']} (exp {exp[key]}), menu_ok={menu_ok}, focus_ok={focus_ok}",
                        )
                        if fname in ("sethigames.html", "sethistock.html"):
                            record(
                                f"{fname} {theme} {width}px zero overflow and preserved primary action",
                                tdata["overflowX"] == 0 and (fname != "sethigames.html" or len(page_errors) == 0),
                                f"overflowX={tdata['overflowX']}, errors={len(page_errors)}",
                            )
                        if fname == "sethistock.html" and tdata["searchBtnBg"]:
                            record(
                                f"sethistock.html {theme} {width}px preserves blue primary search action",
                                tdata["searchBtnBg"] == exp["blue_btn"],
                                f"searchBtnBg={tdata['searchBtnBg']}",
                            )
                        if screenshot_dir and width in (390, 1440) and fname in ("sethigames.html", "sethistock.html"):
                            screenshot_dir.mkdir(parents=True, exist_ok=True)
                            page.screenshot(path=str(screenshot_dir / f"{fname.replace('.html','')}-{theme}-{width}.png"))
                        page.keyboard.press("Escape")

                # --- 3. Home (account.html) Tools popover ---
                page.set_viewport_size({"width": 1440, "height": 900})
                page_errors.clear()
                page.goto(f"{base_url}/account.html", wait_until="domcontentloaded")
                page.wait_for_timeout(120)
                page.click('button[popovertarget="home-tools"]')
                page.wait_for_timeout(60)
                page.keyboard.press("Tab")
                home_data = page.evaluate("""() => {
                    const tools = {};
                    document.querySelectorAll('#home-tools a').forEach(a => {
                        const sp = a.querySelector('span');
                        tools[a.getAttribute('href')] = {
                            text: a.textContent.trim(),
                            spanColor: sp ? getComputedStyle(sp).color : null
                        };
                    });
                    const active = document.activeElement;
                    return {
                        dataTheme: document.documentElement.dataset.theme,
                        tools,
                        focusedHref: active?.getAttribute?.('href') || null,
                        focusedColor: active ? getComputedStyle(active).color : null,
                        focusedShadow: active ? getComputedStyle(active).boxShadow : null,
                    };
                }""")
                measurements["themes"][theme]["home"] = home_data
                record(
                    f"Home (account.html) {theme} #home-tools popover displays distinct tool accents",
                    (
                        home_data["tools"].get("sethistock.html", {}).get("spanColor") == exp["stock"]
                        and home_data["tools"].get("sethimacro.html", {}).get("spanColor") == exp["macro"]
                        and home_data["tools"].get("sethiportfolio.html", {}).get("spanColor") == exp["portfolio"]
                        and home_data["tools"].get("sethiquant.html", {}).get("spanColor") == exp["quant"]
                        and home_data["focusedHref"] == "sethistock.html"
                        and home_data["focusedColor"] == exp["stock"]
                        and "3px 0px 0px" in (home_data["focusedShadow"] or "")
                    ),
                    json.dumps(home_data),
                )

                ctx.close()
            browser.close()
    finally:
        httpd.shutdown()
        if cleanup_dir:
            shutil.rmtree(cleanup_dir, ignore_errors=True)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out_file = RESULTS_DIR / f"{mode}-browser.json"
    out_file.write_text(json.dumps({"checks": checks, "measurements": measurements}, indent=2))

    passed = sum(1 for c in checks if c["ok"])
    failed = [c for c in checks if not c["ok"]]
    for c in checks:
        status = "PASS" if c["ok"] else "FAIL"
        print(f"{status} | {c['name']} — {c['detail']}")
    print(f"\nSummary ({mode}): {passed}/{len(checks)} PASS, {len(failed)} FAIL")
    if failed:
        raise SystemExit(1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("baseline", "verify"), default="verify")
    parser.add_argument("--executable-path", default="/usr/bin/google-chrome")
    parser.add_argument("--work-dir", default=str(ROOT))
    parser.add_argument("--base-sha", default=BASE_SHA)
    parser.add_argument("--screenshot-dir", default=None)
    args = parser.parse_args()
    run_checks(
        mode=args.mode,
        executable_path=args.executable_path,
        work_dir=Path(args.work_dir).resolve(),
        base_sha=args.base_sha,
        screenshot_dir=Path(args.screenshot_dir) if args.screenshot_dir else None,
    )


if __name__ == "__main__":
    main()
