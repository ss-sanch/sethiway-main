#!/usr/bin/env python3
"""
SW-08 Playwright verification suite: SethiMacro data freshness using payload timestamps.

Exercises fresh, stale, mixed, timeless-unknown, unavailable-then-retry, and
offline-CDN fallback scenarios across mobile (320x844, 390x844) and desktop (1440x900)
with 100% mocked local synthetic fixtures (zero leaked production requests).
"""

from __future__ import annotations

import argparse
import copy
import datetime as dt
import functools
import http.server
import json
import pathlib
import socketserver
import sys
import threading
import time
import urllib.parse
from typing import Any

from playwright.sync_api import Page, Route, sync_playwright

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURES_PATH = REPO_ROOT / "tests" / "fixtures" / "sw08-macro-fixtures.json"

ALLOWED_LOCAL_HOSTS = {"127.0.0.1", "localhost"}
MOCKED_BACKEND_HOSTS = {
    "sethimacro.sethiway.com",
    "gqqftksplktxfrilltsx.supabase.co",
    "sethistock-api.onrender.com",
    "api.web3forms.com",
}
CDN_HOSTS = {"cdn.tailwindcss.com", "cdn.plot.ly", "cdn.jsdelivr.net"}

TEST_TAILWIND_CSS = r"""
*, *::before, *::after { box-sizing: border-box; }
[hidden] { display: none !important; }
.hidden { display: none !important; }
body { margin: 0; font-family: system-ui, -apple-system, sans-serif; color: #111827; background: #f9fafb; }
img, svg { max-width: 100%; height: auto; }
button, a, input, textarea { font: inherit; }
a { color: inherit; text-decoration: none; }
.block { display: block; }
.inline-flex { display: inline-flex; }
.flex { display: flex; }
.grid { display: grid; grid-template-columns: minmax(0, 1fr); }
.grid-cols-1 { grid-template-columns: minmax(0, 1fr); }
.grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.grid-rows-2 { grid-template-rows: repeat(2, minmax(0, 1fr)); }
.flex-col { flex-direction: column; }
.flex-wrap { flex-wrap: wrap; }
.flex-1 { flex: 1 1 0%; }
.flex-grow { flex-grow: 1; }
.flex-shrink-0, .shrink-0 { flex-shrink: 0; }
.items-center { align-items: center; }
.items-start { align-items: flex-start; }
.items-end { align-items: flex-end; }
.items-baseline { align-items: baseline; }
.justify-between { justify-content: space-between; }
.justify-center { justify-content: center; }
.justify-end { justify-content: flex-end; }
.justify-start { justify-content: flex-start; }
.self-start { align-self: flex-start; }
.min-w-0 { min-width: 0; }
.min-h-screen { min-height: 100vh; }
.max-w-full { max-width: 100%; }
.max-w-md { max-width: 28rem; }
.max-w-4xl { max-width: 56rem; }
.max-w-7xl { max-width: 80rem; }
.max-w-\[1400px\] { max-width: 1400px; }
.max-w-\[1600px\] { max-width: 1600px; }
.w-full { width: 100%; }
.w-1\.5 { width: 0.375rem; }
.w-2\.5 { width: 0.625rem; }
.w-3\.5 { width: 0.875rem; }
.w-4 { width: 1rem; }
.w-5 { width: 1.25rem; }
.w-16 { width: 4rem; }
.w-px { width: 1px; }
.h-1\.5 { height: 0.375rem; }
.h-2\.5 { height: 0.625rem; }
.h-3\.5 { height: 0.875rem; }
.h-4 { height: 1rem; }
.h-5 { height: 1.25rem; }
.h-8 { height: 2rem; }
.h-16 { height: 4rem; }
.h-52 { height: 13rem; }
.h-full { height: 100%; }
.h-px { height: 1px; }
.mx-auto { margin-left: auto; margin-right: auto; }
.my-2 { margin-top: 0.5rem; margin-bottom: 0.5rem; }
.mt-0\.5 { margin-top: 0.125rem; }
.mt-1 { margin-top: 0.25rem; }
.mt-1\.5 { margin-top: 0.375rem; }
.mt-2 { margin-top: 0.5rem; }
.mt-3 { margin-top: 0.75rem; }
.mt-4 { margin-top: 1rem; }
.mt-auto { margin-top: auto; }
.mb-0 { margin-bottom: 0; }
.mb-0\.5 { margin-bottom: 0.125rem; }
.mb-1 { margin-bottom: 0.25rem; }
.mb-1\.5 { margin-bottom: 0.375rem; }
.mb-2 { margin-bottom: 0.5rem; }
.mb-3 { margin-bottom: 0.75rem; }
.mb-4 { margin-bottom: 1rem; }
.mb-5 { margin-bottom: 1.25rem; }
.mb-6 { margin-bottom: 1.5rem; }
.mb-8 { margin-bottom: 2rem; }
.mb-9 { margin-bottom: 2.25rem; }
.p-2\.5 { padding: 0.625rem; }
.p-3 { padding: 0.75rem; }
.p-3\.5 { padding: 0.875rem; }
.p-4 { padding: 1rem; }
.p-5 { padding: 1.25rem; }
.px-1\.5 { padding-left: 0.375rem; padding-right: 0.375rem; }
.px-2 { padding-left: 0.5rem; padding-right: 0.5rem; }
.px-2\.5 { padding-left: 0.625rem; padding-right: 0.625rem; }
.px-3 { padding-left: 0.75rem; padding-right: 0.75rem; }
.px-3\.5 { padding-left: 0.875rem; padding-right: 0.875rem; }
.px-4 { padding-left: 1rem; padding-right: 1rem; }
.px-5 { padding-left: 1.25rem; padding-right: 1.25rem; }
.px-6 { padding-left: 1.5rem; padding-right: 1.5rem; }
.py-0\.5 { padding-top: 0.125rem; padding-bottom: 0.125rem; }
.py-1 { padding-top: 0.25rem; padding-bottom: 0.25rem; }
.py-1\.5 { padding-top: 0.375rem; padding-bottom: 0.375rem; }
.py-2 { padding-top: 0.5rem; padding-bottom: 0.5rem; }
.py-3 { padding-top: 0.75rem; padding-bottom: 0.75rem; }
.py-4 { padding-top: 1rem; padding-bottom: 1rem; }
.pt-1 { padding-top: 0.25rem; }
.pt-4 { padding-top: 1rem; }
.pt-5 { padding-top: 1.25rem; }
.pt-12 { padding-top: 3rem; }
.pb-0 { padding-bottom: 0; }
.pb-5 { padding-bottom: 1.25rem; }
.pb-6 { padding-bottom: 1.5rem; }
.pb-8 { padding-bottom: 2rem; }
.pb-9 { padding-bottom: 2.25rem; }
.gap-1 { gap: 0.25rem; }
.gap-1\.5 { gap: 0.375rem; }
.gap-2 { gap: 0.5rem; }
.gap-3 { gap: 0.75rem; }
.gap-4 { gap: 1rem; }
.space-y-1 > * + * { margin-top: 0.25rem; }
.space-y-4 > * + * { margin-top: 1rem; }
.rounded-md { border-radius: 0.375rem; }
.rounded-lg { border-radius: 0.5rem; }
.rounded-xl { border-radius: 0.75rem; }
.rounded-2xl { border-radius: 1rem; }
.rounded-full { border-radius: 9999px; }
.border { border-width: 1px; border-style: solid; border-color: #e5e7eb; }
.border-t { border-top-width: 1px; border-top-style: solid; border-top-color: #e5e7eb; }
.border-y { border-top-width: 1px; border-bottom-width: 1px; border-style: solid; border-color: #e5e7eb; }
.border-t-4 { border-top-width: 4px; border-top-style: solid; }
.border-gray-100 { border-color: #f3f4f6; }
.border-gray-200 { border-color: #e5e7eb; }
.border-gray-300 { border-color: #d1d5db; }
.border-gray-800 { border-color: #1f2937; }
.border-blue-100 { border-color: #dbeafe; }
.border-blue-200 { border-color: #bfdbfe; }
.border-emerald-200 { border-color: #a7f3d0; }
.border-amber-200 { border-color: #fde68a; }
.border-rose-200 { border-color: #fecdd3; }
.border-red-300 { border-color: #fca5a5; }
.border-purple-200 { border-color: #e9d5ff; }
.border-t-indigo-600 { border-top-color: #4f46e5; }
.border-t-purple-500 { border-top-color: #a855f7; }
.border-t-blue-500 { border-top-color: #3b82f6; }
.border-t-emerald-500 { border-top-color: #10b981; }
.border-t-gray-800 { border-top-color: #1f2937; }
.bg-white { background-color: #ffffff; }
.bg-gray-50 { background-color: #f9fafb; }
.bg-gray-100 { background-color: #f3f4f6; }
.bg-gray-900 { background-color: #111827; }
.bg-blue-50 { background-color: #eff6ff; }
.bg-blue-600 { background-color: #2563eb; }
.bg-emerald-50 { background-color: #ecfdf5; }
.bg-amber-50 { background-color: #fffbeb; }
.bg-amber-500 { background-color: #f59e0b; }
.bg-rose-50 { background-color: #fff1f2; }
.text-white { color: #ffffff; }
.text-gray-400 { color: #9ca3af; }
.text-gray-500 { color: #6b7280; }
.text-gray-600 { color: #4b5563; }
.text-gray-700 { color: #374151; }
.text-gray-800 { color: #1f2937; }
.text-gray-900 { color: #111827; }
.text-blue-600 { color: #2563eb; }
.text-blue-700 { color: #1d4ed8; }
.text-blue-800 { color: #1e40af; }
.text-blue-900 { color: #1e3a8a; }
.text-emerald-700 { color: #047857; }
.text-emerald-800 { color: #065f46; }
.text-amber-700 { color: #b45309; }
.text-amber-800 { color: #92400e; }
.text-rose-700 { color: #be123c; }
.text-rose-800 { color: #9f1239; }
.text-red-600 { color: #dc2626; }
.text-red-800 { color: #991b1b; }
.text-green-600 { color: #16a34a; }
.text-indigo-600 { color: #4f46e5; }
.text-indigo-900 { color: #312e81; }
.text-sky-600 { color: #0284c7; }
.text-xs { font-size: 0.75rem; line-height: 1rem; }
.text-sm { font-size: 0.875rem; line-height: 1.25rem; }
.text-base { font-size: 1rem; line-height: 1.5rem; }
.text-lg { font-size: 1.125rem; line-height: 1.75rem; }
.text-xl { font-size: 1.25rem; line-height: 1.75rem; }
.text-2xl { font-size: 1.5rem; line-height: 2rem; }
.text-3xl { font-size: 1.875rem; line-height: 2.25rem; }
.text-\[9px\] { font-size: 9px; line-height: 1.3; }
.text-\[10px\] { font-size: 10px; line-height: 1.35; }
.text-\[11px\] { font-size: 11px; line-height: 1.4; }
.font-medium { font-weight: 500; }
.font-semibold { font-weight: 600; }
.font-bold { font-weight: 700; }
.font-black { font-weight: 900; }
.uppercase { text-transform: uppercase; }
.tracking-tight { letter-spacing: -0.025em; }
.tracking-wide { letter-spacing: 0.025em; }
.tracking-wider { letter-spacing: 0.05em; }
.tracking-widest { letter-spacing: 0.1em; }
.leading-tight { line-height: 1.25; }
.leading-relaxed { line-height: 1.625; }
.text-center { text-align: center; }
.text-left { text-align: left; }
.text-right { text-align: right; }
.truncate { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.whitespace-nowrap { white-space: nowrap; }
.overflow-hidden { overflow: hidden; }
.relative { position: relative; }
.absolute { position: absolute; }
.fixed { position: fixed; }
.inset-0 { inset: 0; }
.z-0 { z-index: 0; }
.z-10 { z-index: 10; }
.z-20 { z-index: 20; }
.opacity-0 { opacity: 0; }
.opacity-30 { opacity: 0.3; }
.opacity-100 { opacity: 1; }
.pointer-events-none { pointer-events: none; }
.shadow-sm { box-shadow: 0 1px 2px 0 rgb(0 0 0 / 0.05); }
.cursor-pointer { cursor: pointer; }
.focus-visible\:outline:focus-visible { outline-style: solid; }
.focus-visible\:outline-2:focus-visible { outline-width: 2px; }
.focus-visible\:outline-offset-2:focus-visible { outline-offset: 2px; }
.focus-visible\:outline-blue-500:focus-visible { outline-color: #3b82f6; }
.focus-visible\:outline-red-600:focus-visible { outline-color: #dc2626; }
details:not([open]) .group-open\:inline { display: none; }
details[open] .group-open\:hidden { display: none; }
details[open] .group-open\:inline { display: inline; }
@media (min-width: 640px) {
    .sm\:grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .sm\:flex-row { flex-direction: row; }
    .sm\:flex-nowrap { flex-wrap: nowrap; }
    .sm\:items-end { align-items: flex-end; }
    .sm\:justify-between { justify-content: space-between; }
    .sm\:text-5xl { font-size: 3rem; line-height: 1; }
}
@media (min-width: 768px) {
    .md\:grid-cols-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
    .md\:flex-row { flex-direction: row; }
    .md\:px-6 { padding-left: 1.5rem; padding-right: 1.5rem; }
}
@media (min-width: 1024px) {
    .lg\:grid-cols-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .lg\:grid-cols-5 { grid-template-columns: repeat(5, minmax(0, 1fr)); }
    .lg\:flex-row { flex-direction: row; }
    .lg\:items-start { align-items: flex-start; }
    .lg\:px-6 { padding-left: 1.5rem; padding-right: 1.5rem; }
}
@media (min-width: 1280px) {
    .xl\:grid-cols-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
    .xl\:grid-cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
    .xl\:grid-cols-6 { grid-template-columns: repeat(6, minmax(0, 1fr)); }
    .xl\:flex-row { flex-direction: row; }
    .xl\:items-start { align-items: flex-start; }
    .xl\:p-4 { padding: 1rem; }
    .xl\:p-5 { padding: 1.25rem; }
}
"""

