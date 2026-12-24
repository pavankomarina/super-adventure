#!/usr/bin/env python3
"""Daily market & macro data updater for the Super Adventure Portfolio Dashboard.

Sources (all free, zero API keys required):
  - Yahoo Finance (yfinance primary + v8 chart API fallback) for indices, FX, commodities, equities
  - FRED public CSV endpoints for credit spreads (HY/IG OAS), Treasury yields, curves, real yields, Fed assets
  - CNN Fear & Greed JSON endpoint (with transparent Macro Composite Proxy fallback)

Outputs:
  - data/market_data.json       (REST / fetch friendly snapshot)
  - data/market_data.js         (window.MARKET_DATA wrapper so index.html works via file:// too)
  - data/history/daily_log.jsonl (append-only daily macro/regime log, deduplicated by date)
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import requests
except ImportError:
    requests = None  # Pure math/helpers remain importable for unit tests without network deps

try:
    import yfinance as yf
except ImportError:
    yf = None  # Gracefully fall back to Yahoo v8 chart endpoint

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"
DATA_DIR = ROOT / "data"
HISTORY_DIR = DATA_DIR / "history"
MACRO_CONFIG_PATH = CONFIG_DIR / "macro_config.json"
WATCHLIST_PATH = CONFIG_DIR / "watchlist.json"
AI_THESIS_PATH = CONFIG_DIR / "ai_thesis.json"
OUTPUT_JSON_PATH = DATA_DIR / "market_data.json"
OUTPUT_JS_PATH = DATA_DIR / "market_data.js"
DAILY_LOG_PATH = HISTORY_DIR / "daily_log.jsonl"

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json,text/plain,*/*",
    "Accept-Language": "en-US,en;q=0.9",
}

if requests is not None:
    SESSION = requests.Session()
    SESSION.headers.update(BROWSER_HEADERS)
else:
    SESSION = None


def safe_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    if math.isnan(num) or math.isinf(num):
        return None
    return num


def round_opt(val: Optional[float], digits: int = 2) -> Optional[float]:
    if val is None:
        return None
    return round(val, digits)


def pct_change(current: Optional[float], previous: Optional[float]) -> Optional[float]:
    if current is None or previous is None or previous == 0:
        return None
    return round(((current - previous) / abs(previous)) * 100.0, 2)


def clamp(val: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, val))


def deduplicate_and_sort_series(
    rows: List[Tuple[str, float, float, float]]
) -> List[Tuple[str, float, float, float]]:
    """Deduplicate by YYYY-MM-DD (keep latest positive close) and sort ascending."""
    by_date: Dict[str, Tuple[str, float, float, float]] = {}
    for dt, c, h, l in rows:
        if c is None or c <= 0 or math.isnan(c) or math.isinf(c):
            continue
        high_clean = h if (h is not None and h > 0 and h >= c) else c
        low_clean = l if (l is not None and l > 0 and l <= c) else c
        by_date[dt] = (dt, c, high_clean, low_clean)
    return [by_date[d] for d in sorted(by_date.keys())]


def compute_dividend_yield_pct(info: Dict[str, Any], price: Optional[float]) -> Optional[float]:
    """Deterministically compute dividend yield % without yfinance version ambiguity.

    Prefer dividendRate / price (always accurate), then trailingAnnualDividendYield (decimal).
    """
    div_rate = safe_float(info.get("dividendRate"))
    if div_rate is not None and div_rate >= 0 and price and price > 0:
        pct = (div_rate / price) * 100.0
        if 0.0 <= pct <= 25.0:
            return round(pct, 2)

    trailing_dec = safe_float(info.get("trailingAnnualDividendYield"))
    if trailing_dec is not None and 0.0 <= trailing_dec <= 0.25:
        return round(trailing_dec * 100.0, 2)

    return None


def is_date_stale(as_of: Optional[str], max_days: int = 8) -> bool:
    if not as_of:
        return True
    try:
        dt = datetime.strptime(as_of[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
        age = (datetime.now(timezone.utc) - dt).days
        return age > max_days
    except ValueError:
        return True


def atomic_write_text(path: Path, content: str) -> None:
    """Write file atomically so partial/corrupted outputs never replace valid snapshots."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(content, encoding="utf-8")
    os.replace(tmp_path, path)


def load_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    try:
        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception as exc:
        print(f"[WARN] Failed reading {path}: {exc}")
        return default


def downsample_series(points: List[Tuple[str, float]], max_points: int = 65) -> List[Dict[str, Any]]:
    if not points:
        return []
    if len(points) <= max_points:
        return [{"date": d, "value": round(v, 4)} for d, v in points]
    step = (len(points) - 1) / float(max_points - 1)
    indices = sorted(set(round(i * step) for i in range(max_points)))
    if indices[-1] != len(points) - 1:
        indices.append(len(points) - 1)
    return [{"date": points[i][0], "value": round(points[i][1], 4)} for i in indices]


def fetch_yahoo_v8_series(symbol: str, range_str: str = "max", interval: str = "1d") -> List[Tuple[str, float, float, float]]:
    """Return list of (date_str, close, high, low) using Yahoo Finance v8 chart API."""
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
    params = {"range": range_str, "interval": interval, "includePrePost": "false"}
    for attempt in range(3):
        try:
            resp = SESSION.get(url, params=params, timeout=20)
            if resp.status_code == 429:
                time.sleep(2.0 * (attempt + 1))
                continue
            resp.raise_for_status()
            payload = resp.json()
            result = payload.get("chart", {}).get("result")
            if not result:
                return []
            r0 = result[0]
            timestamps = r0.get("timestamp") or []
            quote = (r0.get("indicators", {}).get("quote") or [{}])[0]
            closes = quote.get("close") or []
            highs = quote.get("high") or []
            lows = quote.get("low") or []
            out: List[Tuple[str, float, float, float]] = []
            for idx, ts in enumerate(timestamps):
                c = safe_float(closes[idx] if idx < len(closes) else None)
                if c is None:
                    continue
                h = safe_float(highs[idx] if idx < len(highs) else c) or c
                l = safe_float(lows[idx] if idx < len(lows) else c) or c
                dt = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
                out.append((dt, c, h, l))
            return deduplicate_and_sort_series(out)
        except Exception as exc:
            if attempt == 2:
                print(f"[WARN] Yahoo v8 failed for {symbol} ({range_str}): {exc}")
            time.sleep(1.0 * (attempt + 1))
    return []


