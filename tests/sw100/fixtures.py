"""Synthetic deterministic fixtures for SW-100 private admin dashboard benchmarks."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

TICKERS = [
    "MSFT", "AAPL", "NVDA", "GOOGL", "AMZN", "META", "TSLA", "BRK.B",
    "JPM", "V", "UNH", "XOM", "LLY", "AVGO", "COST", "MA",
    "HD", "PG", "MRK", "ABBV", "ADBE", "CRM", "NFLX", "ORCL",
    "AZN.L", "SHEL.L", "HSBA.L", "ULVR.L", "BP.L", "RIO.L",
]
PROJECTS = ["SethiStock", "SethiMacro", "SethiPortfolio", "SethiQuant", "SethiGames"]
ACTIONS = ["search", "quote", "analyse", "compare", "rebalance"]
STATUSES = ["full", "full", "full", "partial", "error"]


def build_owner_metrics(signup_count: int) -> dict:
    base_ts = datetime(2026, 12, 30, 12, 0, 0, tzinfo=timezone.utc)
    signups = []
    for i in range(signup_count):
        status = "verified" if i % 4 != 0 else "pending"
        signups.append({
            "email": f"member-{i + 1:04d}@synthetic.example.test",
            "status": status,
            "created_at": (base_ts - timedelta(minutes=i * 17)).isoformat(),
        })
    return {
        "verified_members": 1240 + signup_count,
        "active_members": 412 + (signup_count // 3),
        "recorded_browsers": 5890 + signup_count * 2,
        "recent_signups": signups,
    }


def build_telemetry_payload(row_count: int) -> dict:
    base_ts = datetime(2026, 12, 30, 14, 30, 0, tzinfo=timezone.utc)

    recent_stock_loads = []
    for i in range(row_count):
        ticker = TICKERS[i % len(TICKERS)]
        cache_hit = (i % 3) != 0
        snapshot_hit = (i % 2) == 0
        server_state = "warm" if (i % 5) != 0 else "cold"
        quote_ms = 120 + (i % 9) * 45
        full_ms = quote_ms + 340 + (i % 13) * 80
        backend_ms = 90 + (i % 7) * 35
        recent_stock_loads.append({
            "created_at": (base_ts - timedelta(seconds=i * 42)).isoformat(),
            "ticker": ticker,
            "snapshot_hit": snapshot_hit,
            "snapshot_ms": 28 + (i % 5) * 9 if snapshot_hit else None,
            "quote_ms": quote_ms,
            "full_ms": full_ms,
            "backend_ms": backend_ms,
            "server_state": server_state,
            "server_wake_ms": 1850 + (i % 4) * 320 if server_state == "cold" else 14 + (i % 5) * 4,
            "cache_hit": cache_hit,
            "status": STATUSES[i % len(STATUSES)],
        })

    ticker_load_count = min(row_count, len(TICKERS) * max(1, row_count // 25))
    ticker_loads = []
    for i in range(ticker_load_count):
        base_ticker = TICKERS[i % len(TICKERS)]
        suffix = "" if i < len(TICKERS) else f"-{i // len(TICKERS)}"
        ticker_loads.append({
            "ticker": f"{base_ticker}{suffix}",
            "loads": 15 + (i % 40),
            "avg_quote_ms": 140 + (i % 11) * 22,
            "avg_full_ms": 620 + (i % 15) * 55,
        })

    top_tickers = [
        {"ticker": row["ticker"], "count": 400 - (i % 100) * 3}
        for i, row in enumerate(ticker_loads[: max(10, min(row_count, 200))])
    ]

    recent_logs = []
    for i in range(row_count):
        recent_logs.append({
            "created_at": (base_ts - timedelta(seconds=i * 29)).isoformat(),
            "project": PROJECTS[i % len(PROJECTS)],
            "action": ACTIONS[i % len(ACTIONS)],
            "ticker": TICKERS[i % len(TICKERS)] if (i % 4) != 3 else None,
        })

    markowitz_logs = []
    for i in range(row_count):
        t1 = TICKERS[i % len(TICKERS)]
        t2 = TICKERS[(i + 1) % len(TICKERS)]
        t3 = TICKERS[(i + 2) % len(TICKERS)]
        t4 = TICKERS[(i + 3) % len(TICKERS)]
        markowitz_logs.append({
            "timestamp": (base_ts - timedelta(seconds=i * 53)).isoformat(),
            "searched_assets": f"{t1}, {t2}, {t3}, {t4}",
            "max_sharpe_ratio": f"{1.15 + (i % 9) * 0.08:.2f}",
            "expected_return": f"{9.2 + (i % 7) * 0.7:.1f}",
            "volatility": f"{11.4 + (i % 6) * 0.8:.1f}",
            "optimal_weights": {t1: 34, t2: 28, t3: 22, t4: 16},
        })

    return {
        "total_events": 14820 + row_count * 2,
        "load_performance": {
            "samples": row_count,
            "avg_quote_ms": 265,
            "avg_full_ms": 842,
            "p95_full_ms": 1910,
            "timeout_rate_pct": 1.4,
            "avg_cold_full_ms": 2140,
            "avg_cached_full_ms": 412,
            "avg_server_wake_ms": 1420,
            "server_cold_rate_pct": 18.5,
            "avg_snapshot_ms": 41,
            "snapshot_hit_rate_pct": 52.0,
        },
        "recent_stock_loads": recent_stock_loads,
        "ticker_loads": ticker_loads,
        "top_tickers": top_tickers,
        "project_breakdown": {
            "SethiStock": 5400,
            "SethiMacro": 3100,
            "SethiPortfolio": 2850,
            "SethiQuant": 2120,
        },
        "recent_logs": recent_logs,
        "markowitz_logs": markowitz_logs,
    }
