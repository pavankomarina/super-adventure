#!/usr/bin/env python3
"""Build a password-protected static site (_site/) using real AES-256-GCM encryption.

Unlike fake client-side JS password checks, this encrypts BOTH the dashboard HTML
AND all market data with:
  - PBKDF2-HMAC-SHA256 (310,000 iterations, random 16-byte salt)
  - AES-256-GCM authenticated encryption (random 12-byte IV, 128-bit auth tag)

The deployed _site/ folder contains ZERO plaintext tickers, prices, or dashboard HTML.
When an authorized user enters the password in their browser, Web Crypto API decrypts
everything locally in memory over HTTPS (GitHub Pages).

Usage:
  DASHBOARD_PASSWORD="your-strong-password" python3 scripts/build_encrypted_site.py
"""

from __future__ import annotations

import base64
import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE_DIR = ROOT / "_site"
INDEX_HTML = ROOT / "index.html"
CSS_PATH = ROOT / "assets" / "styles.css"
APP_JS_PATH = ROOT / "assets" / "app.js"
DATA_JSON_PATH = ROOT / "data" / "market_data.json"

PBKDF2_ITERATIONS = 310_000


def encrypt_payload(plaintext_bytes: bytes, password: str) -> dict:
    try:
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    except ImportError as exc:
        raise RuntimeError(
            "Missing 'cryptography' package. Run: pip install -r scripts/requirements.txt"
        ) from exc

    salt = os.urandom(16)
    iv = os.urandom(12)
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=PBKDF2_ITERATIONS,
    )
    key = kdf.derive(password.encode("utf-8"))
    aesgcm = AESGCM(key)
    ciphertext = aesgcm.encrypt(iv, plaintext_bytes, None)

    # Round-trip self-verification before writing anything
    verify_kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=PBKDF2_ITERATIONS,
    )
    verify_key = verify_kdf.derive(password.encode("utf-8"))
    recovered = AESGCM(verify_key).decrypt(iv, ciphertext, None)
    if recovered != plaintext_bytes:
        raise RuntimeError("Encryption round-trip verification failed!")

    return {
        "v": 1,
        "alg": "AES-256-GCM",
        "kdf": "PBKDF2-SHA256",
        "iter": PBKDF2_ITERATIONS,
        "salt": base64.b64encode(salt).decode("ascii"),
        "iv": base64.b64encode(iv).decode("ascii"),
        "ct": base64.b64encode(ciphertext).decode("ascii"),
    }


def extract_body_inner_html(full_html: str) -> str:
    match = re.search(r"<body[^>]*>(.*)</body>", full_html, flags=re.DOTALL | re.IGNORECASE)
    if not match:
        raise ValueError("Could not extract <body> content from index.html")
    body = match.group(1)
    # Remove the local plaintext data/app script tags; decrypted versions are injected in memory
    body = re.sub(r'<script\s+src="data/market_data\.js"\s*></script>', "", body, flags=re.IGNORECASE)
    body = re.sub(r'<script\s+src="assets/app\.js"\s*></script>', "", body, flags=re.IGNORECASE)
    return body.strip()