def fetch_symbol_bundle(symbol: str, full_history: bool = False, include_info: bool = False) -> Dict[str, Any]:
    """Fetch price history and optional fundamentals via yfinance, falling back to v8 chart API."""
    series: List[Tuple[str, float, float, float]] = []
    info: Dict[str, Any] = {}

    if yf is not None:
        period = "max" if full_history else "2y"
        for attempt in range(2):
            try:
                ticker = yf.Ticker(symbol)
                hist = ticker.history(period=period, interval="1d", auto_adjust=False)
                if hist is not None and not hist.empty:
                    for idx, row in hist.iterrows():
                        c = safe_float(row.get("Close"))
                        if c is None:
                            continue
                        h = safe_float(row.get("High")) or c
                        l = safe_float(row.get("Low")) or c
                        dt = idx.strftime("%Y-%m-%d")
                        series.append((dt, c, h, l))
                if include_info:
                    try:
                        raw_info = ticker.info or {}
                        if isinstance(raw_info, dict):
                            info = raw_info
                    except Exception as exc:
                        print(f"[WARN] yfinance .info failed for {symbol}: {exc}")
                if series:
                    break
            except Exception as exc:
                if attempt == 1:
                    print(f"[WARN] yfinance history failed for {symbol}: {exc}")
                time.sleep(0.8)

    if not series:
        v8_range = "max" if full_history else "2y"
        series = fetch_yahoo_v8_series(symbol, range_str=v8_range, interval="1d")
    else:
        series = deduplicate_and_sort_series(series)

    return {"series": series, "info": info}


def price_on_or_before(series: List[Tuple[str, float, float, float]], target_date: str) -> Optional[float]:
    val: Optional[float] = None
    for dt, c, _, _ in series:
        if dt <= target_date:
            val = c
        else:
            break
    return val


def compute_price_metrics(series: List[Tuple[str, float, float, float]]) -> Dict[str, Any]:
    if not series:
        return {}
    last_dt, last_close, _, _ = series[-1]
    prev_close = series[-2][1] if len(series) >= 2 else last_close
    last_date_obj = datetime.strptime(last_dt, "%Y-%m-%d")

    # Calendar-based lookbacks (robust across US/CA holidays)
    def ret_days(days: int) -> Optional[float]:
        cutoff = (last_date_obj - timedelta(days=days)).strftime("%Y-%m-%d")
        base = price_on_or_before(series, cutoff)
        return pct_change(last_close, base)

    # YTD baseline: last close of previous calendar year
    prev_year_end = f"{last_date_obj.year - 1}-12-31"
    ytd_base = price_on_or_before(series, prev_year_end) or series[0][1]

    # 52-week window (approx 365 calendar days)
    cutoff_52w = (last_date_obj - timedelta(days=365)).strftime("%Y-%m-%d")
    window_52w = [row for row in series if row[0] >= cutoff_52w] or series[-252:]
    high_52w_row = max(window_52w, key=lambda r: r[2])
    low_52w_row = min(window_52w, key=lambda r: r[3])

    high_52w = high_52w_row[2]
    low_52w = low_52w_row[3]
    range_52w = high_52w - low_52w
    pos_52w = ((last_close - low_52w) / range_52w * 100.0) if range_52w > 0 else 50.0

    # All-time (within fetched history)
    ath_row = max(series, key=lambda r: r[2])
    atl_row = min(series, key=lambda r: r[3])

    # Moving averages
    closes = [r[1] for r in series]
    sma_50 = sum(closes[-50:]) / 50.0 if len(closes) >= 50 else None
    sma_125 = sum(closes[-125:]) / 125.0 if len(closes) >= 125 else None
    sma_200 = sum(closes[-200:]) / 200.0 if len(closes) >= 200 else None

    if sma_50 and sma_200:
        if last_close > sma_50 and sma_50 > sma_200:
            trend = "Strong Uptrend"
        elif last_close > sma_200 and last_close <= sma_50:
            trend = "Pullback in Uptrend"
        elif last_close <= sma_200 and last_close > sma_50:
            trend = "Recovery Attempt"
        else:
            trend = "Downtrend"
    elif sma_50:
        trend = "Above 50D MA" if last_close > sma_50 else "Below 50D MA"
    else:
        trend = "Insufficient History"

    # 1Y sparkline (last 365 days)
    spark_1y = downsample_series([(r[0], r[1]) for r in window_52w], max_points=65)

    return {
        "as_of": last_dt,
        "price": round(last_close, 2),
        "prev_close": round(prev_close, 2),
        "change_1d_pct": pct_change(last_close, prev_close),
        "change_1w_pct": ret_days(7),
        "change_1m_pct": ret_days(30),
        "change_3m_pct": ret_days(91),
        "change_6m_pct": ret_days(182),
        "change_1y_pct": ret_days(365),
        "ytd_pct": pct_change(last_close, ytd_base),
        "high_52w": round(high_52w, 2),
        "high_52w_date": high_52w_row[0],
        "low_52w": round(low_52w, 2),
        "low_52w_date": low_52w_row[0],
        "pct_from_52w_high": pct_change(last_close, high_52w),
        "range_52w_pos": round(clamp(pos_52w), 1),
        "ath": round(ath_row[2], 2),
        "ath_date": ath_row[0],
        "pct_from_ath": pct_change(last_close, ath_row[2]),
        "atl": round(atl_row[3], 2),
        "atl_date": atl_row[0],
        "history_start": series[0][0],
        "sma_50": round_opt(sma_50, 2),
        "sma_125": round_opt(sma_125, 2),
        "sma_200": round_opt(sma_200, 2),
        "vs_200d_pct": pct_change(last_close, sma_200),
        "trend": trend,
        "sparkline": spark_1y,
    }


