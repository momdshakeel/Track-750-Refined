"""Trendlyne MF inflow mapping for the MF Inflow screen.

The primary source is data/mf_inflow.csv, refreshed by
.github/workflows/mf_inflow.yml from GitHub Actions (where Trendlyne's public
screener API is reachable). The app can also try a live fetch on Refresh, or
use a session-only CSV uploaded by the user; neither of those writes a file.
"""
# --- MF INFLOW PANEL START (rollback-safe) ---
import gzip
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

API_URL = "https://trendlyne.com/fundamentals/api/tl-all-in-one-screener-data-get/v2/"
SCREEN_PK = 31264
GROUP_TYPE = "index"
GROUP_NAME = "NFTYTOTMKT"
PAGE_SIZE = 100
CACHE_SECONDS = 15 * 60
SAVED_CSV = Path(__file__).resolve().parent / "data" / "mf_inflow.csv"
HOLDINGS_CSV = SAVED_CSV.parent / "mf_holdings_3m.csv"
DETAIL_GZ = SAVED_CSV.parent / "mf_holdings_detail.json.gz"
IDS_JSON = SAVED_CSV.parent / "mf_holdings_ids.json"
HOLDINGS_COLS = [
    "MF_Data_Month", "MF_Data_Month_2", "MF_Data_Month_3",
    "MF_Shares_M1", "MF_Shares_M2", "MF_Shares_M3",
    "MF_Shares_Chg_M1", "MF_Shares_Chg_M2", "MF_Shares_Chg_%",
    "MF_Shares_Chg_3M", "MF_Shares_3M_Chg_%",
    "MFs_Holders", "MFs_Bought", "MFs_Sold",
]

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "X-Requested-With": "XMLHttpRequest",
    "Referer": "https://trendlyne.com/fundamentals/stock-screener/31264/"
               "mutual-funds-increased-shareholding-in-past-month/index/"
               "NFTYTOTMKT/nifty-total-market/",
}

_SYMBOL_COLS = ("NSE Symbol", "NSEcode", "Symbol", "NSE symbol")
_NAME_COLS = ("Stock", "shortname", "Company Name", "Company")
_MONTH_COLS = ("Month Change %", "MF_Month_Chg_%", "month_changeP", "Month Chg %")
_STATE_KEY = "mf_inflow_month_change_frame"
_STATE_AT_KEY = "mf_inflow_month_change_fetched_at"


def _empty_result():
    return pd.DataFrame(columns=["Symbol", "Stock_Name", "MF_Month_Chg_%"])


def _pick_column(frame, candidates):
    for name in candidates:
        if name in frame.columns:
            return name
    return None


def _numeric(series):
    """Parse Trendlyne values such as '1.85%' or '1,234.5' into floats."""
    return pd.to_numeric(
        series.astype(str).str.replace("%", "", regex=False)
        .str.replace(",", "", regex=False).str.strip(),
        errors="coerce",
    )


def _normalise_raw(raw):
    """Normalise a Trendlyne table (saved CSV or upload) into symbol/month-change rows."""
    symbol_col = _pick_column(raw, _SYMBOL_COLS)
    month_col = _pick_column(raw, _MONTH_COLS)
    name_col = _pick_column(raw, _NAME_COLS)

    if symbol_col is None and name_col is None:
        raise ValueError("The CSV needs a 'NSE Symbol' or 'Stock' column.")

    out = pd.DataFrame(index=raw.index)
    out["Symbol"] = (raw[symbol_col] if symbol_col else pd.Series("", index=raw.index)).astype(str).str.strip()
    out["Stock_Name"] = (raw[name_col] if name_col else pd.Series("", index=raw.index)).astype(str).str.strip()

    if month_col:
        out["MF_Month_Chg_%"] = _numeric(raw[month_col])
    else:
        out["MF_Month_Chg_%"] = float("nan")

    # The source query already applies MF holding change > 0. Do not re-filter on
    # its rounded display value, which can be 0.00 for a small positive change.

    out = out[(out["Symbol"].ne("")) | (out["Stock_Name"].ne(""))].copy()
    out = out[out["MF_Month_Chg_%"] > 0].copy()
    out = out.drop_duplicates(subset="Symbol" if symbol_col else "Stock_Name", keep="first")
    return out[["Symbol", "Stock_Name", "MF_Month_Chg_%"]].reset_index(drop=True)


def parse_uploaded_csv(uploaded):
    """Normalise the user's final Trendlyne CSV into symbol/month-change rows."""
    if uploaded is None:
        return _empty_result()
    return _normalise_raw(pd.read_csv(uploaded))


