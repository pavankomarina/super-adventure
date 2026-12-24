#!/usr/bin/env python3
"""Generate a clearly labeled preview snapshot (is_demo_seed=true) for offline UI inspection.

Replace immediately with real daily market data by running:
  - GitHub Actions workflow: "Update Market Data"
  - OR locally: pip install -r scripts/requirements.txt && python3 scripts/update_data.py
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
HISTORY_DIR = DATA_DIR / "history"


def gen_spark(start: float, end: float, points: int = 52, wobble: float = 0.02, seed: int = 1):
    out = []
    today = datetime(2026, 12, 24, tzinfo=timezone.utc)
    for i in range(points):
        t = i / (points - 1)
        wave = math.sin(t * math.pi * 4 + seed) * wobble + math.cos(t * math.pi * 7 + seed * 1.7) * (wobble * 0.45)
        val = start + (end - start) * t + (start * wave)
        if i == points - 1:
            val = end
        dt = (today - timedelta(days=(points - 1 - i) * 7)).strftime("%Y-%m-%d")
        out.append({"date": dt, "value": round(val, 3)})
    return out


def build_demo():
    snapshot = {
        "schema_version": "1.0.0",
        "is_demo_seed": True,
        "updated_at": "2026-12-24T16:45:00Z",
        "data_source_summary": "PREVIEW SEED — Run GitHub Actions 'Update Market Data' to sync live Yahoo Finance, FRED & CNN feeds",
        "portfolio_goal": {
            "starting_capital": 100000,
            "target_capital": 10000000,
            "default_cagr_pct": 18.0,
            "default_monthly_contribution": 1500
        },
        "regime": {
            "score": 66.4,
            "label": "Constructive / Selective",
            "color": "sky",
            "posture": "Preview posture: Own high-ROIC compounders with pricing power and fortress balance sheets. Watch credit spreads and 10Y real yields closely before chasing high-multiple growth.",
            "allocation_hint": "75-85% Equities / 15-25% T-Bills & Cash",
            "signals": [
                {
                    "name": "Credit Spreads (HY OAS)",
                    "score": 85.0,
                    "status": "bullish",
                    "reading": "3.12%",
                    "takeaway": "Credit markets calm — no systemic distress."
                },
                {
                    "name": "S&P 500 Trend (vs 200D)",
                    "score": 86.0,
                    "status": "bullish",
                    "reading": "+6.8%",
                    "takeaway": "Strong uptrend above 200D MA — stay invested in leaders."
                },
                {
                    "name": "Volatility (VIX)",
                    "score": 58.0,
                    "status": "neutral",
                    "reading": "16.4",
                    "takeaway": "Normal volatility — standard position sizing."
                },
                {
                    "name": "Yield Curve (10Y-2Y)",
                    "score": 75.0,
                    "status": "bullish",
                    "reading": "+0.48%",
                    "takeaway": "Normal positive slope — banks & credit creation supported."
                },
                {
                    "name": "10Y Real Yield (TIPS)",
                    "score": 60.0,
                    "status": "neutral",
                    "reading": "1.82%",
                    "takeaway": "Balanced real rate — focus on earnings growth & FCF yield."
                },
                {
                    "name": "Market Breadth (RSP/SPY 3M)",
                    "score": 35.0,
                    "status": "warning",
                    "reading": "-2.40%",
                    "takeaway": "Narrow mega-cap leadership — fragility risk increases."
                }
            ]
        },
        "fear_greed": {
            "score": 62.5,
            "rating": "Greed",
            "previous_close": 59.0,
            "previous_1_week": 54.2,
            "previous_1_month": 47.8,
            "previous_1_year": 68.4,
            "as_of": "2026-12-24",
            "source": "Preview Seed (CNN / Proxy Ready)",
            "is_proxy": True,
            "components": [
                {"name": "Volatility (VIX)", "score": 75.7, "reading": "16.40"},
                {"name": "Credit Spread (HY OAS)", "score": 87.5, "reading": "3.12%"},
                {"name": "S&P 500 vs 125D MA", "score": 69.0, "reading": "+3.80%"},
                {"name": "Breadth (RSP/SPY 1M)", "score": 41.2, "reading": "-1.10%"}
            ],
            "sparkline": gen_spark(48, 62.5, 45, 0.14, 3)
        },
        "indices": {
            "sp500": {
                "id": "sp500", "symbol": "^GSPC", "name": "S&P 500", "short_name": "SPX",
                "region": "US", "currency": "USD", "role": "Core US Large-Cap Benchmark", "color": "#38bdf8",
                "as_of": "2026-12-24", "price": 6045.20, "prev_close": 6018.40,
                "change_1d_pct": 0.45, "change_1w_pct": 1.28, "change_1m_pct": 3.42,
                "change_3m_pct": 6.15, "change_6m_pct": 10.80, "change_1y_pct": 18.60, "ytd_pct": 17.90,
                "high_52w": 6128.40, "high_52w_date": "2026-11-28", "low_52w": 4982.10, "low_52w_date": "2026-01-16",
                "pct_from_52w_high": -1.36, "range_52w_pos": 92.8,
                "ath": 6128.40, "ath_date": "2026-11-28", "pct_from_ath": -1.36,
                "atl": 4.40, "atl_date": "1932-06-01", "history_start": "1927-12-30",
                "sma_50": 5920.0, "sma_125": 5785.0, "sma_200": 5660.2, "vs_200d_pct": 6.80,
                "trend": "Strong Uptrend", "stale": False,
                "sparkline": gen_spark(5100, 6045.2, 52, 0.03, 1)
            },
            "nasdaq100": {
                "id": "nasdaq100", "symbol": "^NDX", "name": "Nasdaq 100", "short_name": "NDX",
                "region": "US", "currency": "USD", "role": "US Growth & Tech Leader", "color": "#a855f7",
                "as_of": "2026-12-24", "price": 21680.50, "prev_close": 21540.10,
                "change_1d_pct": 0.65, "change_1w_pct": 1.84, "change_1m_pct": 4.60,
                "change_3m_pct": 8.40, "change_6m_pct": 13.50, "change_1y_pct": 24.20, "ytd_pct": 23.10,
                "high_52w": 22110.00, "high_52w_date": "2026-12-03", "low_52w": 17120.40, "low_52w_date": "2026-01-19",
                "pct_from_52w_high": -1.94, "range_52w_pos": 91.4,
                "ath": 22110.00, "ath_date": "2026-12-03", "pct_from_ath": -1.94,
                "atl": 106.75, "atl_date": "1985-10-08", "history_start": "1985-10-01",
                "sma_50": 21050.0, "sma_125": 20310.0, "sma_200": 19780.0, "vs_200d_pct": 9.61,
                "trend": "Strong Uptrend", "stale": False,
                "sparkline": gen_spark(17600, 21680.5, 52, 0.04, 2)
            },
            "tsx": {
                "id": "tsx", "symbol": "^GSPTSE", "name": "S&P/TSX Composite", "short_name": "TSX",
                "region": "CA", "currency": "CAD", "role": "Canadian Equity Benchmark (Energy/Financials)", "color": "#f43f5e",
                "as_of": "2026-12-24", "price": 25410.80, "prev_close": 25360.00,
                "change_1d_pct": 0.20, "change_1w_pct": 0.65, "change_1m_pct": 2.15,
                "change_3m_pct": 4.90, "change_6m_pct": 9.40, "change_1y_pct": 16.40, "ytd_pct": 15.80,
                "high_52w": 25890.00, "high_52w_date": "2026-11-21", "low_52w": 21450.00, "low_52w_date": "2026-01-12",
                "pct_from_52w_high": -1.85, "range_52w_pos": 89.2,
                "ath": 25890.00, "ath_date": "2026-11-21", "pct_from_ath": -1.85,
                "atl": 1330.00, "atl_date": "1982-06-25", "history_start": "1979-06-29",
                "sma_50": 24850.0, "sma_125": 24110.0, "sma_200": 23590.0, "vs_200d_pct": 7.72,
                "trend": "Strong Uptrend", "stale": False,
                "sparkline": gen_spark(21900, 25410.8, 52, 0.025, 4)
            },
            "russell2000": {
                "id": "russell2000", "symbol": "^RUT", "name": "Russell 2000", "short_name": "RUT",
                "region": "US", "currency": "USD", "role": "Small-Cap Risk Appetite & Domestic Credit Gauge", "color": "#f59e0b",
                "as_of": "2026-12-24", "price": 2285.40, "prev_close": 2292.10,
                "change_1d_pct": -0.29, "change_1w_pct": -0.84, "change_1m_pct": 0.90,
                "change_3m_pct": 2.40, "change_6m_pct": 6.10, "change_1y_pct": 11.20, "ytd_pct": 10.60,
                "high_52w": 2466.00, "high_52w_date": "2026-11-11", "low_52w": 1915.00, "low_52w_date": "2026-04-08",
                "pct_from_52w_high": -7.32, "range_52w_pos": 67.2,
                "ath": 2466.00, "ath_date": "2026-11-11", "pct_from_ath": -7.32,
                "atl": 122.40, "atl_date": "1987-12-04", "history_start": "1987-09-10",
                "sma_50": 2302.0, "sma_125": 2210.0, "sma_200": 2165.0, "vs_200d_pct": 5.56,
                "trend": "Pullback in Uptrend", "stale": False,
                "sparkline": gen_spark(2060, 2285.4, 52, 0.05, 5)
            }
        },
        "macro_assets": {
            "wti_oil": {
                "id": "wti_oil", "symbol": "CL=F", "name": "WTI Crude Oil", "category": "commodity",
                "unit": "$/bbl", "color": "#f97316", "as_of": "2026-12-24",
                "price": 71.85, "change_1d_pct": 0.62, "change_1m_pct": -2.10, "change_1y_pct": -4.40, "ytd_pct": -3.90,
                "high_52w": 84.20, "low_52w": 65.10, "range_52w_pos": 35.3,
                "analyst_note": "Inflation & consumer tax barometer; sweet spot ~$65-$85.",
                "sparkline": gen_spark(76, 71.85, 52, 0.06, 6)
            },
            "brent_oil": {
                "id": "brent_oil", "symbol": "BZ=F", "name": "Brent Crude Oil", "category": "commodity",
                "unit": "$/bbl", "color": "#fb923c", "as_of": "2026-12-24",
                "price": 75.40, "change_1d_pct": 0.55, "change_1m_pct": -1.85, "change_1y_pct": -3.80, "ytd_pct": -3.20,
                "high_52w": 88.60, "low_52w": 68.70, "range_52w_pos": 33.7,
                "analyst_note": "Global seaborne oil benchmark; spread vs WTI tracks geopolitical risk.",
                "sparkline": gen_spark(79, 75.4, 52, 0.06, 7)
            },
            "gold": {
                "id": "gold", "symbol": "GC=F", "name": "Gold Futures", "category": "commodity",
                "unit": "$/oz", "color": "#eab308", "as_of": "2026-12-24",
                "price": 2684.50, "change_1d_pct": 0.34, "change_1m_pct": 2.90, "change_1y_pct": 26.80, "ytd_pct": 25.90,
                "high_52w": 2790.00, "low_52w": 2045.00, "range_52w_pos": 85.8,
                "analyst_note": "Monetary debasement & real-yield hedge; tracks sovereign risk.",
                "sparkline": gen_spark(2120, 2684.5, 52, 0.03, 8)
            },
            "copper": {
                "id": "copper", "symbol": "HG=F", "name": "Copper Futures", "category": "commodity",
                "unit": "$/lb", "color": "#b45309", "as_of": "2026-12-24",
                "price": 4.22, "change_1d_pct": -0.45, "change_1m_pct": 1.20, "change_1y_pct": 8.60, "ytd_pct": 7.90,
                "high_52w": 5.12, "low_52w": 3.74, "range_52w_pos": 34.8,
                "analyst_note": "Dr. Copper: industrial growth & global PMI proxy.",
                "sparkline": gen_spark(3.88, 4.22, 52, 0.06, 9)
            },
            "dxy": {
                "id": "dxy", "symbol": "DX-Y.NYB", "name": "US Dollar Index (DXY)", "category": "fx",
                "unit": "idx", "color": "#22c55e", "as_of": "2026-12-24",
                "price": 105.82, "change_1d_pct": -0.18, "change_1m_pct": 1.45, "change_1y_pct": 3.20, "ytd_pct": 3.10,
                "high_52w": 108.10, "low_52w": 100.20, "range_52w_pos": 71.1,
                "analyst_note": "Strong surging DXY tightens global liquidity & pressures multinationals.",
                "sparkline": gen_spark(102.5, 105.82, 52, 0.02, 10)
            },
            "usdcad": {
                "id": "usdcad", "symbol": "CAD=X", "name": "USD / CAD", "category": "fx",
                "unit": "CAD", "color": "#14b8a6", "as_of": "2026-12-24",
                "price": 1.402, "change_1d_pct": -0.12, "change_1m_pct": 1.10, "change_1y_pct": 4.90, "ytd_pct": 4.80,
                "high_52w": 1.428, "low_52w": 1.335, "range_52w_pos": 72.0,
                "analyst_note": "Essential for TSX vs US unhedged returns and purchasing power.",
                "sparkline": gen_spark(1.34, 1.402, 52, 0.015, 11)
            },
            "vix": {
                "id": "vix", "symbol": "^VIX", "name": "CBOE Volatility Index (VIX)", "category": "volatility",
                "unit": "pts", "color": "#ef4444", "as_of": "2026-12-24",
                "price": 16.40, "change_1d_pct": -3.10, "change_1m_pct": -8.40, "change_1y_pct": 12.10, "ytd_pct": 10.50,
                "high_52w": 38.50, "low_52w": 11.80, "range_52w_pos": 17.2,
                "analyst_note": "<15 calm/complacent; 15-25 normal; >30 panic/opportunity if credit holds.",
                "sparkline": gen_spark(14.8, 16.4, 52, 0.18, 12)
            },
            "vix3m": {
                "id": "vix3m", "symbol": "^VIX3M", "name": "CBOE 3-Month VIX", "category": "volatility",
                "unit": "pts", "color": "#f87171", "as_of": "2026-12-24",
                "price": 19.10, "change_1d_pct": -1.40, "change_1m_pct": -3.50, "change_1y_pct": 7.20, "ytd_pct": 6.40,
                "high_52w": 32.10, "low_52w": 14.50, "range_52w_pos": 26.1,
                "analyst_note": "Compare VIX/VIX3M > 1.0 (backwardation) for acute stress.",
                "sparkline": gen_spark(17.5, 19.1, 52, 0.12, 13)
            },
            "rsp": {
                "id": "rsp", "symbol": "RSP", "name": "S&P 500 Equal Weight ETF", "category": "breadth",
                "unit": "$", "color": "#06b6d4", "as_of": "2026-12-24",
                "price": 182.40, "change_1d_pct": 0.15, "change_1m_pct": 2.25, "change_1y_pct": 13.90, "ytd_pct": 13.10,
                "high_52w": 188.60, "low_52w": 156.20, "range_52w_pos": 80.9,
                "analyst_note": "RSP/SPY ratio measures market breadth beyond mega-cap leaders.",
                "sparkline": gen_spark(160, 182.4, 52, 0.03, 14)
            },
            "spy": {
                "id": "spy", "symbol": "SPY", "name": "SPDR S&P 500 ETF", "category": "breadth",
                "unit": "$", "color": "#3b82f6", "as_of": "2026-12-24",
                "price": 602.10, "change_1d_pct": 0.44, "change_1m_pct": 3.40, "change_1y_pct": 18.50, "ytd_pct": 17.85,
                "high_52w": 610.20, "low_52w": 496.50, "range_52w_pos": 92.9,
                "sma_125": 579.80,
                "analyst_note": "Liquid benchmark for breadth & regime moving averages.",
                "sparkline": gen_spark(508, 602.1, 52, 0.03, 15)
            }
        },
        "ratios": {
            "copper_gold": {
                "name": "Copper / Gold (×1000)", "unit": "ratio", "as_of": "2026-12-24",
                "value": 1.572, "change_1m_pct": -1.65, "change_3m_pct": -3.10, "change_1y_pct": -14.35,
                "analyst_note": "Rising = global industrial growth optimism; falling = defensive slowdown.",
                "sparkline": gen_spark(1.83, 1.572, 52, 0.04, 16)
            },
            "oil_gold": {
                "name": "WTI / Gold (×100)", "unit": "ratio", "as_of": "2026-12-24",
                "value": 2.676, "change_1m_pct": -4.85, "change_3m_pct": -8.20, "change_1y_pct": -24.60,
                "analyst_note": "Higher = inflation/energy cycle leading; lower = monetary/safe-haven demand.",
                "sparkline": gen_spark(3.58, 2.676, 52, 0.05, 17)
            },
            "breadth_rsp_spy": {
                "name": "Breadth (RSP / SPY)", "unit": "ratio", "as_of": "2026-12-24",
                "value": 0.303, "change_1m_pct": -1.10, "change_3m_pct": -2.40, "change_1y_pct": -3.88,
                "analyst_note": "Rising = broad healthy rally; falling = narrow mega-cap concentration.",
                "sparkline": gen_spark(0.316, 0.303, 52, 0.015, 18)
            },
            "credit_hyg_ief": {
                "name": "Credit Proxy (HYG / IEF)", "unit": "ratio", "as_of": "2026-12-24",
                "value": 0.842, "change_1m_pct": 0.72, "change_3m_pct": 1.65, "change_1y_pct": 4.10,
                "analyst_note": "Market-implied junk credit appetite; divergence below S&P warns of selloffs.",
                "sparkline": gen_spark(0.808, 0.842, 52, 0.012, 19)
            },
            "vix_term_structure": {
                "name": "VIX / VIX3M", "unit": "ratio", "as_of": "2026-12-24",
                "value": 0.859, "change_1m_pct": -5.08, "change_3m_pct": -3.20, "change_1y_pct": 4.55,
                "analyst_note": "<0.90 contango (calm); >1.00 backwardation (acute institutional panic).",
                "sparkline": gen_spark(0.82, 0.859, 52, 0.07, 20)
            },
            "brent_wti_spread": {
                "name": "Brent - WTI Spread", "unit": "$/bbl", "as_of": "2026-12-24",
                "value": 3.55,
                "analyst_note": "Wide spread signals international supply/geopolitical stress."
            }
        },
        "fred": {
            "hy_oas": {
                "id": "hy_oas", "series_id": "BAMLH0A0HYM2", "name": "US High Yield OAS",
                "group": "credit_spread", "unit": "%", "as_of": "2026-12-23",
                "value": 3.12, "prev_value": 3.16, "delta_1d": -0.04, "delta_1m": -0.18, "delta_3m": -0.34, "delta_1y": -0.52,
                "high_1y": 4.18, "low_1y": 2.91, "source": "FRED (Preview)", "stale": False,
                "analyst_note": "The #1 equity bear-market early warning. <3.5% benign; 4.5-6% stress; >6% crisis.",
                "sparkline": gen_spark(3.64, 3.12, 52, 0.08, 21)
            },
            "ig_oas": {
                "id": "ig_oas", "series_id": "BAMLC0A0CM", "name": "US Investment Grade OAS",
                "group": "credit_spread", "unit": "%", "as_of": "2026-12-23",
                "value": 0.92, "prev_value": 0.93, "delta_1d": -0.01, "delta_1m": -0.05, "delta_3m": -0.11, "delta_1y": -0.22,
                "high_1y": 1.24, "low_1y": 0.86, "source": "FRED (Preview)", "stale": False,
                "analyst_note": "Blue-chip corporate borrowing stress. <1.0% tight; >1.6% defensive warning.",
                "sparkline": gen_spark(1.14, 0.92, 52, 0.07, 22)
            },
            "dgs3m": {
                "id": "dgs3m", "series_id": "DGS3MO", "name": "US 3-Month Treasury",
                "group": "yield", "unit": "%", "as_of": "2026-12-23",
                "value": 4.18, "prev_value": 4.20, "delta_1d": -0.02, "delta_1m": -0.14, "delta_3m": -0.42, "delta_1y": -1.08,
                "high_1y": 5.32, "low_1y": 4.10, "source": "FRED (Preview)", "stale": False,
                "analyst_note": "Policy rate anchor & T-bill cash yield hurdle.",
                "sparkline": gen_spark(5.26, 4.18, 52, 0.02, 23)
            },
            "dgs2y": {
                "id": "dgs2y", "series_id": "DGS2", "name": "US 2-Year Treasury",
                "group": "yield", "unit": "%", "as_of": "2026-12-23",
                "value": 3.84, "prev_value": 3.86, "delta_1d": -0.02, "delta_1m": -0.11, "delta_3m": -0.22, "delta_1y": -0.58,
                "high_1y": 4.78, "low_1y": 3.55, "source": "FRED (Preview)", "stale": False,
                "analyst_note": "Market's expectation for Fed policy over next 24 months.",
                "sparkline": gen_spark(4.42, 3.84, 52, 0.04, 24)
            },
            "dgs5y": {
                "id": "dgs5y", "series_id": "DGS5", "name": "US 5-Year Treasury",
                "group": "yield", "unit": "%", "as_of": "2026-12-23",
                "value": 4.02, "prev_value": 4.03, "delta_1d": -0.01, "delta_1m": -0.04, "delta_3m": 0.08, "delta_1y": -0.18,
                "high_1y": 4.65, "low_1y": 3.45, "source": "FRED (Preview)", "stale": False,
                "analyst_note": "Belly of the curve; key for corporate refinancing.",
                "sparkline": gen_spark(4.20, 4.02, 52, 0.04, 25)
            },
            "dgs10y": {
                "id": "dgs10y", "series_id": "DGS10", "name": "US 10-Year Treasury",
                "group": "yield", "unit": "%", "as_of": "2026-12-23",
                "value": 4.32, "prev_value": 4.31, "delta_1d": 0.01, "delta_1m": 0.08, "delta_3m": 0.24, "delta_1y": 0.14,
                "high_1y": 4.79, "low_1y": 3.65, "source": "FRED (Preview)", "stale": False,
                "analyst_note": "Global discount rate for equity multiples & mortgages.",
                "sparkline": gen_spark(4.18, 4.32, 52, 0.05, 26)
            },
            "dgs30y": {
                "id": "dgs30y", "series_id": "DGS30", "name": "US 30-Year Treasury",
                "group": "yield", "unit": "%", "as_of": "2026-12-23",
                "value": 4.62, "prev_value": 4.60, "delta_1d": 0.02, "delta_1m": 0.11, "delta_3m": 0.29, "delta_1y": 0.28,
                "high_1y": 4.98, "low_1y": 3.92, "source": "FRED (Preview)", "stale": False,
                "analyst_note": "Long-run inflation & fiscal term-premium signal.",
                "sparkline": gen_spark(4.34, 4.62, 52, 0.04, 27)
            },
            "t10y2y": {
                "id": "t10y2y", "series_id": "T10Y2Y", "name": "10Y - 2Y Yield Curve",
                "group": "curve", "unit": "%", "as_of": "2026-12-23",
                "value": 0.48, "prev_value": 0.45, "delta_1d": 0.03, "delta_1m": 0.19, "delta_3m": 0.46, "delta_1y": 0.72,
                "high_1y": 0.52, "low_1y": -0.45, "source": "FRED (Preview)", "stale": False,
                "analyst_note": "Deep inversion warns of slowdown; rapid re-steepening often precedes recessions.",
                "sparkline": gen_spark(-0.24, 0.48, 52, 0.09, 28)
            },
            "t10y3m": {
                "id": "t10y3m", "series_id": "T10Y3M", "name": "10Y - 3M Yield Curve",
                "group": "curve", "unit": "%", "as_of": "2026-12-23",
                "value": 0.14, "prev_value": 0.11, "delta_1d": 0.03, "delta_1m": 0.22, "delta_3m": 0.66, "delta_1y": 1.22,
                "high_1y": 0.18, "low_1y": -1.35, "source": "FRED (Preview)", "stale": False,
                "analyst_note": "NY Fed's preferred recession probability spread.",
                "sparkline": gen_spark(-1.08, 0.14, 52, 0.08, 29)
            },
            "real10y": {
                "id": "real10y", "series_id": "DFII10", "name": "10Y Real Yield (TIPS)",
                "group": "yield", "unit": "%", "as_of": "2026-12-23",
                "value": 1.82, "prev_value": 1.80, "delta_1d": 0.02, "delta_1m": 0.05, "delta_3m": 0.16, "delta_1y": -0.06,
                "high_1y": 2.28, "low_1y": 1.48, "source": "FRED (Preview)", "stale": False,
                "analyst_note": "True cost of capital after inflation; surging real yields compress Nasdaq P/E multiples.",
                "sparkline": gen_spark(1.88, 1.82, 52, 0.06, 30)
            },
            "fed_assets": {
                "id": "fed_assets", "series_id": "WALCL", "name": "Fed Balance Sheet",
                "group": "liquidity", "unit": "$B", "as_of": "2026-12-18",
                "value": 6812.4, "prev_value": 6824.0, "delta_1d": -11.6, "delta_1m": -48.2, "delta_3m": -142.0, "delta_1y": -498.0,
                "high_1y": 7310.0, "low_1y": 6805.0, "source": "FRED (Preview)", "stale": False,
                "analyst_note": "Macro liquidity tide. Expanding = tailwind; QT = headwind.",
                "sparkline": gen_spark(7310, 6812.4, 52, 0.008, 31)
            }
        },
        "watchlist": [
            {"symbol": "AAPL", "name": "Apple Inc.", "category": "US Compounder", "sector": "Technology", "currency": "USD", "thesis": "Ecosystem moat & buyback machine", "price": 248.30, "change_1d_pct": 0.48, "change_1w_pct": 1.40, "change_1m_pct": 5.20, "change_3m_pct": 9.80, "change_6m_pct": 14.50, "change_1y_pct": 28.10, "ytd_pct": 27.40, "high_52w": 254.90, "low_52w": 168.40, "pct_from_52w_high": -2.59, "range_52w_pos": 92.4, "pe_trailing": 34.2, "pe_forward": 29.8, "market_cap": 3760000000000, "beta": 1.24, "dividend_yield_pct": 0.41, "rs_vs_spx_1y": 9.50, "trend": "Strong Uptrend", "sma_50": 236.2, "sma_200": 212.5, "sparkline": gen_spark(194, 248.3, 40, 0.04, 1)},
            {"symbol": "MSFT", "name": "Microsoft Corp.", "category": "US Compounder", "sector": "Technology", "currency": "USD", "thesis": "Enterprise cloud + AI workflow standard", "price": 442.80, "change_1d_pct": 0.62, "change_1m_pct": 4.10, "change_1w_pct": 1.15, "change_3m_pct": 3.40, "change_6m_pct": 5.20, "change_1y_pct": 19.20, "ytd_pct": 18.60, "high_52w": 468.35, "low_52w": 366.50, "pct_from_52w_high": -5.46, "range_52w_pos": 74.9, "pe_trailing": 35.1, "pe_forward": 30.2, "market_cap": 3290000000000, "beta": 0.90, "dividend_yield_pct": 0.75, "rs_vs_spx_1y": 0.60, "trend": "Strong Uptrend", "sma_50": 428.0, "sma_200": 418.2, "sparkline": gen_spark(372, 442.8, 40, 0.04, 2)},
            {"symbol": "NVDA", "name": "NVIDIA Corp.", "category": "Growth / AI", "sector": "Semiconductors", "currency": "USD", "thesis": "Compute infrastructure leader (watch cycle & valuation)", "price": 138.40, "change_1d_pct": 1.42, "change_1w_pct": 2.90, "change_1m_pct": -1.80, "change_3m_pct": 16.50, "change_6m_pct": 12.10, "change_1y_pct": 148.50, "ytd_pct": 142.00, "high_52w": 152.89, "low_52w": 52.10, "pct_from_52w_high": -9.48, "range_52w_pos": 85.6, "pe_trailing": 52.4, "pe_forward": 31.8, "market_cap": 3390000000000, "beta": 1.68, "dividend_yield_pct": 0.03, "rs_vs_spx_1y": 129.90, "trend": "Pullback in Uptrend", "sma_50": 139.2, "sma_200": 116.4, "sparkline": gen_spark(56, 138.4, 40, 0.09, 3)},
            {"symbol": "AMZN", "name": "Amazon.com Inc.", "category": "US Compounder", "sector": "Consumer Cyclical", "currency": "USD", "thesis": "AWS + retail margin expansion & FCF inflection", "price": 224.60, "change_1d_pct": 0.85, "change_1w_pct": 2.10, "change_1m_pct": 8.40, "change_3m_pct": 18.20, "change_6m_pct": 21.50, "change_1y_pct": 46.20, "ytd_pct": 44.80, "high_52w": 233.00, "low_52w": 144.05, "pct_from_52w_high": -3.61, "range_52w_pos": 90.6, "pe_trailing": 45.8, "pe_forward": 34.6, "market_cap": 2360000000000, "beta": 1.15, "dividend_yield_pct": None, "rs_vs_spx_1y": 27.60, "trend": "Strong Uptrend", "sma_50": 209.5, "sma_200": 187.4, "sparkline": gen_spark(154, 224.6, 40, 0.05, 4)},
            {"symbol": "GOOGL", "name": "Alphabet Inc.", "category": "US Compounder", "sector": "Communication", "currency": "USD", "thesis": "Search cash cow + cloud + AI valuation anchor", "price": 194.20, "change_1d_pct": 0.54, "change_1w_pct": 3.40, "change_1m_pct": 11.20, "change_3m_pct": 19.60, "change_6m_pct": 8.90, "change_1y_pct": 36.80, "ytd_pct": 35.10, "high_52w": 201.42, "low_52w": 130.67, "pct_from_52w_high": -3.58, "range_52w_pos": 89.8, "pe_trailing": 24.9, "pe_forward": 21.3, "market_cap": 2380000000000, "beta": 1.04, "dividend_yield_pct": 0.41, "rs_vs_spx_1y": 18.20, "trend": "Strong Uptrend", "sma_50": 178.4, "sma_200": 168.1, "sparkline": gen_spark(142, 194.2, 40, 0.05, 5)},
            {"symbol": "BRK-B", "name": "Berkshire Hathaway", "category": "Defensive Compounder", "sector": "Financials", "currency": "USD", "thesis": "Fortress balance sheet & opportunistic capital allocator", "price": 456.80, "change_1d_pct": 0.12, "change_1w_pct": -0.45, "change_1m_pct": -1.60, "change_3m_pct": 1.90, "change_6m_pct": 11.40, "change_1y_pct": 27.60, "ytd_pct": 26.80, "high_52w": 491.67, "low_52w": 352.00, "pct_from_52w_high": -7.09, "range_52w_pos": 75.0, "pe_trailing": 15.8, "pe_forward": 21.4, "market_cap": 984000000000, "beta": 0.85, "dividend_yield_pct": None, "rs_vs_spx_1y": 9.00, "trend": "Pullback in Uptrend", "sma_50": 462.1, "sma_200": 430.2, "sparkline": gen_spark(358, 456.8, 40, 0.03, 6)},
            {"symbol": "COST", "name": "Costco Wholesale", "category": "Quality Compounder", "sector": "Consumer Defensive", "currency": "USD", "thesis": "Membership flywheel & pricing discipline", "price": 948.50, "change_1d_pct": 0.31, "change_1w_pct": -1.10, "change_1m_pct": 2.40, "change_3m_pct": 6.80, "change_6m_pct": 12.10, "change_1y_pct": 42.30, "ytd_pct": 41.20, "high_52w": 1007.00, "low_52w": 650.00, "pct_from_52w_high": -5.81, "range_52w_pos": 83.6, "pe_trailing": 54.6, "pe_forward": 49.2, "market_cap": 420000000000, "beta": 0.78, "dividend_yield_pct": 0.49, "rs_vs_spx_1y": 23.70, "trend": "Strong Uptrend", "sma_50": 932.0, "sma_200": 850.0, "sparkline": gen_spark(668, 948.5, 40, 0.03, 7)},
            {"symbol": "V", "name": "Visa Inc.", "category": "Quality Compounder", "sector": "Financials", "currency": "USD", "thesis": "Global payment toll-booth with 65%+ margins", "price": 316.40, "change_1d_pct": 0.25, "change_1w_pct": 0.90, "change_1m_pct": 3.80, "change_3m_pct": 14.50, "change_6m_pct": 16.20, "change_1y_pct": 22.80, "ytd_pct": 21.90, "high_52w": 321.65, "low_52w": 252.70, "pct_from_52w_high": -1.63, "range_52w_pos": 92.4, "pe_trailing": 31.8, "pe_forward": 26.9, "market_cap": 612000000000, "beta": 0.92, "dividend_yield_pct": 0.74, "rs_vs_spx_1y": 4.20, "trend": "Strong Uptrend", "sma_50": 302.1, "sma_200": 281.4, "sparkline": gen_spark(258, 316.4, 40, 0.03, 8)},
            {"symbol": "SHOP.TO", "name": "Shopify Inc. (TSX)", "category": "TSX Growth", "sector": "Technology", "currency": "CAD", "thesis": "Canadian e-commerce operating system", "price": 158.20, "change_1d_pct": 1.15, "change_1w_pct": 3.20, "change_1m_pct": 14.80, "change_3m_pct": 42.10, "change_6m_pct": 68.40, "change_1y_pct": 54.60, "ytd_pct": 52.10, "high_52w": 164.50, "low_52w": 66.80, "pct_from_52w_high": -3.83, "range_52w_pos": 93.6, "pe_trailing": 74.2, "pe_forward": 58.1, "market_cap": 204000000000, "beta": 2.12, "dividend_yield_pct": None, "rs_vs_spx_1y": 36.00, "trend": "Strong Uptrend", "sma_50": 136.4, "sma_200": 106.5, "sparkline": gen_spark(102, 158.2, 40, 0.08, 9)},
            {"symbol": "CSU.TO", "name": "Constellation Software", "category": "TSX Compounder", "sector": "Technology", "currency": "CAD", "thesis": "World-class serial VMS acquirer", "price": 4520.00, "change_1d_pct": 0.42, "change_1w_pct": 0.88, "change_1m_pct": 3.10, "change_3m_pct": 5.40, "change_6m_pct": 14.80, "change_1y_pct": 37.90, "ytd_pct": 36.80, "high_52w": 4655.00, "low_52w": 3240.00, "pct_from_52w_high": -2.90, "range_52w_pos": 90.5, "pe_trailing": 78.4, "pe_forward": 34.5, "market_cap": 95800000000, "beta": 0.82, "dividend_yield_pct": 0.12, "rs_vs_spx_1y": 19.30, "trend": "Strong Uptrend", "sma_50": 4410.0, "sma_200": 4020.0, "sparkline": gen_spark(3280, 4520, 40, 0.03, 10)},
            {"symbol": "RY.TO", "name": "Royal Bank of Canada", "category": "TSX Financials", "sector": "Financials", "currency": "CAD", "thesis": "Premier Canadian bank & dividend compounder", "price": 176.40, "change_1d_pct": 0.18, "change_1w_pct": 0.40, "change_1m_pct": 2.80, "change_3m_pct": 7.10, "change_6m_pct": 21.50, "change_1y_pct": 34.20, "ytd_pct": 32.80, "high_52w": 182.10, "low_52w": 128.40, "pct_from_52w_high": -3.13, "range_52w_pos": 89.4, "pe_trailing": 14.9, "pe_forward": 13.6, "market_cap": 249000000000, "beta": 0.88, "dividend_yield_pct": 3.35, "rs_vs_spx_1y": 15.60, "trend": "Strong Uptrend", "sma_50": 171.2, "sma_200": 154.8, "sparkline": gen_spark(131, 176.4, 40, 0.025, 11)},
            {"symbol": "CNQ.TO", "name": "Canadian Natural Res.", "category": "TSX Energy", "sector": "Energy", "currency": "CAD", "thesis": "Long-life oil sands cash generator & inflation hedge", "price": 44.10, "change_1d_pct": -0.35, "change_1w_pct": -1.80, "change_1m_pct": -4.60, "change_3m_pct": -2.10, "change_6m_pct": -8.40, "change_1y_pct": 2.40, "ytd_pct": 1.80, "high_52w": 55.89, "low_52w": 41.20, "pct_from_52w_high": -21.09, "range_52w_pos": 19.7, "pe_trailing": 12.1, "pe_forward": 11.4, "market_cap": 93200000000, "beta": 1.18, "dividend_yield_pct": 5.05, "rs_vs_spx_1y": -16.20, "trend": "Downtrend", "sma_50": 46.8, "sma_200": 48.2, "sparkline": gen_spark(43, 44.1, 40, 0.07, 12)},
            {"symbol": "ENB.TO", "name": "Enbridge Inc.", "category": "TSX Infrastructure", "sector": "Energy", "currency": "CAD", "thesis": "Regulated midstream income & yield anchor", "price": 59.80, "change_1d_pct": 0.22, "change_1w_pct": 0.65, "change_1m_pct": 2.10, "change_3m_pct": 9.40, "change_6m_pct": 22.80, "change_1y_pct": 26.40, "ytd_pct": 25.10, "high_52w": 61.20, "low_52w": 45.40, "pct_from_52w_high": -2.29, "range_52w_pos": 91.1, "pe_trailing": 22.4, "pe_forward": 19.8, "market_cap": 130000000000, "beta": 0.72, "dividend_yield_pct": 6.28, "rs_vs_spx_1y": 7.80, "trend": "Strong Uptrend", "sma_50": 57.6, "sma_200": 52.3, "sparkline": gen_spark(47, 59.8, 40, 0.03, 13)},
            {"symbol": "META", "name": "Meta Platforms Inc.", "category": "Growth / AI", "sector": "Communication", "currency": "USD", "thesis": "Ad efficiency engine & high ROIC", "price": 608.40, "change_1d_pct": 0.92, "change_1w_pct": 1.75, "change_1m_pct": 6.80, "change_3m_pct": 11.20, "change_6m_pct": 19.60, "change_1y_pct": 64.20, "ytd_pct": 62.50, "high_52w": 638.40, "low_52w": 344.20, "pct_from_52w_high": -4.70, "range_52w_pos": 89.8, "pe_trailing": 28.6, "pe_forward": 24.1, "market_cap": 1540000000000, "beta": 1.21, "dividend_yield_pct": 0.33, "rs_vs_spx_1y": 45.60, "trend": "Strong Uptrend", "sma_50": 584.2, "sma_200": 518.6, "sparkline": gen_spark(370, 608.4, 40, 0.05, 14)},
            {"symbol": "AVGO", "name": "Broadcom Inc.", "category": "Growth / AI", "sector": "Semiconductors", "currency": "USD", "thesis": "Custom AI ASICs, networking & VMware cash-flow compounder", "price": 234.60, "change_1d_pct": 1.65, "change_1w_pct": 4.80, "change_1m_pct": 36.20, "change_3m_pct": 41.50, "change_6m_pct": 33.80, "change_1y_pct": 108.40, "ytd_pct": 104.20, "high_52w": 251.88, "low_52w": 106.20, "pct_from_52w_high": -6.86, "range_52w_pos": 88.1, "pe_trailing": 58.2, "pe_forward": 34.8, "market_cap": 1090000000000, "beta": 1.28, "dividend_yield_pct": 1.01, "rs_vs_spx_1y": 89.80, "trend": "Strong Uptrend", "sma_50": 188.4, "sma_200": 162.5, "sparkline": gen_spark(112, 234.6, 40, 0.08, 15)},
            {"symbol": "TSM", "name": "Taiwan Semiconductor", "category": "Growth / AI", "sector": "Semiconductors", "currency": "USD", "thesis": "Sole leading-edge AI foundry (monitor Taiwan geopolitical risk)", "price": 204.10, "change_1d_pct": 0.78, "change_1w_pct": 2.40, "change_1m_pct": 9.80, "change_3m_pct": 17.40, "change_6m_pct": 16.90, "change_1y_pct": 94.50, "ytd_pct": 91.20, "high_52w": 212.60, "low_52w": 99.60, "pct_from_52w_high": -4.00, "range_52w_pos": 92.5, "pe_trailing": 30.8, "pe_forward": 23.4, "market_cap": 1058000000000, "beta": 1.26, "dividend_yield_pct": 1.24, "rs_vs_spx_1y": 75.90, "trend": "Strong Uptrend", "sma_50": 192.6, "sma_200": 166.4, "sparkline": gen_spark(105, 204.1, 40, 0.06, 16)},
            {"symbol": "ASML", "name": "ASML Holding N.V.", "category": "Growth / AI", "sector": "Semiconductors", "currency": "USD", "thesis": "EUV lithography monopoly enabling advanced AI chips", "price": 728.50, "change_1d_pct": -0.42, "change_1w_pct": 0.90, "change_1m_pct": 5.40, "change_3m_pct": -8.20, "change_6m_pct": -26.40, "change_1y_pct": -1.80, "ytd_pct": -2.60, "high_52w": 1110.09, "low_52w": 645.45, "pct_from_52w_high": -34.37, "range_52w_pos": 17.9, "pe_trailing": 38.2, "pe_forward": 28.9, "market_cap": 288000000000, "beta": 1.19, "dividend_yield_pct": 0.92, "rs_vs_spx_1y": -20.40, "trend": "Downtrend", "sma_50": 712.0, "sma_200": 854.0, "sparkline": gen_spark(745, 728.5, 40, 0.09, 17)},
            {"symbol": "CEG", "name": "Constellation Energy", "category": "AI Power & Infra", "sector": "Utilities", "currency": "USD", "thesis": "Nuclear baseload supplier for hyperscaler AI data centers", "price": 236.80, "change_1d_pct": 1.12, "change_1w_pct": -2.40, "change_1m_pct": 4.20, "change_3m_pct": -5.60, "change_6m_pct": 8.90, "change_1y_pct": 98.40, "ytd_pct": 95.10, "high_52w": 288.75, "low_52w": 112.10, "pct_from_52w_high": -17.99, "range_52w_pos": 70.6, "pe_trailing": 29.4, "pe_forward": 25.6, "market_cap": 74200000000, "beta": 1.05, "dividend_yield_pct": 0.60, "rs_vs_spx_1y": 79.80, "trend": "Pullback in Uptrend", "sma_50": 244.0, "sma_200": 208.5, "sparkline": gen_spark(120, 236.8, 40, 0.11, 18)},
            {"symbol": "VST", "name": "Vistra Corp.", "category": "AI Power & Infra", "sector": "Utilities", "currency": "USD", "thesis": "Power producer benefiting from tightening grid capacity", "price": 144.20, "change_1d_pct": 1.48, "change_1w_pct": 3.10, "change_1m_pct": 7.40, "change_3m_pct": 29.50, "change_6m_pct": 64.20, "change_1y_pct": 268.00, "ytd_pct": 255.00, "high_52w": 168.67, "low_52w": 36.80, "pct_from_52w_high": -14.51, "range_52w_pos": 81.4, "pe_trailing": 28.1, "pe_forward": 22.8, "market_cap": 49100000000, "beta": 1.32, "dividend_yield_pct": 0.62, "rs_vs_spx_1y": 249.40, "trend": "Strong Uptrend", "sma_50": 135.4, "sma_200": 98.2, "sparkline": gen_spark(39, 144.2, 40, 0.11, 19)},
            {"symbol": "VRT", "name": "Vertiv Holdings Co", "category": "AI Power & Infra", "sector": "Industrials", "currency": "USD", "thesis": "Data-center thermal, liquid cooling & power equipment leader", "price": 122.90, "change_1d_pct": 0.88, "change_1w_pct": -1.60, "change_1m_pct": -3.20, "change_3m_pct": 24.80, "change_6m_pct": 38.40, "change_1y_pct": 152.60, "ytd_pct": 146.00, "high_52w": 155.84, "low_52w": 46.90, "pct_from_52w_high": -21.14, "range_52w_pos": 69.8, "pe_trailing": 68.5, "pe_forward": 34.2, "market_cap": 46200000000, "beta": 1.62, "dividend_yield_pct": 0.12, "rs_vs_spx_1y": 134.00, "trend": "Pullback in Uptrend", "sma_50": 125.8, "sma_200": 96.4, "sparkline": gen_spark(49, 122.9, 40, 0.10, 20)},
            {"symbol": "PLTR", "name": "Palantir Technologies", "category": "Growth / AI", "sector": "Technology", "currency": "USD", "thesis": "Defense & enterprise AI ontology platform (watch valuation)", "price": 80.40, "change_1d_pct": 1.92, "change_1w_pct": 6.40, "change_1m_pct": 24.80, "change_3m_pct": 118.40, "change_6m_pct": 226.00, "change_1y_pct": 348.00, "ytd_pct": 338.00, "high_52w": 84.80, "low_52w": 15.66, "pct_from_52w_high": -5.19, "range_52w_pos": 93.6, "pe_trailing": 392.0, "pe_forward": 168.0, "market_cap": 182000000000, "beta": 2.65, "dividend_yield_pct": None, "rs_vs_spx_1y": 329.40, "trend": "Strong Uptrend", "sma_50": 62.4, "sma_200": 37.8, "sparkline": gen_spark(18, 80.4, 40, 0.12, 21)}
        ],
        "ai_thesis": json.loads((ROOT / "config" / "ai_thesis.json").read_text(encoding="utf-8")),
        "history": [
            {"date": "2026-10-15", "regime_score": 58.2, "fear_greed": 51.4, "sp500": 5810.0, "hy_oas": 3.38},
            {"date": "2026-10-30", "regime_score": 54.6, "fear_greed": 46.8, "sp500": 5760.0, "hy_oas": 3.45},
            {"date": "2026-11-15", "regime_score": 63.1, "fear_greed": 58.0, "sp500": 5940.0, "hy_oas": 3.22},
            {"date": "2026-12-01", "regime_score": 68.0, "fear_greed": 65.2, "sp500": 6035.0, "hy_oas": 3.09},
            {"date": "2026-12-15", "regime_score": 65.1, "fear_greed": 59.8, "sp500": 6012.0, "hy_oas": 3.16},
            {"date": "2026-12-24", "regime_score": 66.4, "fear_greed": 62.5, "sp500": 6045.2, "hy_oas": 3.12}
        ],
        "warnings": [
            "Preview seed active — trigger the GitHub Actions 'Update Market Data' workflow to populate real live quotes."
        ]
    }
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    HISTORY_DIR.mkdir(parents=True, exist_ok=True)
    with (DATA_DIR / "market_data.json").open("w", encoding="utf-8") as fh:
        json.dump(snapshot, fh, indent=2)
        fh.write("\n")
    with (DATA_DIR / "market_data.js").open("w", encoding="utf-8") as fh:
        fh.write("// Preview seed (is_demo_seed=true) — replaced automatically by daily GitHub Actions\n")
        fh.write("window.MARKET_DATA = ")
        json.dump(snapshot, fh, separators=(",", ":"))
        fh.write(";\n")
    with (HISTORY_DIR / "daily_log.jsonl").open("w", encoding="utf-8") as fh:
        for row in snapshot["history"]:
            fh.write(json.dumps(row) + "\n")
    print("[OK] Generated preview seed in data/market_data.json and data/market_data.js")


if __name__ == "__main__":
    build_demo()