def fetch_fred_series(series_id: str, scale: float = 1.0, lookback_days: int = 800) -> Optional[Dict[str, Any]]:
    """Fetch public FRED series via CSV endpoint (no API key required)."""
    url = "https://fred.stlouisfed.org/graph/fredgraph.csv"
    start_date = (datetime.now(timezone.utc) - timedelta(days=lookback_days)).strftime("%Y-%m-%d")
    params = {"id": series_id, "cosd": start_date}
    fred_headers = {
        "User-Agent": "super-adventure-market-dashboard/1.0",
        "Accept": "text/csv,text/plain,*/*",
    }
    for attempt in range(3):
        try:
            resp = SESSION.get(url, params=params, headers=fred_headers, timeout=35)
            resp.raise_for_status()
            body = resp.text.lstrip("\ufeff")
            if body.lstrip().startswith("<!") or "<html" in body[:200].lower():
                raise ValueError(f"Unexpected HTML response from FRED ({resp.status_code}): {body[:120]!r}")
            rows: List[Tuple[str, float]] = []
            reader = csv.reader(io.StringIO(body))
            header = next(reader, None)
            if not header:
                return None
            for row in reader:
                if len(row) < 2:
                    continue
                dt, raw_val = row[0].strip(), row[1].strip()
                if not raw_val or raw_val == ".":
                    continue
                val = safe_float(raw_val)
                if val is None:
                    continue
                rows.append((dt, val * scale))
            if not rows:
                return None

            # Deduplicate FRED rows by date & sort ascending
            by_date: Dict[str, float] = {}
            for dt, v in rows:
                by_date[dt] = v
            rows = [(d, by_date[d]) for d in sorted(by_date.keys())]

            last_dt, last_val = rows[-1]
            prev_val = rows[-2][1] if len(rows) >= 2 else last_val
            last_obj = datetime.strptime(last_dt, "%Y-%m-%d")

            def val_days_ago(days: int) -> Optional[float]:
                cutoff = (last_obj - timedelta(days=days)).strftime("%Y-%m-%d")
                candidate = None
                for dt, v in rows:
                    if dt <= cutoff:
                        candidate = v
                    else:
                        break
                return candidate

            val_1m = val_days_ago(30)
            val_3m = val_days_ago(91)
            val_1y = val_days_ago(365)

            cutoff_1y = (last_obj - timedelta(days=365)).strftime("%Y-%m-%d")
            window_1y = [r for r in rows if r[0] >= cutoff_1y] or rows
            high_1y = max(r[1] for r in window_1y)
            low_1y = min(r[1] for r in window_1y)

            return {
                "series_id": series_id,
                "as_of": last_dt,
                "value": round(last_val, 3),
                "prev_value": round(prev_val, 3),
                "delta_1d": round(last_val - prev_val, 3),
                "delta_1m": round(last_val - val_1m, 3) if val_1m is not None else None,
                "delta_3m": round(last_val - val_3m, 3) if val_3m is not None else None,
                "delta_1y": round(last_val - val_1y, 3) if val_1y is not None else None,
                "high_1y": round(high_1y, 3),
                "low_1y": round(low_1y, 3),
                "source": "FRED",
                "stale": False,
                "sparkline": downsample_series(window_1y, max_points=65),
            }
        except Exception as exc:
            if attempt == 2:
                print(f"[WARN] FRED failed for {series_id}: {exc}")
            time.sleep(1.0 * (attempt + 1))
    return None


def rating_from_score(score: float) -> str:
    if score < 25:
        return "Extreme Fear"
    if score < 45:
        return "Fear"
    if score < 55:
        return "Neutral"
    if score < 75:
        return "Greed"
    return "Extreme Greed"


def fetch_cnn_fear_greed() -> Optional[Dict[str, Any]]:
    url = "https://production.dataviz.cnn.io/index/fearandgreed/graphdata"
    headers = dict(BROWSER_HEADERS)
    headers["Referer"] = "https://www.cnn.com/markets/fear-and-greed"
    for attempt in range(2):
        try:
            resp = SESSION.get(url, headers=headers, timeout=15)
            resp.raise_for_status()
            payload = resp.json()
            fg = payload.get("fear_and_greed") or {}
            score = safe_float(fg.get("score"))
            if score is None:
                return None
            hist_raw = payload.get("fear_and_greed_historical", {}).get("data") or []
            hist_points: List[Tuple[str, float]] = []
            for item in hist_raw[-260:]:
                ts_ms = safe_float(item.get("x"))
                y = safe_float(item.get("y"))
                if ts_ms is not None and y is not None:
                    dt = datetime.fromtimestamp(ts_ms / 1000.0, tz=timezone.utc).strftime("%Y-%m-%d")
                    hist_points.append((dt, y))
            return {
                "score": round(score, 1),
                "rating": (fg.get("rating") or rating_from_score(score)).title(),
                "previous_close": round_opt(safe_float(fg.get("previous_close")), 1),
                "previous_1_week": round_opt(safe_float(fg.get("previous_1_week")), 1),
                "previous_1_month": round_opt(safe_float(fg.get("previous_1_month")), 1),
                "previous_1_year": round_opt(safe_float(fg.get("previous_1_year")), 1),
                "as_of": fg.get("timestamp", datetime.now(timezone.utc).isoformat())[:10],
                "source": "CNN Fear & Greed",
                "is_proxy": False,
                "sparkline": downsample_series(hist_points, max_points=65),
            }
        except Exception as exc:
            if attempt == 1:
                print(f"[INFO] CNN Fear & Greed unavailable ({exc}); will compute composite proxy.")
            time.sleep(1.0)
    return None


