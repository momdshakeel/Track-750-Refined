"""
Temporary fundamentals popup for MarketPulse 750.

Rollback: delete this file and remove the clearly marked FUNDAMENTALS PANEL blocks in app.py.

Design rules:
- The launcher is a native Streamlit button placed just outside the chart iframe.
- Data is fetched only after the launcher is clicked.
- Data lives only in st.session_state; no CSV, JSON, cache folder, or repository file is written.
- The popup is a self-contained iframe with a close button, Escape support and backdrop close.
- Chart construction, drawing tools and existing screens are not changed.
"""
from __future__ import annotations

import html as _html
import json
import re
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

import pandas as pd
import streamlit as st

_CACHE_KEY = "mp_fundamentals_cache"
_REQUEST_KEY = "mp_fundamentals_request"
_CACHE_TTL_SECONDS = 15 * 60
_HELP_TEXT = "Fundamentals snapshot"
_MODAL_MARKER = "MPF_MODAL"

_LAUNCHER_CSS = """<style>
/* Only the fundamentals launcher: scoped by its Streamlit key prefix. */
[class*="st-key-mpf_open_"]{display:flex!important;justify-content:flex-end!important;margin:0!important}
[class*="st-key-mpf_open_"] button[data-testid="stBaseButton-tertiary"]{
  width:30px!important;height:30px!important;min-width:30px!important;padding:0!important;
  border-radius:50%!important;border:1px solid var(--mp-line,rgba(128,128,128,.35))!important;
  background:transparent!important;color:var(--mp-text,#64748b)!important;
  font-size:0!important;line-height:1!important;box-shadow:none!important;
}
[class*="st-key-mpf_open_"] button[data-testid="stBaseButton-tertiary"]:hover{
  background:var(--mp-accent,#2563eb)!important;color:#fff!important;
  border-color:var(--mp-accent,#2563eb)!important;
}
[class*="st-key-mpf_open_"] button[data-testid="stBaseButton-tertiary"] span[data-testid="stIconMaterial"]{
  font-size:16px!important;line-height:1!important;
}
</style>"""

_MODAL_IFRAME_CSS = """<style>
/* Scope only the fundamentals popup iframe created by components.html. */
body:has(iframe[srcdoc*="MPF_MODAL"]) iframe[srcdoc*="MPF_MODAL"]{
  position:fixed!important;inset:0!important;width:100vw!important;height:100vh!important;
  border:0!important;z-index:2147483647!important;background:transparent!important;
}
</style>"""


# ---------------------------- public API ----------------------------

def _queue_request(symbol: str) -> None:
    st.session_state[_REQUEST_KEY] = {"symbol": symbol, "nonce": str(time.time_ns())}


def render_launcher(symbol: str, context: str = "chart", inline: bool = False) -> None:
    """Render a tiny native button; clicking it only records a one-shot request.
    inline=True: render only the button (caller controls layout)."""
    st.markdown(_LAUNCHER_CSS, unsafe_allow_html=True)
    sym = str(symbol or "").strip().upper()
    key = "mpf_open_" + re.sub(r"\W+", "_", f"{context}_{sym}")

    def _btn():
        st.button(
            "Fundamentals snapshot",
            icon=":material/bar_chart:",
            help=_HELP_TEXT,
            key=key,
            type="tertiary",
            on_click=_queue_request,
            args=(sym,),
        )

    if inline:
        _btn()
        return
    left, right = st.columns([1, 0.12], gap="small", vertical_alignment="center")
    with right:
        _btn()


def render_if_requested(symbol: str, company: str = "") -> None:
    """Fetch once on click and render the temporary popup. No disk writes."""
    request = st.session_state.pop(_REQUEST_KEY, None)
    if not request or str(request.get("symbol", "")).upper() != str(symbol or "").strip().upper():
        return

    sym = str(symbol).strip().upper()
    with st.spinner("Loading fundamentals snapshot…"):
        payload = _get_session_payload(sym, company)

    import streamlit.components.v1 as components  # local import; not needed on normal load

    document = _modal_html(payload)
    st.markdown(_MODAL_IFRAME_CSS, unsafe_allow_html=True)
    components.html(document, height=100, scrolling=False)


# ---------------------------- session cache ----------------------------

def _get_session_payload(symbol: str, company: str = "") -> Dict[str, Any]:
    cache = st.session_state.setdefault(_CACHE_KEY, {})
    cached = cache.get(symbol)
    now = time.time()
    if (cached and now - float(cached.get("ts", 0)) < _CACHE_TTL_SECONDS
            and isinstance(cached.get("data"), dict)
            and not cached["data"].get("error")):
        payload = dict(cached["data"])
        if company:
            payload["company"] = str(company)
        payload["from_session_cache"] = True
        return payload

    payload = _fetch_fundamentals(symbol, company)
    payload["from_session_cache"] = False
    cache[symbol] = {"ts": now, "data": payload}
    return payload


# ---------------------------- Yahoo fetch (lazy) ----------------------------

