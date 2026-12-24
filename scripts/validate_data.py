#!/usr/bin/env python3
"""Validate generated data/market_data.json before GitHub Actions commits it."""

from __future__ import annotations

import json
import sys
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "market_data.json"
JS_PATH = Path(__file__).resolve().parent.parent / "data" / "market_data.js"

REQUIRED_TOP_KEYS = [
    "schema_version",
    "updated_at",
    "regime",
    "fear_greed",
    "indices",
    "macro_assets",
    "fred",
    "watchlist",
]


def main(argv=None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description="Validate generated market data snapshot.")
    parser.add_argument(
        "--require-live",
        action="store_true",
        help="Fail if is_demo_seed is true (used after live GitHub Actions fetches).",
    )
    args = parser.parse_args(argv)

    if not DATA_PATH.exists():
        print(f"[FAIL] Missing {DATA_PATH}", file=sys.stderr)
        return 1
    if not JS_PATH.exists():
        print(f"[FAIL] Missing {JS_PATH}", file=sys.stderr)
        return 1

    try:
        data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"[FAIL] Invalid JSON in {DATA_PATH}: {exc}", file=sys.stderr)
        return 1

    if args.require_live and data.get("is_demo_seed"):
        print("[FAIL] Expected live snapshot, but is_demo_seed is true", file=sys.stderr)
        return 1

    missing = [k for k in REQUIRED_TOP_KEYS if k not in data]
    if missing:
        print(f"[FAIL] Missing top-level keys: {missing}", file=sys.stderr)
        return 1

    if not data["indices"]:
        print("[FAIL] indices map is empty", file=sys.stderr)
        return 1

    fg_score = data["fear_greed"].get("score")
    if fg_score is None or not (0 <= fg_score <= 100):
        print(f"[FAIL] Invalid fear_greed.score: {fg_score}", file=sys.stderr)
        return 1

    reg_score = data["regime"].get("score")
    if reg_score is None or not (0 <= reg_score <= 100):
        print(f"[FAIL] Invalid regime.score: {reg_score}", file=sys.stderr)
        return 1

    if not isinstance(data["watchlist"], list) or len(data["watchlist"]) == 0:
        print("[FAIL] watchlist is empty", file=sys.stderr)
        return 1

    # Check for duplicate watchlist symbols
    syms = [w.get("symbol") for w in data["watchlist"] if isinstance(w, dict)]
    if len(syms) != len(set(syms)):
        print("[FAIL] Duplicate symbols detected in watchlist", file=sys.stderr)
        return 1

    # Check finite numeric integrity across entire JSON payload
    import math
    def check_finite(obj, path="$"):
        if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
            raise ValueError(f"Non-finite float at {path}")
        if isinstance(obj, dict):
            for k, v in obj.items():
                check_finite(v, f"{path}.{k}")
        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                check_finite(v, f"{path}[{i}]")

    try:
        check_finite(data)
    except ValueError as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 1

    # Sanity bounds on core indices & yields
    for idx_id, idx in data["indices"].items():
        price = idx.get("price")
        if price is None or price <= 0:
            print(f"[FAIL] Invalid price for index {idx_id}: {price}", file=sys.stderr)
            return 1
        if idx.get("ath") is not None and idx["ath"] < price * 0.99:
            print(f"[FAIL] ATH ({idx['ath']}) < current price ({price}) for {idx_id}", file=sys.stderr)
            return 1

    for y_key in ("dgs3m", "dgs2y", "dgs10y", "dgs30y"):
        if y_key in data["fred"]:
            y_val = data["fred"][y_key].get("value")
            if y_val is not None and not (-2.0 <= y_val <= 25.0):
                print(f"[FAIL] Out-of-range yield {y_key}={y_val}", file=sys.stderr)
                return 1

    # Verify market_data.js wraps valid JSON
    js_text = JS_PATH.read_text(encoding="utf-8")
    if "window.MARKET_DATA =" not in js_text:
        print("[FAIL] market_data.js missing window.MARKET_DATA assignment", file=sys.stderr)
        return 1

    print(
        f"[PASS] Schema v{data['schema_version']} | "
        f"Demo={data.get('is_demo_seed', False)} | "
        f"Indices={len(data['indices'])} | "
        f"Macro={len(data['macro_assets'])} | "
        f"FRED={len(data['fred'])} | "
        f"Watchlist={len(data['watchlist'])} | "
        f"Regime={reg_score} ({data['regime']['label']}) | "
        f"F&G={fg_score}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