def compute_composite_fear_greed(
    vix: Optional[float],
    hy_oas: Optional[float],
    spy_metrics: Dict[str, Any],
    breadth_1m_pct: Optional[float],
    hyg_ief_1m_pct: Optional[float],
) -> Dict[str, Any]:
    """Transparent 0-100 market sentiment proxy when CNN endpoint is unreachable."""
    components: List[Dict[str, Any]] = []

    if vix is not None:
        # VIX 12 -> 90 (greed), VIX 20 -> 50 (neutral), VIX 35 -> 5 (extreme fear)
        vix_score = clamp(100.0 - (vix - 10.0) * 3.8)
        components.append({"name": "Volatility (VIX)", "score": round(vix_score, 1), "reading": f"{vix:.2f}"})

    if hy_oas is not None:
        # HY OAS 2.8% -> 90, 4.0% -> 52, 6.5% -> 8
        hy_score = clamp(100.0 - (hy_oas - 2.6) * 24.0)
        components.append({"name": "Credit Spread (HY OAS)", "score": round(hy_score, 1), "reading": f"{hy_oas:.2f}%"})
    elif hyg_ief_1m_pct is not None:
        proxy_score = clamp(50.0 + hyg_ief_1m_pct * 10.0)
        components.append({"name": "Credit Appetite (HYG/IEF 1M)", "score": round(proxy_score, 1), "reading": f"{hyg_ief_1m_pct:+.2f}%"})

    sma125 = spy_metrics.get("sma_125")
    spy_price = spy_metrics.get("price")
    if sma125 and spy_price:
        dev_pct = (spy_price - sma125) / sma125 * 100.0
        mom_score = clamp(50.0 + dev_pct * 5.0)
        components.append({"name": "S&P 500 vs 125D MA", "score": round(mom_score, 1), "reading": f"{dev_pct:+.2f}%"})

    if breadth_1m_pct is not None:
        br_score = clamp(50.0 + breadth_1m_pct * 8.0)
        components.append({"name": "Breadth (RSP/SPY 1M)", "score": round(br_score, 1), "reading": f"{breadth_1m_pct:+.2f}%"})

    if components:
        avg_score = round(sum(c["score"] for c in components) / len(components), 1)
    else:
        avg_score = 50.0

    return {
        "score": avg_score,
        "rating": rating_from_score(avg_score),
        "previous_close": None,
        "previous_1_week": None,
        "previous_1_month": None,
        "previous_1_year": None,
        "as_of": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "source": "Macro Composite Proxy",
        "is_proxy": True,
        "components": components,
        "sparkline": [],
    }


def compute_ratio_series(
    num_series: List[Tuple[str, float, float, float]],
    den_series: List[Tuple[str, float, float, float]],
    multiplier: float = 1.0,
) -> Optional[Dict[str, Any]]:
    if not num_series or not den_series:
        return None
    den_map = {dt: c for dt, c, _, _ in den_series if c and c != 0}
    aligned: List[Tuple[str, float]] = []
    for dt, c, _, _ in num_series:
        d = den_map.get(dt)
        if d:
            aligned.append((dt, (c / d) * multiplier))
    if not aligned:
        return None
    last_dt, last_val = aligned[-1]
    last_obj = datetime.strptime(last_dt, "%Y-%m-%d")

    def pct_ago(days: int) -> Optional[float]:
        cutoff = (last_obj - timedelta(days=days)).strftime("%Y-%m-%d")
        base = None
        for dt, v in aligned:
            if dt <= cutoff:
                base = v
            else:
                break
        return pct_change(last_val, base)

    cutoff_1y = (last_obj - timedelta(days=365)).strftime("%Y-%m-%d")
    win = [r for r in aligned if r[0] >= cutoff_1y] or aligned
    return {
        "as_of": last_dt,
        "value": round(last_val, 3),
        "change_1m_pct": pct_ago(30),
        "change_3m_pct": pct_ago(91),
        "change_1y_pct": pct_ago(365),
        "sparkline": downsample_series(win, max_points=65),
    }