def load_saved_csv():
    """Read the workflow-refreshed data/mf_inflow.csv without writing anything."""
    if not SAVED_CSV.exists():
        return _empty_result(), None
    try:
        saved_at = datetime.fromtimestamp(SAVED_CSV.stat().st_mtime, timezone.utc)
        frame = _normalise_raw(pd.read_csv(SAVED_CSV))
        return frame, saved_at
    except Exception:
        return _empty_result(), None


def _fetch_page(page_number):
    response = requests.get(
        API_URL,
        params={
            "perPageCount": PAGE_SIZE,
            "groupType": GROUP_TYPE,
            "groupName": GROUP_NAME,
            "screenpk": SCREEN_PK,
            "pageNumber": page_number,
        },
        headers=_HEADERS,
        timeout=25,
    )
    response.raise_for_status()
    try:
        payload = response.json()
    except ValueError as error:
        raise RuntimeError(
            "Trendlyne asked for human verification. Upload the final CSV in the page instead."
        ) from error
    if str(payload.get("head", {}).get("status", "")) != "0":
        raise RuntimeError(payload.get("head", {}).get("statusDescription") or "Trendlyne query failed")
    body = payload.get("body") or {}
    headers = [item.get("unique_name") for item in body.get("tableHeaders", [])]
    rows = body.get("tableData") or []
    frame = pd.DataFrame(rows, columns=headers)
    return frame, bool(body.get("isNextPage"))


def fetch_month_change_frame():
    """Fetch all public Trendlyne rows with MF 1M > 0 and positive Month Chg %."""
    all_rows = []
    page = 0
    while True:
        frame, has_next = _fetch_page(page)
        if frame.empty:
            break
        all_rows.append(frame)
        if not has_next or page >= 25:
            break
        page += 1

    if not all_rows:
        return _empty_result()

    raw = pd.concat(all_rows, ignore_index=True)
    out = pd.DataFrame(index=raw.index)
    out["Symbol"] = (raw.get("NSEcode") if "NSEcode" in raw else pd.Series("", index=raw.index)).astype(str).str.strip()
    out["Stock_Name"] = (raw.get("shortname") if "shortname" in raw else pd.Series("", index=raw.index)).astype(str).str.strip()
    out["MF_Month_Chg_%"] = (pd.to_numeric(raw["month_changeP"], errors="coerce")
                              if "month_changeP" in raw else float("nan"))

    # Trendlyne's saved query already enforces MF holding change > 0; keep its
    # rows even when the rounded MF column displays 0.00.
    out = out[out["MF_Month_Chg_%"] > 0].copy()
    out = out[(out["Symbol"].ne("")) | (out["Stock_Name"].ne(""))].copy()
    out = out.drop_duplicates(subset="Symbol", keep="first")
    return out[["Symbol", "Stock_Name", "MF_Month_Chg_%"]].reset_index(drop=True)


def load_month_change_with_source(force_refresh=False):
    """Return (rows, fetched_at, error, source_label).

    Prefers the workflow-refreshed data/mf_inflow.csv so deployed hosts blocked
    by Trendlyne's WAF still work. A live fetch is attempted only on Refresh or
    when no saved CSV exists; CSV upload in the page always overrides both.
    """
    now = datetime.now(timezone.utc)
    saved, saved_at = load_saved_csv()
    saved_source = "Saved Trendlyne CSV (GitHub feed)"

    if not force_refresh and not saved.empty:
        return saved, saved_at, None, saved_source

    cached = st.session_state.get(_STATE_KEY)
    cached_at = st.session_state.get(_STATE_AT_KEY)
    fresh_live = (
        not force_refresh
        and cached is not None
        and cached_at is not None
        and (now - cached_at).total_seconds() < CACHE_SECONDS
    )
    if fresh_live:
        return cached.copy(), cached_at, None, "Live Trendlyne feed"

    try:
        frame = fetch_month_change_frame()
        fetched_at = now
        st.session_state[_STATE_KEY] = frame
        st.session_state[_STATE_AT_KEY] = fetched_at
        return frame.copy(), fetched_at, None, "Live Trendlyne feed"
    except Exception as error:
        if not saved.empty:
            return saved, saved_at, (
                f"Live Trendlyne refresh unavailable ({error}); using the saved CSV."
            ), saved_source
        message = f"Automatic Trendlyne fetch unavailable: {error}"
        if cached is not None:
            return cached.copy(), cached_at, message, "Live Trendlyne feed (cached)"
        return _empty_result(), None, message, ""


def load_month_change(force_refresh=False):
    """Backwards-compatible wrapper returning (rows, fetched_at, error)."""
    frame, fetched_at, error, _source = load_month_change_with_source(force_refresh)
    return frame, fetched_at, error