TEST_PLOTLY_STUB_JS = r"""
window.Plotly = {
    newPlot(target, data, layout) {
        const el = typeof target === 'string' ? document.getElementById(target) : target;
        if (!el) return Promise.resolve();
        const rect = el.getBoundingClientRect();
        const width = Math.max(200, Math.round(rect.width || el.clientWidth || 320));
        const height = Math.max(150, Math.round(rect.height || el.clientHeight || 240));
        const traces = Array.isArray(data) ? data : [];
        const paths = traces.map((trace, idx) => {
            const ys = (trace.y || []).map(Number).filter(Number.isFinite);
            if (!ys.length) return '';
            const minY = Math.min(...ys);
            const maxY = Math.max(...ys);
            const span = maxY - minY || 1;
            const coords = ys.map((y, i) => {
                const px = Math.round((i / Math.max(1, ys.length - 1)) * (width - 24) + 12);
                const py = Math.round(height - 20 - ((y - minY) / span) * (height - 40));
                return `${px},${py}`;
            });
            const color = (trace.line && trace.line.color) || (idx === 0 ? '#2563eb' : '#10b981');
            return `<polyline fill="none" stroke="${color}" stroke-width="2" points="${coords.join(' ')}"/>`;
        }).join('');
        el.innerHTML = `<div class="js-plotly-plot" style="width:100%;height:${height}px"><svg class="main-svg" viewBox="0 0 ${width} ${height}" width="100%" height="${height}" role="img" aria-label="Synthetic chart">${paths}</svg></div>`;
        return Promise.resolve(el);
    },
    purge(target) {
        const el = typeof target === 'string' ? document.getElementById(target) : target;
        if (el) el.innerHTML = '';
    }
};
"""


class QuietHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


class ReusableThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def start_local_server() -> tuple[ReusableThreadingHTTPServer, str]:
    handler = functools.partial(QuietHTTPRequestHandler, directory=str(REPO_ROOT))
    server = ReusableThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{port}"


def load_fixtures() -> dict[str, Any]:
    with FIXTURES_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def iso_offset(minutes_delta: int = 0, days_delta: int = 0) -> str:
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    target = now + dt.timedelta(minutes=minutes_delta, days=days_delta)
    return target.isoformat().replace("+00:00", "Z")


def build_scenario_responses(fixtures: dict[str, Any], mode: str) -> dict[str, Any]:
    base = fixtures["datasets"]
    fresh_live_ts = iso_offset(minutes_delta=-5)
    fresh_snap_ts = iso_offset(minutes_delta=-15)
    cached_ttl_ts = iso_offset(minutes_delta=-25)
    stale_ts = iso_offset(days_delta=-3)

    snap_key_by_dataset = {
        "jobs": "pillar-jobs",
        "rates": "pillar-rates",
        "gdp": "pillar-gdp",
        "fx": "pillar-fx",
        "sig": "quant-signals",
        "cal": "calendar-timeline",
        "yieldCurveData": "pillar-yield-curve",
        "commData": "pillar-commodities",
    }

    if mode == "fresh":
        snapshots = []
        live = {}
        for ds_key, snap_key in snap_key_by_dataset.items():
            payload = copy.deepcopy(base[ds_key])
            snapshots.append({
                "snapshot_key": snap_key,
                "payload": copy.deepcopy(payload),
                "generated_at": fresh_snap_ts,
                "ttl_seconds": 3600,
                "source_status": "fresh",
                "updated_at": fresh_snap_ts,
            })
            payload["generated_at"] = fresh_live_ts
            live[snap_key] = {"status": 200, "body": payload}
        ai_payload = copy.deepcopy(base["macro_ai"])
        ai_payload["generated_at"] = fresh_live_ts
        return {
            "snapshots": {"status": 200, "body": snapshots},
            "ai_snapshot": {
                "status": 200,
                "body": [{
                    "snapshot_key": "macro-ai",
                    "payload": copy.deepcopy(base["macro_ai"]),
                    "generated_at": fresh_snap_ts,
                    "ttl_seconds": 86400,
                    "updated_at": fresh_snap_ts,
                }],
            },
            "live": live,
            "ai_live": {"status": 200, "body": ai_payload},
        }

    if mode == "stale":
        snapshots = []
        live = {}
        for ds_key, snap_key in snap_key_by_dataset.items():
            payload = copy.deepcopy(base[ds_key])
            snapshots.append({
                "snapshot_key": snap_key,
                "payload": copy.deepcopy(payload),
                "generated_at": stale_ts,
                "ttl_seconds": 3600,
                "source_status": "stale",
                "updated_at": stale_ts,
            })
            payload["generated_at"] = stale_ts
            payload["ttl_seconds"] = 3600
            live[snap_key] = {"status": 200, "body": payload}
        ai_payload = copy.deepcopy(base["macro_ai"])
        ai_payload["generated_at"] = stale_ts
        ai_payload["ttl_seconds"] = 3600
        return {
            "snapshots": {"status": 200, "body": snapshots},
            "ai_snapshot": {
                "status": 200,
                "body": [{
                    "snapshot_key": "macro-ai",
                    "payload": copy.deepcopy(base["macro_ai"]),
                    "generated_at": stale_ts,
                    "ttl_seconds": 3600,
                    "source_status": "stale",
                    "updated_at": stale_ts,
                }],
            },
            "live": live,
            "ai_live": {"status": 200, "body": ai_payload},
        }

    if mode == "mixed":
        # Fresh: jobs (minus US_Wages -> unavailable), fx, sig (with Sahm_Rule stale & Taylor_Rule N/A -> unavailable)
        # Cached: yieldCurveData (live 503 -> falls back to 25m-old snapshot within 3600s TTL)
        # Stale: rates (live 503 -> falls back to 3d-old snapshot), commData (live 503 -> stale=true snapshot)
        # Unknown: gdp (live 200 with NO timestamp), macro-ai (live 200 with future timestamp 2099-01-01)
        # Unavailable: cal (live 503 & no snapshot)
        jobs_live = copy.deepcopy(base["jobs"])
        jobs_live["US_Wages"] = []
        jobs_live["generated_at"] = fresh_live_ts

        fx_live = copy.deepcopy(base["fx"])
        fx_live["generated_at"] = fresh_live_ts

        sig_live = copy.deepcopy(base["sig"])
        sig_live["generated_at"] = fresh_live_ts
        sig_live["Sahm_Rule"]["updated_at"] = stale_ts
        sig_live["Taylor_Rule"] = {"actual_rate": "N/A", "policy_bias": "Unavailable"}

        gdp_live = copy.deepcopy(base["gdp"])  # deliberately timeless

        ai_live = copy.deepcopy(base["macro_ai"])
        ai_live["generated_at"] = fixtures["timestamps"]["future_iso"]  # future -> rejected -> unknown

        snapshots = [
            {
                "snapshot_key": "pillar-rates",
                "payload": copy.deepcopy(base["rates"]),
                "generated_at": stale_ts,
                "ttl_seconds": 3600,
                "source_status": "stale",
                "updated_at": stale_ts,
            },
            {
                "snapshot_key": "pillar-yield-curve",
                "payload": copy.deepcopy(base["yieldCurveData"]),
                "generated_at": cached_ttl_ts,
                "ttl_seconds": 3600,
                "source_status": "ok",
                "updated_at": cached_ttl_ts,
            },
            {
                "snapshot_key": "pillar-commodities",
                "payload": {**copy.deepcopy(base["commData"]), "stale": True},
                "generated_at": stale_ts,
                "ttl_seconds": 3600,
                "source_status": "stale",
                "updated_at": stale_ts,
            },
        ]

        return {
            "snapshots": {"status": 200, "body": snapshots},
            "ai_snapshot": {"status": 200, "body": []},
            "live": {
                "pillar-jobs": {"status": 200, "body": jobs_live},
                "pillar-fx": {"status": 200, "body": fx_live},
                "quant-signals": {"status": 200, "body": sig_live},
                "pillar-gdp": {"status": 200, "body": gdp_live},
                "pillar-rates": {"status": 503, "body": {"detail": "Service unavailable"}},
                "pillar-yield-curve": {"status": 503, "body": {"detail": "Service unavailable"}},
                "pillar-commodities": {"status": 503, "body": {"detail": "Service unavailable"}},
                "calendar-timeline": {"status": 503, "body": {"detail": "Service unavailable"}},
            },
            "ai_live": {"status": 200, "body": ai_live},
        }

    if mode == "timeless_unknown":
        live = {}
        for ds_key, snap_key in snap_key_by_dataset.items():
            payload = copy.deepcopy(base[ds_key])
            # Explicitly test invalid/corrupt/future timestamp variants on two payloads
            if snap_key == "pillar-jobs":
                payload["generated_at"] = fixtures["timestamps"]["invalid_calendar_iso"]
            elif snap_key == "pillar-rates":
                payload["updated_at"] = fixtures["timestamps"]["invalid_text"]
            elif snap_key == "pillar-fx":
                payload["as_of"] = fixtures["timestamps"]["future_iso"]
            live[snap_key] = {"status": 200, "body": payload}
        return {
            "snapshots": {"status": 200, "body": []},
            "ai_snapshot": {"status": 200, "body": []},
            "live": live,
            "ai_live": {"status": 200, "body": copy.deepcopy(base["macro_ai"])},
        }

    if mode == "unavailable":
        live = {
            snap_key: {"status": 503, "body": {"detail": "Service unavailable"}}
            for snap_key in snap_key_by_dataset.values()
        }
        return {
            "snapshots": {"status": 200, "body": []},
            "ai_snapshot": {"status": 200, "body": []},
            "live": live,
            "ai_live": {"status": 503, "body": {"detail": "AI unavailable"}},
        }

    raise ValueError(f"Unknown scenario mode: {mode}")


