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

from mf_inflow_panel import (
    API_URL,
    GROUP_NAME,
    GROUP_TYPE,
    PAGE_SIZE,
    SCREEN_PK,
    _HEADERS,
    _numeric,
)

ROOT = Path(__file__).resolve().parent
OUT_PATH = ROOT / "data" / "mf_inflow.csv"
MAX_PAGES = 25


def _get(url, params, headers):
    """Try Chrome TLS impersonation first, then plain requests as a fallback."""
    try:
        from curl_cffi import requests as cffi_requests

        response = cffi_requests.get(
            url, params=params, headers=headers, impersonate="chrome124", timeout=30
        )
        response.raise_for_status()
        return response.json()
    except Exception as cffi_error:
        import requests

        print(f"Browser-TLS fetch failed ({cffi_error}); trying requests", flush=True)
        response = requests.get(url, params=params, headers=headers, timeout=30)
        response.raise_for_status()
        return response.json()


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
            _HEADERS,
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
        time.sleep(0.4)
    return all_rows


def main():
    rows = fetch_all_rows()
    if not rows:
        raise RuntimeError("Trendlyne returned no rows; keeping the previous CSV")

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
