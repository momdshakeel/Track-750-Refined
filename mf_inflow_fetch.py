"""Fetch Trendlyne's public MF inflow screener and save data/mf_inflow.csv.

Run by .github/workflows/mf_inflow.yml from GitHub Actions, where the public
Trendlyne screener API is reachable. The app reads the saved CSV so visitors on
hosts blocked by Trendlyne's WAF (HTTP 405) still get the MF Inflow screen.
"""
from __future__ import annotations

import csv
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

# Self-contained: do not import mf_inflow_panel (it requires Streamlit).
API_URL = "https://trendlyne.com/fundamentals/api/tl-all-in-one-screener-data-get/v2/"
SCREEN_PK = 31264
GROUP_TYPE = "index"
GROUP_NAME = "NFTYTOTMKT"
PAGE_SIZE = 100
MAX_PAGES = 25
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "X-Requested-With": "XMLHttpRequest",
    "Referer": "https://trendlyne.com/fundamentals/stock-screener/31264/"
               "mutual-funds-increased-shareholding-in-past-month/index/"
               "NFTYTOTMKT/nifty-total-market/",
}

ROOT = Path(__file__).resolve().parent
OUT_PATH = ROOT / "data" / "mf_inflow.csv"


def _numeric(series):
    return pd.to_numeric(
        series.astype(str).str.replace("%", "", regex=False)
        .str.replace(",", "", regex=False).str.strip(),
        errors="coerce",
    )


def _is_waf(response):
    return (
        response.status_code in (403, 405, 429)
        or str(response.headers.get("x-amzn-waf-action", "")).lower() == "captcha"
        or "Human Verification" in (response.text or "")[:2000]
    )


def _get(url, params, headers):
    """Try browser TLS profiles first, then plain requests as a fallback."""
    last_error = None
    profiles = []
    try:
        from curl_cffi import requests as cffi_requests

        profiles = [(p, lambda p=p: cffi_requests.get(
            url, params=params, headers=headers, impersonate=p, timeout=30
        )) for p in ("chrome124", "chrome", "safari17_0")]
    except ImportError:
        pass
    import requests

    profiles.append(("requests", lambda: requests.get(url, params=params, headers=headers, timeout=30)))

    for attempt in range(2):
        for name, call in profiles:
            try:
                response = call()
                if _is_waf(response):
                    last_error = RuntimeError(
                        f"Trendlyne AWS WAF challenge ({response.status_code}, "
                        f"action={response.headers.get('x-amzn-waf-action') or 'block'})"
                    )
                    print(f"Fetch with {name} hit WAF; trying next", flush=True)
                    time.sleep(1)
                    continue
                response.raise_for_status()
                return response.json()
            except Exception as error:
                last_error = error
                print(f"Fetch with {name} failed ({error}); trying next", flush=True)
                time.sleep(0.5)
        if attempt == 0:
            print("Retrying after a short pause", flush=True)
            time.sleep(6)
    raise RuntimeError(f"Trendlyne fetch blocked: {last_error}")


def fetch_all_rows():
    all_rows = []
    for page in range(MAX_PAGES + 1):
        payload = _get(
            API_URL,
            {
                "perPageCount": PAGE_SIZE,
                "groupType": GROUP_TYPE,
                "groupName": GROUP_NAME,
                "screenpk": SCREEN_PK,
                "pageNumber": page,
            },
            HEADERS,
        )
        if str(payload.get("head", {}).get("status", "")) != "0":
            raise RuntimeError(
                payload.get("head", {}).get("statusDescription") or "Trendlyne query failed"
            )
        body = payload.get("body") or {}
        headers = [item.get("unique_name") for item in body.get("tableHeaders", [])]
        rows = body.get("tableData") or []
        if rows:
            all_rows.extend(pd.DataFrame(rows, columns=headers).to_dict("records"))
        print(f"Page {page}: {len(rows)} rows", flush=True)
        if not body.get("isNextPage") or not rows:
            break
        time.sleep(1.0)
    return all_rows


def main():
    try:
        rows = fetch_all_rows()
    except Exception as error:
        if OUT_PATH.exists():
            print(f"::warning::Trendlyne fetch failed ({error}); keeping existing {OUT_PATH.name}", flush=True)
            return
        raise
    if not rows:
        if OUT_PATH.exists():
            print("::warning::Trendlyne returned no rows; keeping existing CSV", flush=True)
            return
        raise RuntimeError("Trendlyne returned no rows")

    raw = pd.DataFrame(rows)
    out = pd.DataFrame(
        {
            "NSE Symbol": raw.get("NSEcode", pd.Series("", index=raw.index)).astype(str).str.strip(),
            "Stock": raw.get("shortname", pd.Series("", index=raw.index)).astype(str).str.strip(),
            "Month Change %": _numeric(raw["month_changeP"]) if "month_changeP" in raw else float("nan"),
            "MF holding change 1Month %": _numeric(raw["MFPTC1M"]) if "MFPTC1M" in raw else float("nan"),
        }
    )
    out = out[(out["NSE Symbol"].ne("")) | (out["Stock"].ne(""))].copy()
    out = out[out["Month Change %"] > 0].copy()
    out = out.drop_duplicates(subset="NSE Symbol", keep="first")
    if out.empty:
        raise RuntimeError("No positive Month Change % rows; keeping the previous CSV")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT_PATH, index=False, quoting=csv.QUOTE_MINIMAL)
    print(
        f"Saved {len(out)} rows to {OUT_PATH} at {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC",
        flush=True,
    )


if __name__ == "__main__":
    main()