def make_route_handler(
    state_ref: dict[str, Any],
    network_log: dict[str, list[str]],
    abort_cdns: bool = False,
):
    cors_headers = {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "*",
    }

    def fulfill_json(route: Route, body: Any, status: int = 200) -> None:
        route.fulfill(
            status=status,
            content_type="application/json",
            headers=cors_headers,
            body=json.dumps(body),
        )

    def handle_route(route: Route) -> None:
        url = route.request.url
        parsed = urllib.parse.urlparse(url)
        host = parsed.hostname or ""

        if host in ALLOWED_LOCAL_HOSTS:
            route.continue_()
            return

        if host in CDN_HOSTS:
            if abort_cdns:
                network_log["aborted_cdns"].append(url)
                route.abort()
                return
            network_log["mocked_cdns"].append(url)
            if host == "cdn.tailwindcss.com":
                route.fulfill(status=200, content_type="text/css", body="")
                return
            if host == "cdn.plot.ly":
                route.fulfill(status=200, content_type="application/javascript", body=TEST_PLOTLY_STUB_JS)
                return
            route.fulfill(status=200, content_type="application/javascript", body="")
            return

        if host in MOCKED_BACKEND_HOSTS and route.request.method == "OPTIONS":
            network_log["mocked_requests"].append(url)
            route.fulfill(status=204, headers=cors_headers, body="")
            return

        scenario = state_ref["scenario"]

        if host == "gqqftksplktxfrilltsx.supabase.co":
            network_log["mocked_requests"].append(url)
            qs = urllib.parse.parse_qs(parsed.query)
            if qs.get("snapshot_key") == ["eq.macro-ai"]:
                resp = scenario["ai_snapshot"]
                fulfill_json(route, resp["body"], resp["status"])
            else:
                resp = scenario["snapshots"]
                fulfill_json(route, resp["body"], resp["status"])
            return

        if host == "sethimacro.sethiway.com":
            network_log["mocked_requests"].append(url)
            endpoint = parsed.path.removeprefix("/api/").strip("/")
            if endpoint == "macro-ai":
                resp = scenario["ai_live"]
                fulfill_json(route, resp["body"], resp["status"])
                return
            resp = scenario["live"].get(endpoint, {"status": 404, "body": {"detail": "Not mocked"}})
            fulfill_json(route, resp["body"], resp["status"])
            return

        if host in {"sethistock-api.onrender.com", "api.web3forms.com"}:
            network_log["mocked_requests"].append(url)
            fulfill_json(route, {"ok": True}, 200)
            return

        network_log["blocked_external"].append(url)
        route.abort()

    return handle_route