def compute_macro_regime(
    indices_map: Dict[str, Dict[str, Any]],
    fred_map: Dict[str, Dict[str, Any]],
    macro_map: Dict[str, Dict[str, Any]],
    ratios: Dict[str, Any],
    fear_greed: Dict[str, Any],
    thresholds: Dict[str, Any],
) -> Dict[str, Any]:
    """Institutional-style 0-100 macro regime score for capital allocation decisions."""
    signals: List[Dict[str, Any]] = []
    weights_total = 0.0
    score_sum = 0.0

    def add_signal(name: str, weight: float, sig_score: float, status: str, reading: str, takeaway: str) -> None:
        nonlocal weights_total, score_sum
        sc = clamp(sig_score)
        weights_total += weight
        score_sum += sc * weight
        signals.append({
            "name": name,
            "score": round(sc, 1),
            "status": status,
            "reading": reading,
            "takeaway": takeaway,
        })

    # 1. Credit Spreads (highest weight — smart money warning)
    hy_oas = (fred_map.get("hy_oas") or {}).get("value")
    hyg_ief_3m = (ratios.get("credit_hyg_ief") or {}).get("change_3m_pct")
    if hy_oas is not None:
        if hy_oas < thresholds.get("hy_oas_benign", 3.5):
            sc, st, tk = 85, "bullish", "Credit markets calm — no systemic distress."
        elif hy_oas < thresholds.get("hy_oas_caution", 4.5):
            sc, st, tk = 58, "neutral", "Slightly wider — watch for acceleration."
        elif hy_oas < thresholds.get("hy_oas_crisis", 6.0):
            sc, st, tk = 30, "warning", "Credit stress rising — protect capital & favor quality."
        else:
            sc, st, tk = 10, "danger", "Crisis spreads — high recession risk / eventual generational buy."
        add_signal("Credit Spreads (HY OAS)", 25, sc, st, f"{hy_oas:.2f}%", tk)
    elif hyg_ief_3m is not None:
        if hyg_ief_3m >= 0.5:
            sc, st, tk = 80, "bullish", "HYG/IEF rising — credit risk appetite healthy (Yahoo proxy)."
        elif hyg_ief_3m >= -2.0:
            sc, st, tk = 58, "neutral", "HYG/IEF stable — no acute credit stress (Yahoo proxy)."
        elif hyg_ief_3m >= -5.0:
            sc, st, tk = 32, "warning", "HYG/IEF weakening — watch high-yield credit (Yahoo proxy)."
        else:
            sc, st, tk = 14, "danger", "HYG/IEF dropping sharply — credit stress warning."
        add_signal("Credit Proxy (HYG/IEF 3M)", 25, sc, st, f"{hyg_ief_3m:+.2f}%", tk)

    # 2. Equity Primary Trend (S&P 500 vs 200D MA)
    spx = indices_map.get("sp500") or {}
    vs_200 = spx.get("vs_200d_pct")
    if vs_200 is not None:
        if vs_200 > 5:
            sc, st, tk = 86, "bullish", "Strong uptrend above 200D MA — stay invested in leaders."
        elif vs_200 > 0:
            sc, st, tk = 68, "bullish", "Constructive trend above 200D MA."
        elif vs_200 > -5:
            sc, st, tk = 40, "warning", "Testing 200D MA — tighten risk & avoid low-quality beta."
        else:
            sc, st, tk = 18, "danger", "Primary downtrend — preserve dry powder for turn confirmation."
        add_signal("S&P 500 Trend (vs 200D)", 20, sc, st, f"{vs_200:+.1f}%", tk)

    # 3. Volatility Regime (VIX)
    vix = (macro_map.get("vix") or {}).get("price")
    if vix is not None:
        if vix < thresholds.get("vix_calm", 15):
            sc, st, tk = 78, "bullish", "Low volatility — trend-friendly (guard against complacency)."
        elif vix < thresholds.get("vix_elevated", 22):
            sc, st, tk = 58, "neutral", "Normal volatility — standard position sizing."
        elif vix < thresholds.get("vix_stress", 30):
            sc, st, tk = 34, "warning", "Elevated hedging — stagger entries patiently."
        else:
            sc, st, tk = 16, "danger", "Panic regime — great hunting ground only if credit stabilizes."
        add_signal("Volatility (VIX)", 15, sc, st, f"{vix:.1f}", tk)

    # 4. Yield Curve (10Y-2Y)
    t10y2y = (fred_map.get("t10y2y") or {}).get("value")
    if t10y2y is not None:
        if t10y2y >= 0.4:
            sc, st, tk = 75, "bullish", "Normal positive slope — banks & credit creation supported."
        elif t10y2y >= 0.0:
            sc, st, tk = 55, "neutral", "Flat-to-positive curve — watch labor & credit follow-through."
        else:
            sc, st, tk = 30, "warning", "Inverted curve — tighter monetary conditions & late-cycle risk."
        add_signal("Yield Curve (10Y-2Y)", 12, sc, st, f"{t10y2y:+.2f}%", tk)

    # 5. Real Cost of Capital (10Y TIPS)
    real10 = (fred_map.get("real10y") or {}).get("value")
    if real10 is not None:
        if real10 < 1.2:
            sc, st, tk = 82, "bullish", "Accommodative real yields — tailwind for growth multiples."
        elif real10 < thresholds.get("real_yield_tight", 2.0):
            sc, st, tk = 60, "neutral", "Balanced real rate — focus on earnings growth & FCF yield."
        else:
            sc, st, tk = 34, "warning", "Tight real yields — high-multiple story stocks face headwinds."
        add_signal("10Y Real Yield (TIPS)", 13, sc, st, f"{real10:.2f}%", tk)

    # 6. Market Breadth (RSP/SPY 3M)
    br_3m = (ratios.get("breadth_rsp_spy") or {}).get("change_3m_pct")
    if br_3m is not None:
        if br_3m > 1.5:
            sc, st, tk = 82, "bullish", "Broad participation — healthy institutional accumulation."
        elif br_3m > -2.0:
            sc, st, tk = 60, "neutral", "Balanced breadth."
        else:
            sc, st, tk = 35, "warning", "Narrow mega-cap leadership — fragility risk increases."
        add_signal("Market Breadth (RSP/SPY 3M)", 15, sc, st, f"{br_3m:+.2f}%", tk)

    overall = round(score_sum / weights_total, 1) if weights_total > 0 else 50.0
    fg_score = fear_greed.get("score", 50.0) or 50.0

    if overall >= 70:
        label = "Risk-On Expansion"
        badge_color = "emerald"
        posture = (
            "Stay heavily invested in high-ROIC compounders and leading indices. "
            "Trim only extreme overextensions; add on routine pullbacks toward the 50D MA."
        )
        allocation_hint = "85-95% Equities / 5-15% Dry Powder"
    elif overall >= 52:
        label = "Constructive / Selective"
        badge_color = "sky"
        posture = (
            "Own profitable compounders with pricing power and clean balance sheets. "
            "Be selective on high-multiple speculation; watch credit spreads and real yields."
        )
        allocation_hint = "75-85% Equities / 15-25% T-Bills & Cash"
    elif overall >= 36:
        label = "Late-Cycle Caution"
        badge_color = "amber"
        posture = (
            "Raise your quality bar aggressively. Avoid leverage and weak balance sheets. "
            "Let T-bills pay you while waiting for asymmetric drawdown entries."
        )
        allocation_hint = "60-75% Equities / 25-40% T-Bills & Gold"
    else:
        if fg_score < 28:
            label = "Capitulation / Hunting Zone"
            badge_color = "rose"
            posture = (
                "Macro stress + extreme fear often seed the biggest 100K → 10M wealth jumps. "
                "Deploy dry powder in tranches into best-in-class businesses — wait for credit spreads to stop widening."
            )
            allocation_hint = "Staged Tranche Buying / Quality Focus"
        else:
            label = "Defensive / Risk-Off"
            badge_color = "rose"
            posture = (
                "Capital preservation comes first: avoiding a -50% drawdown saves years of compounding. "
                "Hold Fortress Balance Sheet compounders, cash/T-bills, and hedges."
            )
            allocation_hint = "50-65% Core Quality / 35-50% Cash & Hedges"

    return {
        "score": overall,
        "label": label,
        "color": badge_color,
        "posture": posture,
        "allocation_hint": allocation_hint,
        "signals": signals,
    }