def merge_master_with_month_change(master, inflow):
    """Keep every Master List column and append Trendlyne Month Chg % where matched."""
    column = "MF_Month_Chg_%"
    if master is None or master.empty:
        out = master.iloc[0:0].copy() if master is not None else pd.DataFrame()
        out[column] = pd.Series(dtype=float)
        return out

    out = master.copy()
    if inflow is None or inflow.empty:
        out[column] = float("nan")
        return out.iloc[0:0].copy()

    by_symbol = dict(zip(inflow["Symbol"].astype(str).str.strip().str.upper(), inflow[column]))
    by_name = dict(zip(inflow["Stock_Name"].astype(str).str.strip().str.upper(), inflow[column]))
    symbols = (out["Symbol"].astype(str).str.strip().str.upper() if "Symbol" in out.columns
               else pd.Series("", index=out.index))
    values = symbols.map(by_symbol)

    if "Company Name" in out.columns and values.isna().any():
        names = out["Company Name"].astype(str).str.strip().str.upper()
        values = values.fillna(names.map(by_name))

    out[column] = pd.to_numeric(values, errors="coerce")
    out = out[out[column].notna()].copy()
    if out.empty:
        return out
    sort_cols = [c for c in ["Confluence_Score", column, "RS_Rating"] if c in out.columns]
    return out.sort_values(sort_cols, ascending=[False] * len(sort_cols))


def load_holdings_3m():
    """Read the workflow-refreshed 3-month MF shareholdings summary CSV."""
    if not HOLDINGS_CSV.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(HOLDINGS_CSV)
    except Exception:
        return pd.DataFrame()


def load_holdings_detail(symbol):
    """Return the fund-level 3-month table for one symbol from the compressed cache."""
    if not DETAIL_GZ.exists() or not symbol:
        return None
    key = str(symbol).strip().upper()
    try:
        with gzip.open(DETAIL_GZ, "rt", encoding="utf-8") as handle:
            entry = json.load(handle).get(key)
        if not entry:
            return None
        detail = dict(entry.get("detail") or {})
        if not detail.get("url") and IDS_JSON.exists():
            ids = json.loads(IDS_JSON.read_text(encoding="utf-8"))
            hit = ids.get(key)
            if hit and hit.get("sid") and hit.get("slug"):
                detail["url"] = (
                    f"https://trendlyne.com/equity/monthly-mutual-fund-share-holding/"
                    f"{hit['sid']}/{key}/latest/{hit['slug']}/"
                )
        return detail
    except Exception:
        return None


def _cell_number(value):
    text = str(value if value is not None else "").strip().replace(",", "").replace("%", "")
    if text in ("", "-", "--", "nan", "None"):
        return None
    try:
        number = float(text)
        return int(number) if number.is_integer() else number
    except ValueError:
        return None


def holdings_detail_frame(detail):
    """Turn a Trendlyne fund-level entry into a DataFrame for the popup table."""
    if not detail:
        return None, None
    months = list(detail.get("months") or ["M1", "M2", "M3"])[:3]
    while len(months) < 3:
        months.append(f"M{len(months) + 1}")
    m1, m2, m3 = months
    columns = [
        "MF", "AUM (Cr)", "AUM %",
        f"{m1} Shares Held", f"{m1} Month Change", f"{m1} Month Change %",
        f"{m2} Shares Held", f"{m2} Month Change %",
        f"{m3} Shares Held", f"{m3} Month Change %",
    ]
    clean = []
    for row in detail.get("funds") or []:
        cells = list(row) + [""] * (10 - len(row))
        cells[0] = str(cells[0] or "").strip()
        out = [cells[0]]
        for idx in range(1, 10):
            out.append(_cell_number(cells[idx]) if idx in (1, 3, 4, 6, 8)
                       else (str(cells[idx] or "").strip() or "–"))
        clean.append(out)
    frame = pd.DataFrame(clean, columns=columns)
    total = detail.get("total") or []
    return frame, total


def holdings_months():
    """Return the last 3 published month labels (latest first) for column titles."""
    frame = load_holdings_3m()
    if frame.empty or "MF_Data_Month" not in frame.columns:
        return ["M1", "M2", "M3"]
    months = [str(x) for x in frame["MF_Data_Month"].dropna().unique().tolist()]
    out = [months[0]] if months else ["M1"]
    out += [str(frame[c].dropna().iloc[0]) if c in frame.columns and len(frame[c].dropna()) else f"M{i}"
            for i, c in enumerate(("MF_Data_Month_2", "MF_Data_Month_3"), start=2)]
    return out


