"""Build the public review copy only. Never deploy this output to production."""
from __future__ import annotations

import argparse
from collections import deque
from html.parser import HTMLParser
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
from urllib.parse import urlsplit

PUBLIC_HTML_STEMS = (
    "index",
    "account",
    "sethistock",
    "sethimacro",
    "sethiportfolio",
    "sethiquant",
    "sethigames",
    "privacy",
    "terms",
)
OPTIONAL_HTML_STEMS = ("404",)
EXCLUDED_HTML_NAMES = frozenset(
    {
        "admin.html",
        "sethiportfolio-admin.html",
        "market-risk-lab-v2.html",
    }
)
EXCLUDED_INTERNAL_NAMES = frozenset(
    {
        "CNAME",
        ".nojekyll",
        ".gitignore",
        "PROGRESS.md",
        "AGENTS.md",
        "BACKLOG.md",
        "DESIGN.md",
        "REVIEW.md",
        "CHANGELOG.md",
        "README.md",
        "PILOT.md",
    }
)
JS_KNOWN_FRAGMENTS = frozenset(
    {
        "account.html#watchlist",
        "account.html#portfolio",
        "account.html#customise",
    }
)
ASSET_EXTENSIONS = (
    "js",
    "css",
    "png",
    "jpg",
    "jpeg",
    "svg",
    "ico",
    "webp",
    "woff",
    "woff2",
    "json",
)
PREVIEW_GUARD_FILENAME = "review-guard.js"
HOME_DEMO_FILENAME = "home-demo.js"
BUILD_MARKER_FILENAME = ".sethiway-preview-build"
BUILD_MARKER_CONTENT = "sethiway-preview-build-v1\n"
ROBOTS_META = '<meta name="robots" content="noindex,nofollow,noarchive">'
ROBOTS_TXT = "User-agent: *\nDisallow: /\n"

REVIEW_GUARD_JS = """(() => {
    'use strict';

    const TELEMETRY_PATTERNS = [
        '/telemetry/',
        'markowitz_telemetry',
        'sethiway_record_member_activity'
    ];
    const FEEDBACK_PATTERNS = [
        'web3forms.com',
        'preview-feedback-disabled'
    ];
    const DISABLED_MESSAGE = 'Account and feedback submissions are disabled in this preview.';

    function extractUrl(input) {
        if (typeof input === 'string') return input;
        if (input && typeof input.url === 'string') return input.url;
        return String(input || '');
    }

    function matchesAny(url, patterns) {
        const value = extractUrl(url).toLowerCase();
        return patterns.some(pattern => value.includes(pattern));
    }

    function isBlockedForm(form) {
        if (!form || form.nodeName !== 'FORM') return false;
        const action = (form.getAttribute('action') || '').toLowerCase();
        if (action.includes('web3forms') || action.includes('preview-feedback-disabled')) return true;
        if (form.matches('#idea-form, #auth-form, #admin-login-form')) return true;
        return Boolean(form.querySelector('input[type="email"], input[type="password"], textarea[name="message"]'));
    }

    function showNotice(form) {
        if (!form || typeof document === 'undefined') return;
        let notice = form.querySelector('[data-preview-disabled-notice]');
        if (!notice) {
            notice = document.createElement('p');
            notice.setAttribute('data-preview-disabled-notice', 'true');
            notice.setAttribute('role', 'status');
            notice.style.cssText = 'margin-top:0.75rem;font-size:0.875rem;font-weight:600;color:#1e40af;';
            form.appendChild(notice);
        }
        notice.textContent = DISABLED_MESSAGE;
    }

    if (typeof document !== 'undefined') {
        document.addEventListener('submit', event => {
            const form = event.target;
            if (!isBlockedForm(form)) return;
            event.preventDefault();
            event.stopImmediatePropagation();
            showNotice(form);
        }, true);
    }

    if (typeof HTMLFormElement !== 'undefined' && HTMLFormElement.prototype) {
        const nativeSubmit = HTMLFormElement.prototype.submit;
        HTMLFormElement.prototype.submit = function previewGuardedSubmit() {
            if (isBlockedForm(this)) {
                showNotice(this);
                return;
            }
            return nativeSubmit.apply(this, arguments);
        };
    }

    if (typeof window !== 'undefined' && typeof window.fetch === 'function') {
        const nativeFetch = window.fetch.bind(window);
        window.fetch = (input, init) => {
            if (matchesAny(input, TELEMETRY_PATTERNS)) {
                return Promise.resolve(new Response('{}', {
                    status: 200,
                    headers: { 'Content-Type': 'application/json' }
                }));
            }
            if (matchesAny(input, FEEDBACK_PATTERNS)) {
                return Promise.resolve(new Response(JSON.stringify({
                    success: false,
                    message: DISABLED_MESSAGE
                }), {
                    status: 403,
                    headers: { 'Content-Type': 'application/json' }
                }));
            }
            return nativeFetch(input, init);
        };
    }

    if (typeof navigator !== 'undefined' && typeof navigator.sendBeacon === 'function') {
        const nativeBeacon = navigator.sendBeacon.bind(navigator);
        navigator.sendBeacon = (url, data) => {
            if (matchesAny(url, TELEMETRY_PATTERNS) || matchesAny(url, FEEDBACK_PATTERNS)) {
                return true;
            }
            return nativeBeacon(url, data);
        };
    }

    if (typeof XMLHttpRequest !== 'undefined' && XMLHttpRequest.prototype) {
        const nativeOpen = XMLHttpRequest.prototype.open;
        const nativeSend = XMLHttpRequest.prototype.send;
        XMLHttpRequest.prototype.open = function previewGuardedOpen(method, url) {
            this._previewBlocked = matchesAny(url, TELEMETRY_PATTERNS) || matchesAny(url, FEEDBACK_PATTERNS);
            return nativeOpen.apply(this, arguments);
        };
        XMLHttpRequest.prototype.send = function previewGuardedSend() {
            if (this._previewBlocked) return;
            return nativeSend.apply(this, arguments);
        };
    }
})();
"""