def add_ticker_to_watchlist(symbol: str) -> None:
    import re
    sym = symbol.strip().upper()
    if not sym:
        return
    if not re.match(r"^[A-Z0-9.\-^=]{1,15}$", sym):
        print(f"[WARN] Invalid ticker format '{sym}' — ignored.")
        return
    wl = load_json(WATCHLIST_PATH, {"description": "", "tickers": []})
    existing = {t.get("symbol", "").upper() for t in wl.get("tickers", [])}
    if sym in existing:
        print(f"[INFO] Ticker {sym} already in watchlist.")
        return
    # Verify Yahoo can resolve it before permanently adding
    bundle = fetch_symbol_bundle(sym, full_history=False, include_info=True)
    if not bundle["series"]:
        print(f"[WARN] Could not verify ticker '{sym}' on Yahoo Finance — not added.")
        return
    name = bundle["info"].get("shortName") or bundle["info"].get("longName") or sym
    wl.setdefault("tickers", []).append({
        "symbol": sym,
        "category": "Custom Watchlist",
        "thesis": f"Added via automation ({name})",
    })
    with WATCHLIST_PATH.open("w", encoding="utf-8") as fh:
        json.dump(wl, fh, indent=2)
        fh.write("\n")
    print(f"[OK] Added {sym} ({name}) to {WATCHLIST_PATH}")


def append_daily_log(snapshot: Dict[str, Any]) -> None:
    HISTORY_DIR.mkdir(parents=True, exist_ok=True)
    today = snapshot["updated_at"][:10]
    entry = {
        "date": today,
        "regime_score": snapshot["regime"]["score"],
        "regime_label": snapshot["regime"]["label"],
        "fear_greed": snapshot["fear_greed"]["score"],
        "sp500": (snapshot["indices"].get("sp500") or {}).get("price"),
        "nasdaq100": (snapshot["indices"].get("nasdaq100") or {}).get("price"),
        "tsx": (snapshot["indices"].get("tsx") or {}).get("price"),
        "vix": (snapshot["macro_assets"].get("vix") or {}).get("price"),
        "hy_oas": (snapshot["fred"].get("hy_oas") or {}).get("value"),
        "dgs10y": (snapshot["fred"].get("dgs10y") or {}).get("value"),
        "wti_oil": (snapshot["macro_assets"].get("wti_oil") or {}).get("price"),
        "gold": (snapshot["macro_assets"].get("gold") or {}).get("price"),
        "usdcad": (snapshot["macro_assets"].get("usdcad") or {}).get("price"),
    }
    lines: List[Dict[str, Any]] = []
    if DAILY_LOG_PATH.exists():
        with DAILY_LOG_PATH.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                    if obj.get("date") != today:
                        lines.append(obj)
                except Exception:
                    continue
    lines.append(entry)
    lines = lines[-750:]  # Keep ~3 years of trading days compact
    with DAILY_LOG_PATH.open("w", encoding="utf-8") as fh:
        for obj in lines:
            fh.write(json.dumps(obj) + "\n")