def compute_mf_strength(holdings):
    """Universe-relative 0-100 score for strong, broad, persistent MF accumulation.

    35% 1-month share-growth percentile + 25% 3-month share-growth percentile +
    25% net fund-breadth percentile (Bought - Sold) / Holders +
    15% two-consecutive-month accumulation bonus. Percentile ranks keep tiny-base
    percentage spikes from distorting the ranking.
    """
    if holdings is None or holdings.empty:
        return {}
    h = holdings.copy()
    h["_sym"] = h["Symbol"].astype(str).str.strip().str.upper()
    h = h.drop_duplicates(subset="_sym", keep="first").set_index("_sym")

    def pct(col):
        if col not in h.columns:
            return pd.Series(0.5, index=h.index)
        return pd.to_numeric(h[col], errors="coerce").rank(pct=True)

    p1, p3, pb = pct("MF_Shares_Chg_%"), pct("MF_Shares_3M_Chg_%"), None
    bought = pd.to_numeric(h["MFs_Bought"], errors="coerce") if "MFs_Bought" in h else pd.Series(index=h.index, dtype=float)
    sold = pd.to_numeric(h["MFs_Sold"], errors="coerce") if "MFs_Sold" in h else pd.Series(index=h.index, dtype=float)
    holders = pd.to_numeric(h["MFs_Holders"], errors="coerce") if "MFs_Holders" in h else pd.Series(index=h.index, dtype=float)
    breadth = ((bought - sold) / holders.replace(0, float("nan"))).clip(-1, 1)
    pb = breadth.rank(pct=True)
    m1 = pd.to_numeric(h["MF_Shares_Chg_M1"], errors="coerce") if "MF_Shares_Chg_M1" in h else pd.Series(index=h.index, dtype=float)
    m2 = pd.to_numeric(h["MF_Shares_Chg_M2"], errors="coerce") if "MF_Shares_Chg_M2" in h else pd.Series(index=h.index, dtype=float)
    both = ((m1 > 0) & (m2 > 0)).astype(float)
    valid = (pd.to_numeric(h["MF_Shares_M1"], errors="coerce").notna() if "MF_Shares_M1" in h
             else pd.Series(False, index=h.index))
    score = (100 * (0.35 * p1.fillna(0) + 0.25 * p3.fillna(0)
                    + 0.25 * pb.fillna(0) + 0.15 * both)).round().astype(int)
    return score.where(valid).to_dict()


def merge_holdings_3m(base, inflow, holdings, master=None, inflow_only=False):
    """Full filtered universe + Master List tags + MF Month Chg % + 3M MF shareholdings."""
    if base is None or base.empty:
        return base.iloc[0:0].copy() if base is not None else pd.DataFrame()

    out = base.copy()
    column = "MF_Month_Chg_%"
    symbols = (out["Symbol"].astype(str).str.strip().str.upper() if "Symbol" in out.columns
               else pd.Series("", index=out.index))
    for col in HOLDINGS_COLS:
        out[col] = float("nan") if col not in ("MF_Data_Month", "MF_Data_Month_2", "MF_Data_Month_3") else ""
    out[column] = float("nan")
    out["MF_Strength"] = float("nan")

    if master is not None and not master.empty and "Symbol" in master.columns:
        m = master.copy()
        m["_sym"] = m["Symbol"].astype(str).str.strip().str.upper()
        m = m.drop_duplicates(subset="_sym", keep="first").set_index("_sym")
        for col in ("Confluence_Score", "Tier", "Filter_Count", "In_Filters"):
            if col in m.columns and col not in out.columns:
                out[col] = symbols.map(m[col])

    if inflow is not None and not inflow.empty:
        by_symbol = dict(zip(inflow["Symbol"].astype(str).str.strip().str.upper(), inflow[column]))
        values = symbols.map(by_symbol)
        if "Company Name" in out.columns and values.isna().any():
            by_name = dict(zip(inflow["Stock_Name"].astype(str).str.strip().str.upper(), inflow[column]))
            values = values.fillna(out["Company Name"].astype(str).str.strip().str.upper().map(by_name))
        out[column] = pd.to_numeric(values, errors="coerce")

    if holdings is not None and not holdings.empty:
        h = holdings.copy()
        h["_sym"] = h["Symbol"].astype(str).str.strip().str.upper()
        h = h.drop_duplicates(subset="_sym", keep="first")
        by_symbol = h.set_index("_sym")
        for col in HOLDINGS_COLS:
            if col in by_symbol.columns:
                out[col] = symbols.map(by_symbol[col])
        out["MF_Strength"] = symbols.map(compute_mf_strength(holdings))

    if inflow_only:
        out = out[out[column].notna()].copy()
    sort_cols = [c for c in ["MF_Strength", "MF_Shares_Chg_%", column, "RS_Rating"] if c in out.columns]
    return out.sort_values(sort_cols, ascending=[False] * len(sort_cols))
# --- MF INFLOW PANEL END ---