_REVENUE_KEYS = ("Total Revenue", "Revenue", "Revenues", "Sales Revenue", "Sales")
_EPS_KEYS = ("Diluted EPS", "Basic EPS", "EPS", "Normalized EPS", "EPS - Basic", "Reported EPS")
_NET_INCOME_KEYS = (
    "Net Income Common Stockholders", "Net Income", "Net Income Applicable To Common Shares",
    "Net Income From Continuing Operation Net Minority Interest", "Net Income Including Noncontrolling Interests",
)
_DILUTED_SHARES_KEYS = ("Diluted Average Shares", "Diluted Shares", "Average Diluted Shares")
_BASIC_SHARES_KEYS = ("Basic Average Shares", "Basic Shares", "Average Basic Shares")
_OP_KEYS = ("Operating Income", "Operating Income Or Loss", "Operating Profit", "Operating Income (Loss)")
_OPM_KEYS = ("Operating Margin", "Operating Margin %", "Operating Profit Margin")



def _fetch_fundamentals(symbol: str, company: str = "") -> Dict[str, Any]:
    sym = str(symbol or "").strip().upper()
    yahoo_symbol = sym if sym.endswith((".NS", ".BO")) else sym + ".NS"

    # Primary: Screener.in (consolidated) for EPS/Sales/P-E/ROE (more reliable for Indian equities)
    screener = _fetch_screener(sym)
    yf_payload = _fetch_yfinance(sym, yahoo_symbol)

    quarterly = screener.get("quarterly") or yf_payload.get("quarterly") or []
    annual_eps = screener.get("annual_eps") or []
    # merge annual price range from yfinance history with screener EPS
    annual = _merge_annual(annual_eps, yf_payload.get("annual") or [])

    metrics = {
        "eps_growth": screener.get("eps_growth"),
        "pe": screener.get("pe"),
        "pe_range_5y": None,
        "roe": screener.get("roe"),
    }
    # fill missing metrics from yfinance
    yfm = yf_payload.get("metrics") or {}
    for k in ("eps_growth", "pe", "roe"):
        if metrics.get(k) is None:
            metrics[k] = yfm.get(k)
    # 5Y P/E range: compute from annual EPS + FY price hi/lo (needs both)
    metrics["pe_range_5y"] = _pe_range_5y(annual) or yfm.get("pe_range_5y")

    # if annual EPS missing but yfinance has eps, keep it
    if not annual and yf_payload.get("annual"):
        annual = yf_payload.get("annual")

    error = ""
    if not quarterly and not annual and not any(v is not None for v in metrics.values()):
        error = screener.get("error") or yf_payload.get("error") or "No fundamentals data available for this symbol."

    return {
        "symbol": sym,
        "company": str(company or screener.get("company") or yf_payload.get("company") or ""),
        "yahoo_symbol": yahoo_symbol,
        "quarterly": quarterly,
        "annual": annual,
        "metrics": metrics,
        "as_of": datetime.now().strftime("%d %b %Y"),
        "error": error,
        "source": "Screener.in + Yahoo Finance" if (screener.get("ok") and (yf_payload.get("ok") or annual)) else ("Screener.in" if screener.get("ok") else "Yahoo Finance"),
    }


def _error_payload(symbol: str, company: str, yahoo_symbol: str, message: str) -> Dict[str, Any]:
    return {
        "symbol": symbol,
        "company": str(company or ""),
        "yahoo_symbol": yahoo_symbol,
        "quarterly": [],
        "annual": [],
        "metrics": {"eps_growth": None, "pe": None, "pe_range_5y": None, "roe": None},
        "as_of": datetime.now().strftime("%d %b %Y"),
        "error": str(message or "Data unavailable"),
        "source": "",
    }


# ---------------------------- Screener.in fetch ----------------------------

def _fetch_screener(symbol: str) -> Dict[str, Any]:
    out: Dict[str, Any] = {"ok": False, "quarterly": [], "annual_eps": [], "eps_growth": None, "pe": None, "roe": None, "company": "", "error": ""}
    sym = str(symbol or "").strip().upper()
    if not sym:
        out["error"] = "Missing symbol"
        return out
    urls = [
        f"https://www.screener.in/company/{sym}/consolidated/",
        f"https://www.screener.in/company/{sym}/",
    ]
    html = None
    used_url = ""
    try:
        import requests
        from bs4 import BeautifulSoup  # noqa: F401
    except Exception as exc:
        out["error"] = f"requests/bs4 unavailable: {exc}"
        return out

    headers = {"User-Agent": "Mozilla/5.0"}
    for url in urls:
        try:
            r = requests.get(url, headers=headers, timeout=15)
            if r.status_code == 200 and "quarters" in r.text.lower():
                html = r.text
                used_url = url
                break
        except Exception:
            continue
    if not html:
        out["error"] = "Screener page not available"
        return out

    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html, "html.parser")
    except Exception as exc:
        out["error"] = f"Screener parse error: {exc}"
        return out

    # company name
    try:
        h1 = soup.find("h1")
        if h1:
            out["company"] = h1.get_text(" ", strip=True)
    except Exception:
        pass

    # quarterly
    qsec = soup.find(id="quarters")
    if qsec:
        qtable = qsec.find("table")
        out["quarterly"] = _screener_quarterly_rows(qtable)

    # annual EPS from profit-loss
    pl = soup.find(id="profit-loss")
    if pl:
        ptable = pl.find("table")
        out["annual_eps"] = _screener_annual_eps_rows(ptable)

    # top ratios: P/E, ROE
    top = soup.find(id="top-ratios")
    if top:
        for li in top.find_all("li"):
            name_el = li.find("span", class_="name")
            val_el = li.find("span", class_="value") or li.find("span", class_="number")
            if not name_el:
                continue
            name = name_el.get_text(" ", strip=True).lower()
            val_txt = (val_el.get_text(" ", strip=True) if val_el else li.get_text(" ", strip=True))
            if "stock p/e" in name or name == "p/e":
                out["pe"] = _parse_num(val_txt)
            elif name == "roe" or "return on equity" in name:
                out["roe"] = _parse_pct(val_txt)

    # EPS growth rate (latest annual EPS vs previous)
    eps_vals = [r.get("eps") for r in out["annual_eps"] if r.get("eps") is not None]
    if len(eps_vals) >= 2:
        out["eps_growth"] = _growth(float(eps_vals[0]), float(eps_vals[1]))

    out["ok"] = bool(out["quarterly"] or out["annual_eps"] or out["pe"] is not None or out["roe"] is not None)
    if not out["ok"]:
        out["error"] = "Screener data not found"
    out["url"] = used_url
    return out


