# Super Adventure — Macro & Equity Portfolio Dashboard

A colorful, zero-build HTML dashboard built for long-term wealth compounding (**\$100K → \$10M**), updated **automatically every trading day via GitHub Actions** with zero API keys required.

## What's Included

- **Macro Regime Command Center**: 0–100 composite regime score synthesizing credit spreads, equity trend, volatility, yield curve, 10Y real yields, and breadth — with portfolio posture & allocation hints.
- **Fear & Greed Index**: CNN Fear & Greed gauge (with transparent automatic Macro Composite Proxy fallback if CNN blocks cloud runner IPs).
- **Core Equity Benchmarks**: **S&P 500 (`^GSPC`)**, **Nasdaq 100 (`^NDX`)**, **S&P/TSX Composite (`^GSPTSE`)**, and **Russell 2000 (`^RUT`)** — featuring YTD %, 1W/1M/3M/6M/1Y gains, **Historic All-Time High & Low side panel**, 52W range bar, trend vs 200D MA, and 1Y SVG curves.
- **Bonds, Yield Curve & Credit Spreads (FRED Public CSV)**:
  - US Treasury Yields: 3M, 2Y, 5Y, 10Y, 30Y + interactive SVG Yield Curve chart.
  - Spreads & Real Rates: `10Y–2Y`, `10Y–3M`, **10Y Real Yield (TIPS `DFII10`)**.
  - Credit Spreads: **US High Yield OAS (`BAMLH0A0HYM2`)** & **IG OAS (`BAMLC0A0CM`)**.
  - Macro Liquidity: **Fed Balance Sheet (`WALCL`)**.
- **Commodities, FX & Institutional Ratios**:
  - WTI Oil, Brent Oil, Gold, Copper, DXY, **USD/CAD**, VIX, VIX3M.
  - Ratios: Copper/Gold, WTI/Gold, Breadth (`RSP/SPY`), Credit Proxy (`HYG/IEF`), `VIX/VIX3M`, Brent–WTI spread.
- **Interactive Stock Tracker & Screener**:
  - Tracks **1W, 1M, 3M, 6M, 1Y gains**, **52W High/Low + visual range bar**, **Trailing & Forward P/E**, Market Cap, Beta, Dividend Yield, **200D Trend**, and **1Y Alpha vs S&P 500**.
  - Instant search, category filters (`All`, `Compounders`, `Growth / AI`, `TSX`, `ETFs`), sortable columns, and click-to-open detail modal.
  - **Custom Ticker Tracking**: Add any US or TSX ticker (`.TO`) right from the UI or permanently via GitHub Actions `workflow_dispatch` input `add_ticker`.
- **\$100K → \$10M Compounding Lab**: Interactive CAGR & monthly contribution curve + drawdown recovery math.
- **Veteran Analyst Playbook**: See [ANALYST_PLAYBOOK.md](./ANALYST_PLAYBOOK.md) for what we added and what noise we removed.

---

## Architecture (Scalable & Zero-Cost)

```text
config/
  macro_config.json         # Indices, macro assets, FRED series & regime thresholds
  watchlist.json            # Curated US + TSX tickers updated daily
scripts/
  update_data.py            # Multi-source resilient fetcher (Yahoo + FRED CSV + CNN)
  validate_data.py          # Strict schema & sanity check run before CI commits
  seed_demo_data.py         # Offline preview seed generator (is_demo_seed=true)
data/
  market_data.json          # Versioned JSON snapshot (fetch/API friendly)
  market_data.js            # Zero-CORS JS wrapper (works even by opening index.html directly!)
  history/daily_log.jsonl   # Append-only daily regime & macro history log
.github/workflows/
  update-market-data.yml    # Daily Mon-Fri 22:30 UTC cron + manual dispatch w/ add_ticker
  deploy-pages.yml          # Automated GitHub Pages deployment
index.html                  # Executive dashboard UI
assets/styles.css           # Vibrant dark/light responsive design system
assets/app.js               # Pure inline-SVG charts, screener, modal & calculator
```

