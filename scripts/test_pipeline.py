#!/usr/bin/env python3
"""Comprehensive unit & integration test suite for the Super Adventure dashboard pipeline.

Runs with zero network access (HTTP calls are mocked) and works both locally and in GitHub Actions.
If 'cryptography' is installed (always true in CI), full AES-256-GCM encrypt/decrypt/wrong-password
round-trip tests also execute.
"""

from __future__ import annotations

import base64
import json
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_encrypted_site as bes  # noqa: E402
import update_data as ud  # noqa: E402

try:
    import cryptography  # noqa: F401
    HAS_CRYPTO = True
except ImportError:
    HAS_CRYPTO = False


class MockResponse:
    def __init__(self, status_code: int = 200, text: str = "", json_data=None):
        self.status_code = status_code
        self.text = text
        self._json = json_data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        return self._json


class TestHelpers(unittest.TestCase):
    def test_pct_change(self):
        self.assertEqual(ud.pct_change(120, 100), 20.0)
        self.assertEqual(ud.pct_change(80, 100), -20.0)
        self.assertEqual(ud.pct_change(100, 100), 0.0)
        self.assertIsNone(ud.pct_change(100, 0))
        self.assertIsNone(ud.pct_change(None, 100))

    def test_safe_float_and_round_opt(self):
        self.assertEqual(ud.safe_float("42.5"), 42.5)
        self.assertEqual(ud.safe_float(0), 0.0)
        self.assertIsNone(ud.safe_float(float("nan")))
        self.assertIsNone(ud.safe_float(float("inf")))
        self.assertIsNone(ud.safe_float(float("-inf")))
        self.assertIsNone(ud.safe_float("abc"))
        self.assertIsNone(ud.safe_float(None))
        self.assertEqual(ud.round_opt(3.14159, 2), 3.14)
        self.assertIsNone(ud.round_opt(None, 2))

    def test_clamp(self):
        self.assertEqual(ud.clamp(-10), 0.0)
        self.assertEqual(ud.clamp(55), 55.0)
        self.assertEqual(ud.clamp(150), 100.0)

    def test_downsample_series(self):
        pts = [(f"2026-01-{i+1:02d}", float(i)) for i in range(10)]
        self.assertEqual(len(ud.downsample_series(pts, max_points=20)), 10)
        big = [(f"d{i}", float(i)) for i in range(250)]
        ds = ud.downsample_series(big, max_points=65)
        self.assertLessEqual(len(ds), 65)
        self.assertEqual(ds[0]["date"], "d0")
        self.assertEqual(ds[-1]["date"], "d249")
        self.assertEqual(ud.downsample_series([], 10), [])

    def test_deduplicate_and_sort_series(self):
        raw = [
            ("2026-01-03", 103.0, 104.0, 102.0),
            ("2026-01-01", 100.0, 101.0, 99.0),
            ("2026-01-01", 100.5, 101.5, 99.5),  # duplicate date keeps latest
            ("2026-01-02", -5.0, 10.0, -5.0),    # invalid negative close dropped
            ("2026-01-02", float("nan"), 10.0, 1.0),  # NaN dropped
            ("2026-01-02", 102.0, 101.0, 103.0), # high < close & low > close clamped cleanly
        ]
        cleaned = ud.deduplicate_and_sort_series(raw)
        self.assertEqual([r[0] for r in cleaned], ["2026-01-01", "2026-01-02", "2026-01-03"])
        self.assertEqual(cleaned[0][1], 100.5)
        self.assertEqual(cleaned[1], ("2026-01-02", 102.0, 102.0, 102.0))

    def test_dividend_yield_pct_avoids_100x_bug(self):
        # Apple-like: dividendRate=1.00, price=250 -> 0.40% (never 40%!)
        self.assertEqual(ud.compute_dividend_yield_pct({"dividendRate": 1.00, "dividendYield": 0.40}, 250.0), 0.4)
        # CSU.TO-like: dividendRate=5.40, price=4500 -> 0.12% (old bug made this 12%!)
        self.assertEqual(ud.compute_dividend_yield_pct({"dividendRate": 5.40, "dividendYield": 0.12}, 4500.0), 0.12)
        # Fallback to trailingAnnualDividendYield (decimal)
        self.assertEqual(ud.compute_dividend_yield_pct({"trailingAnnualDividendYield": 0.0335}, 176.0), 3.35)
        # Absurd glitch yield filtered out
        self.assertIsNone(ud.compute_dividend_yield_pct({"dividendRate": 500.0}, 10.0))
        # Non-dividend stock
        self.assertIsNone(ud.compute_dividend_yield_pct({}, 100.0))

    def test_is_date_stale(self):
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        old = (datetime.now(timezone.utc) - timedelta(days=20)).strftime("%Y-%m-%d")
        self.assertFalse(ud.is_date_stale(today, max_days=8))
        self.assertTrue(ud.is_date_stale(old, max_days=8))
        self.assertTrue(ud.is_date_stale(None))
        self.assertTrue(ud.is_date_stale("not-a-date"))

    def test_atomic_write_text(self):
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "nested" / "out.json"
            ud.atomic_write_text(target, '{"ok": true}\n')
            self.assertEqual(json.loads(target.read_text()), {"ok": True})
            self.assertFalse(target.with_suffix(".json.tmp").exists())