def _screener_quarterly_rows(table) -> List[Dict[str, Any]]:
    if table is None:
        return []
    rows = _screener_table_rows(table)
    if not rows:
        return []
    headers = rows[0][1:]  # period labels
    sales = _screener_find_row(rows, ["sales", "revenue"])
    eps = _screener_find_row(rows, ["eps in rs", "eps"])
    out = []
    # use last 9 columns (most recent quarters) but keep chronological mapping
    n = len(headers)
    start = max(0, n - 9)
    for i in range(start, n):
        period = headers[i]
        sales_v = _parse_num(sales[i+1]) if sales and i+1 < len(sales) else None
        eps_v = _parse_num(eps[i+1]) if eps and i+1 < len(eps) else None
        # YoY: same quarter previous year = 4 quarters back
        yoy_i = i - 4
        sales_yoy = _parse_num(sales[yoy_i+1]) if (sales and yoy_i >= 0 and yoy_i+1 < len(sales)) else None
        eps_yoy = _parse_num(eps[yoy_i+1]) if (eps and yoy_i >= 0 and yoy_i+1 < len(eps)) else None
        out.append({
            "period": _screener_qtr_label(period),
            "eps": eps_v,
            "eps_chg": _growth(eps_v, eps_yoy),
            "sales": sales_v,
            "sales_chg": _growth(sales_v, sales_yoy),
        })
    out.reverse()  # newest first
    return out


def _screener_annual_eps_rows(table) -> List[Dict[str, Any]]:
    if table is None:
        return []
    rows = _screener_table_rows(table)
    if not rows:
        return []
    headers = rows[0][1:]
    eps = _screener_find_row(rows, ["eps in rs", "eps"])
    if not eps:
        return []
    out = []
    for i, h in enumerate(headers):
        year = _screener_year(h)
        if year is None:
            continue
        eps_v = _parse_num(eps[i+1]) if i+1 < len(eps) else None
        out.append({"year": str(year), "eps": eps_v})
    # newest first, keep last 8
    out.reverse()
    return out[:8]


def _screener_table_rows(table) -> List[List[str]]:
    rows = []
    for tr in table.find_all("tr"):
        cells = [c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])]
        if cells:
            rows.append(cells)
    return rows


def _screener_find_row(rows: List[List[str]], labels: List[str]):
    for row in rows:
        if not row:
            continue
        label = str(row[0]).strip().lower().replace("+", "").strip()
        for want in labels:
            w = want.lower()
            if label == w or label.startswith(w) or w in label:
                return row
    return None


def _screener_year(text: str) -> Optional[int]:
    m = re.search(r'(20\d{2})', str(text or ""))
    if m:
        return int(m.group(1))
    m = re.search(r"([A-Za-z]{3})\s*(\d{2})", str(text or ""))
    if m:
        # Mar 25 -> 2025
        yy = int(m.group(2))
        return 2000 + yy
    return None


def _screener_qtr_label(text: str) -> str:
    t = str(text or "").strip()
    # "Sep 2023" -> "Sep-23"
    m = re.match(r"([A-Za-z]{3})\s*(20\d{2})", t)
    if m:
        return f"{m.group(1)}-{m.group(2)[-2:]}"
    m = re.match(r"([A-Za-z]{3})\s*(\d{2})", t)
    if m:
        return f"{m.group(1)}-{m.group(2)}"
    return t


def _parse_num(text: Any) -> Optional[float]:
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return _number(text)
    s = str(text).strip()
    if not s or s in {"-", "--", "NA", "null", "None"}:
        return None
    s = s.replace(",", "").replace("%", "").replace("?", "").replace("Cr.", "").replace("Cr", "")
    s = s.replace("\xa0", " ").strip()
    m = re.search(r"[-+]?\d*\.?\d+", s)
    if not m:
        return None
    try:
        return float(m.group(0))
    except Exception:
        return None


def _parse_pct(text: Any) -> Optional[float]:
    v = _parse_num(text)
    return v


