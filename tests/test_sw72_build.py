"""Offline tests for the SW-72 static preview build (review/build.py).

Run from the repository root:
    python3 tests/test_sw72_build.py [/path/to/chromium]
"""
from __future__ import annotations

import functools
import hashlib
import http.server
from pathlib import Path
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading
import urllib.request

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from review import build as preview_build  # noqa: E402


def _tree_hashes(root: Path) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            rel = path.relative_to(root).as_posix()
            hashes[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes


def _find_browser(explicit_path: str | None = None) -> str | None:
    if explicit_path:
        candidate = Path(explicit_path)
        if not candidate.is_file():
            raise AssertionError(f"Requested browser executable does not exist: {explicit_path}")
        return str(candidate)
    for name in ("/usr/bin/google-chrome", "google-chrome", "chromium", "chromium-browser"):
        if name.startswith("/") and Path(name).is_file():
            return name
        found = shutil.which(name)
        if found:
            return found
    return None


class _QuietStaticHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass


def test_clean_repeatable_build_and_exclusions() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        out_dir = Path(tmp) / "review-dist"
        out_dir.mkdir(parents=True)
        (out_dir / "admin.html").write_text("stale admin", encoding="utf-8")
        (out_dir / "stale-dir").mkdir()
        (out_dir / "stale-dir" / "old.txt").write_text("stale", encoding="utf-8")

        summary1 = preview_build.build_preview(REPO_ROOT, out_dir)
        hashes1 = _tree_hashes(out_dir)

        assert not (out_dir / "admin.html").exists(), "Stale admin.html survived clean rerun"
        assert not (out_dir / "stale-dir").exists(), "Stale directory survived clean rerun"

        summary2 = preview_build.build_preview(REPO_ROOT, out_dir)
        hashes2 = _tree_hashes(out_dir)
        assert hashes1 == hashes2, "Repeated build outputs differed"
        assert summary1["file_count"] == summary2["file_count"]

        expected_html = {f"{stem}.html" for stem in preview_build.PUBLIC_HTML_STEMS}
        assert expected_html.issubset(hashes1.keys())
        assert "robots.txt" in hashes1
        assert "review-guard.js" in hashes1
        assert "home-demo.js" in hashes1

        for excluded in (
            "admin.html",
            "sethiportfolio-admin.html",
            "market-risk-lab-v2.html",
            "PROGRESS.md",
            "CNAME",
            ".nojekyll",
            "style.css",
            "sethistock-research.js",
            "sethistock_logo.png",
            "Sethiway logo.jpg",
            "Sethiway logo and Title.jpg",
        ):
            assert excluded not in hashes1, f"Excluded or unused file present in output: {excluded}"

        for dynamic_js in (
            "sethistock-ui-stability.js",
            "sethistock-company-drivers.js",
            "sethistock-valuation-v2.js",
            "sethistock-valuation-v2-polish.js",
            "sethistock-valuation-v2-lbo-polish.js",
            "sethistock-valuation-v2-info-fix.js",
            "sethistock-valuation-v2-visual-polish.js",
        ):
            assert dynamic_js in hashes1, f"Dynamic JS asset missing from output: {dynamic_js}"

        robots = (out_dir / "robots.txt").read_text(encoding="utf-8")
        assert "User-agent: *" in robots and "Disallow: /" in robots

        for html_name in expected_html:
            text = (out_dir / html_name).read_text(encoding="utf-8")
            assert text.count('<meta name="robots" content="noindex,nofollow,noarchive">') == 1
            assert 'src="review-guard.js"' in text
            assert "api.web3forms.com" not in text
            assert 'name="access_key"' not in text
            assert "admin.html" not in text
            assert "sethiportfolio-admin.html" not in text
            assert "market-risk-lab-v2.html" not in text
            assert "#owner-tools" not in text

        index_html = (out_dir / "index.html").read_text(encoding="utf-8")
        assert ">Try Home</a>" in index_html
        assert 'id="login-modal"' not in index_html

        portfolio_html = (out_dir / "sethiportfolio.html").read_text(encoding="utf-8")
        assert "Portfolio Admin" not in portfolio_html

        stock_html = (out_dir / "sethistock.html").read_text(encoding="utf-8")
        assert "Add to Portfolio" not in stock_html

        account_html = (out_dir / "account.html").read_text(encoding="utf-8")
        assert 'src="home-demo.js"' in account_html
        assert "Preview with sample data" in account_html

        games_html = (out_dir / "sethigames.html").read_text(encoding="utf-8")
        inspector = preview_build._HtmlLinkInspector()
        inspector.feed(games_html)
        assert not inspector.inline_scripts, "sethigames.html must have no inline scripts under CSP"


def test_negative_missing_asset_broken_link_and_unused_files() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        src = tmp_path / "src"
        out = tmp_path / "out"
        src.mkdir()
        (src / "review").mkdir()
        (src / "review" / "home-demo.js").write_text("console.log('demo');", encoding="utf-8")
        (src / "app.js").write_text("console.log('ok');", encoding="utf-8")
        (src / "unused-legacy.js").write_text("console.log('unused');", encoding="utf-8")

        for stem in preview_build.PUBLIC_HTML_STEMS:
            extra = '<script src="app.js"></script><a href="privacy.html">Privacy</a>' if stem == "index" else ""
            (src / f"{stem}.html").write_text(
                f"<!doctype html><html><head><title>{stem}</title>{extra}</head><body><main id=\"top\"></main></body></html>",
                encoding="utf-8",
            )

        summary = preview_build.build_preview(src, out)
        assert "app.js" in summary["files"]
        assert "unused-legacy.js" not in summary["files"]

        # 1. Missing JS asset must fail without overwriting the prior valid output.
        (src / "index.html").write_text(
            "<!doctype html><html><head><title>idx</title><script src=\"missing.js\"></script></head><body></body></html>",
            encoding="utf-8",
        )
        try:
            preview_build.build_preview(src, out)
            raise AssertionError("Expected BuildError for missing.js")
        except preview_build.BuildError as exc:
            assert "missing.js" in str(exc)
        assert (out / "index.html").is_file(), "Prior valid output should survive failed rebuild"

        # 2. Broken relative HTML link must fail.
        (src / "index.html").write_text(
            "<!doctype html><html><head><title>idx</title></head><body><a href=\"admin.html\">Admin</a></body></html>",
            encoding="utf-8",
        )
        try:
            preview_build.build_preview(src, out)
            raise AssertionError("Expected BuildError for admin.html link")
        except preview_build.BuildError:
            pass

        # 3. Broken same-page fragment must fail.
        (src / "index.html").write_text(
            "<!doctype html><html><head><title>idx</title></head><body><a href=\"#missing-section\">Jump</a></body></html>",
            encoding="utf-8",
        )
        try:
            preview_build.build_preview(src, out)
            raise AssertionError("Expected BuildError for #missing-section")
        except preview_build.BuildError as exc:
            assert "#missing-section" in str(exc)


def test_cli_build_and_http_serving(browser_path: str | None) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        out_dir = Path(tmp) / "review-dist"
        res = subprocess.run(
            [sys.executable, str(REPO_ROOT / "review" / "build.py"), "--output", str(out_dir)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, res.stderr
        assert "Built " in res.stdout

        handler = functools.partial(_QuietStaticHandler, directory=str(out_dir))
        with socketserver.TCPServer(("127.0.0.1", 0), handler) as httpd:
            port = httpd.server_address[1]
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            try:
                base_url = f"http://127.0.0.1:{port}"
                with urllib.request.urlopen(f"{base_url}/robots.txt") as resp:
                    assert resp.status == 200
                    assert "Disallow: /" in resp.read().decode("utf-8")
                for stem in preview_build.PUBLIC_HTML_STEMS:
                    with urllib.request.urlopen(f"{base_url}/{stem}.html") as resp:
                        assert resp.status == 200
                        body = resp.read().decode("utf-8")
                        assert 'name="robots" content="noindex,nofollow,noarchive"' in body
                for forbidden in ("admin.html", "sethiportfolio-admin.html", "PROGRESS.md", "CNAME"):
                    try:
                        urllib.request.urlopen(f"{base_url}/{forbidden}")
                        raise AssertionError(f"Expected 404 for excluded file {forbidden}")
                    except urllib.error.HTTPError as err:
                        assert err.code == 404

                if browser_path:
                    _exercise_with_browser(base_url, browser_path)
                else:
                    print("Browser binary unavailable; skipped Playwright HTTP checks.")
            finally:
                httpd.shutdown()


def _exercise_with_browser(base_url: str, browser_path: str) -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=browser_path, args=["--no-sandbox"])
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()
        page.set_default_timeout(5000)

        page_errors: list[tuple[str, str]] = []
        local_failures: list[tuple[str, int]] = []
        blocked_leaks: list[str] = []

        page.on("pageerror", lambda err: page_errors.append((page.url, str(err))))
        page.on(
            "response",
            lambda resp: local_failures.append((resp.url, resp.status))
            if resp.url.startswith(base_url) and resp.status >= 400
            else None,
        )

        def handle_route(route) -> None:
            url = route.request.url
            low = url.lower()
            if any(
                bad in low
                for bad in (
                    "web3forms",
                    "/telemetry/",
                    "markowitz_telemetry",
                    "sethiway_record_member_activity",
                    "admin.html",
                    "sethiportfolio-admin.html",
                    "market-risk-lab-v2.html",
                )
            ):
                blocked_leaks.append(url)
                return route.abort()
            if url.startswith(base_url):
                return route.continue_()
            if "tailwindcss" in low or "plotly" in low or "supabase" in low:
                return route.fulfill(status=200, content_type="application/javascript", body="")
            return route.fulfill(status=200, content_type="application/json", body="{}")

        page.route("**/*", handle_route)

        # 1. Verify every public page loads cleanly at desktop and mobile widths.
        for stem in preview_build.PUBLIC_HTML_STEMS:
            for width, height in ((1440, 900), (390, 844)):
                page.set_viewport_size({"width": width, "height": height})
                page.goto(f"{base_url}/{stem}.html", wait_until="domcontentloaded")
                page.wait_for_timeout(300)
                robots = page.locator('meta[name="robots"]').get_attribute("content")
                assert robots == "noindex,nofollow,noarchive", (stem, robots)
                assert page.title().startswith("Preview · "), (stem, page.title())

        # 2. Verify index.html Try Home navigation, #owner-tools harmlessness and blocked feedback form.
        page.set_viewport_size({"width": 1440, "height": 900})
        page.goto(f"{base_url}/index.html#owner-tools", wait_until="domcontentloaded")
        assert page.locator("#login-modal").count() == 0
        page.fill("#name", "Preview Tester")
        page.fill("#email", "preview@example.com")
        page.fill("#message", "Checking preview form block")
        page.click('#idea-form button[type="submit"]')
        notice = page.locator("#idea-form [data-preview-disabled-notice]")
        notice.wait_for()
        assert "disabled in this preview" in notice.inner_text()

        # Verify Try Home links to synthetic demo Home (account.html).
        page.click('a[data-member-link]')
        page.wait_for_url(f"{base_url}/account.html")
        page.locator("#paper-chart").wait_for()
        assert "Preview with sample data" in page.locator("body").inner_text()

        # 3. Verify review-guard.js blocks direct fetch/sendBeacon/XHR telemetry & feedback calls.
        for stem in ("sethistock", "sethimacro", "sethiportfolio", "sethiquant"):
            page.goto(f"{base_url}/{stem}.html", wait_until="domcontentloaded")
            page.wait_for_timeout(1200)
            guard_results = page.evaluate(
                """async () => {
                    const tRes = await fetch('https://sethistock-api.onrender.com/api/telemetry/log', { method: 'POST', body: '{}' });
                    const mRes = await fetch('https://gqqftksplktxfrilltsx.supabase.co/rest/v1/markowitz_telemetry', { method: 'POST', body: '{}' });
                    const fRes = await fetch('https://api.web3forms.com/submit', { method: 'POST', body: '{}' });
                    const beaconOk = navigator.sendBeacon('https://sethistock-api.onrender.com/api/telemetry/log', '{}');
                    const xhr = new XMLHttpRequest();
                    xhr.open('POST', 'https://api.web3forms.com/submit');
                    xhr.send('{}');
                    return {
                        telemetryStatus: tRes.status,
                        markowitzStatus: mRes.status,
                        feedbackStatus: fRes.status,
                        beaconOk
                    };
                }"""
            )
            assert guard_results["telemetryStatus"] == 200
            assert guard_results["markowitzStatus"] == 200
            assert guard_results["feedbackStatus"] == 403
            assert guard_results["beaconOk"] is True

        # 4. Verify feedback form blocking on a tool page.
        page.goto(f"{base_url}/sethiportfolio.html", wait_until="domcontentloaded")
        page.fill('form[action="#preview-feedback-disabled"] input[type="email"]', "preview@example.com")
        page.fill('form[action="#preview-feedback-disabled"] textarea[name="message"]', "Test feedback")
        page.click('form[action="#preview-feedback-disabled"] button[type="submit"]')
        page.locator('form[action="#preview-feedback-disabled"] [data-preview-disabled-notice]').wait_for()

        # 5. Verify sethigames.html CSP compatibility and offline interactive lobby.
        page.goto(f"{base_url}/sethigames.html", wait_until="domcontentloaded")
        page.locator("#academy #lessons").wait_for()

        assert not page_errors, f"Unexpected page errors: {page_errors}"
        assert not local_failures, f"Unexpected local HTTP failures: {local_failures}"
        assert not blocked_leaks, f"Blocked endpoints leaked to network layer: {blocked_leaks}"
        browser.close()


def main() -> int:
    explicit_browser = sys.argv[1] if len(sys.argv) > 1 else None
    browser_path = _find_browser(explicit_browser)
    test_clean_repeatable_build_and_exclusions()
    test_negative_missing_asset_broken_link_and_unused_files()
    test_cli_build_and_http_serving(browser_path)
    print("SW-72 preview build and HTTP/browser tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