class TestMetricsAndRegime(unittest.TestCase):
    def _build_linear_series(self, days: int = 420, start: float = 100.0, step: float = 0.25):
        base = datetime(2025, 11, 1)
        out = []
        for i in range(days):
            dt = (base + timedelta(days=i)).strftime("%Y-%m-%d")
            c = round(start + i * step, 2)
            out.append((dt, c, c + 1.0, c - 1.0))
        return out

    def test_compute_price_metrics_uptrend(self):
        series = self._build_linear_series()
        m = ud.compute_price_metrics(series)
        self.assertEqual(m["price"], series[-1][1])
        self.assertEqual(m["ath"], series[-1][2])
        self.assertEqual(m["atl"], series[0][3])
        self.assertEqual(m["trend"], "Strong Uptrend")
        self.assertGreater(m["change_1w_pct"], 0)
        self.assertGreater(m["change_1m_pct"], 0)
        self.assertGreater(m["change_3m_pct"], 0)
        self.assertGreater(m["change_6m_pct"], 0)
        self.assertGreater(m["change_1y_pct"], 0)
        self.assertGreater(m["ytd_pct"], 0)
        self.assertLessEqual(len(m["sparkline"]), 65)

    def test_compute_price_metrics_downtrend_and_empty(self):
        self.assertEqual(ud.compute_price_metrics([]), {})
        series = self._build_linear_series(days=260, start=200.0, step=-0.4)
        m = ud.compute_price_metrics(series)
        self.assertEqual(m["trend"], "Downtrend")
        self.assertLess(m["change_1m_pct"], 0)
        self.assertLess(m["vs_200d_pct"], 0)

    def test_compute_price_metrics_pullback_and_recovery(self):
        # Pullback in Uptrend: close <= sma50, close > sma200
        base = datetime(2025, 6, 1)
        pullback = []
        for i in range(250):
            dt = (base + timedelta(days=i)).strftime("%Y-%m-%d")
            c = 100.0 + i * 0.5 if i < 230 else 215.0 - (i - 229) * 1.2
            pullback.append((dt, c, c + 1.0, c - 1.0))
        self.assertEqual(ud.compute_price_metrics(pullback)["trend"], "Pullback in Uptrend")

        # Recovery Attempt: close > sma50, close <= sma200
        recov = []
        for i in range(250):
            dt = (base + timedelta(days=i)).strftime("%Y-%m-%d")
            c = 250.0 - i * 0.5 if i < 230 else 135.0 + (i - 229) * 1.2
            recov.append((dt, c, c + 1.0, c - 1.0))
        self.assertEqual(ud.compute_price_metrics(recov)["trend"], "Recovery Attempt")

    def test_compute_ratio_series_aligns_dates_and_handles_empty(self):
        num = [("2026-01-01", 10.0, 10.0, 10.0), ("2026-01-02", 12.0, 12.0, 12.0), ("2026-01-03", 15.0, 15.0, 15.0)]
        den = [("2026-01-01", 2.0, 2.0, 2.0), ("2026-01-02", 0.0, 0.0, 0.0), ("2026-01-03", 3.0, 3.0, 3.0)]
        res = ud.compute_ratio_series(num, den, multiplier=1.0)
        self.assertEqual(res["value"], 5.0)
        self.assertEqual(len(res["sparkline"]), 2)
        self.assertIsNone(ud.compute_ratio_series([], den))

    def test_composite_fear_greed_bounds_and_hyg_fallback(self):
        calm = ud.compute_composite_fear_greed(12.0, 2.8, {"price": 600, "sma_125": 560}, 2.0, 1.5)
        panic = ud.compute_composite_fear_greed(45.0, 7.5, {"price": 450, "sma_125": 550}, -5.0, -4.0)
        proxy = ud.compute_composite_fear_greed(20.0, None, {"price": 500, "sma_125": 500}, 0.0, -2.0)
        self.assertGreater(calm["score"], 75)
        self.assertLess(panic["score"], 25)
        self.assertTrue(proxy["is_proxy"])
        self.assertTrue(any("HYG/IEF" in c["name"] for c in proxy["components"]))

    def test_macro_regime_all_bands(self):
        t = {"vix_calm": 15, "vix_elevated": 22, "vix_stress": 30, "hy_oas_benign": 3.5, "hy_oas_caution": 4.5, "hy_oas_crisis": 6.0, "real_yield_tight": 2.0}
        risk_on = ud.compute_macro_regime(
            {"sp500": {"vs_200d_pct": 8.0}},
            {"hy_oas": {"value": 3.0}, "t10y2y": {"value": 0.6}, "real10y": {"value": 1.0}},
            {"vix": {"price": 13.5}},
            {"breadth_rsp_spy": {"change_3m_pct": 2.5}},
            {"score": 68.0},
            t,
        )
        self.assertEqual(risk_on["label"], "Risk-On Expansion")

        caution = ud.compute_macro_regime(
            {"sp500": {"vs_200d_pct": 1.5}},
            {"hy_oas": {"value": 4.8}, "t10y2y": {"value": -0.2}, "real10y": {"value": 2.2}},
            {"vix": {"price": 19.0}},
            {"breadth_rsp_spy": {"change_3m_pct": -2.5}},
            {"score": 45.0},
            t,
        )
        self.assertEqual(caution["label"], "Late-Cycle Caution")

        capitulation = ud.compute_macro_regime(
            {"sp500": {"vs_200d_pct": -12.0}},
            {"hy_oas": {"value": 7.2}, "t10y2y": {"value": -0.6}, "real10y": {"value": 2.6}},
            {"vix": {"price": 42.0}},
            {"breadth_rsp_spy": {"change_3m_pct": -6.0}},
            {"score": 14.0},
            t,
        )
        self.assertEqual(capitulation["label"], "Capitulation / Hunting Zone")

        defensive = ud.compute_macro_regime(
            {"sp500": {"vs_200d_pct": -12.0}},
            {"hy_oas": {"value": 7.2}, "t10y2y": {"value": -0.6}, "real10y": {"value": 2.6}},
            {"vix": {"price": 42.0}},
            {"breadth_rsp_spy": {"change_3m_pct": -6.0}},
            {"score": 52.0},
            t,
        )
        self.assertEqual(defensive["label"], "Defensive / Risk-Off")