def build_gate_html(encrypted_bundle: dict, css_text: str) -> str:
    payload_json = json.dumps(encrypted_bundle, separators=(",", ":"))
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="robots" content="noindex,nofollow" />
  <title>Super Adventure — Protected Dashboard</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link
    href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;600;700&display=swap"
    rel="stylesheet"
  />
  <style id="base-styles">{css_text}</style>
  <style>
    .gate-wrap {{
      min-height: 100vh;
      display: grid;
      place-items: center;
      padding: 24px;
      position: relative;
      z-index: 2;
    }}
    .gate-card {{
      width: 100%;
      max-width: 420px;
      padding: 34px 30px;
      text-align: center;
      background: linear-gradient(155deg, rgba(56, 189, 248, 0.12), var(--bg-card) 48%, rgba(168, 85, 247, 0.12));
    }}
    .gate-icon {{
      width: 56px;
      height: 56px;
      border-radius: 16px;
      margin: 0 auto 16px;
      background: linear-gradient(135deg, #38bdf8 0%, #8b5cf6 55%, #ec4899 100%);
      display: grid;
      place-items: center;
      color: #fff;
      box-shadow: 0 12px 28px rgba(139, 92, 246, 0.4);
    }}
    .gate-title {{
      font-size: 1.35rem;
      font-weight: 800;
      letter-spacing: -0.02em;
      margin-bottom: 6px;
    }}
    .gate-sub {{
      font-size: 0.85rem;
      color: var(--text-muted);
      margin-bottom: 22px;
    }}
    .gate-input-wrap {{
      position: relative;
      margin-bottom: 14px;
    }}
    .gate-input {{
      width: 100%;
      padding: 12px 44px 12px 14px;
      border-radius: 12px;
      border: 1px solid var(--border);
      background: rgba(15, 23, 42, 0.6);
      color: var(--text);
      font-family: var(--font-sans);
      font-size: 0.95rem;
      outline: none;
    }}
    .gate-input:focus {{
      border-color: var(--cyan);
      box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.18);
    }}
    .gate-eye {{
      position: absolute;
      right: 10px;
      top: 50%;
      transform: translateY(-50%);
      background: none;
      border: none;
      color: var(--text-muted);
      cursor: pointer;
      font-size: 1rem;
      padding: 4px;
    }}
    .gate-remember {{
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      font-size: 0.78rem;
      color: var(--text-muted);
      margin-bottom: 18px;
      cursor: pointer;
    }}
    .gate-btn {{
      width: 100%;
      padding: 12px 16px;
      font-size: 0.92rem;
    }}
    .gate-error {{
      margin-top: 12px;
      font-size: 0.8rem;
      color: #fb7185;
      min-height: 1.2em;
    }}
    .gate-foot {{
      margin-top: 18px;
      font-size: 0.7rem;
      color: var(--text-muted);
    }}
    @keyframes shake {{
      0%, 100% {{ transform: translateX(0); }}
      20%, 60% {{ transform: translateX(-8px); }}
      40%, 80% {{ transform: translateX(8px); }}
    }}
    .shake {{ animation: shake 0.35s ease; }}
  </style>
</head>
<body>
  <div class="bg-orb orb-1"></div>
  <div class="bg-orb orb-2"></div>
  <div class="bg-orb orb-3"></div>

  <div class="gate-wrap" id="gate-root">
    <form class="card gate-card" id="unlock-form" autocomplete="off">
      <div class="gate-icon" aria-hidden="true">
        <svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
          <rect x="3" y="11" width="18" height="11" rx="2" ry="2"></rect>
          <path d="M7 11V7a5 5 0 0 1 10 0v4"></path>
        </svg>
      </div>
      <h1 class="gate-title">Super Adventure</h1>
      <p class="gate-sub">Private Macro &amp; Portfolio Dashboard · Enter password to decrypt.</p>

      <div class="gate-input-wrap">
        <input id="pw-input" class="gate-input" type="password" placeholder="Dashboard password" required autofocus />
        <button id="pw-toggle" class="gate-eye" type="button" aria-label="Show password">👁</button>
      </div>

      <label class="gate-remember">
        <input type="checkbox" id="remember-tab" checked />
        Keep unlocked in this browser tab
      </label>

      <button type="submit" id="unlock-btn" class="btn-primary gate-btn">Unlock Dashboard</button>
      <div id="gate-error" class="gate-error" role="alert"></div>
      <div class="gate-foot">AES-256-GCM encrypted · Decrypted locally in your browser</div>
    </form>
  </div>

  <script>
    (function () {{
      "use strict";
      const ENC = {payload_json};
      const SESSION_KEY = "sa_unlocked_pw_v1";

      function b64ToBytes(b64) {{
        const bin = atob(b64);
        const bytes = new Uint8Array(bin.length);
        for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
        return bytes;
      }}

      async function decryptWithPassword(password) {{
        if (!window.crypto || !window.crypto.subtle) {{
          throw new Error("Secure browser context (HTTPS) is required to unlock.");
        }}
        const enc = new TextEncoder();
        const keyMat = await crypto.subtle.importKey(
          "raw",
          enc.encode(password),
          {{ name: "PBKDF2" }},
          false,
          ["deriveKey"]
        );
        const aesKey = await crypto.subtle.deriveKey(
          {{
            name: "PBKDF2",
            salt: b64ToBytes(ENC.salt),
            iterations: ENC.iter,
            hash: "SHA-256",
          }},
          keyMat,
          {{ name: "AES-GCM", length: 256 }},
          false,
          ["decrypt"]
        );
        const plainBuf = await crypto.subtle.decrypt(
          {{ name: "AES-GCM", iv: b64ToBytes(ENC.iv) }},
          aesKey,
          b64ToBytes(ENC.ct)
        );
        const jsonStr = new TextDecoder().decode(plainBuf);
        return JSON.parse(jsonStr);
      }}

      function mountDashboard(bundle) {{
        document.title = "Super Adventure — Macro & Equity Command Center ($100K → $10M)";
        window.MARKET_DATA = bundle.data;
        document.body.innerHTML = bundle.html;
        const script = document.createElement("script");
        script.textContent = bundle.js;
        document.body.appendChild(script);
      }}

      const form = document.getElementById("unlock-form");
      const pwInput = document.getElementById("pw-input");
      const pwToggle = document.getElementById("pw-toggle");
      const errEl = document.getElementById("gate-error");
      const btn = document.getElementById("unlock-btn");
      const rememberEl = document.getElementById("remember-tab");

      pwToggle.addEventListener("click", () => {{
        const show = pwInput.type === "password";
        pwInput.type = show ? "text" : "password";
        pwToggle.textContent = show ? "🙈" : "👁";
      }});

      async function tryUnlock(password, saveSession) {{
        btn.disabled = true;
        btn.textContent = "Decrypting…";
        errEl.textContent = "";
        try {{
          const bundle = await decryptWithPassword(password);
          if (saveSession) sessionStorage.setItem(SESSION_KEY, password);
          else sessionStorage.removeItem(SESSION_KEY);
          mountDashboard(bundle);
        }} catch (err) {{
          sessionStorage.removeItem(SESSION_KEY);
          btn.disabled = false;
          btn.textContent = "Unlock Dashboard";
          errEl.textContent = err.message && err.message.includes("HTTPS")
            ? err.message
            : "Incorrect password. Please try again.";
          form.classList.remove("shake");
          void form.offsetWidth;
          form.classList.add("shake");
          pwInput.select();
        }}
      }}

      form.addEventListener("submit", (e) => {{
        e.preventDefault();
        if (!pwInput.value) return;
        tryUnlock(pwInput.value, rememberEl.checked);
      }});

      // Auto-unlock on refresh within the same browser tab session
      const saved = sessionStorage.getItem(SESSION_KEY);
      if (saved) {{
        tryUnlock(saved, true);
      }}
    }})();
  </script>