def inject_test_tailwind_style(page: Page) -> None:
    page.add_style_tag(content=TEST_TAILWIND_CSS)


def inspect_layout_metrics(page: Page) -> dict[str, Any]:
    return page.evaluate(
        """() => {
            const docOverflow = document.documentElement.scrollWidth - window.innerWidth;
            const header = document.querySelector('.site-header');
            const hRect = header ? header.getBoundingClientRect() : null;
            const statusChip = document.getElementById('macro-data-status');
            const statusRect = statusChip ? statusChip.getBoundingClientRect() : null;
            const banner = document.getElementById('macro-availability-banner');
            const loader = document.getElementById('global-loader');
            const loaderVisible = Boolean(loader && getComputedStyle(loader).display !== 'none' && Number(getComputedStyle(loader).opacity) > 0.05);
            const dashContent = document.getElementById('macro-dashboard-content');
            const dashOpacity = dashContent ? getComputedStyle(dashContent).opacity : null;

            const freshnessBadges = [...document.querySelectorAll('.macro-freshness-badge')];
            const outOfViewportBadges = [];
            for (const badge of freshnessBadges) {
                if (badge.closest('details:not([open])')) continue;
                const r = badge.getBoundingClientRect();
                if (r.width === 0 || r.height === 0) continue;
                if (r.left < -1 || r.right > window.innerWidth + 1) {
                    outOfViewportBadges.push({
                        id: badge.parentElement?.id || null,
                        text: (badge.textContent || '').trim(),
                        left: r.left,
                        right: r.right,
                        innerWidth: window.innerWidth
                    });
                }
            }

            return {
                innerWidth: window.innerWidth,
                scrollWidth: document.documentElement.scrollWidth,
                docOverflow,
                headerTop: hRect ? Math.round(hRect.top) : null,
                headerBottom: hRect ? Math.round(hRect.bottom) : null,
                statusText: (statusChip?.textContent || '').trim(),
                statusState: statusChip?.dataset.freshnessState || null,
                statusTimestamp: statusChip?.dataset.timestamp || null,
                statusWithinViewport: Boolean(statusRect && statusRect.left >= 0 && statusRect.right <= window.innerWidth),
                bannerVisible: Boolean(banner && !banner.hidden && getComputedStyle(banner).display !== 'none'),
                loaderVisible,
                dashOpacity,
                badgeCount: freshnessBadges.length,
                outOfViewportBadges
            };
        }"""
    )