---

## Setup Daily Automation & Live Hosting (2 Minutes)

### 1. Push this repo to GitHub
```bash
git add .
git commit -m "feat: add macro & equity portfolio dashboard with daily GitHub Actions"
git push origin main
```

### 2. Add your Dashboard Password (Required for Encrypted GitHub Pages)
Your deployed HTML page is encrypted with **AES-256-GCM + PBKDF2-SHA256 (310,000 iterations)** via [build_encrypted_site.py](./scripts/build_encrypted_site.py). Zero plaintext prices, tickers, or HTML are uploaded to GitHub Pages.

1. Go to your repo **Settings → Secrets and variables → Actions → New repository secret**.
2. Name: **`DASHBOARD_PASSWORD`**
3. Value: A strong shared password (8+ characters) for your ~10 authorized users.
4. Go to **Settings → Actions → General → Workflow permissions** → select **Read and write permissions** → Save.
5. Go to **Settings → Pages → Build and deployment → Source** → select **GitHub Actions**.

> **Important repo privacy note:** If the GitHub repository itself is **public**, someone could view `data/market_data.json` directly in the GitHub repo view even though GitHub Pages is encrypted. Keep the repo **Private** (with GitHub Pro Pages, or Cloudflare Pages + free Access email OTP for up to 50 users).

### 3. Trigger your first live sync
1. Open the **Actions** tab → **Update Market Data** → **Run workflow**.
2. Once finished, it validates the data, replaces the preview seed with real live quotes, commits `data/`, and triggers **Deploy Dashboard to GitHub Pages**.
3. From then on, it automatically updates **every morning at 10:30 UTC (6:30 AM EDT / 5:30 AM EST)** so everything is ready well before **8:00 AM ET** year-round (accounting for DST & GitHub Actions cron jitter).

### Dashboard Pages (6 Hash-Routed Tabs — Single Password Unlock!)
- **`#overview`**: 1-minute morning brief — Macro Regime Score, Fear & Greed, S&P 500 / Nasdaq 100 / TSX strip & key macro pulse.
- **`#equities`**: Full S&P 500, Nasdaq 100, TSX & Russell 2000 cards (with historic ATH/ATL side panels) + sortable/filterable stock screener.
- **`#bonds-oil-credit`**: US Treasury Yield Curve (3M–30Y), `10Y–2Y`, `10Y–3M`, 10Y Real Yield, HY/IG Credit Spreads, Fed Balance Sheet, WTI/Brent Oil, Gold & Copper.
- **`#macro`**: Regime vs Fear & Greed daily history, sentiment drivers, DXY, USD/CAD, VIX / VIX3M & institutional ratios (`RSP/SPY`, Copper/Gold, etc.).
- **`#ai-thesis`**: 4-layer AI value chain (Compute, Hyperscalers, Power/Grid, Software) configured in `config/ai_thesis.json`, plus interactive bull/risk checklists.
- **`#lab`**: Interactive \$100K → \$10M compounding lab, drawdown recovery math & Signal vs Noise playbook.

### Adding a New Stock Ticker Permanently
Option A (easiest, from your phone or browser):
- Go to **Actions → Update Market Data → Run workflow**
- Enter a ticker in **`add_ticker`** (e.g. `AMD`, `PLTR`, `BN.TO`, `ATD.TO`) → click **Run workflow**.

Option B:
- Edit `config/watchlist.json` and commit — the next workflow run picks it up automatically.

---

## Running Locally

Open `index.html` directly in any browser (works with zero server thanks to `data/market_data.js`), or run a live update locally:

```bash
python3 -m pip install -r scripts/requirements.txt
python3 scripts/update_data.py
python3 scripts/validate_data.py
```

---

## Disclaimer
Educational and analytical decision-support tool only — not licensed financial advice. Verify all market data with your brokerage before making investment decisions.