</body>
</html>
"""


def main() -> int:
    password = os.environ.get("DASHBOARD_PASSWORD", "").strip()
    if not password:
        print(
            "[ERROR] DASHBOARD_PASSWORD environment variable is empty.\n"
            "Set it in GitHub: Repo Settings -> Secrets and variables -> Actions -> New repository secret -> DASHBOARD_PASSWORD",
            file=sys.stderr,
        )
        return 1
    if len(password) < 8:
        print("[ERROR] DASHBOARD_PASSWORD must be at least 8 characters.", file=sys.stderr)
        return 1

    full_html = INDEX_HTML.read_text(encoding="utf-8")
    css_text = CSS_PATH.read_text(encoding="utf-8")
    app_js = APP_JS_PATH.read_text(encoding="utf-8")
    data_obj = json.loads(DATA_JSON_PATH.read_text(encoding="utf-8"))

    # Add a handy Lock button into the decrypted topbar automatically
    body_html = extract_body_inner_html(full_html)
    lock_btn = (
        '<button class="btn-icon" title="Lock Dashboard" aria-label="Lock dashboard" '
        'onclick="sessionStorage.removeItem(\'sa_unlocked_pw_v1\');location.reload();">🔒</button>'
    )
    body_html = body_html.replace(
        '<div class="topbar-actions">',
        f'<div class="topbar-actions">{lock_btn}',
        1,
    )

    bundle = {
        "html": body_html,
        "data": data_obj,
        "js": app_js,
    }
    plaintext = json.dumps(bundle, separators=(",", ":")).encode("utf-8")
    encrypted = encrypt_payload(plaintext, password)

    if SITE_DIR.exists():
        shutil.rmtree(SITE_DIR)
    SITE_DIR.mkdir(parents=True, exist_ok=True)
    # Prevent GitHub Pages Jekyll from altering anything
    (SITE_DIR / ".nojekyll").write_text("", encoding="utf-8")

    gate_html = build_gate_html(encrypted, css_text)
    (SITE_DIR / "index.html").write_text(gate_html, encoding="utf-8")

    # Safety assertion: ensure zero plaintext data files leaked into _site/
    leaked = [p for p in SITE_DIR.rglob("*") if "market_data" in p.name or "watchlist" in p.name]
    if leaked:
        print(f"[ERROR] Plaintext data leaked into _site/: {leaked}", file=sys.stderr)
        return 1

    print(
        f"[OK] Built encrypted _site/index.html "
        f"({(SITE_DIR / 'index.html').stat().st_size / 1024:.1f} KB, "
        f"AES-256-GCM + PBKDF2-SHA256 x{PBKDF2_ITERATIONS}, round-trip verified)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
