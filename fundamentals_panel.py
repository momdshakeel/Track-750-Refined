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
    screener = _fetch_screener(sym)

    quarterly = screener.get("quarterly") or []
    annual = screener.get("annual_eps") or []
    metrics = {
        "eps_growth": screener.get("eps_growth"),
        "pe": screener.get("pe"),
        "pe_range_5y": None,  # not available from Screener-only view
        "roe": screener.get("roe"),
    }

    error = ""
    if not quarterly and not annual and not any(v is not None for v in metrics.values()):
        error = screener.get("error") or "No fundamentals data available for this symbol on Screener.in."

    return {
        "symbol": sym,
        "company": str(company or screener.get("company") or ""),
        "yahoo_symbol": "",
        "quarterly": quarterly,
        "annual": annual,
        "metrics": metrics,
        "compounded": screener.get("compounded") or [],
        "as_of": datetime.now().strftime("%d %b %Y"),
        "error": error,
        "source": "Screener.in",
        "statement_type": screener.get("statement_type") or "",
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
        "source": "Screener.in",
        "statement_type": "",
    }


# ---------------------------- Screener.in fetch (only source) ----------------------------

def _fetch_screener(symbol: str) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "ok": False, "quarterly": [], "annual_eps": [], "eps_growth": None,
        "pe": None, "roe": None, "company": "", "error": "", "statement_type": "",
    }
    sym = str(symbol or "").strip().upper()
    if not sym:
        out["error"] = "Missing symbol"
        return out
    urls = [
        (f"https://www.screener.in/company/{sym}/consolidated/", "Consolidated"),
        (f"https://www.screener.in/company/{sym}/", "Standalone"),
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
    for url, stype in urls:
        try:
            r = requests.get(url, headers=headers, timeout=15)
            if r.status_code == 200 and "quarters" in r.text.lower():
                html = r.text
                used_url = url
                out["statement_type"] = stype
                break
        except Exception:
            continue
    if not html:
        out["error"] = "Screener page not available for this symbol."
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

    # Compounded growth / CAGR / ROE history cards
    out["compounded"] = _screener_compounded_cards(soup)

    out["ok"] = bool(out["quarterly"] or out["annual_eps"] or out["pe"] is not None or out["roe"] is not None or out["compounded"])
    if not out["ok"]:
        out["error"] = "Screener data not found for this symbol."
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
    n = len(headers)
    start = max(0, n - 9)
    for i in range(start, n):
        period = headers[i]
        sales_v = _parse_num(sales[i+1]) if sales and i+1 < len(sales) else None
        eps_v = _parse_num(eps[i+1]) if eps and i+1 < len(eps) else None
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
        yy = int(m.group(2))
        return 2000 + yy
    return None


def _screener_qtr_label(text: str) -> str:
    t = str(text or "").strip()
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


def _screener_compounded_cards(soup) -> List[Dict[str, Any]]:
    """Extract Screener 'Compounded Sales/Profit Growth', 'Stock Price CAGR', 'Return on Equity' tables."""
    wanted = [
        "Compounded Sales Growth",
        "Compounded Profit Growth",
        "Stock Price CAGR",
        "Return on Equity",
    ]
    out: List[Dict[str, Any]] = []
    seen = set()
    for table in soup.find_all("table"):
        rows = _screener_table_rows(table)
        if not rows:
            continue
        title = str(rows[0][0] or "").strip() if len(rows[0]) == 1 else ""
        if not title:
            # sometimes title is in th spanning
            th = table.find("th")
            if th and th.get("colspan"):
                title = th.get_text(" ", strip=True)
        title_norm = title.lower().strip()
        match = None
        for w in wanted:
            if title_norm == w.lower():
                match = w
                break
        if not match or match in seen:
            continue
        items = []
        for row in rows[1:]:
            if len(row) < 2:
                continue
            label = str(row[0]).strip().rstrip(":")
            value = str(row[1]).strip()
            if not label:
                continue
            items.append({"label": label, "value": value if value and value != "%" else "?"})
        if items:
            out.append({"title": match, "items": items})
            seen.add(match)
    # keep requested order
    order = {w:i for i,w in enumerate(wanted)}
    out.sort(key=lambda x: order.get(x.get("title"), 99))
    return out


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
.metrics{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-top:12px}
.metric{border:1px solid var(--line);border-radius:12px;background:var(--card);padding:10px 12px;min-width:0}
.metric .k{font-size:.67rem;font-weight:800;color:var(--muted);text-transform:uppercase;letter-spacing:.04em;margin-bottom:4px}
.metric .v{font-size:1.05rem;font-weight:800;line-height:1.2}
.metric .v.good{color:var(--good)} .metric .v.bad{color:var(--bad)}
.metric .s{margin-top:3px;font-size:.67rem;color:var(--muted);font-weight:600}
.cmp-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-top:12px}
.cmp{border:1px solid var(--line);border-radius:12px;background:var(--card);padding:10px 12px;min-width:0}
.cmp .t{font-size:.72rem;font-weight:800;color:var(--fg);margin-bottom:8px;line-height:1.25}
.cmp .row{display:flex;align-items:baseline;justify-content:space-between;gap:10px;padding:4px 0;border-bottom:1px dashed rgba(100,116,139,.18);font-size:.73rem}
.cmp .row:last-child{border-bottom:0;padding-bottom:0}
.cmp .k{color:var(--muted);font-weight:700}
.cmp .val{font-weight:800;font-variant-numeric:tabular-nums}
.cmp .val.good{color:var(--good)} .cmp .val.bad{color:var(--bad)} .cmp .val.mut{color:var(--muted)}
.empty{padding:18px 10px;text-align:center;color:var(--muted);font-weight:600;font-size:.8rem}
#mpf-foot{margin:10px 2px 0;font-size:.67rem;line-height:1.45;color:var(--muted);font-weight:600}
@media(max-width:980px){.cmp-grid{grid-template-columns:repeat(2,1fr)}}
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
        <h3>Quarterly <small id="qtr-sub">Qtr results</small></h3>
        <div class="tblwrap" id="qtr-wrap"></div>
      </div>
      <div class="card">
        <h3>Annual <small>EPS (Yearly)</small></h3>
        <div class="tblwrap" id="ann-wrap"></div>
      </div>
    </div>

    <div class="metrics" id="metrics"></div>
    <div id="compounded" class="cmp-grid"></div>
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
  let html='<table><thead><tr><th>Year</th><th>EPS (INR)</th></tr></thead><tbody>';
  for(const r of rows){
    html+='<tr>'+
      '<td>'+esc(r.year||'?')+'</td>'+
      '<td>'+fmtEps(r.eps)+'</td>'+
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
  const roe=m.roe;
  const egVal = n(eg)?fmtPct(eg):'?';
  const egCls = n(eg)?(eg>=0?'good':'bad'):'';
  const peVal = n(pe)?fmtNum(pe, pe>=100?0:1):'?';
  const roeVal = n(roe)?(Math.round(roe)+'%'):'?';
  const roeCls = n(roe)?(roe>=15?'good':(roe<0?'bad':'')) : '';
  $('#metrics').innerHTML =
    metricCard('EPS Growth Rate', egVal, 'Latest annual EPS vs previous year', egCls) +
    metricCard('P/E Ratio', peVal, 'Current (Screener)', '') +
    metricCard('Return on Equity', roeVal, 'ROE (Screener)', roeCls);
}