def build_snapshot() -> Dict[str, Any]:
    config = load_json(MACRO_CONFIG_PATH)
    watchlist = load_json(WATCHLIST_PATH, {"tickers": []})
    ai_thesis = load_json(AI_THESIS_PATH, {})
    previous = load_json(OUTPUT_JSON_PATH, {}) or {}
    if previous.get("is_demo_seed"):
        previous = {}

    warnings: List[str] = []
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # 1. Indices (max history for true ATH/ATL)
    indices_out: Dict[str, Any] = {}
    for idx_cfg in config["indices"]:
        idx_id = idx_cfg["id"]
        symbol = idx_cfg["symbol"]
        print(f"[FETCH] Index {idx_id} ({symbol}) ...")
        bundle = fetch_symbol_bundle(symbol, full_history=True, include_info=False)
        metrics = compute_price_metrics(bundle["series"])
        if metrics:
            indices_out[idx_id] = {**idx_cfg, **metrics, "stale": False}
        elif previous.get("indices", {}).get(idx_id):
            prev_item = dict(previous["indices"][idx_id])
            prev_item["stale"] = True
            indices_out[idx_id] = prev_item
            warnings.append(f"Index {symbol} failed; kept cached value from {prev_item.get('as_of')}.")
        else:
            warnings.append(f"Index {symbol} unavailable and no prior cache.")

    # 2. Macro assets (2Y history)
    macro_out: Dict[str, Any] = {}
    macro_series_cache: Dict[str, List[Tuple[str, float, float, float]]] = {}
    for m_cfg in config["macro_assets"]:
        m_id = m_cfg["id"]
        symbol = m_cfg["symbol"]
        print(f"[FETCH] Macro {m_id} ({symbol}) ...")
        bundle = fetch_symbol_bundle(symbol, full_history=False, include_info=False)
        if bundle["series"]:
            macro_series_cache[m_id] = bundle["series"]
            metrics = compute_price_metrics(bundle["series"])
            macro_out[m_id] = {**m_cfg, **metrics, "stale": False}
        elif previous.get("macro_assets", {}).get(m_id):
            prev_item = dict(previous["macro_assets"][m_id])
            prev_item["stale"] = True
            macro_out[m_id] = prev_item
            warnings.append(f"Macro {symbol} failed; kept cached value.")
        else:
            warnings.append(f"Macro {symbol} unavailable.")

    # 3. Derived macro ratios
    ratios: Dict[str, Any] = {}
    cu_au = compute_ratio_series(
        macro_series_cache.get("copper", []), macro_series_cache.get("gold", []), multiplier=1000.0
    )
    if cu_au:
        ratios["copper_gold"] = {
            "name": "Copper / Gold (×1000)",
            "unit": "ratio",
            "analyst_note": "Rising = global industrial growth optimism; falling = defensive slowdown.",
            **cu_au,
        }
    oil_au = compute_ratio_series(
        macro_series_cache.get("wti_oil", []), macro_series_cache.get("gold", []), multiplier=100.0
    )
    if oil_au:
        ratios["oil_gold"] = {
            "name": "WTI / Gold (×100)",
            "unit": "ratio",
            "analyst_note": "Higher = inflation/energy cycle leading; lower = monetary/safe-haven demand.",
            **oil_au,
        }
    breadth = compute_ratio_series(
        macro_series_cache.get("rsp", []), macro_series_cache.get("spy", []), multiplier=1.0
    )
    if breadth:
        ratios["breadth_rsp_spy"] = {
            "name": "Breadth (RSP / SPY)",
            "unit": "ratio",
            "analyst_note": "Rising = broad healthy rally; falling = narrow mega-cap concentration.",
            **breadth,
        }
    hyg_ief = compute_ratio_series(
        macro_series_cache.get("hyg", []), macro_series_cache.get("ief", []), multiplier=1.0
    )
    if hyg_ief:
        ratios["credit_hyg_ief"] = {
            "name": "Credit Proxy (HYG / IEF)",
            "unit": "ratio",
            "analyst_note": "Market-implied junk credit appetite; divergence below S&P warns of selloffs.",
            **hyg_ief,
        }
    vix_term = compute_ratio_series(
        macro_series_cache.get("vix", []), macro_series_cache.get("vix3m", []), multiplier=1.0
    )
    if vix_term:
        ratios["vix_term_structure"] = {
            "name": "VIX / VIX3M",
            "unit": "ratio",
            "analyst_note": "<0.90 contango (calm); >1.00 backwardation (acute institutional panic).",
            **vix_term,
        }
    brent_p = (macro_out.get("brent_oil") or {}).get("price")
    wti_p = (macro_out.get("wti_oil") or {}).get("price")
    if brent_p is not None and wti_p is not None:
        ratios["brent_wti_spread"] = {
            "name": "Brent - WTI Spread",
            "unit": "$/bbl",
            "value": round(brent_p - wti_p, 2),
            "as_of": (macro_out.get("brent_oil") or {}).get("as_of"),
            "analyst_note": "Wide spread signals international supply/geopolitical stress.",
        }

    # 4. FRED series (credit spreads, yields, curves, real yield, liquidity)
    fred_out: Dict[str, Any] = {}
    for f_cfg in config["fred_series"]:
        f_id = f_cfg["id"]
        sid = f_cfg["series_id"]
        print(f"[FETCH] FRED {f_id} ({sid}) ...")
        res = fetch_fred_series(sid, scale=float(f_cfg.get("scale", 1.0)))
        if res:
            fred_out[f_id] = {**f_cfg, **res}
        elif previous.get("fred", {}).get(f_id):
            prev_item = dict(previous["fred"][f_id])
            prev_item["stale"] = True
            fred_out[f_id] = prev_item
            warnings.append(f"FRED {sid} failed; kept cached value.")
        else:
            warnings.append(f"FRED {sid} unavailable.")

    # Yahoo yield fallback if a key FRED Treasury yield failed
    yf_yield_map = {
        "dgs10y": ("^TNX", 1.0),
        "dgs30y": ("^TYX", 1.0),
        "dgs5y": ("^FVX", 1.0),
        "dgs3m": ("^IRX", 1.0),
    }
    for f_id, (ysym, mult) in yf_yield_map.items():
        if f_id not in fred_out or fred_out[f_id].get("stale"):
            bundle = fetch_symbol_bundle(ysym, full_history=False, include_info=False)
            if bundle["series"]:
                last_dt, last_val, _, _ = bundle["series"][-1]
                prev_val = bundle["series"][-2][1] if len(bundle["series"]) >= 2 else last_val
                fred_out[f_id] = {
                    "id": f_id,
                    "series_id": ysym,
                    "name": f_id.upper(),
                    "group": "yield",
                    "unit": "%",
                    "as_of": last_dt,
                    "value": round(last_val * mult, 3),
                    "prev_value": round(prev_val * mult, 3),
                    "delta_1d": round((last_val - prev_val) * mult, 3),
                    "source": "Yahoo Fallback",
                    "stale": False,
                    "sparkline": downsample_series([(r[0], r[1] * mult) for r in bundle["series"][-252:]], 65),
                }

    # 5. Fear & Greed (CNN primary, transparent composite fallback)
    print("[FETCH] Fear & Greed Index ...")
    fg = fetch_cnn_fear_greed()
    if not fg:
        fg = compute_composite_fear_greed(
            vix=(macro_out.get("vix") or {}).get("price"),
            hy_oas=(fred_out.get("hy_oas") or {}).get("value"),
            spy_metrics=macro_out.get("spy") or {},
            breadth_1m_pct=(ratios.get("breadth_rsp_spy") or {}).get("change_1m_pct"),
            hyg_ief_1m_pct=(ratios.get("credit_hyg_ief") or {}).get("change_1m_pct"),
        )

    # 6. Watchlist stocks (with fundamentals & relative strength vs S&P 500)
    spx_1y = (indices_map_val := indices_out.get("sp500") or {}).get("change_1y_pct")
    watchlist_out: List[Dict[str, Any]] = []
    prev_wl_map = {item["symbol"]: item for item in previous.get("watchlist", []) if isinstance(item, dict) and "symbol" in item}

    for entry in watchlist.get("tickers", []):
        sym = entry["symbol"].strip().upper()
        print(f"[FETCH] Stock {sym} ...")
        bundle = fetch_symbol_bundle(sym, full_history=False, include_info=True)
        metrics = compute_price_metrics(bundle["series"])
        if metrics:
            info = bundle.get("info") or {}
            stock_1y = metrics.get("change_1y_pct")
            rs_vs_spx = round(stock_1y - spx_1y, 2) if (stock_1y is not None and spx_1y is not None) else None
            trailing_pe = safe_float(info.get("trailingPE"))
            forward_pe = safe_float(info.get("forwardPE"))
            # Guard against absurd Yahoo glitch P/E values while keeping high-multiple growth intact
            if trailing_pe is not None and not (0 < trailing_pe < 500):
                trailing_pe = None
            if forward_pe is not None and not (0 < forward_pe < 500):
                forward_pe = None
            div_yield = compute_dividend_yield_pct(info, metrics.get("price"))
            watchlist_out.append({
                "symbol": sym,
                "name": info.get("shortName") or info.get("longName") or sym,
                "category": entry.get("category", "Equity"),
                "thesis": entry.get("thesis", ""),
                "sector": info.get("sector") or ("ETF" if info.get("quoteType") == "ETF" else "—"),
                "currency": info.get("currency") or ("CAD" if sym.endswith(".TO") else "USD"),
                "market_cap": safe_float(info.get("marketCap")),
                "pe_trailing": round_opt(trailing_pe, 1),
                "pe_forward": round_opt(forward_pe, 1),
                "beta": round_opt(safe_float(info.get("beta")), 2),
                "dividend_yield_pct": div_yield,
                "rs_vs_spx_1y": rs_vs_spx,
                **metrics,
                "stale": is_date_stale(metrics.get("as_of"), max_days=8),
            })
        elif sym in prev_wl_map:
            cached = dict(prev_wl_map[sym])
            cached["stale"] = True
            watchlist_out.append(cached)
            warnings.append(f"Stock {sym} failed; kept cached snapshot.")
        else:
            warnings.append(f"Stock {sym} unavailable.")

        time.sleep(0.15)  # Gentle pacing against rate limits

    # 7. Macro Regime Synthesis
    regime = compute_macro_regime(
        indices_map=indices_out,
        fred_map=fred_out,
        macro_map=macro_out,
        ratios=ratios,
        fear_greed=fg,
        thresholds=config.get("regime_thresholds", {}),
    )

    # Read recent history for regime chart
    history_rows: List[Dict[str, Any]] = []
    if DAILY_LOG_PATH.exists():
        with DAILY_LOG_PATH.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    history_rows.append(json.loads(line))
                except Exception:
                    continue

    snapshot: Dict[str, Any] = {
        "schema_version": config.get("schema_version", "1.0.0"),
        "is_demo_seed": False,
        "updated_at": now_iso,
        "data_source_summary": "Yahoo Finance + FRED Public CSV + CNN Fear & Greed (w/ Composite Fallback)",
        "portfolio_goal": config.get("portfolio_goal", {}),
        "regime": regime,
        "fear_greed": fg,
        "indices": indices_out,
        "macro_assets": macro_out,
        "ratios": ratios,
        "fred": fred_out,
        "watchlist": watchlist_out,
        "ai_thesis": ai_thesis,
        "history": history_rows[-180:],
        "warnings": warnings,
    }
    return snapshot