def _merge_annual(annual_eps: List[Dict[str, Any]], annual_yf: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    yf_by_year = {str(r.get("year")): r for r in (annual_yf or []) if r.get("year")}
    out = []
    seen = set()
    for r in (annual_eps or []):
        y = str(r.get("year"))
        yf = yf_by_year.get(y, {})
        out.append({
            "year": y,
            "eps": r.get("eps") if r.get("eps") is not None else yf.get("eps"),
            "hi": yf.get("hi"),
            "lo": yf.get("lo"),
        })
        seen.add(y)
    # add yf-only years (for price range) if missing
    for r in (annual_yf or []):
        y = str(r.get("year"))
        if y in seen:
            continue
        out.append({"year": y, "eps": r.get("eps"), "hi": r.get("hi"), "lo": r.get("lo")})
        seen.add(y)
    out.sort(key=lambda r: int(r["year"]) if str(r.get("year","")).isdigit() else 0, reverse=True)
    return out[:8]


def _pe_range_5y(annual: List[Dict[str, Any]]) -> Optional[tuple]:
    pe_vals = []
    for r in (annual or [])[:5]:
        eps = r.get("eps")
        hi = r.get("hi")
        lo = r.get("lo")
        if eps is None:
            continue
        try:
            e = float(eps)
        except Exception:
            continue
        if e <= 0:
            continue
        if hi is not None:
            pe_vals.append(float(hi) / e)
        if lo is not None:
            pe_vals.append(float(lo) / e)
    if not pe_vals:
        return None
    return (min(pe_vals), max(pe_vals))


# ---------------------------- Yahoo fallback (lazy) ----------------------------

def _fetch_yfinance(symbol: str, yahoo_symbol: str) -> Dict[str, Any]:
    res = {"ok": False, "quarterly": [], "annual": [], "metrics": {"eps_growth": None, "pe": None, "pe_range_5y": None, "roe": None}, "error": "", "company": ""}
    try:
        import yfinance as yf
    except Exception as exc:
        res["error"] = f"yfinance unavailable: {exc}"
        return res
    try:
        ticker = yf.Ticker(yahoo_symbol)
        quarterly_df = _statement(ticker, "quarterly")
        annual_df = _statement(ticker, "yearly")
        try:
            info = ticker.get_info() or {}
        except Exception:
            info = {}
        try:
            hist = ticker.history(period="10y", interval="1d", auto_adjust=False)
        except Exception:
            hist = None
    except Exception as exc:
        res["error"] = str(exc)
        return res

    quarterly = _qtr_rows(quarterly_df, info=info)
    annual = _annual_rows(annual_df, hist, info=info)
    metrics = _metrics(info, quarterly, annual)
    res.update({"ok": bool(quarterly or annual or any(v is not None for v in metrics.values())), "quarterly": quarterly, "annual": annual, "metrics": metrics})
    try:
        res["company"] = str(info.get("shortName") or info.get("longName") or "")
    except Exception:
        pass
    return res


def _statement(ticker: Any, freq: str) -> Optional[pd.DataFrame]:
    """New yfinance uses get_income_stmt(freq=...); older versions use financials props."""
    candidates = (
        ("get_income_stmt", {"freq": freq}),
        ("get_financials", {}),
    ) if freq == "yearly" else (
        ("get_income_stmt", {"freq": freq}),
        ("income_stmt", {}),
        ("get_quarterly_financials", {}),
    )
    for name, kwargs in candidates:
        obj = getattr(ticker, name, None)
        if obj is None:
            continue
        try:
            frame = obj(**kwargs) if callable(obj) else obj
        except TypeError:
            try:
                frame = obj() if callable(obj) else obj
            except Exception:
                frame = None
        except Exception:
            frame = None
        if isinstance(frame, pd.DataFrame) and not frame.empty:
            return frame

    prop = "quarterly_financials" if freq == "quarterly" else "financials"
    try:
        frame = getattr(ticker, prop)
    except Exception:
        frame = None
    if callable(frame):
        try:
            frame = frame()
        except Exception:
            frame = None
    return frame if isinstance(frame, pd.DataFrame) and not frame.empty else None


def _qtr_rows(frame: Optional[pd.DataFrame], info: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    if frame is None or frame.empty:
        return []
    rev_idx = _pick_index(frame, _REVENUE_KEYS)
    eps_idx = _pick_index(frame, _EPS_KEYS)
    net_idx = _pick_index(frame, _NET_INCOME_KEYS)
    dil_shares_idx = _pick_index(frame, _DILUTED_SHARES_KEYS)
    basic_shares_idx = _pick_index(frame, _BASIC_SHARES_KEYS)

    # fallback EPS from current market info shares if statement EPS missing
    info = info or {}
    info_shares = _number(info.get("sharesOutstanding"))

    if rev_idx is None and eps_idx is None and net_idx is None:
        return []
    periods = _sorted_periods(frame)
    rows: List[Dict[str, Any]] = []
    for i, col in enumerate(periods[:9]):
        revenue = _crore(_number(_value(frame, rev_idx, col))) if rev_idx is not None else None
        eps = _number(_value(frame, eps_idx, col)) if eps_idx is not None else None
        if eps is None and net_idx is not None:
            net = _number(_value(frame, net_idx, col))
            shares = _number(_value(frame, dil_shares_idx, col)) if dil_shares_idx is not None else None
            if shares is None and basic_shares_idx is not None:
                shares = _number(_value(frame, basic_shares_idx, col))
            if shares is None:
                shares = info_shares
            if net is not None and shares:
                eps = net / shares
        yoy_col = _yoy_period(periods, i, False)
        yoy_revenue = _crore(_number(_value(frame, rev_idx, yoy_col))) if (rev_idx is not None and yoy_col is not None) else None
        yoy_eps = _number(_value(frame, eps_idx, yoy_col)) if (eps_idx is not None and yoy_col is not None) else None
        if yoy_eps is None and net_idx is not None and yoy_col is not None:
            net_y = _number(_value(frame, net_idx, yoy_col))
            shares_y = _number(_value(frame, dil_shares_idx, yoy_col)) if dil_shares_idx is not None else None
            if shares_y is None and basic_shares_idx is not None:
                shares_y = _number(_value(frame, basic_shares_idx, yoy_col))
            if shares_y is None:
                shares_y = info_shares
            if net_y is not None and shares_y:
                yoy_eps = net_y / shares_y
        rows.append({
            "period": _period_label(col, False),
            "eps": eps,
            "eps_chg": _growth(eps, yoy_eps),
            "sales": revenue,
            "sales_chg": _growth(revenue, yoy_revenue),
        })
    return rows


def _annual_rows(frame: Optional[pd.DataFrame], hist: Optional[pd.DataFrame], info: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    periods = _sorted_periods(frame) if isinstance(frame, pd.DataFrame) and not frame.empty else []
    eps_idx = _pick_index(frame, _EPS_KEYS) if isinstance(frame, pd.DataFrame) and not frame.empty else None
    net_idx = _pick_index(frame, _NET_INCOME_KEYS) if isinstance(frame, pd.DataFrame) and not frame.empty else None
    dil_shares_idx = _pick_index(frame, _DILUTED_SHARES_KEYS) if isinstance(frame, pd.DataFrame) and not frame.empty else None
    basic_shares_idx = _pick_index(frame, _BASIC_SHARES_KEYS) if isinstance(frame, pd.DataFrame) and not frame.empty else None
    info = info or {}
    info_shares = _number(info.get("sharesOutstanding"))
    seen_years = set()
    for col in periods[:8]:
        p = _as_period(col)
        year = p.year if p else None
        if year is None:
            continue
        seen_years.add(year)
        eps = _number(_value(frame, eps_idx, col)) if eps_idx is not None else None
        if eps is None and net_idx is not None:
            net = _number(_value(frame, net_idx, col))
            shares = _number(_value(frame, dil_shares_idx, col)) if dil_shares_idx is not None else None
            if shares is None and basic_shares_idx is not None:
                shares = _number(_value(frame, basic_shares_idx, col))
            if shares is None:
                shares = info_shares
            if net is not None and shares:
                eps = net / shares
        hi, lo = _year_price_range(hist, year)
        rows.append({"year": str(year), "eps": eps, "hi": hi, "lo": lo})

    # If income statement is sparse, still show price ranges for recent years
    if len(rows) < 5 and isinstance(hist, pd.DataFrame) and not hist.empty:
        years = _available_years(hist)
        for y in years:
            if y in seen_years:
                continue
            hi, lo = _year_price_range(hist, y)
            rows.append({"year": str(y), "eps": None, "hi": hi, "lo": lo})
            seen_years.add(y)
            if len(rows) >= 8:
                break
    rows.sort(key=lambda r: int(r["year"]) if str(r.get("year", "")).isdigit() else 0, reverse=True)
    return rows[:8]


def _available_years(hist: pd.DataFrame) -> List[int]:
    try:
        idx = pd.to_datetime(hist.index)
        years = sorted(set(int(y) for y in idx.year), reverse=True)
        return years[:8]
    except Exception:
        return []


def _year_price_range(hist: Optional[pd.DataFrame], year: int) -> tuple:
    """Approx fiscal-year range ending Mar-<year> (Apr prev year to Mar year)."""
    if hist is None or not isinstance(hist, pd.DataFrame) or hist.empty:
        return (None, None)
    try:
        h = hist.copy()
        h.index = pd.to_datetime(h.index)
        if getattr(h.index, "tz", None) is not None:
            h.index = h.index.tz_localize(None)
        start = pd.Timestamp(year=year - 1, month=4, day=1)
        end = pd.Timestamp(year=year, month=3, day=31, hour=23, minute=59, second=59)
        mask = (h.index >= start) & (h.index <= end)
        sub = h.loc[mask]
        if sub.empty:
            # fallback to calendar year
            sub = h[h.index.year == int(year)]
        if sub.empty or "High" not in sub.columns or "Low" not in sub.columns:
            return (None, None)
        hi = pd.to_numeric(sub["High"], errors="coerce").max()
        lo = pd.to_numeric(sub["Low"], errors="coerce").min()
        return (float(hi) if pd.notna(hi) else None, float(lo) if pd.notna(lo) else None)
    except Exception:
        return (None, None)


def _metrics(info: Dict[str, Any], quarterly: List[Dict[str, Any]], annual: List[Dict[str, Any]]) -> Dict[str, Any]:
    pe = _number(info.get("trailingPE")) or _number(info.get("forwardPE"))
    roe = _number(info.get("returnOnEquity"))
    if roe is not None and abs(roe) <= 1.5:
        roe = roe * 100.0

    # EPS growth rate: prefer latest annual EPS YoY, else TTM/annual proxy
    eps_growth = None
    annual_eps = [(r.get("year"), r.get("eps")) for r in annual if r.get("eps") is not None]
    if len(annual_eps) >= 2:
        cur = float(annual_eps[0][1])
        prev = float(annual_eps[1][1])
        eps_growth = _growth(cur, prev)
    if eps_growth is None and len(quarterly) >= 5:
        cur = quarterly[0].get("eps")
        prev = quarterly[4].get("eps") if len(quarterly) > 4 else None
        if cur is not None and prev is not None:
            eps_growth = _growth(float(cur), float(prev))

    # 5-year P/E range from annual EPS and yearly high/low
    pe_vals = []
    for r in annual[:5]:
        eps = r.get("eps")
        hi = r.get("hi")
        lo = r.get("lo")
        if eps is None or float(eps) == 0:
            continue
        e = float(eps)
        if e > 0:
            if hi is not None:
                pe_vals.append(float(hi) / e)
            if lo is not None:
                pe_vals.append(float(lo) / e)
        else:
            # negative EPS: ignore for P/E range
            pass
    pe_range = None
    if pe_vals:
        lo_pe = min(pe_vals)
        hi_pe = max(pe_vals)
        if hi_pe > 0 and lo_pe >= 0:
            pe_range = (lo_pe, hi_pe)

    return {
        "eps_growth": eps_growth,
        "pe": pe,
        "pe_range_5y": pe_range,
        "roe": roe,
    }


def _pick_index(frame: pd.DataFrame, keys: tuple) -> Optional[Any]:
    norm = {_norm(k): k for k in frame.index}
    for key in keys:
        nk = _norm(key)
        if nk in norm:
            return norm[nk]
    for key in keys:
        nk = _norm(key)
        for idx_norm, idx in norm.items():
            if nk in idx_norm or idx_norm in nk:
                return idx
    return None


def _value(frame: pd.DataFrame, idx: Any, col: Any) -> Any:
    if idx is None:
        return None
    try:
        return frame.loc[idx, col]
    except Exception:
        return None


def _sorted_periods(frame: pd.DataFrame) -> List[Any]:
    cols = list(frame.columns)
    dated = []
    for c in cols:
        p = _as_period(c)
        if p is not None:
            dated.append((p, c))
    if dated:
        dated.sort(key=lambda x: x[0], reverse=True)
        return [c for _, c in dated]
    return cols


def _yoy_period(periods: List[Any], index: int, annual: bool) -> Optional[Any]:
    if index + 1 >= len(periods):
        return None
    current = _as_period(periods[index])
    if current is not None:
        for j in range(index + 1, len(periods)):
            other = _as_period(periods[j])
            if other is None:
                continue
            if annual and other.year == current.year - 1:
                return periods[j]
            if not annual and other.year == current.year - 1 and other.month == current.month:
                return periods[j]
    fallback = index + 1 if annual else index + 4
    return periods[fallback] if fallback < len(periods) else None


def _as_period(value: Any) -> Optional[pd.Timestamp]:
    try:
        ts = pd.to_datetime(value)
    except Exception:
        return None
    if pd.isna(ts):
        return None
    return pd.Timestamp(ts)


def _period_label(value: Any, annual: bool) -> str:
    p = _as_period(value)
    if p is None:
        return str(value)
    if annual:
        return str(p.year)
    # quarterly label like Sep-25
    return f"{p.strftime('%b')}-{p.strftime('%y')}"


def _number(value: Any) -> Optional[float]:
    try:
        if value is None or (isinstance(value, float) and pd.isna(value)):
            return None
        if pd.isna(value):
            return None
        v = float(value)
        if not pd.notna(v):
            return None
        return v
    except Exception:
        return None


def _crore(value: Optional[float]) -> Optional[float]:
    if value is None:
        return None
    return float(value) / 1e7


def _growth(current: Optional[float], previous: Optional[float]) -> Optional[float]:
    if current is None or previous is None or previous == 0:
        return None
    return (current / previous - 1.0) * 100.0


def _norm(text: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(text or "").lower()).strip()

def _modal_html(payload: Dict[str, Any]) -> str:
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    symbol = _html.escape(str(payload.get("symbol", "")))
    company = _html.escape(str(payload.get("company", "")))
    return _MODAL_TEMPLATE.replace("__DATA__", data_json).replace("__SYMBOL__", symbol).replace("__COMPANY__", company)


_MODAL_TEMPLATE = r"""<!--MPF_MODAL--><!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{--bg:#fff;--fg:#1f2937;--line:rgba(100,116,139,.28);--soft:rgba(148,163,184,.10);
  --good:#16a34a;--bad:#dc2626;--muted:#64748b;--accent:#2563eb;--card:#f8fafc}
html.dark{--good:#34d399;--bad:#f87171;--muted:#94a3b8;--accent:#60a5fa;--card:rgba(148,163,184,.08)}
*{box-sizing:border-box}
html,body{margin:0;padding:0;width:100%;height:100%;font-family:system-ui,-apple-system,"Segoe UI",sans-serif;color:var(--fg);background:transparent}
#mpf-overlay{position:fixed;inset:0;display:flex;align-items:center;justify-content:center;padding:14px;z-index:10}
#mpf-backdrop{position:absolute;inset:0;background:rgba(15,23,42,.52)}
#mpf-panel{position:relative;width:min(980px,100%);max-height:92vh;overflow:auto;background:var(--bg);color:var(--fg);
  border:1px solid var(--line);border-radius:16px;box-shadow:0 24px 70px rgba(0,0,0,.35);padding:16px 18px 14px}
#mpf-head{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;margin-bottom:12px}
#mpf-head h2{margin:0;font-size:1.08rem;font-weight:800;letter-spacing:.01em}
#mpf-head h2 span{color:var(--muted);font-weight:700;font-size:.8rem}
#mpf-head p{margin:3px 0 0;font-size:.74rem;color:var(--muted);font-weight:600}
#mpf-close{flex:none;width:30px;height:30px;border-radius:50%;border:1px solid var(--line);background:transparent;
  color:var(--fg);font-size:1.1rem;line-height:1;cursor:pointer}
#mpf-close:hover{background:var(--accent);color:#fff;border-color:var(--accent)}
.grid{display:grid;grid-template-columns:1.35fr .95fr;gap:12px;align-items:start}
.card{border:1px solid var(--line);border-radius:12px;background:var(--card);padding:10px 10px 8px;min-width:0}
.card h3{margin:0 0 8px;font-size:.82rem;font-weight:800;display:flex;align-items:center;justify-content:space-between;gap:8px}
.card h3 small{font-size:.68rem;color:var(--muted);font-weight:700}
.tblwrap{overflow:auto}
table{width:100%;border-collapse:collapse;font-size:.76rem;font-variant-numeric:tabular-nums}
th,td{padding:7px 8px;border-bottom:1px solid var(--line);white-space:nowrap;text-align:right}
th{font-weight:800;font-size:.68rem;color:var(--muted);text-transform:uppercase;letter-spacing:.03em}
th:first-child,td:first-child{text-align:left;font-weight:700}
tbody tr:last-child td{border-bottom:0}
tbody tr:hover{background:var(--soft)}
.pos{color:var(--good);font-weight:800}.neg{color:var(--bad);font-weight:800}.mut{color:var(--muted)}
.metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-top:12px}
.metric{border:1px solid var(--line);border-radius:12px;background:var(--card);padding:10px 12px;min-width:0}
.metric .k{font-size:.67rem;font-weight:800;color:var(--muted);text-transform:uppercase;letter-spacing:.04em;margin-bottom:4px}
.metric .v{font-size:1.05rem;font-weight:800;line-height:1.2}
.metric .v.good{color:var(--good)} .metric .v.bad{color:var(--bad)}
.metric .s{margin-top:3px;font-size:.67rem;color:var(--muted);font-weight:600}
.empty{padding:18px 10px;text-align:center;color:var(--muted);font-weight:600;font-size:.8rem}
#mpf-foot{margin:10px 2px 0;font-size:.67rem;line-height:1.45;color:var(--muted);font-weight:600}
@media(max-width:860px){.grid{grid-template-columns:1fr}.metrics{grid-template-columns:repeat(2,1fr)}}
@media(max-width:520px){#mpf-overlay{padding:8px}#mpf-panel{padding:12px 10px}.metrics{grid-template-columns:1fr 1fr}.metric .v{font-size:.96rem}th,td{padding:6px 6px;font-size:.72rem}}
</style></head><body>
<div id="mpf-overlay" role="dialog" aria-modal="true" aria-label="Fundamentals snapshot">
  <div id="mpf-backdrop"></div>
  <section id="mpf-panel">
    <div id="mpf-head">
      <div>
        <h2>Fundamental snapshot ? __SYMBOL__ <span>__COMPANY__</span></h2>
        <p id="mpf-sub">Quarterly / Annual fundamentals (Yahoo Finance)</p>
      </div>
      <button id="mpf-close" type="button" aria-label="Close fundamentals">?</button>
    </div>

    <div class="grid">
      <div class="card">
        <h3>Quarterly <small>Qtr results</small></h3>
        <div class="tblwrap" id="qtr-wrap"></div>
      </div>
      <div class="card">
        <h3>Annual <small>EPS &amp; price range (FY)</small></h3>
        <div class="tblwrap" id="ann-wrap"></div>
      </div>
    </div>

    <div class="metrics" id="metrics"></div>
    <p id="mpf-foot"></p>
  </section>
</div>
<script>
const DATA=__DATA__;
const $=s=>document.querySelector(s);
function esc(s){return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');}
function n(v){return typeof v==='number' && isFinite(v);}
function fmtNum(v,d){ if(!n(v)) return '?'; const x=Number(v); const abs=Math.abs(x); const dp=(d!=null)?d:(abs>=100?0:(abs>=10?1:2)); return x.toLocaleString('en-IN',{minimumFractionDigits:dp,maximumFractionDigits:dp}); }
function fmtPct(v){ if(!n(v)) return '?'; const x=Number(v); const s=(x>0?'+':'')+Math.round(x)+'%'; return s; }
function pctClass(v){ if(!n(v)) return 'mut'; return v>0?'pos':(v<0?'neg':'mut'); }
function fmtPrice(v){ if(!n(v)) return '?'; return Number(v).toLocaleString('en-IN',{maximumFractionDigits:0}); }
function fmtEps(v){ if(!n(v)) return '?'; const x=Number(v); const dp=Math.abs(x)>=100?1:2; return x.toLocaleString('en-IN',{minimumFractionDigits:dp,maximumFractionDigits:dp}); }

function renderQtr(){
  const rows=(DATA.quarterly||[]).slice(0,9);
  if(!rows.length){ $('#qtr-wrap').innerHTML='<div class="empty">No quarterly data available.</div>'; return; }
  let html='<table><thead><tr><th>Quarter</th><th>EPS</th><th>%Chg</th><th>Sales (Cr)</th><th>%Chg</th></tr></thead><tbody>';
  for(const r of rows){
    html+='<tr>'+
      '<td>'+esc(r.period||'?')+'</td>'+
      '<td>'+fmtEps(r.eps)+'</td>'+
      '<td class="'+pctClass(r.eps_chg)+'">'+fmtPct(r.eps_chg)+'</td>'+
      '<td>'+fmtNum(r.sales, (n(r.sales)&&Math.abs(r.sales)>=100)?1:2)+'</td>'+
      '<td class="'+pctClass(r.sales_chg)+'">'+fmtPct(r.sales_chg)+'</td>'+
    '</tr>';
  }
  html+='</tbody></table>';
  $('#qtr-wrap').innerHTML=html;
}

function renderAnnual(){
  const rows=(DATA.annual||[]).slice(0,8);
  if(!rows.length){ $('#ann-wrap').innerHTML='<div class="empty">No annual data available.</div>'; return; }
  let html='<table><thead><tr><th>Year (MAR)</th><th>EPS (INR)</th><th>Price HI</th><th>Price LO</th></tr></thead><tbody>';
  for(const r of rows){
    html+='<tr>'+
      '<td>'+esc(r.year||'?')+'</td>'+
      '<td>'+fmtEps(r.eps)+'</td>'+
      '<td>'+fmtPrice(r.hi)+'</td>'+
      '<td>'+fmtPrice(r.lo)+'</td>'+
    '</tr>';
  }
  html+='</tbody></table>';
  $('#ann-wrap').innerHTML=html;
}

function metricCard(label, value, sub, cls){
  return '<div class="metric"><div class="k">'+esc(label)+'</div><div class="v '+(cls||'')+'">'+esc(value)+'</div>'+(sub?'<div class="s">'+esc(sub)+'</div>':'')+'</div>';
}
function renderMetrics(){
  const m=DATA.metrics||{};
  const eg=m.eps_growth;
  const pe=m.pe;
  const pr=m.pe_range_5y;
  const roe=m.roe;
  const egVal = n(eg)?fmtPct(eg):'?';
  const egCls = n(eg)?(eg>=0?'good':'bad'):'';
  const peVal = n(pe)?fmtNum(pe, pe>=100?0:1):'?';
  let prVal='?';
  if(Array.isArray(pr) && pr.length===2 && n(pr[0]) && n(pr[1])){
    prVal = Math.round(pr[0]) + ' - ' + Math.round(pr[1]);
  }
  const roeVal = n(roe)?(Math.round(roe)+'%'):'?';
  const roeCls = n(roe)?(roe>=15?'good':(roe<0?'bad':'')) : '';
  $('#metrics').innerHTML =
    metricCard('EPS Growth Rate', egVal, 'Latest annual EPS vs previous year', egCls) +
    metricCard('P/E Ratio', peVal, 'Trailing / current', '') +
    metricCard('5-Year P/E Range', prVal, 'From annual EPS & FY price range', '') +
    metricCard('Return on Equity', roeVal, 'ROE', roeCls);
}

function render(){
  const err=DATA.error;
  if(err){
    $('#qtr-wrap').innerHTML='<div class="empty">'+esc(err)+'</div>';
    $('#ann-wrap').innerHTML='<div class="empty">?</div>';
    $('#metrics').innerHTML='';
  } else {
    renderQtr(); renderAnnual(); renderMetrics();
  }
  const asof=DATA.as_of?('As of '+DATA.as_of+' ? '):'';
  const src = DATA.source || 'Screener.in / Yahoo Finance';
  $('#mpf-sub').textContent = (DATA.company?DATA.company+' ? ':'') + 'Quarterly / Annual fundamentals';
  $('#mpf-foot').textContent = asof + 'Source: ' + src + ' (unofficial). Quarterly/Annual EPS & Sales + P/E/ROE prefer Screener.in; FY Price HI/LO uses Yahoo price history (Apr?Mar). P/E range is approximate. Temporary session-only view.';
}

function closeModal(){
  try{window.frameElement.style.display='none';}catch(e){}
  try{const f=parent.document.getElementById('mpf-modal-frame');if(f)f.style.display='none';}catch(e){}
  try{parent.document.querySelectorAll('iframe[srcdoc*="MPF_MODAL"]').forEach(f=>{if(f!==window.frameElement)f.style.display='none';});}catch(e){}
  document.body.innerHTML='';
}

function applyTheme(){
  try{
    let doc=null;
    try{doc=window.parent&&window.parent.document;}catch(e){}
    const root=doc?doc.documentElement:document.documentElement;
    const hasDark=root.classList.contains('dark')||root.getAttribute('data-theme')==='dark';
    document.documentElement.classList.toggle('dark', !!hasDark);
    const bg=getComputedStyle(root).getPropertyValue('--mp-card').trim() || (hasDark?'#1e293b':'#ffffff');
    const fg=getComputedStyle(root).getPropertyValue('--mp-text').trim() || (hasDark?'#f8fafc':'#1f2937');
    const line=getComputedStyle(root).getPropertyValue('--mp-line').trim();
    const accent=getComputedStyle(root).getPropertyValue('--mp-accent').trim();
    const st=document.documentElement.style;
    if(bg) st.setProperty('--bg', bg);
    if(fg) st.setProperty('--fg', fg);
    if(line) st.setProperty('--line', line);
    if(accent) st.setProperty('--accent', accent);
  }catch(e){
    try{ document.documentElement.classList.toggle('dark', !!(window.parent && window.parent.matchMedia && window.parent.matchMedia('(prefers-color-scheme: dark)').matches)); }catch(e2){}
  }
}

$('#mpf-close').addEventListener('click',closeModal);
$('#mpf-backdrop').addEventListener('click',closeModal);
document.addEventListener('keydown',e=>{if(e.key==='Escape')closeModal()});
applyTheme(); render();
</script></body></html>"""
