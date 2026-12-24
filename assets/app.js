/* Super Adventure Portfolio Dashboard — 6-Tab Hash-Routed SPA (Zero Dependencies) */
(function () {
  "use strict";

  const CUSTOM_TICKERS_KEY = "super_adventure_custom_tickers_v1";
  const AI_CHECKS_KEY = "super_adventure_ai_checks_v1";
  const THEME_KEY = "super_adventure_theme";
  const VALID_TABS = ["overview", "equities", "bonds-oil-credit", "macro", "ai-thesis", "lab"];

  let DATA = window.MARKET_DATA || null;
  let sortState = { key: "change_1y_pct", dir: "desc" };
  let activeCategory = "All";
  let searchQuery = "";

  // -------- Formatting Helpers --------
  function fmtNum(v, digits = 2) {
    if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
    return Number(v).toLocaleString("en-US", {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    });
  }

  function fmtPct(v, showPlus = true) {
    if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
    const num = Number(v);
    const sign = showPlus && num > 0 ? "+" : "";
    return `${sign}${num.toFixed(2)}%`;
  }

  function fmtCap(v) {
    if (!v || Number.isNaN(Number(v))) return "—";
    const n = Number(v);
    if (n >= 1e12) return `$${(n / 1e12).toFixed(2)}T`;
    if (n >= 1e9) return `$${(n / 1e9).toFixed(1)}B`;
    if (n >= 1e6) return `$${(n / 1e6).toFixed(0)}M`;
    return `$${n.toLocaleString("en-US")}`;
  }

  function clsPct(v) {
    if (v === null || v === undefined) return "";
    return Number(v) >= 0 ? "pos" : "neg";
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function trendPillClass(trend) {
    if (!trend) return "pill-muted";
    const t = trend.toLowerCase();
    if (t.includes("strong uptrend")) return "pill-emerald";
    if (t.includes("pullback")) return "pill-sky";
    if (t.includes("recovery")) return "pill-amber";
    if (t.includes("downtrend")) return "pill-rose";
    return "pill-muted";
  }

  function convictionPillClass(conv) {
    const c = (conv || "").toLowerCase();
    if (c === "core") return "pill-emerald";
    if (c === "tactical") return "pill-amber";
    if (c.includes("valuation")) return "pill-rose";
    return "pill-sky";
  }

  // -------- Inline SVG Builders (fast & offline-safe) --------
  function buildSparklineSVG(points, color = "#38bdf8", height = 56, fill = true) {
    if (!Array.isArray(points) || points.length < 2) {
      return `<div style="height:${height}px;display:grid;place-items:center;font-size:0.7rem;color:var(--text-muted)">No curve</div>`;
    }
    const vals = points.map((p) => Number(p.value));
    const min = Math.min(...vals);
    const max = Math.max(...vals);
    const span = max - min || 1;
    const w = 260;
    const pad = 4;
    const coords = vals.map((v, i) => {
      const x = (i / (vals.length - 1)) * w;
      const y = height - pad - ((v - min) / span) * (height - pad * 2);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    });
    const linePath = `M ${coords.join(" L ")}`;
    const areaPath = `${linePath} L ${w},${height} L 0,${height} Z`;
    const gradId = `sg_${Math.random().toString(36).slice(2, 9)}`;
    return `
      <svg viewBox="0 0 ${w} ${height}" width="100%" height="${height}" preserveAspectRatio="none" aria-hidden="true">
        <defs>
          <linearGradient id="${gradId}" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="${color}" stop-opacity="0.38" />
            <stop offset="100%" stop-color="${color}" stop-opacity="0.02" />
          </linearGradient>
        </defs>
        ${fill ? `<path d="${areaPath}" fill="url(#${gradId})" />` : ""}
        <path d="${linePath}" fill="none" stroke="${color}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" />
      </svg>
    `;
  }

  function buildRegimeRingSVG(score, colorName) {
    const colorMap = { emerald: "#10b981", sky: "#38bdf8", amber: "#f59e0b", rose: "#f43f5e" };
    const stroke = colorMap[colorName] || "#38bdf8";
    const r = 58;
    const circ = 2 * Math.PI * r;
    const pct = Math.max(0, Math.min(100, Number(score) || 0));
    const offset = circ - (pct / 100) * circ;
    return `
      <svg viewBox="0 0 140 140" width="100%" height="100%">
        <circle cx="70" cy="70" r="${r}" fill="none" stroke="rgba(148,163,184,0.18)" stroke-width="12" />
        <circle cx="70" cy="70" r="${r}" fill="none" stroke="${stroke}" stroke-width="12"
          stroke-linecap="round" stroke-dasharray="${circ}" stroke-dashoffset="${offset}"
          transform="rotate(-90 70 70)" />
        <text x="70" y="67" text-anchor="middle" fill="currentColor" font-family="JetBrains Mono, monospace" font-size="30" font-weight="800">${pct.toFixed(0)}</text>
        <text x="70" y="88" text-anchor="middle" fill="var(--text-muted)" font-family="Inter, sans-serif" font-size="11" font-weight="700">OUT OF 100</text>
      </svg>
    `;
  }

  function buildFearGreedGaugeSVG(score) {
    const s = Math.max(0, Math.min(100, Number(score) || 50));
    const angleDeg = -180 + (s / 100) * 180;
    const rad = (angleDeg * Math.PI) / 180;
    const cx = 140, cy = 132, r = 92;
    const nx = cx + r * Math.cos(rad);
    const ny = cy + r * Math.sin(rad);
    return `
      <svg viewBox="0 0 280 155" width="100%" height="150">
        <defs>
          <linearGradient id="fgGrad" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stop-color="#f43f5e" />
            <stop offset="28%" stop-color="#f97316" />
            <stop offset="50%" stop-color="#eab308" />
            <stop offset="75%" stop-color="#84cc16" />
            <stop offset="100%" stop-color="#10b981" />
          </linearGradient>
        </defs>
        <path d="M 32 132 A 108 108 0 0 1 248 132" fill="none" stroke="rgba(148,163,184,0.16)" stroke-width="20" stroke-linecap="round" />
        <path d="M 32 132 A 108 108 0 0 1 248 132" fill="none" stroke="url(#fgGrad)" stroke-width="18" stroke-linecap="round" />
        <text x="24" y="150" fill="var(--text-muted)" font-size="9" font-weight="700">FEAR</text>
        <text x="140" y="15" text-anchor="middle" fill="var(--text-muted)" font-size="9" font-weight="700">NEUTRAL</text>
        <text x="256" y="150" text-anchor="end" fill="var(--text-muted)" font-size="9" font-weight="700">GREED</text>
        <line x1="${cx}" y1="${cy}" x2="${nx.toFixed(1)}" y2="${ny.toFixed(1)}" stroke="currentColor" stroke-width="4" stroke-linecap="round" />
        <circle cx="${cx}" cy="${cy}" r="8" fill="currentColor" />
      </svg>
    `;
  }

  function buildRangeBarHTML(low, high, pos, fmtFn) {
    const p = Math.max(0, Math.min(100, Number(pos) || 50));
    return `
      <div class="range-wrap">
        <div class="range-bar">
          <div class="range-fill" style="width:${p}%"></div>
          <div class="range-marker" style="left:${p}%"></div>
        </div>
        <div class="range-labels">
          <span>${fmtFn(low)}</span>
          <span>${fmtFn(high)}</span>
        </div>
      </div>
    `;
  }

  function buildAssetCardHTML(m) {
    return `
      <div class="card macro-card" style="--accent:${m.color || "#38bdf8"}">
        <div class="card-header" style="margin-bottom:4px;">
          <div>
            <div class="card-kicker">${escapeHtml(m.symbol)} · ${escapeHtml(m.category)}</div>
            <div style="font-weight:700;font-size:0.95rem;">${escapeHtml(m.name)}</div>
          </div>
        </div>
        <div>
          <span class="macro-price">${fmtNum(m.price, m.id === "usdcad" ? 3 : 2)}</span>
          <span class="macro-unit">${escapeHtml(m.unit || "")}</span>
        </div>
        <div class="macro-meta">
          <span class="${clsPct(m.change_1d_pct)}">1D ${fmtPct(m.change_1d_pct)}</span>
          <span class="${clsPct(m.change_1m_pct)}">1M ${fmtPct(m.change_1m_pct)}</span>
          <span class="${clsPct(m.ytd_pct)}">YTD ${fmtPct(m.ytd_pct)}</span>
        </div>
        <div style="height:46px;">${buildSparklineSVG(m.sparkline, m.color || "#38bdf8", 46, true)}</div>
        ${m.low_52w !== undefined ? buildRangeBarHTML(m.low_52w, m.high_52w, m.range_52w_pos, (v) => fmtNum(v, m.id === "usdcad" ? 2 : 1)) : ""}
        <p class="macro-note">${escapeHtml(m.analyst_note || "")}</p>
      </div>`;
  }

  function buildRatioCardHTML(r) {
    return `
      <div class="card ratio-card">
        <div class="card-kicker">MACRO RATIO</div>
        <div style="font-weight:800;font-size:0.95rem;">${escapeHtml(r.name)}</div>
        <div style="display:flex;align-items:baseline;justify-content:space-between;gap:10px;">
          <strong class="mono" style="font-size:1.35rem;">${fmtNum(r.value, 3)}${r.unit === "$/bbl" ? " $/bbl" : ""}</strong>
          <span class="mono ${clsPct(r.change_3m_pct)}" style="font-size:0.75rem;">${r.change_3m_pct !== undefined ? `3M ${fmtPct(r.change_3m_pct)}` : ""}</span>
        </div>
        ${r.sparkline ? `<div style="height:38px;">${buildSparklineSVG(r.sparkline, "#c084fc", 38, true)}</div>` : ""}
        <p class="macro-note">${escapeHtml(r.analyst_note || "")}</p>
      </div>`;
  }

  // -------- Local Storage Helpers --------
  function loadJSON(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch {
      return fallback;
    }
  }

  function saveJSON(key, val) {
    localStorage.setItem(key, JSON.stringify(val));
  }

  // -------- Hash-Routed Tab Navigation --------
  function switchTab(tabId) {
    const target = VALID_TABS.includes(tabId) ? tabId : "overview";
    document.querySelectorAll(".page-view").forEach((el) => {
      if (el.dataset.page === target) el.classList.add("active");
      else el.classList.remove("active");
    });
    document.querySelectorAll("#page-nav .nav-tab").forEach((el) => {
      if (el.dataset.tab === target) el.classList.add("active");
      else el.classList.remove("active");
    });
    if (window.location && window.location.hash !== `#${target}` && typeof history !== "undefined" && history.replaceState) {
      history.replaceState(null, "", `#${target}`);
    }
    if (typeof window.scrollTo === "function") {
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  }

  function bindTabs() {
    document.querySelectorAll("#page-nav .nav-tab").forEach((link) => {
      link.addEventListener("click", (e) => {
        if (e && typeof e.preventDefault === "function") e.preventDefault();
        switchTab(link.dataset.tab);
      });
    });
    if (typeof window.addEventListener === "function") {
      window.addEventListener("hashchange", () => {
        const hashTab = (window.location.hash || "").replace(/^#/, "");
        switchTab(hashTab);
      });
    }
    const initial = window.location && window.location.hash ? window.location.hash.replace(/^#/, "") : "overview";
    switchTab(initial);
  }

  // -------- Render Header & Banner --------
  function renderHeader() {
    const updatedEl = document.getElementById("last-updated");
    const ts = DATA.updated_at ? new Date(DATA.updated_at).toLocaleString() : "Unknown";
    updatedEl.textContent = `Updated: ${ts}${DATA.is_demo_seed ? " · Preview Seed" : ""}`;

    const pill = document.getElementById("data-source-pill");
    pill.textContent = DATA.is_demo_seed
      ? "PREVIEW SEED — Run GitHub Action for Live Data"
      : "Live Daily Feed: Yahoo + FRED + CNN";

    const banner = document.getElementById("status-banner");
    const bannerText = document.getElementById("banner-text");
    if (DATA.is_demo_seed) {
      banner.classList.remove("hidden");
      bannerText.innerHTML =
        `⚡ <strong>Preview Snapshot Loaded:</strong> Showing realistic sample data for visual inspection. ` +
        `Run <strong>GitHub Actions → Update Market Data</strong> to pull live daily quotes (runs every morning by 8:00 AM ET).`;
    } else if (DATA.warnings && DATA.warnings.length > 0) {
      banner.classList.remove("hidden");
      bannerText.textContent = `⚠️ ${DATA.warnings.length} feed warning(s) on last sync — cached values shown where needed.`;
    }
  }

  // -------- Page 1: Overview --------
  function renderOverview() {
    const reg = DATA.regime || {};
    const badge = document.getElementById("regime-badge");
    badge.className = `pill pill-${reg.color || "sky"}`;
    badge.textContent = reg.label || "Neutral";

    document.getElementById("regime-ring-container").innerHTML = buildRegimeRingSVG(reg.score, reg.color);
    document.getElementById("allocation-hint").textContent = reg.allocation_hint || "Balanced Allocation";
    document.getElementById("regime-posture").textContent = reg.posture || "";

    document.getElementById("regime-signals-grid").innerHTML = (reg.signals || [])
      .map(
        (s) => `
        <div class="signal-chip" title="${escapeHtml(s.takeaway)}">
          <div class="sig-top">
            <span class="sig-name">${escapeHtml(s.name)}</span>
            <span class="signal-dot dot-${escapeHtml(s.status)}"></span>
          </div>
          <span class="sig-val">${escapeHtml(s.reading)}</span>
          <span class="sig-note">${escapeHtml(s.takeaway)}</span>
        </div>`
      )
      .join("");

    // Fear & Greed
    const fg = DATA.fear_greed || {};
    const score = Number(fg.score) || 0;
    document.getElementById("fg-source-badge").textContent = fg.source || "Sentiment";
    document.getElementById("fg-gauge-container").innerHTML = buildFearGreedGaugeSVG(score);
    document.getElementById("fg-score-text").textContent = score.toFixed(1);

    const ratingPill = document.getElementById("fg-rating-pill");
    ratingPill.className = `pill ${score < 35 ? "pill-rose" : score >= 60 ? "pill-emerald" : "pill-amber"}`;
    ratingPill.textContent = fg.rating || "Neutral";

    document.getElementById("fg-comparisons").innerHTML = [
      ["Prev Close", fg.previous_close],
      ["1W Ago", fg.previous_1_week],
      ["1M Ago", fg.previous_1_month],
      ["1Y Ago", fg.previous_1_year],
    ]
      .map(
        ([label, val]) => `
        <div class="fg-comp">
          <span>${label}</span>
          <strong>${val !== null && val !== undefined ? Number(val).toFixed(1) : "—"}</strong>
        </div>`
      )
      .join("");

    // Core Index Strip
    const indices = DATA.indices || {};
    document.getElementById("overview-indices-strip").innerHTML = ["sp500", "nasdaq100", "tsx"]
      .map((id) => indices[id])
      .filter(Boolean)
      .map((idx) => {
        const ytdCls = idx.ytd_pct === null || idx.ytd_pct === undefined ? "pill-muted" : idx.ytd_pct >= 0 ? "pill-emerald" : "pill-rose";
        return `
          <div class="card overview-idx-card" style="--accent:${idx.color || "#38bdf8"}">
            <div class="idx-title-row">
              <div>
                <div class="idx-name">${escapeHtml(idx.name)}</div>
                <div class="idx-symbol">${escapeHtml(idx.symbol)} · ATH ${fmtNum(idx.ath, 0)}</div>
              </div>
              <span class="idx-ytd-badge ${ytdCls}">YTD ${fmtPct(idx.ytd_pct)}</span>
            </div>
            <div class="idx-price-row" style="margin:2px 0;">
              <span class="idx-price" style="font-size:1.55rem;">${fmtNum(idx.price, 2)}</span>
              <span class="mono ${clsPct(idx.change_1d_pct)}" style="font-weight:700">${fmtPct(idx.change_1d_pct)}</span>
              <span class="mono ${clsPct(idx.pct_from_ath)}" style="font-size:0.75rem;">${fmtPct(idx.pct_from_ath)} vs ATH</span>
            </div>
            <div style="height:44px;">${buildSparklineSVG(idx.sparkline, idx.color || "#38bdf8", 44, true)}</div>
          </div>`;
      })
      .join("");

    // Key Macro Pulse Strip
    const f = DATA.fred || {};
    const m = DATA.macro_assets || {};
    const tiles = [
      { label: "US 10Y Yield", val: f.dgs10y ? `${fmtNum(f.dgs10y.value, 2)}%` : "—", sub: f.real10y ? `Real ${fmtNum(f.real10y.value, 2)}%` : "", color: "#38bdf8" },
      { label: "HY Credit OAS", val: f.hy_oas ? `${fmtNum(f.hy_oas.value, 2)}%` : "—", sub: f.hy_oas && f.hy_oas.value < 3.5 ? "Benign" : "Watch", color: f.hy_oas && f.hy_oas.value >= 4.5 ? "#f43f5e" : "#10b981" },
      { label: "WTI Oil", val: m.wti_oil ? `$${fmtNum(m.wti_oil.price, 2)}` : "—", sub: m.wti_oil ? fmtPct(m.wti_oil.ytd_pct) + " YTD" : "", color: "#f97316" },
      { label: "Gold", val: m.gold ? `$${fmtNum(m.gold.price, 0)}` : "—", sub: m.gold ? fmtPct(m.gold.ytd_pct) + " YTD" : "", color: "#eab308" },
      { label: "VIX", val: m.vix ? fmtNum(m.vix.price, 1) : "—", sub: m.vix && m.vix.price > 25 ? "Elevated" : "Calm", color: "#ef4444" },
      { label: "USD / CAD", val: m.usdcad ? fmtNum(m.usdcad.price, 3) : "—", sub: m.usdcad ? fmtPct(m.usdcad.ytd_pct) + " YTD" : "", color: "#14b8a6" },
    ];
    document.getElementById("overview-macro-strip").innerHTML = tiles
      .map(
        (t) => `
        <div class="card pulse-tile" style="--accent:${t.color}">
          <span>${escapeHtml(t.label)}</span>
          <strong>${escapeHtml(t.val)}</strong>
          <small style="color:var(--text-muted)">${escapeHtml(t.sub)}</small>
        </div>`
      )
      .join("");
  }

  // -------- Page 2: Equities --------
  function renderIndices() {
    const grid = document.getElementById("indices-grid");
    const indices = DATA.indices || {};
    grid.innerHTML = ["sp500", "nasdaq100", "tsx", "russell2000"]
      .map((id) => indices[id])
      .filter(Boolean)
      .map((idx) => {
        const ytdCls = idx.ytd_pct === null || idx.ytd_pct === undefined ? "pill-muted" : idx.ytd_pct >= 0 ? "pill-emerald" : "pill-rose";
        return `
          <article class="card index-card" style="--accent:${idx.color || "#38bdf8"}">
            <div class="idx-main">
              <div class="idx-title-row">
                <div>
                  <div class="idx-name">${escapeHtml(idx.name)}</div>
                  <div class="idx-symbol">${escapeHtml(idx.symbol)} · ${escapeHtml(idx.currency)} · ${escapeHtml(idx.role || "")}</div>
                </div>
                <span class="pill ${trendPillClass(idx.trend)}">${escapeHtml(idx.trend || "—")}</span>
              </div>
              <div class="idx-price-row">
                <span class="idx-price">${fmtNum(idx.price, 2)}</span>
                <span class="mono ${clsPct(idx.change_1d_pct)}" style="font-weight:700">${fmtPct(idx.change_1d_pct)}</span>
                <span class="idx-ytd-badge ${ytdCls}">YTD ${fmtPct(idx.ytd_pct)}</span>
              </div>
              <div class="idx-returns-strip">
                <div class="ret-box"><span>1W</span><strong class="${clsPct(idx.change_1w_pct)}">${fmtPct(idx.change_1w_pct)}</strong></div>
                <div class="ret-box"><span>1M</span><strong class="${clsPct(idx.change_1m_pct)}">${fmtPct(idx.change_1m_pct)}</strong></div>
                <div class="ret-box"><span>3M</span><strong class="${clsPct(idx.change_3m_pct)}">${fmtPct(idx.change_3m_pct)}</strong></div>
                <div class="ret-box"><span>6M</span><strong class="${clsPct(idx.change_6m_pct)}">${fmtPct(idx.change_6m_pct)}</strong></div>
                <div class="ret-box"><span>1Y</span><strong class="${clsPct(idx.change_1y_pct)}">${fmtPct(idx.change_1y_pct)}</strong></div>
              </div>
              <div class="idx-spark-box">${buildSparklineSVG(idx.sparkline, idx.color || "#38bdf8", 62, true)}</div>
            </div>
            <aside class="idx-side-panel">
              <div class="historic-block">
                <div class="historic-label">Historic All-Time High</div>
                <div class="historic-val text-emerald">${fmtNum(idx.ath, 2)}</div>
                <div class="historic-sub">${escapeHtml(idx.ath_date || "—")} · <span class="${clsPct(idx.pct_from_ath)}">${fmtPct(idx.pct_from_ath)}</span> from ATH</div>
              </div>
              <div class="historic-block">
                <div class="historic-label">Historic Low (Since ${(idx.history_start || "").slice(0, 4) || "start"})</div>
                <div class="historic-val" style="color:var(--amber)">${fmtNum(idx.atl, 2)}</div>
                <div class="historic-sub">${escapeHtml(idx.atl_date || "—")}</div>
              </div>
              <div>
                <div class="historic-label">52-Week Range (${fmtNum(idx.range_52w_pos, 0)}%ile)</div>
                ${buildRangeBarHTML(idx.low_52w, idx.high_52w, idx.range_52w_pos, (v) => fmtNum(v, 0))}
              </div>
            </aside>
          </article>`;
      })
      .join("");
  }

  // -------- Page 3: Bonds, Oil & Credit --------
  function renderBondsOilCredit() {
    const fred = DATA.fred || {};
    const points = [
      { label: "3M", item: fred.dgs3m },
      { label: "2Y", item: fred.dgs2y },
      { label: "5Y", item: fred.dgs5y },
      { label: "10Y", item: fred.dgs10y },
      { label: "30Y", item: fred.dgs30y },
    ].filter((p) => p.item && p.item.value !== undefined);

    const badges = [];
    if (fred.t10y2y) badges.push(`<span class="pill ${fred.t10y2y.value < 0 ? "pill-rose" : "pill-emerald"}">10Y–2Y: ${fred.t10y2y.value >= 0 ? "+" : ""}${fmtNum(fred.t10y2y.value, 2)}%</span>`);
    if (fred.t10y3m) badges.push(`<span class="pill ${fred.t10y3m.value < 0 ? "pill-amber" : "pill-sky"}">10Y–3M: ${fred.t10y3m.value >= 0 ? "+" : ""}${fmtNum(fred.t10y3m.value, 2)}%</span>`);
    if (fred.real10y) badges.push(`<span class="pill ${fred.real10y.value > 2.0 ? "pill-rose" : "pill-violet"}">Real 10Y: ${fmtNum(fred.real10y.value, 2)}%</span>`);
    document.getElementById("curve-spread-badges").innerHTML = badges.join("");

    const chartBox = document.getElementById("yield-curve-chart");
    if (points.length >= 2) {
      const w = 620, h = 220, padL = 46, padR = 26, padT = 24, padB = 34;
      const vals = points.map((p) => p.item.value);
      const min = Math.floor((Math.min(...vals) - 0.35) * 2) / 2;
      const max = Math.ceil((Math.max(...vals) + 0.35) * 2) / 2;
      const span = max - min || 1;
      const coords = points.map((p, i) => ({
        x: padL + (i / (points.length - 1)) * (w - padL - padR),
        y: padT + (1 - (p.item.value - min) / span) * (h - padT - padB),
        ...p,
      }));
      const lineD = coords.map((c, i) => `${i === 0 ? "M" : "L"} ${c.x.toFixed(1)} ${c.y.toFixed(1)}`).join(" ");
      const areaD = `${lineD} L ${coords[coords.length - 1].x} ${h - padB} L ${coords[0].x} ${h - padB} Z`;
      const gridLines = [0, 0.25, 0.5, 0.75, 1]
        .map((t) => {
          const val = max - t * span;
          const y = padT + t * (h - padT - padB);
          return `<line x1="${padL}" y1="${y}" x2="${w - padR}" y2="${y}" stroke="rgba(148,163,184,0.16)" stroke-dasharray="4 4" /><text x="${padL - 8}" y="${y + 4}" text-anchor="end" fill="var(--text-muted)" font-size="11" font-family="JetBrains Mono">${val.toFixed(1)}%</text>`;
        })
        .join("");
      const dots = coords
        .map(
          (c) => `<circle cx="${c.x}" cy="${c.y}" r="6" fill="#38bdf8" stroke="#0f172a" stroke-width="2" /><text x="${c.x}" y="${c.y - 12}" text-anchor="middle" fill="currentColor" font-size="12" font-weight="700" font-family="JetBrains Mono">${c.item.value.toFixed(2)}%</text><text x="${c.x}" y="${h - 10}" text-anchor="middle" fill="var(--text-muted)" font-size="12" font-weight="700">${c.label}</text>`
        )
        .join("");
      chartBox.innerHTML = `<svg viewBox="0 0 ${w} ${h}" width="100%" height="225"><defs><linearGradient id="ycGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#38bdf8" stop-opacity="0.38" /><stop offset="100%" stop-color="#a855f7" stop-opacity="0.03" /></linearGradient><linearGradient id="ycLine" x1="0%" y1="0%" x2="100%" y2="0%"><stop offset="0%" stop-color="#a855f7" /><stop offset="50%" stop-color="#38bdf8" /><stop offset="100%" stop-color="#10b981" /></linearGradient></defs>${gridLines}<path d="${areaD}" fill="url(#ycGrad)" /><path d="${lineD}" fill="none" stroke="url(#ycLine)" stroke-width="3.2" stroke-linecap="round" />${dots}</svg>`;
    } else {
      chartBox.innerHTML = `<p class="section-desc">Yield curve data unavailable.</p>`;
    }

    document.getElementById("yield-cards-row").innerHTML = points
      .map((p) => {
        const d = p.item.delta_1d;
        const dStr = d !== null && d !== undefined ? `${d >= 0 ? "+" : ""}${(d * 100).toFixed(0)} bps` : "—";
        return `<div class="mini-stat"><span>US ${p.label}</span><strong>${fmtNum(p.item.value, 2)}%</strong><small class="${d > 0 ? "neg" : "pos"}">${dStr}</small></div>`;
      })
      .join("");

    const creditItems = [
      { item: fred.hy_oas, accent: "#10b981", dangerAt: 4.5, warnAt: 3.5, bps: true },
      { item: fred.ig_oas, accent: "#38bdf8", dangerAt: 1.6, warnAt: 1.2, bps: true },
      { item: fred.fed_assets, accent: "#a855f7", dangerAt: 999999, warnAt: 999999, bps: false },
    ].filter((x) => x.item);

    const creditHtml = creditItems
      .map(({ item, accent, dangerAt, warnAt, bps }) => {
        let color = accent;
        let badge = `<span class="pill pill-emerald">Benign</span>`;
        if (bps) {
          if (item.value >= dangerAt) { color = "#f43f5e"; badge = `<span class="pill pill-rose">Stress</span>`; }
          else if (item.value >= warnAt) { color = "#f59e0b"; badge = `<span class="pill pill-amber">Watch</span>`; }
        } else {
          badge = `<span class="pill pill-violet">Liquidity</span>`;
        }
        const valText = bps ? `${fmtNum(item.value, 2)}%` : `$${fmtNum(item.value / 1000, 2)}T`;
        const dFmt = (v) => v === null || v === undefined ? "—" : bps ? `${v >= 0 ? "+" : ""}${(v * 100).toFixed(0)} bps` : `${v >= 0 ? "+" : ""}$${v.toFixed(0)}B`;
        return `
          <div class="card credit-card" style="--accent:${color}">
            <div class="credit-top">
              <div><div class="card-kicker">${escapeHtml(item.series_id)} · ${escapeHtml(item.as_of || "")}</div><div class="card-title">${escapeHtml(item.name)}</div></div>
              ${badge}
            </div>
            <div style="display:flex;align-items:baseline;justify-content:space-between;gap:12px;">
              <div class="credit-val">${valText}</div>
              <div class="credit-deltas"><span>1M: <strong>${dFmt(item.delta_1m)}</strong></span><span>1Y: <strong>${dFmt(item.delta_1y)}</strong></span></div>
            </div>
            <div style="height:44px;">${buildSparklineSVG(item.sparkline, color, 44, true)}</div>
            <p class="credit-note">${escapeHtml(item.analyst_note || "")}</p>
          </div>`;
      })
      .join("");

    const creditProxy = (DATA.ratios || {}).credit_hyg_ief;
    const creditContainer = document.getElementById("credit-cards-container");
    if (creditHtml) {
      creditContainer.innerHTML = creditHtml;
    } else if (creditProxy) {
      const chg3m = creditProxy.change_3m_pct;
      const proxyColor = chg3m !== undefined && chg3m < -2 ? "#f43f5e" : "#10b981";
      creditContainer.innerHTML = `
        <div class="card credit-card" style="--accent:${proxyColor}">
          <div class="credit-top">
            <div><div class="card-kicker">LIVE MARKET PROXY · ${escapeHtml(creditProxy.as_of || "")}</div><div class="card-title">${escapeHtml(creditProxy.name || "HYG / IEF Credit Proxy")}</div></div>
            <span class="pill ${chg3m !== undefined && chg3m < -2 ? "pill-rose" : "pill-amber"}">FRED Fallback</span>
          </div>
          <div style="display:flex;align-items:baseline;justify-content:space-between;gap:12px;">
            <div class="credit-val">${fmtNum(creditProxy.value, 3)}</div>
            <div class="credit-deltas"><span>1M: <strong class="${clsPct(creditProxy.change_1m_pct)}">${fmtPct(creditProxy.change_1m_pct)}</strong></span><span>3M: <strong class="${clsPct(creditProxy.change_3m_pct)}">${fmtPct(creditProxy.change_3m_pct)}</strong></span></div>
          </div>
          <div style="height:44px;">${buildSparklineSVG(creditProxy.sparkline, proxyColor, 44, true)}</div>
          <p class="credit-note">FRED OAS feeds were unavailable on the last sync — showing live HYG/IEF credit risk appetite ratio from Yahoo Finance.</p>
        </div>`;
    } else {
      creditContainer.innerHTML = `
        <div class="card credit-card" style="--accent:#f59e0b">
          <div class="card-title">Credit Spreads Temporarily Unavailable</div>
          <p class="credit-note">FRED OAS series did not respond on the last sync. Will retry automatically on the next run.</p>
        </div>`;
    }

    const assets = DATA.macro_assets || {};
    document.getElementById("commodities-grid").innerHTML = ["wti_oil", "brent_oil", "gold", "copper"]
      .map((id) => assets[id])
      .filter(Boolean)
      .map(buildAssetCardHTML)
      .join("");

    const ratios = DATA.ratios || {};
    document.getElementById("energy-ratios-grid").innerHTML = ["brent_wti_spread", "oil_gold", "credit_hyg_ief"]
      .map((id) => ratios[id])
      .filter(Boolean)
      .map(buildRatioCardHTML)
      .join("");
  }

  // -------- Page 4: Macro & FX --------
  function renderMacroPage() {
    // History chart (Regime vs Fear & Greed)
    const hist = Array.isArray(DATA.history) ? DATA.history : [];
    const hBox = document.getElementById("history-chart");
    if (hist.length >= 2) {
      const w = 620, h = 210, padL = 42, padR = 20, padT = 20, padB = 30;
      const toPath = (key) => {
        const coords = hist
          .map((row, i) => {
            const v = row[key];
            if (v === null || v === undefined) return null;
            const x = padL + (i / (hist.length - 1)) * (w - padL - padR);
            const y = padT + (1 - Math.max(0, Math.min(100, Number(v))) / 100) * (h - padT - padB);
            return `${x.toFixed(1)},${y.toFixed(1)}`;
          })
          .filter(Boolean);
        return coords.length >= 2 ? `M ${coords.join(" L ")}` : "";
      };
      const pReg = toPath("regime_score");
      const pFg = toPath("fear_greed");
      const grid = [0, 25, 50, 75, 100]
        .map((val) => {
          const y = padT + (1 - val / 100) * (h - padT - padB);
          return `<line x1="${padL}" y1="${y}" x2="${w - padR}" y2="${y}" stroke="rgba(148,163,184,0.14)" stroke-dasharray="3 4" /><text x="${padL - 8}" y="${y + 4}" text-anchor="end" fill="var(--text-muted)" font-size="10" font-family="JetBrains Mono">${val}</text>`;
        })
        .join("");
      hBox.innerHTML = `<svg viewBox="0 0 ${w} ${h}" width="100%" height="215">${grid}${pReg ? `<path d="${pReg}" fill="none" stroke="#38bdf8" stroke-width="2.8" stroke-linecap="round" />` : ""}${pFg ? `<path d="${pFg}" fill="none" stroke="#f59e0b" stroke-width="2.4" stroke-dasharray="5 3" stroke-linecap="round" />` : ""}<text x="${padL}" y="${h - 8}" fill="var(--text-muted)" font-size="10">${escapeHtml(hist[0].date || "")}</text><text x="${w - padR}" y="${h - 8}" text-anchor="end" fill="var(--text-muted)" font-size="10">${escapeHtml(hist[hist.length - 1].date || "")}</text></svg>`;
    } else {
      hBox.innerHTML = `<p class="section-desc">History builds automatically with each daily GitHub Actions run.</p>`;
    }

    // Fear & Greed Drivers
    const fg = DATA.fear_greed || {};
    const extraEl = document.getElementById("fg-extra");
    if (Array.isArray(fg.components) && fg.components.length > 0) {
      extraEl.innerHTML = fg.components
        .map(
          (c) => `
          <div class="fg-driver-row">
            <div class="fg-driver-top"><span>${escapeHtml(c.name)}</span><strong class="mono">${escapeHtml(c.reading)} · ${Number(c.score).toFixed(0)}/100</strong></div>
            <div class="fg-bar-track"><div class="fg-bar-fill" style="width:${Math.max(4, Math.min(100, Number(c.score) || 0))}%"></div></div>
          </div>`
        )
        .join("");
    } else {
      extraEl.innerHTML = `<p class="section-desc">Source: <strong>${escapeHtml(fg.source || "CNN Fear & Greed")}</strong> · Current score: <strong class="mono">${fmtNum(fg.score, 1)} (${escapeHtml(fg.rating || "—")})</strong>.</p>`;
    }

    const assets = DATA.macro_assets || {};
    document.getElementById("fx-vol-grid").innerHTML = ["dxy", "usdcad", "vix", "vix3m"]
      .map((id) => assets[id])
      .filter(Boolean)
      .map(buildAssetCardHTML)
      .join("");

    const ratios = DATA.ratios || {};
    document.getElementById("ratios-grid").innerHTML = ["breadth_rsp_spy", "copper_gold", "vix_term_structure", "oil_gold", "credit_hyg_ief", "brent_wti_spread"]
      .map((id) => ratios[id])
      .filter(Boolean)
      .map(buildRatioCardHTML)
      .join("");
  }

  // -------- Page 5: AI Thesis --------
  function renderAIThesis() {
    const thesis = DATA.ai_thesis || {};
    const layers = Array.isArray(thesis.value_chain) ? thesis.value_chain : [];
    const wlMap = {};
    (DATA.watchlist || []).forEach((s) => { wlMap[s.symbol.toUpperCase()] = s; });

    if (thesis.title) document.getElementById("ai-thesis-title").textContent = thesis.title;
    if (thesis.subtitle) document.getElementById("ai-thesis-subtitle").textContent = thesis.subtitle;

    // Collect unique AI stocks for cohort KPIs
    const aiStocks = [];
    const seen = new Set();
    layers.forEach((layer) => {
      (layer.tickers || []).forEach((t) => {
        const sym = t.symbol.toUpperCase();
        if (!seen.has(sym) && wlMap[sym]) {
          seen.add(sym);
          aiStocks.push(wlMap[sym]);
        }
      });
    });

    const avg1y = aiStocks.length ? aiStocks.reduce((a, b) => a + (Number(b.change_1y_pct) || 0), 0) / aiStocks.length : 0;
    const fwdList = aiStocks.map((s) => s.pe_forward).filter((v) => v !== null && v !== undefined && v > 0);
    const avgFwd = fwdList.length ? fwdList.reduce((a, b) => a + Number(b), 0) / fwdList.length : null;
    const uptrendCount = aiStocks.filter((s) => (s.trend || "").toLowerCase().includes("uptrend")).length;
    const leader = aiStocks.slice().sort((a, b) => (b.change_1y_pct || -999) - (a.change_1y_pct || -999))[0];

    document.getElementById("ai-kpi-strip").innerHTML = `
      <div class="card ai-kpi-card" style="--accent:#a855f7"><span>AI Cohort Avg 1Y</span><strong class="${clsPct(avg1y)}">${fmtPct(avg1y)}</strong><small>${aiStocks.length} tracked AI leaders</small></div>
      <div class="card ai-kpi-card" style="--accent:#38bdf8"><span>Avg Forward P/E</span><strong>${avgFwd !== null ? fmtNum(avgFwd, 1) + "×" : "—"}</strong><small>Watch valuation vs growth</small></div>
      <div class="card ai-kpi-card" style="--accent:#10b981"><span>In Primary Uptrend</span><strong>${uptrendCount} / ${aiStocks.length}</strong><small>Above 200D moving average</small></div>
      <div class="card ai-kpi-card" style="--accent:#f59e0b"><span>1Y Top Compounder</span><strong>${leader ? escapeHtml(leader.symbol) : "—"}</strong><small>${leader ? fmtPct(leader.change_1y_pct) + " (1Y)" : ""}</small></div>
    `;

    document.getElementById("ai-layers-container").innerHTML = layers
      .map(
        (layer) => `
        <article class="card ai-layer-card" style="--accent:${layer.color || "#a855f7"}">
          <div class="ai-layer-head">
            <div>
              <h3>${escapeHtml(layer.layer)}</h3>
              <p class="ai-layer-role">${escapeHtml(layer.role || "")}</p>
            </div>
            <div class="ai-layer-metric"><strong>Key Metric:</strong> ${escapeHtml(layer.key_metric || "")}</div>
          </div>
          <div class="ai-tickers-grid">
            ${(layer.tickers || [])
              .map((t) => {
                const s = wlMap[t.symbol.toUpperCase()] || {};
                const hasData = s.price !== undefined && s.price !== null;
                return `
                  <div class="ai-ticker-card" data-symbol="${escapeHtml(t.symbol)}" style="--accent:${layer.color || "#a855f7"}">
                    <div class="ai-ticker-top">
                      <span class="ai-ticker-sym">${escapeHtml(t.symbol)}</span>
                      <span class="pill ${convictionPillClass(t.conviction)}">${escapeHtml(t.conviction || "Core")}</span>
                    </div>
                    <div class="ai-ticker-price">
                      <strong>${hasData ? fmtNum(s.price, 2) : "—"}</strong>
                      <span class="${clsPct(s.change_1d_pct)}" style="font-size:0.74rem;">${hasData ? fmtPct(s.change_1d_pct) : ""}</span>
                    </div>
                    <div class="ai-ticker-metrics">
                      <div><span>1Y</span><strong class="${clsPct(s.change_1y_pct)}">${hasData ? fmtPct(s.change_1y_pct, true) : "—"}</strong></div>
                      <div><span>Fwd P/E</span><strong>${s.pe_forward ? fmtNum(s.pe_forward, 1) : "—"}</strong></div>
                      <div><span>vs 52W Hi</span><strong class="${clsPct(s.pct_from_52w_high)}">${hasData ? fmtPct(s.pct_from_52w_high) : "—"}</strong></div>
                    </div>
                    <p class="ai-ticker-note">${escapeHtml(t.note || "")}</p>
                  </div>`;
              })
              .join("")}
          </div>
        </article>`
      )
      .join("");

    document.querySelectorAll(".ai-ticker-card").forEach((card) => {
      card.addEventListener("click", () => {
        const sym = (card.dataset.symbol || "").toUpperCase();
        if (wlMap[sym]) openStockModal(wlMap[sym]);
      });
    });

    // Interactive Checklists (persisted in localStorage)
    const savedChecks = loadJSON(AI_CHECKS_KEY, {});
    function renderChecklist(elId, items, prefix) {
      const el = document.getElementById(elId);
      el.innerHTML = (items || [])
        .map((text, idx) => {
          const id = `${prefix}_${idx}`;
          const checked = Boolean(savedChecks[id]);
          return `
            <label class="check-item ${checked ? "checked" : ""}">
              <input type="checkbox" data-check-id="${id}" ${checked ? "checked" : ""} />
              <span>${escapeHtml(text)}</span>
            </label>`;
        })
        .join("");
      el.querySelectorAll('input[type="checkbox"]').forEach((box) => {
        box.addEventListener("change", () => {
          savedChecks[box.dataset.checkId] = box.checked;
          saveJSON(AI_CHECKS_KEY, savedChecks);
          renderChecklist(elId, items, prefix);
        });
      });
    }
    renderChecklist("ai-bull-list", thesis.bull_pillars, "bull");
    renderChecklist("ai-risk-list", thesis.risk_checklist, "risk");
  }

  // -------- Watchlist Table & Custom Tracker --------
  function getMergedWatchlist() {
    const base = Array.isArray(DATA.watchlist) ? DATA.watchlist : [];
    const custom = loadJSON(CUSTOM_TICKERS_KEY, []);
    const existing = new Set(base.map((x) => x.symbol.toUpperCase()));
    const placeholders = custom
      .filter((sym) => !existing.has(sym.toUpperCase()))
      .map((sym) => ({
        symbol: sym.toUpperCase(),
        name: "Pending GitHub Action Sync",
        category: "Custom (Queued)",
        sector: "—",
        currency: sym.toUpperCase().endsWith(".TO") ? "CAD" : "USD",
        thesis: "Added locally. Run GitHub Actions → Update Market Data with add_ticker to fetch full metrics.",
        price: null, change_1d_pct: null, change_1w_pct: null, change_1m_pct: null,
        change_3m_pct: null, change_6m_pct: null, change_1y_pct: null,
        range_52w_pos: 50, low_52w: null, high_52w: null,
        pe_trailing: null, pe_forward: null, rs_vs_spx_1y: null,
        trend: "Pending Sync", sparkline: [], is_pending_custom: true,
      }));
    return [...placeholders, ...base];
  }

  function renderCategoryFilters() {
    const items = getMergedWatchlist();
    const cats = new Set(["All"]);
    items.forEach((it) => {
      const c = it.category || "";
      if (c.startsWith("TSX")) cats.add("TSX");
      else if (c.includes("Compounder")) cats.add("Compounders");
      else if (c.includes("Growth")) cats.add("Growth / AI");
      else if (c.includes("Power")) cats.add("AI Power");
      else if (c.includes("ETF")) cats.add("ETFs");
      else if (c) cats.add(c);
    });
    const el = document.getElementById("category-filters");
    el.innerHTML = Array.from(cats)
      .map((c) => `<button class="cat-btn ${c === activeCategory ? "active" : ""}" data-cat="${escapeHtml(c)}">${escapeHtml(c)}</button>`)
      .join("");
    el.querySelectorAll(".cat-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        activeCategory = btn.dataset.cat;
        renderCategoryFilters();
        renderWatchlistTable();
      });
    });
  }

  function matchesCategory(item, cat) {
    if (cat === "All") return true;
    const c = item.category || "";
    if (cat === "TSX") return c.startsWith("TSX") || item.symbol.endsWith(".TO");
    if (cat === "Compounders") return c.includes("Compounder");
    if (cat === "Growth / AI") return c.includes("Growth");
    if (cat === "AI Power") return c.includes("Power");
    if (cat === "ETFs") return c.includes("ETF");
    return c === cat;
  }

  function renderWatchlistTable() {
    const all = getMergedWatchlist();
    const q = searchQuery.trim().toLowerCase();
    const filtered = all.filter((item) => {
      if (!matchesCategory(item, activeCategory)) return false;
      if (!q) return true;
      return (
        item.symbol.toLowerCase().includes(q) ||
        (item.name || "").toLowerCase().includes(q) ||
        (item.sector || "").toLowerCase().includes(q) ||
        (item.category || "").toLowerCase().includes(q)
      );
    });

    filtered.sort((a, b) => {
      const k = sortState.key;
      const av = a[k];
      const bv = b[k];
      const aMissing = av === null || av === undefined;
      const bMissing = bv === null || bv === undefined;
      if (aMissing && bMissing) return 0;
      if (aMissing) return 1;
      if (bMissing) return -1;
      if (typeof av === "string") return sortState.dir === "asc" ? av.localeCompare(bv) : bv.localeCompare(av);
      return sortState.dir === "asc" ? Number(av) - Number(bv) : Number(bv) - Number(av);
    });

    document.getElementById("watchlist-count").textContent = `${filtered.length} ticker${filtered.length === 1 ? "" : "s"}`;
    const tbody = document.getElementById("stock-table-body");
    tbody.innerHTML = filtered
      .map((s) => {
        const sparkColor = (s.change_1y_pct ?? 0) >= 0 ? "#10b981" : "#f43f5e";
        return `
          <tr data-symbol="${escapeHtml(s.symbol)}">
            <td><div class="sym-cell"><span class="sym-ticker">${escapeHtml(s.symbol)}</span><span class="sym-name">${escapeHtml(s.name)}</span></div></td>
            <td class="num"><strong>${s.price !== null ? fmtNum(s.price, 2) : "—"}</strong> <small style="color:var(--text-muted)">${escapeHtml(s.currency || "")}</small></td>
            <td class="num ${clsPct(s.change_1d_pct)}">${fmtPct(s.change_1d_pct)}</td>
            <td class="num ${clsPct(s.change_1w_pct)}">${fmtPct(s.change_1w_pct)}</td>
            <td class="num ${clsPct(s.change_1m_pct)}">${fmtPct(s.change_1m_pct)}</td>
            <td class="num ${clsPct(s.change_3m_pct)}">${fmtPct(s.change_3m_pct)}</td>
            <td class="num ${clsPct(s.change_6m_pct)}">${fmtPct(s.change_6m_pct)}</td>
            <td class="num ${clsPct(s.change_1y_pct)}"><strong>${fmtPct(s.change_1y_pct)}</strong></td>
            <td class="tbl-range">${s.low_52w !== null ? buildRangeBarHTML(s.low_52w, s.high_52w, s.range_52w_pos, (v) => fmtNum(v, 0)) : "—"}</td>
            <td class="num">${s.pe_trailing !== null && s.pe_trailing !== undefined ? fmtNum(s.pe_trailing, 1) : "—"}</td>
            <td class="num">${s.pe_forward !== null && s.pe_forward !== undefined ? fmtNum(s.pe_forward, 1) : "—"}</td>
            <td class="num ${clsPct(s.rs_vs_spx_1y)}">${fmtPct(s.rs_vs_spx_1y)}</td>
            <td><span class="pill ${trendPillClass(s.trend)}">${escapeHtml(s.trend || "—")}</span></td>
            <td class="tbl-spark">${s.sparkline && s.sparkline.length ? buildSparklineSVG(s.sparkline, sparkColor, 28, false) : "—"}</td>
          </tr>`;
      })
      .join("");

    tbody.querySelectorAll("tr").forEach((row) => {
      row.addEventListener("click", () => {
        const found = filtered.find((x) => x.symbol === row.dataset.symbol);
        if (found) openStockModal(found);
      });
    });
  }

  function openStockModal(s) {
    const modal = document.getElementById("stock-modal");
    const content = document.getElementById("modal-content");
    const sparkColor = (s.change_1y_pct ?? 0) >= 0 ? "#10b981" : "#f43f5e";
    content.innerHTML = `
      <div class="card-kicker">${escapeHtml(s.category)} · ${escapeHtml(s.sector || "—")} · ${escapeHtml(s.currency || "")}</div>
      <h2 id="modal-title" style="font-size:1.55rem;margin-top:2px;">${escapeHtml(s.symbol)} <span style="font-weight:500;color:var(--text-muted);font-size:1rem;">${escapeHtml(s.name)}</span></h2>
      <div style="display:flex;align-items:baseline;gap:12px;margin:10px 0 12px;">
        <span class="mono" style="font-size:2rem;font-weight:800;">${s.price !== null ? fmtNum(s.price, 2) : "Pending Sync"}</span>
        <span class="mono ${clsPct(s.change_1d_pct)}" style="font-weight:700;">${fmtPct(s.change_1d_pct)} (1D)</span>
        <span class="pill ${trendPillClass(s.trend)}">${escapeHtml(s.trend)}</span>
      </div>
      <p style="font-size:0.88rem;color:var(--text-soft);margin-bottom:14px;"><strong>Thesis:</strong> ${escapeHtml(s.thesis || "No thesis note added yet.")}</p>
      <div style="height:110px;margin-bottom:10px;">${buildSparklineSVG(s.sparkline, sparkColor, 110, true)}</div>
      <div class="modal-metrics">
        <div class="modal-metric"><span>1W Return</span><strong class="${clsPct(s.change_1w_pct)}">${fmtPct(s.change_1w_pct)}</strong></div>
        <div class="modal-metric"><span>1M Return</span><strong class="${clsPct(s.change_1m_pct)}">${fmtPct(s.change_1m_pct)}</strong></div>
        <div class="modal-metric"><span>3M Return</span><strong class="${clsPct(s.change_3m_pct)}">${fmtPct(s.change_3m_pct)}</strong></div>
        <div class="modal-metric"><span>6M Return</span><strong class="${clsPct(s.change_6m_pct)}">${fmtPct(s.change_6m_pct)}</strong></div>
        <div class="modal-metric"><span>1Y Return</span><strong class="${clsPct(s.change_1y_pct)}">${fmtPct(s.change_1y_pct)}</strong></div>
        <div class="modal-metric"><span>vs S&amp;P 500 (1Y)</span><strong class="${clsPct(s.rs_vs_spx_1y)}">${fmtPct(s.rs_vs_spx_1y)}</strong></div>
        <div class="modal-metric"><span>Trailing P/E</span><strong>${s.pe_trailing !== null && s.pe_trailing !== undefined ? fmtNum(s.pe_trailing, 1) : "—"}</strong></div>
        <div class="modal-metric"><span>Forward P/E</span><strong>${s.pe_forward !== null && s.pe_forward !== undefined ? fmtNum(s.pe_forward, 1) : "—"}</strong></div>
        <div class="modal-metric"><span>52W Low</span><strong>${fmtNum(s.low_52w, 2)}</strong></div>
        <div class="modal-metric"><span>52W High</span><strong>${fmtNum(s.high_52w, 2)}</strong></div>
        <div class="modal-metric"><span>Market Cap</span><strong>${fmtCap(s.market_cap)}</strong></div>
        <div class="modal-metric"><span>Beta / Div</span><strong>${fmtNum(s.beta, 2)} / ${s.dividend_yield_pct ? `${fmtNum(s.dividend_yield_pct, 2)}%` : "—"}</strong></div>
      </div>
      ${s.sma_50 ? `<p class="section-desc">50D MA: <strong class="mono">${fmtNum(s.sma_50, 2)}</strong> · 200D MA: <strong class="mono">${fmtNum(s.sma_200, 2)}</strong> · % from 52W High: <strong class="mono ${clsPct(s.pct_from_52w_high)}">${fmtPct(s.pct_from_52w_high)}</strong></p>` : ""}
    `;
    modal.classList.remove("hidden");
  }

  function bindTrackerEvents() {
    document.getElementById("ticker-search").addEventListener("input", (e) => {
      searchQuery = e.target.value;
      renderWatchlistTable();
    });

    document.querySelectorAll("#stock-table th[data-sort]").forEach((th) => {
      th.addEventListener("click", () => {
        const key = th.dataset.sort;
        if (sortState.key === key) sortState.dir = sortState.dir === "asc" ? "desc" : "asc";
        else sortState = { key, dir: key === "symbol" || key === "trend" ? "asc" : "desc" };
        renderWatchlistTable();
      });
    });

    const addBtn = document.getElementById("add-ticker-btn");
    const addInp = document.getElementById("custom-ticker-input");
    const notice = document.getElementById("custom-ticker-notice");
    addBtn.addEventListener("click", () => {
      const sym = addInp.value.trim().toUpperCase().replace(/[^A-Z0-9.\-^]/g, "");
      if (!sym) return;
      const custom = loadJSON(CUSTOM_TICKERS_KEY, []);
      if (!custom.includes(sym)) {
        custom.push(sym);
        saveJSON(CUSTOM_TICKERS_KEY, custom);
      }
      addInp.value = "";
      notice.classList.remove("hidden");
      notice.innerHTML =
        `✅ Queued <strong>${escapeHtml(sym)}</strong> locally. To sync live gains, 52W H/L &amp; P/E every morning, run ` +
        `<strong>GitHub Actions → Update Market Data</strong> with <code>add_ticker = ${escapeHtml(sym)}</code>.`;
      renderCategoryFilters();
      renderWatchlistTable();
    });

    addInp.addEventListener("keydown", (e) => {
      if (e.key === "Enter") addBtn.click();
    });

    document.getElementById("export-watchlist-btn").addEventListener("click", async () => {
      const custom = loadJSON(CUSTOM_TICKERS_KEY, []);
      const base = (DATA.watchlist || []).map((x) => ({ symbol: x.symbol, category: x.category, thesis: x.thesis || "" }));
      custom.forEach((sym) => {
        if (!base.find((b) => b.symbol === sym)) {
          base.push({ symbol: sym, category: "Custom Watchlist", thesis: "Added from dashboard UI" });
        }
      });
      try {
        await navigator.clipboard.writeText(JSON.stringify({ tickers: base }, null, 2));
        notice.classList.remove("hidden");
        notice.textContent = "📋 Copied watchlist JSON to clipboard! Paste into config/watchlist.json to track permanently.";
      } catch {
        notice.classList.remove("hidden");
        notice.textContent = "Tip: Add tickers via GitHub Actions 'add_ticker' input or edit config/watchlist.json.";
      }
    });
  }

  // -------- Page 6: $10M Compounding Lab --------
  function renderCompoundingLab() {
    const startInp = document.getElementById("inp-start");
    const monthInp = document.getElementById("inp-monthly");
    const cagrInp = document.getElementById("inp-cagr");

    function update() {
      const start = Number(startInp.value);
      const monthly = Number(monthInp.value);
      const cagr = Number(cagrInp.value) / 100;
      const target = 10000000;

      document.getElementById("val-start").textContent = `$${start.toLocaleString("en-US")}`;
      document.getElementById("val-monthly").textContent = `$${monthly.toLocaleString("en-US")}`;
      document.getElementById("val-cagr").textContent = `${(cagr * 100).toFixed(1)}%`;

      const rMonth = Math.pow(1 + cagr, 1 / 12) - 1;
      let bal = start;
      let contributed = start;
      const points = [{ year: 0, value: bal }];
      let months = 0;
      while (bal < target && months < 600) {
        bal = bal * (1 + rMonth) + monthly;
        contributed += monthly;
        months++;
        if (months % 12 === 0 || bal >= target) points.push({ year: months / 12, value: bal });
      }
      document.getElementById("out-years").textContent = bal >= target ? `${(months / 12).toFixed(1)} yrs` : "50+ yrs";
      document.getElementById("out-contributed").textContent = fmtCap(contributed);
      document.getElementById("out-gains").textContent = fmtCap(Math.max(0, bal - contributed));

      const w = 620, h = 230, padL = 58, padR = 24, padT = 22, padB = 34;
      const maxX = Math.max(points[points.length - 1].year, 5);
      const maxY = target * 1.08;
      const coords = points.map((p) => ({
        x: padL + (p.year / maxX) * (w - padL - padR),
        y: padT + (1 - Math.min(p.value, maxY) / maxY) * (h - padT - padB),
      }));
      const lineD = coords.map((c, i) => `${i === 0 ? "M" : "L"} ${c.x.toFixed(1)} ${c.y.toFixed(1)}`).join(" ");
      const areaD = `${lineD} L ${coords[coords.length - 1].x} ${h - padB} L ${coords[0].x} ${h - padB} Z`;
      const grid = [1000000, 2500000, 5000000, 10000000]
        .map((m) => {
          const y = padT + (1 - m / maxY) * (h - padT - padB);
          return `<line x1="${padL}" y1="${y}" x2="${w - padR}" y2="${y}" stroke="rgba(148,163,184,0.16)" stroke-dasharray="4 4" /><text x="${padL - 8}" y="${y + 4}" text-anchor="end" fill="var(--text-muted)" font-size="11" font-family="JetBrains Mono">$${m / 1e6}M</text>`;
        })
        .join("");
      const last = coords[coords.length - 1];
      document.getElementById("comp-chart").innerHTML = `<svg viewBox="0 0 ${w} ${h}" width="100%" height="230"><defs><linearGradient id="compFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#10b981" stop-opacity="0.42" /><stop offset="100%" stop-color="#38bdf8" stop-opacity="0.03" /></linearGradient><linearGradient id="compStroke" x1="0%" y1="0%" x2="100%" y2="0%"><stop offset="0%" stop-color="#38bdf8" /><stop offset="55%" stop-color="#a855f7" /><stop offset="100%" stop-color="#10b981" /></linearGradient></defs>${grid}<path d="${areaD}" fill="url(#compFill)" /><path d="${lineD}" fill="none" stroke="url(#compStroke)" stroke-width="3.2" stroke-linecap="round" /><circle cx="${last.x}" cy="${last.y}" r="6.5" fill="#10b981" stroke="#0f172a" stroke-width="2" /><text x="${padL}" y="${h - 10}" fill="var(--text-muted)" font-size="11">Year 0</text><text x="${w - padR}" y="${h - 10}" text-anchor="end" fill="var(--text-muted)" font-size="11">Year ${maxX.toFixed(0)}</text></svg>`;
    }

    [startInp, monthInp, cagrInp].forEach((el) => el.addEventListener("input", update));
    update();
  }

  // -------- Theme & Modal --------
  function initChrome() {
    const savedTheme = localStorage.getItem(THEME_KEY) || "dark";
    document.documentElement.setAttribute("data-theme", savedTheme);
    const icon = document.getElementById("theme-icon");
    icon.textContent = savedTheme === "dark" ? "☀️" : "🌙";

    document.getElementById("theme-toggle").addEventListener("click", () => {
      const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", next);
      localStorage.setItem(THEME_KEY, next);
      icon.textContent = next === "dark" ? "☀️" : "🌙";
    });

    document.getElementById("banner-close").addEventListener("click", () => {
      document.getElementById("status-banner").classList.add("hidden");
    });

    const closeModal = () => document.getElementById("stock-modal").classList.add("hidden");
    document.getElementById("modal-close").addEventListener("click", closeModal);
    document.getElementById("modal-backdrop").addEventListener("click", closeModal);
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeModal(); });
  }

  // -------- Bootstrap --------
  async function init() {
    initChrome();
    if (!DATA) {
      try {
        const resp = await fetch("data/market_data.json", { cache: "no-store" });
        DATA = await resp.json();
      } catch (err) {
        document.getElementById("last-updated").textContent = "Failed to load market_data.js/json";
        console.error(err);
        return;
      }
    }
    renderHeader();
    renderOverview();
    renderIndices();
    renderBondsOilCredit();
    renderMacroPage();
    renderAIThesis();
    renderCategoryFilters();
    renderWatchlistTable();
    bindTrackerEvents();
    renderCompoundingLab();
    bindTabs();
  }

  init();
})();