def write_outputs(snapshot: Dict[str, Any]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    atomic_write_text(OUTPUT_JSON_PATH, json.dumps(snapshot, indent=2) + "\n")
    js_content = (
        "// Auto-generated daily snapshot for zero-CORS static rendering\n"
        "window.MARKET_DATA = "
        + json.dumps(snapshot, separators=(",", ":"))
        + ";\n"
    )
    atomic_write_text(OUTPUT_JS_PATH, js_content)
    append_daily_log(snapshot)
    print(f"[OK] Atomically wrote {OUTPUT_JSON_PATH} and {OUTPUT_JS_PATH}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Update market & macro dashboard data.")
    parser.add_argument("--add-ticker", type=str, default="", help="Optional ticker symbol to append to config/watchlist.json before updating.")
    args = parser.parse_args()

    if requests is None or SESSION is None:
        print("Missing dependency 'requests'. Run: pip install -r scripts/requirements.txt", file=sys.stderr)
        return 1

    if args.add_ticker.strip():
        add_ticker_to_watchlist(args.add_ticker)

    snapshot = build_snapshot()
    write_outputs(snapshot)

    if snapshot["warnings"]:
        print(f"[SUMMARY] Completed with {len(snapshot['warnings'])} warning(s):")
        for w in snapshot["warnings"][:15]:
            print(f"  - {w}")
    else:
        print("[SUMMARY] All feeds updated cleanly with 0 warnings.")

    # Fail hard only if ALL core indices are missing
    if not snapshot["indices"]:
        print("[ERROR] Zero benchmark indices fetched. Aborting commit.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