class BuildError(RuntimeError):
    """Raised when the preview build or its link/asset verification fails."""


class _HtmlLinkInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: set[str] = set()
        self.links: list[tuple[str, str]] = []
        self.inline_scripts: list[str] = []
        self.inline_styles: list[str] = []
        self._in_script = False
        self._in_style = False
        self._script_buf: list[str] = []
        self._style_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if "id" in attr_map and attr_map["id"]:
            self.ids.add(attr_map["id"])
        for attr in ("href", "src", "poster", "data-src", "action"):
            if attr in attr_map and attr_map[attr].strip():
                self.links.append((attr, attr_map[attr].strip()))
        tag_l = tag.lower()
        if tag_l == "script" and "src" not in attr_map:
            self._in_script = True
            self._script_buf = []
        elif tag_l == "style":
            self._in_style = True
            self._style_buf = []

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if tag_l == "script" and self._in_script:
            self._in_script = False
            self.inline_scripts.append("".join(self._script_buf))
            self._script_buf = []
        elif tag_l == "style" and self._in_style:
            self._in_style = False
            self.inline_styles.append("".join(self._style_buf))
            self._style_buf = []

    def handle_data(self, data: str) -> None:
        if self._in_script:
            self._script_buf.append(data)
        elif self._in_style:
            self._style_buf.append(data)


def _remove_element_by_id(html: str, element_id: str, tag_name: str = "div") -> str:
    pattern = re.compile(
        rf"<{tag_name}\b[^>]*\bid=[\"']{re.escape(element_id)}[\"'][^>]*>",
        re.IGNORECASE,
    )
    match = pattern.search(html)
    if not match:
        return html
    open_re = re.compile(rf"<{tag_name}\b[^>]*>", re.IGNORECASE)
    close_re = re.compile(rf"</{tag_name}\s*>", re.IGNORECASE)
    pos = match.end()
    depth = 1
    while depth > 0:
        next_open = open_re.search(html, pos)
        next_close = close_re.search(html, pos)
        if not next_close:
            raise BuildError(f"Unclosed <{tag_name} id=\"{element_id}\"> while transforming HTML.")
        if next_open and next_open.start() < next_close.start():
            depth += 1
            pos = next_open.end()
        else:
            depth -= 1
            pos = next_close.end()
    return html[: match.start()] + html[pos:]