class TestMockedFetchers(unittest.TestCase):
    def test_fetch_fred_series_parses_csv_and_scales(self):
        csv_body = (
            "DATE,WALCL\n"
            "2026-01-01,7000000\n"
            "2026-01-02,.\n"
            "2026-01-03,6900000\n"
            "2026-01-03,6850000\n"  # duplicate keeps latest
        )
        fake_session = mock.MagicMock()
        fake_session.get.return_value = MockResponse(200, text=csv_body)
        with mock.patch.object(ud, "SESSION", fake_session), mock.patch.object(ud.time, "sleep"):
            res = ud.fetch_fred_series("WALCL", scale=0.001)
        self.assertIsNotNone(res)
        self.assertEqual(res["value"], 6850.0)
        self.assertEqual(res["prev_value"], 7000.0)
        self.assertEqual(res["delta_1d"], -150.0)

    def test_fetch_fred_series_retries_on_failure(self):
        fake_session = mock.MagicMock()
        fake_session.get.side_effect = [
            MockResponse(500),
            MockResponse(200, text="DATE,DGS10\n2026-12-20,4.25\n2026-12-23,4.30\n"),
        ]
        with mock.patch.object(ud, "SESSION", fake_session), mock.patch.object(ud.time, "sleep"):
            res = ud.fetch_fred_series("DGS10")
        self.assertEqual(res["value"], 4.3)
        self.assertEqual(fake_session.get.call_count, 2)

    def test_fetch_yahoo_v8_series_cleans_nulls(self):
        payload = {
            "chart": {
                "result": [
                    {
                        "timestamp": [1735689600, 1735776000, 1735776000],
                        "indicators": {
                            "quote": [
                                {
                                    "close": [100.0, None, 105.0],
                                    "high": [101.0, None, 106.0],
                                    "low": [99.0, None, 104.0],
                                }
                            ]
                        },
                    }
                ]
            }
        }
        fake_session = mock.MagicMock()
        fake_session.get.return_value = MockResponse(200, json_data=payload)
        with mock.patch.object(ud, "SESSION", fake_session):
            rows = ud.fetch_yahoo_v8_series("AAPL", "1y")
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[-1][1], 105.0)

    def test_fetch_cnn_fear_greed_success_and_fallback(self):
        ok_payload = {
            "fear_and_greed": {
                "score": 41.2,
                "rating": "fear",
                "previous_close": 44.0,
                "previous_1_week": 51.0,
                "previous_1_month": 60.0,
                "previous_1_year": 70.0,
                "timestamp": "2026-12-24T12:00:00+00:00",
            },
            "fear_and_greed_historical": {"data": [{"x": 1735689600000, "y": 41.2}]},
        }
        fake_session = mock.MagicMock()
        fake_session.get.return_value = MockResponse(200, json_data=ok_payload)
        with mock.patch.object(ud, "SESSION", fake_session):
            fg = ud.fetch_cnn_fear_greed()
        self.assertEqual(fg["score"], 41.2)
        self.assertFalse(fg["is_proxy"])
        self.assertEqual(fg["rating"], "Fear")

        fake_session.get.side_effect = RuntimeError("blocked")
        with mock.patch.object(ud, "SESSION", fake_session), mock.patch.object(ud.time, "sleep"):
            self.assertIsNone(ud.fetch_cnn_fear_greed())

    def test_add_ticker_rejects_invalid_characters(self):
        with mock.patch.object(ud, "fetch_symbol_bundle") as mock_fetch:
            ud.add_ticker_to_watchlist("AAPL; rm -rf /")
            ud.add_ticker_to_watchlist("../../etc/passwd")
            mock_fetch.assert_not_called()

    def test_append_daily_log_deduplicates_same_date(self):
        with tempfile.TemporaryDirectory() as td:
            log_path = Path(td) / "daily_log.jsonl"
            snap1 = {
                "updated_at": "2026-12-24T16:00:00Z",
                "regime": {"score": 60, "label": "Selective"},
                "fear_greed": {"score": 50},
                "indices": {"sp500": {"price": 6000}},
                "macro_assets": {},
                "fred": {},
            }
            snap2 = {**snap1, "regime": {"score": 62, "label": "Selective"}}
            with mock.patch.object(ud, "HISTORY_DIR", Path(td)), mock.patch.object(ud, "DAILY_LOG_PATH", log_path):
                ud.append_daily_log(snap1)
                ud.append_daily_log(snap2)
            lines = [json.loads(l) for l in log_path.read_text().splitlines() if l.strip()]
            self.assertEqual(len(lines), 1)
            self.assertEqual(lines[0]["regime_score"], 62)