def collect_badge_states(page: Page) -> dict[str, Any]:
    return page.evaluate(
        """() => {
            const ids = [
                'kpi-risk-freshness', 'kpi-sahm-freshness', 'kpi-spread-freshness',
                'kpi-fed-freshness', 'kpi-dxy-freshness',
                'ai-executive-freshness', 'ai-jobs-freshness', 'ai-inflation-freshness',
                'ai-gdp-freshness', 'ai-fx-freshness', 'ai-commodities-freshness',
                'calendar-freshness', 'macro-intelligence-freshness', 'regime-freshness',
                'momentum-freshness', 'pillar-jobs-freshness', 'pillar-rates-freshness',
                'pillar-gdp-freshness', 'pillar-fx-freshness', 'pillar-commodities-freshness',
                'cross-asset-pulse-freshness',
                'chart-unemp-freshness', 'chart-wages-freshness', 'chart-jolts-freshness',
                'chart-nfp-freshness', 'chart-cb-rates-freshness', 'chart-spreads-freshness',
                'chart-inflation-freshness', 'chart-real-yields-freshness',
                'chart-term-structure-freshness', 'chart-yield-spread-freshness',
                'chart-gdp-freshness', 'chart-indpro-freshness', 'chart-retail-freshness',
                'chart-sentiment-freshness', 'chart-dxy-freshness', 'chart-gbp-freshness',
                'chart-eur-freshness', 'chart-jpy-freshness', 'chart-oil-freshness',
                'chart-gold-freshness', 'chart-credit-freshness'
            ];
            const states = {};
            for (const id of ids) {
                const el = document.getElementById(id);
                states[id] = el ? {
                    state: el.dataset.freshnessState || null,
                    timestamp: el.dataset.timestamp || null,
                    text: (el.textContent || '').trim()
                } : null;
            }
            const pulseCards = [...document.querySelectorAll('#cross-asset-pulse-grid > div')].map(card => ({
                text: (card.textContent || '').trim(),
                state: card.querySelector('[data-freshness-state]')?.dataset.freshnessState || null
            }));
            const momentumCards = [...document.querySelectorAll('#regime-components > div')].map(card => ({
                text: (card.textContent || '').trim(),
                state: card.querySelector('[data-freshness-state]')?.dataset.freshnessState || null
            }));
            return { states, pulseCards, momentumCards };
        }"""
    )


def verify_preserved_units(page: Page) -> None:
    checks = page.evaluate(
        """() => {
            const txt = (id) => (document.getElementById(id)?.textContent || '').trim();
            return {
                riskVal: txt('kpi-risk-val'),
                sahmVal: txt('kpi-sahm-val'),
                spreadVal: txt('kpi-spread-val'),
                fedVal: txt('kpi-fed-val'),
                dxyVal: txt('kpi-dxy-val'),
                joltsStrip: txt('chart-jolts-metric-strip'),
                nfpStrip: txt('chart-nfp-metric-strip'),
                wagesStrip: txt('chart-wages-metric-strip'),
                spreadsStrip: txt('chart-spreads-metric-strip'),
                gdpStrip: txt('chart-gdp-metric-strip'),
                oilStrip: txt('chart-oil-metric-strip'),
                goldStrip: txt('chart-gold-metric-strip'),
                creditStrip: txt('chart-credit-metric-strip'),
                unempNote: txt('unemp-freshness'),
                svgCount: document.querySelectorAll('svg.main-svg').length
            };
        }"""
    )
    assert checks["riskVal"] == "38", checks
    assert checks["sahmVal"] == "0.23%", checks
    assert checks["spreadVal"] == "0.35%", checks
    assert checks["fedVal"] == "4.25%", checks
    assert checks["dxyVal"] == "124.6", checks
    assert "7.52m" in checks["joltsStrip"] and "% · 3M" in checks["joltsStrip"], checks
    assert "185k" in checks["nfpStrip"], checks
    assert "4.05%" in checks["wagesStrip"] and "pp · 3M" in checks["wagesStrip"], checks
    assert "4.20%" in checks["spreadsStrip"] and "bp · 1M" in checks["spreadsStrip"], checks
    assert "2.45%" in checks["gdpStrip"] and "pp · 1Q" in checks["gdpStrip"], checks
    assert "$71.4" in checks["oilStrip"], checks
    assert "$2645" in checks["goldStrip"], checks
    assert "3.18%" in checks["creditStrip"] and "-12bp · 1M" in checks["creditStrip"], checks
    assert "Aligned comparison window" in checks["unempNote"] and "US: Nov 2026" in checks["unempNote"], checks
    assert checks["svgCount"] == 21, f"Expected 21 rendered chart SVGs, got {checks['svgCount']}"