def transform_html(filename: str, html: str) -> str:
    html = re.sub(r'<input\b[^>]*\bname=["\']access_key["\'][^>]*>', "", html, flags=re.IGNORECASE)
    html = re.sub(r"https?://api\.web3forms\.com/submit", "#preview-feedback-disabled", html, flags=re.IGNORECASE)
    html = re.sub(r'<meta\b[^>]*\bname=["\']robots["\'][^>]*>\s*', "", html, flags=re.IGNORECASE)
    head_match = re.search(r"<head\b[^>]*>", html, flags=re.IGNORECASE)
    if not head_match:
        raise BuildError(f"Missing <head> tag in {filename}.")
    head_injection = f'{head_match.group(0)}\n    {ROBOTS_META}\n    <script src="{PREVIEW_GUARD_FILENAME}"></script>'
    html = html[: head_match.start()] + head_injection + html[head_match.end() :]
    html = re.sub(r"<title>(?!Preview · )", "<title>Preview · ", html, count=1, flags=re.IGNORECASE)

    if filename == "sethiportfolio.html":
        html = re.sub(
            r'\s*<a\b[^>]*\bhref=["\']sethiportfolio-admin\.html[^"\']*["\'][^>]*>.*?</a>',
            "",
            html,
            flags=re.IGNORECASE | re.DOTALL,
        )
    elif filename == "sethistock.html":
        html = re.sub(
            r'\s*<button\b[^>]*\bopenPortfolioAdminFromStock\(\)[^>]*>.*?</button>',
            "",
            html,
            flags=re.IGNORECASE | re.DOTALL,
        )
        html = re.sub(
            r"function\s+openPortfolioAdminFromStock\s*\(\)\s*\{.*?window\.location\.href\s*=\s*`sethiportfolio-admin\.html[^`]*`;\s*\}",
            "function openPortfolioAdminFromStock() { return; }",
            html,
            flags=re.DOTALL,
        )
    elif filename == "account.html":
        html = re.sub(
            r'<a\b[^>]*\bid=["\']owner-link["\'][^>]*>.*?</a>',
            '<span id="owner-link" hidden></span>',
            html,
            flags=re.IGNORECASE | re.DOTALL,
        )
        html = re.sub(
            r'<a\b[^>]*\bid=["\']leave-preview["\'][^>]*>.*?</a>',
            '<span id="leave-preview" hidden></span>',
            html,
            flags=re.IGNORECASE | re.DOTALL,
        )
        html = re.sub(r'src=["\']sethiway-members\.js[^"\']*["\']', f'src="{HOME_DEMO_FILENAME}"', html)
        html = html.replace(
            '<time id="today"></time>',
            '<time id="today"></time> <small>· Preview with sample data</small>',
        )
    elif filename == "index.html":
        html = _remove_element_by_id(html, "login-modal", "div")
        html = re.sub(
            r"const\s+adminModal\s*=\s*document\.getElementById\('login-modal'\);.*?"
            r"if\s*\(window\.location\.hash\s*===\s*'#owner-tools'\)\s*openAdminModal\(\);",
            "function openAdminModal() {}\n    function closeAdminModal() {}",
            html,
            flags=re.DOTALL,
        )
        html = html.replace(">Sign In</a>", ">Try Home</a>")

    return html


def _is_external_or_special_ref(ref: str) -> bool:
    lower = ref.lower()
    return lower.startswith(("http://", "https://", "//", "mailto:", "tel:", "data:", "javascript:", "blob:"))


def _normalize_local_path(ref: str) -> str | None:
    if not ref or ref.startswith("#") or _is_external_or_special_ref(ref):
        return None
    if "${" in ref:
        return None
    parsed = urlsplit(ref)
    if parsed.scheme or parsed.netloc:
        return None
    path = parsed.path.lstrip("/")
    return path or None