class TestConfigsHtmlAndValidator(unittest.TestCase):
    def test_macro_config_and_watchlist_integrity(self):
        mc = json.loads((ROOT / "config" / "macro_config.json").read_text(encoding="utf-8"))
        wl = json.loads((ROOT / "config" / "watchlist.json").read_text(encoding="utf-8"))

        idx_ids = [i["id"] for i in mc["indices"]]
        self.assertEqual(len(idx_ids), len(set(idx_ids)))
        for req in ("sp500", "nasdaq100", "tsx"):
            self.assertIn(req, idx_ids)

        fred_ids = [f["id"] for f in mc["fred_series"]]
        self.assertEqual(len(fred_ids), len(set(fred_ids)))
        self.assertIn("hy_oas", fred_ids)
        self.assertIn("dgs10y", fred_ids)
        self.assertIn("real10y", fred_ids)

        wl_syms = [t["symbol"].upper() for t in wl["tickers"]]
        self.assertEqual(len(wl_syms), len(set(wl_syms)))
        self.assertGreaterEqual(len(wl_syms), 10)

        ai = json.loads((ROOT / "config" / "ai_thesis.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(ai["value_chain"]), 3)
        self.assertGreaterEqual(len(ai["bull_pillars"]), 3)
        self.assertGreaterEqual(len(ai["risk_checklist"]), 3)
        for layer in ai["value_chain"]:
            for t in layer["tickers"]:
                self.assertIn(
                    t["symbol"].upper(),
                    wl_syms,
                    f"AI thesis ticker {t['symbol']} missing from config/watchlist.json",
                )

    def test_workflow_schedule_and_pages_trigger(self):
        upd = (ROOT / ".github" / "workflows" / "update-market-data.yml").read_text(encoding="utf-8")
        dep = (ROOT / ".github" / "workflows" / "deploy-pages.yml").read_text(encoding="utf-8")
        self.assertIn('cron: "30 10 * * *"', upd)
        self.assertIn("--require-live", upd)
        self.assertIn("workflow_run:", dep)
        self.assertIn("Update Market Data", dep)
        self.assertIn("DASHBOARD_PASSWORD", dep)

    def test_index_html_ids_and_assets_match_app_js(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        js = (ROOT / "assets" / "app.js").read_text(encoding="utf-8")
        html_ids = set(re.findall(r'id="([^"]+)"', html))
        js_ids = set(re.findall(r'getElementById\("([^"]+)"\)', js))
        self.assertEqual(js_ids - html_ids, set(), f"Missing DOM IDs: {js_ids - html_ids}")

        refs = re.findall(r'(?:src|href)="((?!https?://|#|mailto:)[^"]+)"', html)
        for ref in refs:
            self.assertTrue((ROOT / ref).exists(), f"Missing local asset: {ref}")

    def test_validator_rejects_bad_snapshots(self):
        valid_path = ROOT / "data" / "market_data.json"
        valid_res = subprocess.run([sys.executable, str(ROOT / "scripts" / "validate_data.py")], capture_output=True, text=True)
        self.assertEqual(valid_res.returncode, 0, valid_res.stderr)

        # --require-live must fail on demo seed
        live_res = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "validate_data.py"), "--require-live"],
            capture_output=True,
            text=True,
        )
        if json.loads(valid_path.read_text()).get("is_demo_seed"):
            self.assertNotEqual(live_res.returncode, 0)

    def test_validator_catches_duplicates_and_bad_values(self):
        import validate_data as vd
        good = json.loads((ROOT / "data" / "market_data.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as td:
            dp = Path(td) / "market_data.json"
            jp = Path(td) / "market_data.js"
            jp.write_text("window.MARKET_DATA = {};\n", encoding="utf-8")

            bad_dup = json.loads(json.dumps(good))
            bad_dup["watchlist"].append(bad_dup["watchlist"][0])
            dp.write_text(json.dumps(bad_dup), encoding="utf-8")
            with mock.patch.object(vd, "DATA_PATH", dp), mock.patch.object(vd, "JS_PATH", jp):
                self.assertEqual(vd.main([]), 1)

            bad_yield = json.loads(json.dumps(good))
            bad_yield["fred"]["dgs10y"]["value"] = 99.0
            dp.write_text(json.dumps(bad_yield), encoding="utf-8")
            with mock.patch.object(vd, "DATA_PATH", dp), mock.patch.object(vd, "JS_PATH", jp):
                self.assertEqual(vd.main([]), 1)


class TestEncryptionBuilder(unittest.TestCase):
    def test_extract_body_and_gate_html(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        body = bes.extract_body_inner_html(html)
        self.assertNotIn("data/market_data.js", body)
        self.assertNotIn("assets/app.js", body)
        for page_id in ("page-overview", "page-equities", "page-bonds-oil-credit", "page-macro", "page-ai-thesis", "page-lab"):
            self.assertIn(page_id, body)

        dummy = {"v": 1, "alg": "AES-256-GCM", "kdf": "PBKDF2-SHA256", "iter": 310000, "salt": "AA==", "iv": "AA==", "ct": "AA=="}
        gate = bes.build_gate_html(dummy, "body{}")
        self.assertIn("crypto.subtle.decrypt", gate)
        self.assertIn("PBKDF2", gate)
        self.assertNotIn("NVDA", gate)

    @unittest.skipUnless(HAS_CRYPTO, "cryptography package not installed locally (always runs in GitHub Actions CI)")
    def test_aes_256_gcm_roundtrip_and_wrong_password_rejected(self):
        from cryptography.exceptions import InvalidTag
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

        secret = b'{"tickers":["AAPL","CSU.TO"],"price":4520}'
        enc = bes.encrypt_payload(secret, "StrongPass!2026")
        self.assertEqual(enc["alg"], "AES-256-GCM")
        self.assertEqual(enc["iter"], 310_000)

        def attempt_decrypt(pw: str) -> bytes:
            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=base64.b64decode(enc["salt"]),
                iterations=enc["iter"],
            )
            key = kdf.derive(pw.encode("utf-8"))
            return AESGCM(key).decrypt(base64.b64decode(enc["iv"]), base64.b64decode(enc["ct"]), None)

        self.assertEqual(attempt_decrypt("StrongPass!2026"), secret)
        with self.assertRaises(InvalidTag):
            attempt_decrypt("WrongPassword!")


if __name__ == "__main__":
    unittest.main()