def run_browser_scenario(
    playwright_instance,
    base_url: str,
    fixtures: dict[str, Any],
    name: str,
    mode: str,
    width: int,
    height: int,
    screenshot_dir: pathlib.Path | None,
    abort_cdns: bool = False,
) -> dict[str, Any]:
    network_log: dict[str, list[str]] = {
        "mocked_requests": [],
        "mocked_cdns": [],
        "aborted_cdns": [],
        "blocked_external": [],
    }
    state_ref = {"scenario": build_scenario_responses(fixtures, mode)}

    browser = playwright_instance.chromium.launch(headless=True)
    context = browser.new_context(viewport={"width": width, "height": height})
    context.route("**/*", make_route_handler(state_ref, network_log, abort_cdns=abort_cdns))
    page = context.new_page()

    console_errors: list[str] = []
    page_errors: list[str] = []
    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
    page.on("pageerror", lambda err: page_errors.append(str(err)))

    page.goto(f"{base_url}/sethimacro.html", wait_until="domcontentloaded")
    if not abort_cdns:
        inject_test_tailwind_style(page)

    # Wait for dashboard unlock and macro fetch settlement
    page.wait_for_function(
        """() => {
            const chip = document.getElementById('macro-data-status');
            const ai = document.getElementById('ai-executive-freshness');
            const loader = document.getElementById('global-loader');
            const loaderDone = !loader || getComputedStyle(loader).display === 'none' || Number(getComputedStyle(loader).opacity) < 0.1;
            const statusDone = chip && chip.dataset.freshnessState && chip.dataset.freshnessState !== 'refreshing';
            const aiDone = ai && ai.dataset.freshnessState && ai.dataset.freshnessState !== 'refreshing';
            return Boolean(loaderDone && statusDone && aiDone);
        }""",
        timeout=15000,
    )
    page.wait_for_timeout(150)

    # Keyboard interaction check on Cross-Asset Pulse summary (and AI Read more on mixed)
    pulse_summary = page.locator("#cross-asset-pulse > summary")
    pulse_summary.scroll_into_view_if_needed()
    pulse_summary.focus()
    page.keyboard.press("Enter")
    assert page.locator("#cross-asset-pulse").evaluate("el => el.open") is True, "Cross-Asset Pulse failed to open via keyboard Enter"

    if mode == "mixed":
        read_more = page.locator("button[aria-controls='ai-jobs']")
        read_more.scroll_into_view_if_needed()
        read_more.focus()
        page.keyboard.press("Enter")
        assert read_more.get_attribute("aria-expanded") == "true", "AI Read more failed to expand via keyboard Enter"

    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(80)

    metrics = inspect_layout_metrics(page)
    badges = collect_badge_states(page)

    assert not network_log["blocked_external"], f"Unexpected external requests: {network_log['blocked_external']}"
    assert not page_errors, f"Page errors in {name}: {page_errors}"
    unexpected_console_errors = [
        err for err in console_errors
        if not (
            (mode in {"mixed", "unavailable"} and "503 (Service Unavailable)" in err)
            or (abort_cdns and ("ERR_FAILED" in err or "Failed to load resource" in err))
        )
    ]
    assert not unexpected_console_errors, f"Console errors in {name}: {unexpected_console_errors}"

    assert metrics["dashOpacity"] == "1", f"Dashboard stayed dimmed: {metrics}"
    assert not metrics["loaderVisible"], f"Global loader stayed visible: {metrics}"
    if abort_cdns:
        assert metrics["headerTop"] in range(0, 9), f"Header unexpectedly offset in missing-CDN fallback: {metrics}"
        assert not metrics["outOfViewportBadges"], f"Badges overflow viewport in missing-CDN fallback: {metrics['outOfViewportBadges']}"
    else:
        assert metrics["headerTop"] == 0, f"Sticky header not at top: {metrics}"
        if width >= 390:
            assert metrics["docOverflow"] <= 0, f"Horizontal overflow at {width}px ({metrics['docOverflow']}px): {metrics}"
            assert not metrics["outOfViewportBadges"], f"Badges overflow viewport at {width}px: {metrics['outOfViewportBadges']}"

    if mode == "fresh":
        assert metrics["statusState"] == "fresh", metrics
        assert "Fresh ·" in metrics["statusText"] and "UTC" in metrics["statusText"], metrics
        assert not metrics["bannerVisible"], metrics
        verify_preserved_units(page)
        for bid, info in badges["states"].items():
            assert info and info["state"] == "fresh", f"Expected fresh on {bid}, got {info}"
            assert "UTC" in info["text"], f"Expected timestamp on {bid}, got {info}"
        assert len(badges["pulseCards"]) == 6
        assert all(c["state"] == "fresh" for c in badges["pulseCards"]), badges["pulseCards"]
        assert all(c["state"] == "fresh" for c in badges["momentumCards"]), badges["momentumCards"]

    elif mode == "stale":
        assert metrics["statusState"] == "stale", metrics
        assert "Stale ·" in metrics["statusText"] and "3d ago" in metrics["statusText"], metrics
        assert "Fresh" not in metrics["statusText"] and "Live" not in metrics["statusText"], metrics
        assert not metrics["bannerVisible"], metrics
        verify_preserved_units(page)
        for bid, info in badges["states"].items():
            assert info and info["state"] == "stale", f"Expected stale on {bid}, got {info}"
        assert all(c["state"] == "stale" for c in badges["pulseCards"]), badges["pulseCards"]

    elif mode == "mixed":
        assert metrics["statusState"] == "mixed", metrics
        assert "Mixed freshness" in metrics["statusText"], metrics
        assert metrics["bannerVisible"] is True, metrics
        s = badges["states"]
        assert s["kpi-sahm-freshness"]["state"] == "stale", s["kpi-sahm-freshness"]
        assert s["kpi-fed-freshness"]["state"] == "unavailable", s["kpi-fed-freshness"]
        assert s["kpi-spread-freshness"]["state"] == "fresh", s["kpi-spread-freshness"]
        assert s["chart-wages-freshness"]["state"] == "unavailable", s["chart-wages-freshness"]
        assert s["chart-unemp-freshness"]["state"] == "fresh", s["chart-unemp-freshness"]
        assert s["pillar-jobs-freshness"]["state"] == "mixed", s["pillar-jobs-freshness"]
        assert s["pillar-rates-freshness"]["state"] == "mixed", s["pillar-rates-freshness"]
        assert s["chart-cb-rates-freshness"]["state"] == "stale", s["chart-cb-rates-freshness"]
        assert s["chart-term-structure-freshness"]["state"] == "cached", s["chart-term-structure-freshness"]
        assert s["pillar-gdp-freshness"]["state"] == "unknown", s["pillar-gdp-freshness"]
        assert s["pillar-fx-freshness"]["state"] == "fresh", s["pillar-fx-freshness"]
        assert s["pillar-commodities-freshness"]["state"] == "stale", s["pillar-commodities-freshness"]
        assert s["cross-asset-pulse-freshness"]["state"] == "mixed", s["cross-asset-pulse-freshness"]
        assert s["macro-intelligence-freshness"]["state"] == "mixed", s["macro-intelligence-freshness"]
        assert s["calendar-freshness"]["state"] == "unavailable", s["calendar-freshness"]
        assert s["ai-executive-freshness"]["state"] == "unknown", s["ai-executive-freshness"]
        assert "Freshness unknown" in s["ai-executive-freshness"]["text"], s["ai-executive-freshness"]
        if abort_cdns:
            assert "library unavailable" in (page.locator("#chart-unemp").text_content() or ""), "Expected Plotly fallback text when CDN aborted"

    elif mode == "timeless_unknown":
        assert metrics["statusState"] == "unknown", metrics
        assert "Freshness unknown" in metrics["statusText"], metrics
        assert "Fresh ·" not in metrics["statusText"] and "Live" not in metrics["statusText"], metrics
        assert not metrics["bannerVisible"], metrics
        verify_preserved_units(page)
        for bid, info in badges["states"].items():
            assert info and info["state"] == "unknown", f"Expected unknown on {bid}, got {info}"
            assert "Freshness unknown" in info["text"], f"Claimed freshness unexpectedly on {bid}: {info}"

    elif mode == "unavailable":
        assert metrics["statusState"] == "unavailable", metrics
        assert metrics["bannerVisible"] is True, metrics
        for bid, info in badges["states"].items():
            assert info and info["state"] == "unavailable", f"Expected unavailable on {bid}, got {info}"
        ai_spinners = page.locator("#ai-jobs .animate-spin, #ai-executive .animate-spin").count()
        assert ai_spinners == 0, "AI loading spinners stayed active when unavailable"

        if screenshot_dir is not None:
            page.screenshot(path=str(screenshot_dir / f"{name}_before_retry.png"), full_page=False)

        # Switch mocked routes to fresh and activate Retry via keyboard
        state_ref["scenario"] = build_scenario_responses(fixtures, "fresh")
        retry_btn = page.locator("#macro-retry-btn")
        retry_btn.focus()
        page.keyboard.press("Enter")

        page.wait_for_function(
            """() => {
                const chip = document.getElementById('macro-data-status');
                const banner = document.getElementById('macro-availability-banner');
                return chip && chip.dataset.freshnessState === 'fresh' && banner && banner.hidden;
            }""",
            timeout=15000,
        )
        page.wait_for_timeout(120)
        verify_preserved_units(page)
        metrics = inspect_layout_metrics(page)
        assert metrics["statusState"] == "fresh", metrics
        assert not metrics["bannerVisible"], metrics

    if screenshot_dir is not None:
        page.screenshot(path=str(screenshot_dir / f"{name}.png"), full_page=False)
        if name in {"fresh_1440", "mixed_1440", "mixed_390"}:
            page.locator("#job-market").scroll_into_view_if_needed()
            page.wait_for_timeout(80)
            page.screenshot(path=str(screenshot_dir / f"{name}_jobs.png"), full_page=False)
            page.locator("#cross-asset-pulse").scroll_into_view_if_needed()
            page.wait_for_timeout(80)
            page.screenshot(path=str(screenshot_dir / f"{name}_pulse.png"), full_page=False)

    context.close()
    browser.close()

    return {
        "scenario": name,
        "mode": mode,
        "viewport": f"{width}x{height}",
        "status": "PASS",
        "metrics": metrics,
        "mocked_requests": len(network_log["mocked_requests"]),
        "blocked_external": len(network_log["blocked_external"]),
        "page_errors": len(page_errors),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run SW-08 SethiMacro freshness browser tests.")
    parser.add_argument("--screenshot-dir", type=pathlib.Path, default=None)
    parser.add_argument("--json-out", type=pathlib.Path, default=None)
    args = parser.parse_args()

    if args.screenshot_dir is not None:
        args.screenshot_dir.mkdir(parents=True, exist_ok=True)

    fixtures = load_fixtures()
    server, base_url = start_local_server()

    matrix = [
        ("fresh_390", "fresh", 390, 844, False),
        ("fresh_1440", "fresh", 1440, 900, False),
        ("stale_390", "stale", 390, 844, False),
        ("stale_1440", "stale", 1440, 900, False),
        ("mixed_320", "mixed", 320, 844, False),
        ("mixed_390", "mixed", 390, 844, False),
        ("mixed_1440", "mixed", 1440, 900, False),
        ("timeless_unknown_390", "timeless_unknown", 390, 844, False),
        ("timeless_unknown_1440", "timeless_unknown", 1440, 900, False),
        ("unavailable_retry_390", "unavailable", 390, 844, False),
        ("unavailable_retry_1440", "unavailable", 1440, 900, False),
        ("missing_cdn_fallback_390", "mixed", 390, 844, True),
    ]

    results = []
    try:
        with sync_playwright() as p:
            for name, mode, width, height, abort_cdns in matrix:
                res = run_browser_scenario(
                    p, base_url, fixtures, name, mode, width, height, args.screenshot_dir, abort_cdns=abort_cdns
                )
                results.append(res)
                print(
                    f"[PASS] {name} ({width}x{height}): status={res['metrics']['statusState']}, "
                    f"overflow={res['metrics']['docOverflow']}px, mocked={res['mocked_requests']}"
                )
    finally:
        server.shutdown()
        server.server_close()

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(results, indent=2), encoding="utf-8")

    print(f"SW-08 Playwright verification passed ({len(results)} / {len(matrix)} scenarios).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