def _extract_css_assets(css_text: str) -> set[str]:
    refs: set[str] = set()
    for match in re.findall(r"""url\(\s*['"]?([^'")]+)['"]?\s*\)""", css_text, flags=re.IGNORECASE):
        norm = _normalize_local_path(match.strip())
        if norm:
            refs.add(norm)
    for match in re.findall(r"""@import\s+(?:url\()?\s*['"]([^'"]+)['"]""", css_text, flags=re.IGNORECASE):
        norm = _normalize_local_path(match.strip())
        if norm:
            refs.add(norm)
    return refs


def _extract_js_assets(js_text: str) -> set[str]:
    refs: set[str] = set()
    ext_pattern = "|".join(ASSET_EXTENSIONS)
    pattern = re.compile(
        rf"""["'`]([A-Za-z0-9_./-]+\.(?:{ext_pattern})(?:[?#][^"'`]*)?)["'`]"""
    )
    for match in pattern.findall(js_text):
        norm = _normalize_local_path(match)
        if norm and not norm.endswith(".html"):
            refs.add(norm)
    return refs


def _resolve_within_dir(base_dir: Path, rel_path: str, origin: str) -> Path:
    if Path(rel_path).is_absolute():
        raise BuildError(f"Absolute asset/link path not allowed ({rel_path}) in {origin}.")
    candidate = (base_dir / rel_path).resolve()
    base_resolved = base_dir.resolve()
    if candidate != base_resolved and base_resolved not in candidate.parents:
        raise BuildError(f"Path traversal not allowed ({rel_path}) in {origin}.")
    return candidate


def _is_excluded_asset_path(rel_path: str) -> bool:
    name = Path(rel_path).name
    if rel_path in EXCLUDED_HTML_NAMES or name in EXCLUDED_HTML_NAMES or name in EXCLUDED_INTERNAL_NAMES:
        return True
    if rel_path.endswith((".md", ".py")) or rel_path.startswith(("tests/", "review/", "supabase/", ".git/", ".github/")):
        return True
    return False


def _find_symlink_component(raw_path: Path, abs_target: Path) -> Path | None:
    """Walk raw_path lexically without resolving symlinks; return first symlink component if any."""
    anchored = raw_path if raw_path.is_absolute() else Path(os.getcwd()) / raw_path
    cur = Path(anchored.anchor) if anchored.anchor else Path("/")
    parts = anchored.parts[1:] if anchored.anchor else anchored.parts
    for part in parts:
        if part in ("", "."):
            continue
        if part == "..":
            cur = cur.parent
            continue
        cur = cur / part
        if cur.is_symlink():
            if cur in (Path("/tmp"), Path("/var")) and cur != abs_target:
                continue
            return cur
    return None


def _assert_owned_build_dir(out_dir: Path) -> None:
    """Ensure an existing output directory is a real, non-symlink dedicated marked build folder."""
    if out_dir.is_symlink():
        raise BuildError(f"Refusing symlinked output path: {out_dir}")
    if not out_dir.is_dir():
        raise BuildError(f"Output path exists and is not a directory: {out_dir}")
    marker = out_dir / BUILD_MARKER_FILENAME
    if not os.path.lexists(marker):
        raise BuildError(
            f"Refusing to modify unowned output directory without build marker: {out_dir}"
        )
    if marker.is_symlink() or not marker.is_file():
        raise BuildError(f"Invalid build marker in output directory: {marker}")
    try:
        marker_text = marker.read_text(encoding="utf-8")
    except OSError as exc:
        raise BuildError(f"Unable to read build marker in output directory: {exc}") from exc
    if marker_text != BUILD_MARKER_CONTENT:
        raise BuildError(f"Unrecognised build marker content in output directory: {out_dir}")