function valClass(v){
  const s=String(v==null?'':v).trim();
  if(!s || s==='?' || s==='%') return 'mut';
  const m=s.match(/[-+]?\d*\.?\d+/);
  if(!m) return 'mut';
  const n=parseFloat(m[0]);
  if(!isFinite(n)) return 'mut';
  if(n>0) return 'good';
  if(n<0) return 'bad';
  return 'mut';
}
function renderCompounded(){
  const cards = DATA.compounded || [];
  if(!cards.length){ $('#compounded').innerHTML=''; return; }
  let html='';
  for(const c of cards){
    html += '<div class="cmp"><div class="t">'+esc(c.title||'')+'</div>';
    const items = c.items || [];
    for(const it of items){
      const v = (it.value==null||String(it.value).trim()==='') ? '?' : String(it.value).trim();
      html += '<div class="row"><span class="k">'+esc(it.label||'')+'</span><span class="val '+valClass(v)+'">'+esc(v)+'</span></div>';
    }
    html += '</div>';
  }
  $('#compounded').innerHTML = html;
}

function render(){
  const err=DATA.error;
  if(err){
    $('#qtr-wrap').innerHTML='<div class="empty">'+esc(err)+'</div>';
    $('#ann-wrap').innerHTML='<div class="empty">?</div>';
    $('#metrics').innerHTML='';
  } else {
    renderQtr(); renderAnnual(); renderMetrics(); renderCompounded();
  }
  const asof=DATA.as_of?('As of '+DATA.as_of+' ? '):'';
  const stype = DATA.statement_type || 'Consolidated/Standalone';
  const qsub = document.getElementById('qtr-sub');
  if(qsub) qsub.textContent = 'Qtr results ? ' + stype;
  $('#mpf-sub').textContent = (DATA.company?DATA.company+' ? ':'') + stype + ' fundamentals';
  $('#mpf-foot').textContent = asof + 'Source: Screener.in (' + stype + ', unofficial). Quarterly/Annual EPS & Sales, P/E and ROE fetched from Screener.in only. Temporary session-only view.';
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
