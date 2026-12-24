/* Frontend runtime smoke test — executes data/market_data.js + assets/app.js against a DOM stub.
 * Compatible with BOTH Node.js (GitHub Actions CI) AND macOS JavaScriptCore (jsc).
 */
(function () {
  "use strict";

  const isNode = typeof require === "function" && typeof process === "object";
  let fs, path;
  if (isNode) {
    fs = require("fs");
    path = require("path");
  }

  function readText(relPath) {
    if (isNode) {
      return fs.readFileSync(path.join(process.cwd(), relPath), "utf8");
    }
    return readFile(relPath);
  }

  function log(msg) {
    if (isNode) console.log(msg);
    else print(msg);
  }

  function fail(msg) {
    if (isNode) {
      console.error("[FAIL] " + msg);
      process.exit(1);
    }
    throw new Error("[FAIL] " + msg);
  }

  // Minimal DOM element stub tracking innerHTML, textContent, classes, listeners, and value
  function makeElement(id) {
    const classes = new Set();
    const listeners = {};
    const el = {
      id,
      value: id === "inp-start" ? "100000" : id === "inp-monthly" ? "1500" : id === "inp-cagr" ? "18" : "",
      innerHTML: "",
      textContent: "",
      style: {},
      dataset: {},
      className: "",
      classList: {
        add: function (c) { classes.add(c); },
        remove: function (c) { classes.delete(c); },
        contains: function (c) { return classes.has(c); },
      },
      attributes: { "data-theme": "dark" },
      setAttribute: function (k, v) { this.attributes[k] = v; },
      getAttribute: function (k) { return this.attributes[k]; },
      addEventListener: function (ev, fn) {
        if (!listeners[ev]) listeners[ev] = [];
        listeners[ev].push(fn);
      },
      dispatch: function (ev, arg) {
        (listeners[ev] || []).forEach(function (fn) { fn(arg || { target: el }); });
      },
      querySelectorAll: function () { return []; },
    };
    return el;
  }

  const elements = {};
  function getEl(id) {
    if (!elements[id]) elements[id] = makeElement(id);
    return elements[id];
  }

  const store = {};
  const sandboxWindow = { MARKET_DATA: null };
  const sandboxDocument = {
    documentElement: makeElement("html"),
    getElementById: getEl,
    querySelectorAll: function () { return []; },
    addEventListener: function () {},
  };
  const sandboxLocalStorage = {
    getItem: function (k) { return Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null; },
    setItem: function (k, v) { store[k] = String(v); },
    removeItem: function (k) { delete store[k]; },
  };
  const sandboxNavigator = { clipboard: { writeText: function () { return Promise.resolve(); } } };

  // 1. Load data/market_data.js
  const dataSrc = readText("data/market_data.js");
  const loadDataFn = new Function("window", dataSrc);
  loadDataFn(sandboxWindow);
  if (!sandboxWindow.MARKET_DATA || !sandboxWindow.MARKET_DATA.indices) {
    fail("window.MARKET_DATA failed to load from data/market_data.js");
  }

  // 2. Execute assets/app.js in stubbed DOM
  const appSrc = readText("assets/app.js");
  const runAppFn = new Function("window", "document", "localStorage", "navigator", "console", appSrc);
  runAppFn(sandboxWindow, sandboxDocument, sandboxLocalStorage, sandboxNavigator, { error: log, log: log });

  // 3. Assert all major dashboard sections across all 6 pages rendered real markup with zero NaN/undefined leaks
  const mustHaveContent = [
    "regime-ring-container",
    "regime-signals-grid",
    "fg-gauge-container",
    "overview-indices-strip",
    "overview-macro-strip",
    "indices-grid",
    "yield-curve-chart",
    "yield-cards-row",
    "credit-cards-container",
    "commodities-grid",
    "energy-ratios-grid",
    "history-chart",
    "fx-vol-grid",
    "ratios-grid",
    "ai-kpi-strip",
    "ai-layers-container",
    "ai-bull-list",
    "ai-risk-list",
    "stock-table-body",
    "comp-chart",
    "out-years",
  ];

  mustHaveContent.forEach(function (id) {
    const html = String(getEl(id).innerHTML || getEl(id).textContent || "");
    if (html.trim().length < 5) {
      fail("Section '#" + id + "' rendered empty!");
    }
    if (html.indexOf("NaN") !== -1) {
      fail("Section '#" + id + "' contains 'NaN'!");
    }
    if (html.indexOf("undefined") !== -1) {
      fail("Section '#" + id + "' contains 'undefined'!");
    }
  });

  // Verify AI Thesis value chain layers rendered
  const aiHtml = getEl("ai-layers-container").innerHTML;
  ["Compute &amp; Semiconductors", "Hyperscalers &amp; Cloud Distribution", "NVDA", "MSFT", "CEG", "PLTR"].forEach(function (label) {
    if (aiHtml.indexOf(label) === -1) {
      fail("Missing AI Thesis item in ai-layers-container: " + label);
    }
  });

  // Verify core benchmarks & compounding lab outputs
  const idxHtml = getEl("indices-grid").innerHTML;
  ["S&amp;P 500", "Nasdaq 100", "S&amp;P/TSX Composite"].forEach(function (label) {
    if (idxHtml.indexOf(label) === -1) {
      fail("Missing benchmark in indices-grid: " + label);
    }
  });

  const yearsText = getEl("out-years").textContent;
  if (yearsText.indexOf("yrs") === -1) {
    fail("Compounding Lab out-years unexpected value: " + yearsText);
  }

  // Test interactive custom ticker queueing
  getEl("custom-ticker-input").value = "AMD";
  getEl("add-ticker-btn").dispatch("click");
  const savedCustom = JSON.parse(sandboxLocalStorage.getItem("super_adventure_custom_tickers_v1") || "[]");
  if (savedCustom.indexOf("AMD") === -1) {
    fail("Custom ticker 'AMD' was not persisted to localStorage!");
  }

  // Test theme toggle
  getEl("theme-toggle").dispatch("click");
  if (sandboxDocument.documentElement.getAttribute("data-theme") !== "light") {
    fail("Theme toggle did not switch data-theme to light!");
  }

  log(
    "[PASS] Frontend smoke test: " +
      mustHaveContent.length + " sections rendered cleanly, 0 NaN/undefined, " +
      "benchmarks verified, compounding lab=" + yearsText + ", custom ticker & theme toggle OK."
  );
})();