def _validate_build_paths(
    source_dir: Path | None,
    output_dir: Path | None,
) -> tuple[Path, Path]:
    repo_root = Path(__file__).resolve().parent.parent
    raw_src = source_dir if source_dir is not None else repo_root
    src_anchored = raw_src if raw_src.is_absolute() else Path(os.getcwd()) / raw_src
    abs_src = Path(os.path.abspath(os.fspath(src_anchored)))
    src = raw_src.resolve()

    if not src.is_dir():
        raise BuildError(f"Source directory does not exist: {src}")

    raw_out = output_dir if output_dir is not None else (src / "review-dist")
    out_anchored = raw_out if raw_out.is_absolute() else Path(os.getcwd()) / raw_out
    abs_out = Path(os.path.abspath(os.fspath(out_anchored)))

    sym = _find_symlink_component(raw_out, abs_out)
    if sym is not None:
        raise BuildError(f"Symlinked output path is not allowed: {sym}")

    out_parent_resolved = abs_out.parent.resolve() if abs_out.parent.exists() else abs_out.parent
    out_canonical = out_parent_resolved / abs_out.name

    for src_candidate in {src, abs_src}:
        if abs_out == src_candidate or out_canonical == src_candidate:
            raise BuildError("Output directory must not be the source directory.")
        if abs_out in src_candidate.parents or out_canonical in src_candidate.parents:
            raise BuildError("Output directory must not contain the source directory (nested source path).")
        if src_candidate in abs_out.parents or src_candidate in out_canonical.parents:
            dedicated_out = src_candidate / "review-dist"
            if abs_out != dedicated_out and out_canonical != dedicated_out:
                raise BuildError(
                    f"Output directory inside source must be the dedicated 'review-dist' folder: {abs_out}"
                )

    if os.path.lexists(abs_out):
        _assert_owned_build_dir(abs_out)

    return src, abs_out


def collect_required_assets(
    source_dir: Path,
    transformed_htmls: dict[str, str],
    generated_files: dict[str, str],
) -> set[str]:
    required: set[str] = set()
    queue: deque[tuple[str, str]] = deque()

    def enqueue(rel_path: str, origin: str) -> None:
        if rel_path in generated_files:
            return
        if _is_excluded_asset_path(rel_path):
            raise BuildError(f"Excluded or internal asset '{rel_path}' referenced by {origin}.")
        resolved = _resolve_within_dir(source_dir, rel_path, origin)
        if not resolved.is_file():
            raise BuildError(f"Missing required asset '{rel_path}' referenced by {origin}.")
        if rel_path not in required:
            required.add(rel_path)
            if rel_path.endswith((".js", ".css")):
                queue.append((rel_path, resolved.read_text(encoding="utf-8", errors="replace")))

    for html_name, html_text in transformed_htmls.items():
        inspector = _HtmlLinkInspector()
        inspector.feed(html_text)
        for attr, ref in inspector.links:
            if attr == "action":
                continue
            norm = _normalize_local_path(ref)
            if not norm:
                continue
            if norm.endswith(".html"):
                if norm not in transformed_htmls:
                    raise BuildError(f"Invalid or excluded HTML target '{ref}' referenced by {html_name}.")
                continue
            enqueue(norm, html_name)
        for style_text in inspector.inline_styles:
            for css_ref in _extract_css_assets(style_text):
                enqueue(css_ref, f"{html_name} <style>")
        for script_text in inspector.inline_scripts:
            for js_ref in _extract_js_assets(script_text):
                enqueue(js_ref, f"{html_name} <script>")

    for gen_name, gen_text in generated_files.items():
        if gen_name.endswith(".js"):
            for js_ref in _extract_js_assets(gen_text):
                enqueue(js_ref, gen_name)

    while queue:
        asset_name, asset_text = queue.popleft()
        refs = _extract_css_assets(asset_text) if asset_name.endswith(".css") else _extract_js_assets(asset_text)
        for ref in refs:
            enqueue(ref, asset_name)

    return required


def verify_build(out_dir: Path) -> dict[str, object]:
    if out_dir.is_symlink() or not out_dir.is_dir():
        raise BuildError(f"Preview output must be a non-symlink directory: {out_dir}")
    _assert_owned_build_dir(out_dir)

    out_resolved = out_dir.resolve()
    for entry in out_resolved.rglob("*"):
        if entry.is_symlink():
            raise BuildError(f"Symlink entry not allowed in preview output: {entry}")

    published_files = sorted(
        p.relative_to(out_resolved).as_posix()
        for p in out_resolved.rglob("*")
        if p.is_file() and p.relative_to(out_resolved).as_posix() != BUILD_MARKER_FILENAME
    )

    for stem in PUBLIC_HTML_STEMS:
        name = f"{stem}.html"
        if not (out_resolved / name).is_file():
            raise BuildError(f"Missing required public page: {name}")
    for required_file in ("robots.txt", PREVIEW_GUARD_FILENAME, HOME_DEMO_FILENAME):
        if not (out_resolved / required_file).is_file():
            raise BuildError(f"Missing required preview file: {required_file}")

    robots_text = (out_resolved / "robots.txt").read_text(encoding="utf-8")
    if "User-agent: *" not in robots_text or "Disallow: /" not in robots_text:
        raise BuildError("robots.txt does not disallow indexing.")

    for rel in published_files:
        if _is_excluded_asset_path(rel):
            raise BuildError(f"Excluded or internal path leaked into preview output: {rel}")

    html_files = [rel for rel in published_files if rel.endswith(".html")]
    ids_by_page: dict[str, set[str]] = {}
    inspectors: dict[str, _HtmlLinkInspector] = {}

    for html_rel in html_files:
        text = (out_resolved / html_rel).read_text(encoding="utf-8")
        if text.count(ROBOTS_META) != 1:
            raise BuildError(f"{html_rel} must contain exactly one noindex meta tag.")
        if f'src="{PREVIEW_GUARD_FILENAME}"' not in text:
            raise BuildError(f"{html_rel} is missing {PREVIEW_GUARD_FILENAME}.")
        for forbidden in (
            "api.web3forms.com",
            "sethiportfolio-admin.html",
            "admin.html",
            "market-risk-lab-v2.html",
            "#owner-tools",
        ):
            if forbidden in text:
                raise BuildError(f"Forbidden preview string '{forbidden}' found in {html_rel}.")
        if re.search(r'name=["\']access_key["\']', text, flags=re.IGNORECASE):
            raise BuildError(f"Feedback access_key input remained in {html_rel}.")
        if html_rel == "sethigames.html":
            inspector_check = _HtmlLinkInspector()
            inspector_check.feed(text)
            if inspector_check.inline_scripts:
                raise BuildError("sethigames.html must not contain inline <script> tags under its CSP.")

        inspector = _HtmlLinkInspector()
        inspector.feed(text)
        ids_by_page[html_rel] = inspector.ids
        inspectors[html_rel] = inspector

    for html_rel, inspector in inspectors.items():
        for attr, ref in inspector.links:
            if attr == "action":
                if ref != "#preview-feedback-disabled" and not _is_external_or_special_ref(ref):
                    norm_action = _normalize_local_path(ref)
                    if norm_action:
                        target = _resolve_within_dir(out_resolved, norm_action, html_rel)
                        if not target.is_file():
                            raise BuildError(f"Broken form action '{ref}' in {html_rel}.")
                continue
            if _is_external_or_special_ref(ref) or "${" in ref:
                continue
            if ref.startswith("#"):
                frag = ref[1:]
                if frag and frag != "top" and frag not in ids_by_page[html_rel]:
                    raise BuildError(f"Broken fragment '{ref}' in {html_rel}.")
                continue
            parsed = urlsplit(ref)
            rel_target = parsed.path.lstrip("/")
            if not rel_target:
                continue
            target_path = _resolve_within_dir(out_resolved, rel_target, html_rel)
            if not target_path.is_file():
                raise BuildError(f"Missing target '{ref}' referenced in {html_rel}.")
            if parsed.fragment and rel_target.endswith(".html"):
                frag_key = f"{rel_target}#{parsed.fragment}"
                if (
                    parsed.fragment != "top"
                    and parsed.fragment not in ids_by_page.get(rel_target, set())
                    and frag_key not in JS_KNOWN_FRAGMENTS
                ):
                    raise BuildError(f"Broken cross-page fragment '{ref}' in {html_rel}.")

    for rel in published_files:
        if rel.endswith(".css"):
            css_text = (out_resolved / rel).read_text(encoding="utf-8", errors="replace")
            for css_ref in _extract_css_assets(css_text):
                if not _resolve_within_dir(out_resolved, css_ref, rel).is_file():
                    raise BuildError(f"Missing CSS asset '{css_ref}' referenced in {rel}.")
        elif rel.endswith(".js"):
            js_text = (out_resolved / rel).read_text(encoding="utf-8", errors="replace")
            for js_ref in _extract_js_assets(js_text):
                if not _resolve_within_dir(out_resolved, js_ref, rel).is_file():
                    raise BuildError(f"Missing JS asset '{js_ref}' referenced in {rel}.")

    return {
        "file_count": len(published_files),
        "html_pages": html_files,
        "files": published_files,
    }


def build_preview(source_dir: Path | None = None, output_dir: Path | None = None) -> dict[str, object]:
    src, abs_out = _validate_build_paths(source_dir, output_dir)

    home_demo_src = src / "review" / HOME_DEMO_FILENAME
    if not home_demo_src.is_file():
        raise BuildError(f"Missing preview helper script: {home_demo_src}")

    transformed_htmls: dict[str, str] = {}
    for stem in PUBLIC_HTML_STEMS:
        html_path = src / f"{stem}.html"
        if not html_path.is_file():
            raise BuildError(f"Missing required public HTML page: {html_path.name}")
        transformed_htmls[html_path.name] = transform_html(
            html_path.name, html_path.read_text(encoding="utf-8")
        )
    for stem in OPTIONAL_HTML_STEMS:
        html_path = src / f"{stem}.html"
        if html_path.is_file():
            transformed_htmls[html_path.name] = transform_html(
                html_path.name, html_path.read_text(encoding="utf-8")
            )

    generated_files = {
        PREVIEW_GUARD_FILENAME: REVIEW_GUARD_JS,
        HOME_DEMO_FILENAME: home_demo_src.read_text(encoding="utf-8"),
        "robots.txt": ROBOTS_TXT,
        BUILD_MARKER_FILENAME: BUILD_MARKER_CONTENT,
    }
    required_assets = collect_required_assets(src, transformed_htmls, generated_files)

    abs_out.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{abs_out.name}.staging-", dir=str(abs_out.parent)))
    backup: Path | None = None
    try:
        for html_name, html_text in transformed_htmls.items():
            dest = staging / html_name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(html_text, encoding="utf-8")

        for gen_name, gen_text in generated_files.items():
            dest = staging / gen_name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(gen_text, encoding="utf-8")

        for asset_rel in sorted(required_assets):
            src_file = _resolve_within_dir(src, asset_rel, "required asset copy")
            dest = staging / asset_rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src_file, dest)

        summary = verify_build(staging)
        os.chmod(staging, 0o755)

        if os.path.lexists(abs_out):
            _assert_owned_build_dir(abs_out)
            backup = Path(
                tempfile.mkdtemp(prefix=f".{abs_out.name}.backup-", dir=str(abs_out.parent))
            )
            os.replace(abs_out, backup)
            try:
                os.replace(staging, abs_out)
            except Exception:
                if not os.path.lexists(abs_out) and os.path.lexists(backup):
                    try:
                        os.replace(backup, abs_out)
                    except Exception:
                        os.rename(backup, abs_out)
                raise
        else:
            os.replace(staging, abs_out)
    finally:
        if os.path.lexists(staging):
            shutil.rmtree(staging, ignore_errors=True)
        if backup is not None and os.path.lexists(backup) and os.path.lexists(abs_out):
            shutil.rmtree(backup, ignore_errors=True)

    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the SethiWay static preview output.")
    parser.add_argument("--source", type=Path, default=None, help="Source repository directory.")
    parser.add_argument("--output", type=Path, default=None, help="Output directory (default: review-dist).")
    args = parser.parse_args(argv)
    try:
        summary = build_preview(args.source, args.output)
    except BuildError as exc:
        print(f"Preview build failed: {exc}", file=sys.stderr)
        return 1
    print(
        f"Built {summary['file_count']} preview files across {len(summary['html_pages'])} pages."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
