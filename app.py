"""
Nifty Total Market (Nifty 500 + Microcap 250) RS Rating scanner - Streamlit app.
RS Rating, Minervini Trend Template, VCP setups, volume breakouts, Weinstein stages,
liquidity flag, market breadth and sector strength.

Run locally:   pip install -r requirements.txt && streamlit run app.py
Deploy free:   push this folder to GitHub -> share.streamlit.io -> New app -> app.py

How the data arrives: a daily GitHub Actions job (build_data.py, see .github/workflows/) saves the
results to data/latest.csv after the market closes, and this app just reads them - so it opens in
seconds. Until the first daily run exists, the app falls back to calculating everything live.

Files in the repository: app.py, ui.py, nse500_rs_rating.py, build_data.py, requirements.txt,
.github/workflows/daily_scan.yml   (optional: .streamlit/config.toml)
"""
import json
import os
import re
import sys
from html import escape as _esc
from io import BytesIO
from datetime import datetime, timedelta, timezone

import pandas as pd
import numpy as np
import streamlit as st
import streamlit.components.v1 as components
import altair as alt
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nse500_rs_rating as m  # noqa: E402
import market_prices  # noqa: E402
import ui  # noqa: E402
# --- FUNDAMENTALS PANEL START (rollback-safe) ---
import fundamentals_panel as fp  # noqa: E402
# --- FUNDAMENTALS PANEL END ---
# --- MF INFLOW PANEL START (rollback-safe) ---
import mf_inflow_panel as mf  # noqa: E402
# --- MF INFLOW PANEL END ---
# --- QUANT MOMENTUM PANEL START (rollback-safe) ---
import quant_momentum as qm  # noqa: E402
# --- QUANT MOMENTUM PANEL END ---
# --- MODEL PORTFOLIO START (rollback-safe) ---
import model_portfolio as portfolio  # noqa: E402
# --- MODEL PORTFOLIO END ---
# --- MOMENTUM PORTFOLIO START (rollback-safe) ---
import momentum_portfolio as momentum  # noqa: E402
# --- MOMENTUM PORTFOLIO END ---
# --- WATCHLIST START (rollback-safe local feature) ---
import watchlist_store as wl  # noqa: E402
# --- WATCHLIST END ---

CACHE_HOURS = 6
IST = timezone(timedelta(hours=5, minutes=30))
LIQ_TEXT = f"avg {m.LIQUIDITY_DAYS}-day traded value ≥ ₹{m.MIN_TRADED_VALUE_CR:.0f} crore"


def _day_label(value) -> str:
    """App-facing date label: weekday + DD-MM-YYYY (e.g. Mon 07-12-2026)."""
    try:
        stamp = pd.Timestamp(value)
    except (TypeError, ValueError):
        return str(value)
    if pd.isna(stamp):
        return str(value)
    return stamp.strftime("%a %d-%m-%Y")

st.set_page_config(page_title="MarketPulse 750", page_icon="📈", layout="wide")

# --- View routing state (GUI-only navigation) ---
if "mp_view" not in st.session_state:
    st.session_state["mp_view"] = "overview"
_MP_VIEW = st.session_state.get("mp_view", "overview")
_MP_DRILL = _MP_VIEW != "overview"


def show_view(key: str):
    """Set the selected view. Navigation is presentation only; data is unchanged."""
    st.session_state["mp_view"] = key
    # Remount the top menus so an open dropdown closes as soon as it is used.
    st.session_state["mp_nav_epoch"] = int(st.session_state.get("mp_nav_epoch", 0)) + 1
    st.rerun()


# Top-bar menus. Each entry is (label, glyph, view key). View keys reuse the
# existing screens and tables; nothing here changes filters or calculations.
MP_SCAN_VIEWS = (
    ("All Scans overview", "▦", "overview"),
    ("Top Picks", "★", "scan-top-picks"),
    ("Momentum Leader", "↗", "scan-momentum"),
    ("Trend Template", "✓", "scan-trend"),
    ("VCP Setup", "◧", "scan-vcp"),
    ("Darvas Box", "▣", "scan-darvas"),
    ("Entry Candidates", "✦", "scan-entry"),
    ("Volume Breakout", "↥", "scan-volume"),
    ("Pocket Pivot", "◉", "scan-pocket"),
    ("Stage 1 Bases", "🌱", "scan-stage1"),
    ("RS Blue Dot", "●", "scan-bluedot"),
)
MP_RANKED_VIEWS = (
    ("Top 20", "◎", "list-top20"),
)
MP_LIST_VIEWS = (
    ("Watchlist", "?", "list-watchlist"),
    ("Master List", "?", "list-master"),
    ("Monthly Model Portfolio", "?", "portfolio"),
    ("Momentum Portfolio", "?", "momentum-portfolio"),
    ("Weekly Shortlist", "?", "list-weekly"),
    ("Monthly Shortlist", "?", "list-monthly"),
    ("MF Inflow", "?", "list-mf"),
)
MP_SETTINGS_VIEWS = (
    ("Universe & liquidity", "◎", "settings-universe"),
    ("Rating & momentum", "↗", "settings-rating"),
    ("Sector & search", "⌕", "settings-sector"),
    ("Data status & reset", "↻", "settings-data"),
    ("Custom screens & Appearance", "✦", "settings-appearance"),
)
# Drill-down view key -> existing screen label. The screen branches then render
# their own table exactly as before, so table data and behaviour stay untouched.
MP_VIEW_SCREENS = {
    "scan-top-picks": "Top Picks",
    "scan-momentum": "Momentum Leader",
    "scan-trend": "Trend Template",
    "scan-vcp": "VCP Setup",
    "scan-darvas": "Darvas Box",
    "scan-entry": "Entry Candidates",
    "scan-volume": "Volume Breakout",
    "scan-pocket": "Pocket Pivot",
    "scan-stage1": "Stage 1 Bases",
    "scan-bluedot": "RS Blue Dot",
    "list-watchlist": "Watchlist",
    "list-master": "Master List",
    "portfolio": "Monthly Model Portfolio",
    "momentum-portfolio": "Momentum Portfolio",
    "list-weekly": "Weekly Shortlist",
    "list-monthly": "Monthly Shortlist",
    "list-mf": "MF Inflow",
}

# Inject a stylesheet early so loading messages are themed too. The user-selected
# font and density are restored from session state and controls appear in Settings.
font = st.session_state.get("appearance_font", list(ui.FONTS)[0])
density = st.session_state.get("appearance_density", "Comfortable")
ui.inject_css(font)

# ---------------- Page skeleton ----------------
# Containers are created in the order they appear on the page and filled later, so the filter
# widgets can run before the stat cards are counted while the layout stays top-to-bottom.
slot_notice = st.container()
slot_header = st.container()
slot_pills = st.container()
slot_stats = st.container()
slot_scans = st.container()
slot_tabs = st.container()
slot_view = st.container()
with slot_view:
    if _MP_DRILL:
        with st.container(key="mp-back"):
            st.button("← All Scans", key="mp_back_button", on_click=show_view,
                      args=("overview",), use_container_width=False)
    with st.container(key="view-row"):
        v_title, v_view, v_columns = st.columns([5.4, 1.8, 1.9], gap="small", vertical_alignment="center")


_view_row_columns = {"used": False}   # only the first table on a screen takes the button in the view row


def _popover(container, label, **kwargs):
    """A popover button; falls back for Streamlit versions with the older width option."""
    try:
        return container.popover(label, width="stretch", **kwargs)
    except TypeError:
        return container.popover(label, use_container_width=True, **kwargs)


def _open_stock_search():
    """Top search box: choosing a stock opens its chart dialog, then the box clears itself."""
    pick = st.session_state.get("top_stock_search")
    if pick:
        st.session_state["_symbol_chart_request"] = str(pick).split(" · ", 1)[0].strip()
        # No originating table: start the Previous/Next walk from the full rated list.
        st.session_state.pop("_chart_context_symbols", None)
    st.session_state["top_stock_search"] = None


# ---------------- Data loading (cached, shared by all visitors) ----------------
DATA_DIR = os.path.join(HERE, "data")
LATEST = os.path.join(DATA_DIR, "latest.csv")
META = os.path.join(DATA_DIR, "meta.json")
# Optional live data source. When unset, the app reads the committed data/ folder in
# this checkout (ideal for a fresh fork). Set MARKETPULSE_DATA_URL (env var or Streamlit
# secret) to the raw data URL of your own repository to refresh without a redeploy.
def _configured_data_url():
    value = os.environ.get("MARKETPULSE_DATA_URL", "").strip()
    if not value:
        try:
            value = str(st.secrets.get("MARKETPULSE_DATA_URL", "") or "").strip()
        except Exception:
            value = ""
    return value.rstrip("/")


DATA_URL = _configured_data_url()


@st.cache_data(ttl=1800, show_spinner=False)
def load_saved(key, base=None):
    """Load the saved scan. `key` is a freshness marker for Streamlit's cache;
    `base` is the folder or URL containing latest.csv and meta.json."""
    source = base if base is not None else key
    cache_bust = key if isinstance(source, str) and source.startswith("http") else None
    return m.load_saved_results(source, cache_bust=cache_bust)


@st.cache_data(ttl=300, max_entries=30, show_spinner=False)
def load_scan_history_index(refresh_token="initial"):
    """List dated snapshots from the configured source (local folder by default)."""
    if not DATA_URL:
        path = os.path.join(DATA_DIR, "history", "index.json")
        if not os.path.exists(path):
            return []
        with open(path, encoding="utf-8") as handle:
            return json.load(handle).get("scans", [])
    response = requests.get(
        f"{DATA_URL}/history/index.json", params={"_": refresh_token}, timeout=20
    )
    if response.status_code == 404:
        return []
    response.raise_for_status()
    return response.json().get("scans", [])


@st.cache_data(ttl=300, max_entries=30, show_spinner=False)
def load_scan_history(scan_date, refresh_token="initial"):
    """Load one dated full-scan CSV and restore boolean columns from CSV text."""
    if DATA_URL:
        url = f"{DATA_URL}/history/{scan_date}.csv"
        response = requests.get(url, params={"_": refresh_token}, timeout=30)
        response.raise_for_status()
        frame = pd.read_csv(BytesIO(response.content))
    else:
        frame = pd.read_csv(os.path.join(DATA_DIR, "history", f"{scan_date}.csv"))
    for column in frame.columns:
        if frame[column].dtype == object:
            values = set(frame[column].dropna().unique())
            if values and values <= {"True", "False", True, False}:
                frame[column] = frame[column].map(
                    {"True": True, "False": False, True: True, False: False}
                ).fillna(False).astype(bool)
    return frame


# --- WEEKLY SHORTLIST START (rollback-safe loader) ---
@st.cache_data(ttl=300, max_entries=30, show_spinner=False)
def load_weekly_shortlist(refresh_token="initial"):
    """Read the Sunday shortlist history from local data/ or the configured data URL."""
    if DATA_URL:
        response = requests.get(
            f"{DATA_URL}/weekly/weekly_shortlist.json", params={"_": refresh_token}, timeout=20
        )
        if response.status_code == 404:
            return {"snapshots": []}
        response.raise_for_status()
        return response.json()
    path = os.path.join(DATA_DIR, "weekly", "weekly_shortlist.json")
    if not os.path.exists(path):
        return {"snapshots": []}
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)
# --- WEEKLY SHORTLIST END ---


# --- MONTHLY SHORTLIST START (rollback-safe loader) ---
@st.cache_data(ttl=300, max_entries=30, show_spinner=False)
def load_monthly_shortlist(refresh_token="initial"):
    """Read the first-of-month shortlist history from local data/ or the configured data URL."""
    if DATA_URL:
        response = requests.get(
            f"{DATA_URL}/monthly/monthly_shortlist.json", params={"_": refresh_token}, timeout=20
        )
        if response.status_code == 404:
            return {"snapshots": []}
        response.raise_for_status()
        return response.json()
    path = os.path.join(DATA_DIR, "monthly", "monthly_shortlist.json")
    if not os.path.exists(path):
        return {"snapshots": []}
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)
# --- MONTHLY SHORTLIST END ---


# --- MODEL PORTFOLIO START (rollback-safe loader) ---
@st.cache_data(ttl=300, max_entries=20, show_spinner=False)
def load_model_portfolio(refresh_token="initial"):
    """Read the paper model portfolio state from local data/ or the configured data URL."""
    if DATA_URL:
        response = requests.get(
            f"{DATA_URL}/portfolio/model_portfolio.json", params={"_": refresh_token}, timeout=20
        )
        if response.status_code == 404:
            return {}
        response.raise_for_status()
        return response.json()
    path = os.path.join(DATA_DIR, "portfolio", "model_portfolio.json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)
# --- MODEL PORTFOLIO END ---


# --- MOMENTUM PORTFOLIO START (rollback-safe loader) ---
@st.cache_data(ttl=300, max_entries=20, show_spinner=False)
def load_momentum_portfolio(refresh_token="initial"):
    """Read the monthly Momentum Portfolio state from local data/ or the data URL."""
    if DATA_URL:
        response = requests.get(
            f"{DATA_URL}/portfolio/momentum_portfolio.json", params={"_": refresh_token}, timeout=20
        )
        if response.status_code == 404:
            return {}
        response.raise_for_status()
        return response.json()
    path = os.path.join(DATA_DIR, "portfolio", "momentum_portfolio.json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)
# --- MOMENTUM PORTFOLIO END ---


@st.cache_data(ttl=24 * 3600, show_spinner=False)
def fetch_universe():
    """Live fallback: Nifty Total Market list from NSE -> local copy -> Nifty 500 + Microcap 250."""
    return m.load_universe(local_file=os.path.join(HERE, m.LOCAL_UNIVERSE_FILE))


@st.cache_data(ttl=7 * 24 * 3600, show_spinner=False)
def load_shares(tickers: tuple):
    """Live fallback: shares outstanding from Yahoo (cached for a week)."""
    return m.download_shares(list(tickers))


@st.cache_data(ttl=CACHE_HOURS * 3600, show_spinner=False)
def compute(meta: pd.DataFrame, shares: pd.Series):
    """Live fallback: download everything and calculate inside the app (3-5 minutes)."""
    md = m.download_market_data(meta["Ticker"].tolist())
    prices = md["Close"]
    bench = m.get_benchmark()
    result, as_of = m.build_table(prices, bench, meta, ohlcv=md, shares=shares)
    return result, as_of, datetime.now(IST), prices.shape[1]


@st.cache_data(ttl=3600, show_spinner=False, max_entries=200)
def load_chart_history(symbol: str, period: str):
    """Cache on-demand chart downloads so reopening the same stock is instant."""
    return m.download_chart_history(symbol, period)


@st.cache_data(ttl=1800, show_spinner=False, max_entries=40)
def load_day_end_closes(symbols: tuple, as_of: str = ""):
    """Cache the latest Yahoo day-end closes used by the shortlist/portfolio screens."""
    return market_prices.download_day_end_closes(list(symbols), as_of=as_of or None)


@st.cache_data(ttl=6 * 3600, show_spinner=False, max_entries=40)
def load_day_end_closes_asof(symbols: tuple, as_of: str):
    """Historical day-end closes for legacy shortlist snapshots saved before the fix."""
    return market_prices.download_day_end_closes(list(symbols), as_of=as_of)


# --- QUANT MOMENTUM PANEL START (rollback-safe cached engine) ---
@st.cache_data(ttl=12 * 3600, show_spinner=False, max_entries=8)
def compute_quant_momentum_scores(tickers: tuple):
    """Compute the book's 12-1 + FIP shortlist; results are cached in memory for 12 hours."""
    return qm.compute_scores(list(tickers))
# --- QUANT MOMENTUM PANEL END ---


# --- MOMENTUM PORTFOLIO START (rollback-safe cached prices) ---
@st.cache_data(ttl=3600, show_spinner=False, max_entries=6)
def momentum_prices(tickers: tuple):
    """Download adjusted closes for the monthly momentum engine, cached for one hour."""
    return momentum.download_adjusted_close(list(tickers), period=momentum.BENCHMARK_PERIOD)
# --- MOMENTUM PORTFOLIO END ---


saved = None
remote_data_error = None
if DATA_URL:
    try:
        refresh_token = st.session_state.get("data_refresh_token", "initial")
        saved = load_saved(f"{DATA_URL}:{refresh_token}", DATA_URL)
    except Exception as e:
        remote_data_error = e
        saved = None
if saved is None and os.path.exists(LATEST):
    try:
        # The scan can refresh meta.json without changing latest.csv (for example, if
        # the market data is identical). Track both files so the Updated time cannot go stale.
        saved = load_saved((os.path.getmtime(LATEST), os.path.getmtime(META)), DATA_DIR)
    except Exception as e:
        st.warning(f"Could not read the saved data ({e}). Calculating live instead.")

if saved is not None:
    mode = "saved"
    result, info = saved
    as_of = pd.Timestamp(info["as_of"])
    fetched_at = datetime.fromisoformat(info["generated_at"])
    n_universe = int(info.get("universe", len(result)))
else:
    mode = "live"
    st.info("No saved daily data found yet, so the app is calculating everything live. This takes "
            "3-5 minutes. Once the daily GitHub job has run, this page will open in seconds.")
    meta = fetch_universe()
    if meta is None:
        st.warning("Could not download the Nifty Total Market list from NSE. Upload "
                   "`ind_niftytotalmarket_list.csv` (nseindia.com → Indices → Nifty Total Market → "
                   "Download list), or add it to the app folder.")
        up = st.file_uploader("ind_niftytotalmarket_list.csv", type="csv")
        if up is None:
            st.stop()
        meta = m.parse_universe(pd.read_csv(up))
    n_universe = len(meta)

    try:
        with st.spinner("Downloading ~750 stocks from Yahoo Finance (first load takes 3-5 minutes)..."):
            if st.session_state.get("shares_failed"):             # Yahoo throttled us: retry on Refresh only
                shares = pd.Series(float("nan"), index=meta["Ticker"])
            else:
                shares = load_shares(tuple(meta["Ticker"]))
                if shares.notna().mean() < 0.5:                   # don't keep a bad result for a week
                    load_shares.clear()
                    st.session_state["shares_failed"] = True
            result, as_of, fetched_at, n_prices = compute(meta, shares)
    except Exception as e:
        st.error(f"Data download failed: {e}")
        if st.button("Retry"):
            st.rerun()
        st.stop()

if remote_data_error is not None:
    st.warning(f"Could not fetch the latest scan files from GitHub ({remote_data_error}). "
               "Showing the deployed local copy if available.")

n_liquid = int(result["Liquid"].sum())
market_context = m.market_breadth(result)

def reload_latest_data():
    load_saved.clear()
    load_scan_history_index.clear()
    load_scan_history.clear()
    st.session_state["data_refresh_token"] = datetime.now(IST).isoformat(timespec="seconds")
    st.session_state["latest_data_refresh_notice"] = True
    if mode == "live":
        compute.clear()
        fetch_universe.clear()
        st.session_state.pop("shares_failed", None)
    st.rerun()


with slot_header:
    with st.container(key="top-controls"):
        brand_col, nav_col, actions_col = st.columns(
            [2.3, 4.9, 3.0], gap="small", vertical_alignment="center")
        with brand_col:
            st.markdown(
                '<div class="mp-topbrand">'
                '<span class="mp-toplogo"><svg viewBox="0 0 24 24" fill="none" stroke="#fff" '
                'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" width="20" height="20">'
                '<path d="M2 13h4l3-7 4 13 3-6h6"/></svg></span>'
                '<span class="mp-topname"><b>Market<span class="mp-pulse">Pulse</span> '
                '<span class="num">750</span></b><small>Nifty Total Market · Scanner</small></span></div>',
                unsafe_allow_html=True,
            )
        with nav_col:
            with st.container(key="mp-topnav"):
                _nav_epoch = st.session_state.get("mp_nav_epoch", 0)
                nav1, nav2, nav3 = st.columns(3, gap="small")
                with nav1:
                    with st.popover("All Scans", use_container_width=True,
                                    key=f"mp_pop_scans_{_nav_epoch}"):
                        st.markdown('<div class="mp-menu-head">All scans</div>', unsafe_allow_html=True)
                        for _label, _glyph, _key in MP_SCAN_VIEWS:
                            st.button(f"{_glyph}  {_label}", key=f"mpnav_{_key}",
                                      on_click=show_view, args=(_key,), use_container_width=True,
                                      type="primary" if _MP_VIEW == _key else "secondary")
                        st.markdown('<div class="mp-menu-head">Ranked list</div>', unsafe_allow_html=True)
                        for _label, _glyph, _key in MP_RANKED_VIEWS:
                            st.button(f"{_glyph}  {_label}", key=f"mpnav_{_key}",
                                      on_click=show_view, args=(_key,), use_container_width=True,
                                      type="primary" if _MP_VIEW == _key else "secondary")
                with nav2:
                    with st.popover("List & Portfolio", use_container_width=True,
                                    key=f"mp_pop_lists_{_nav_epoch}"):
                        st.markdown('<div class="mp-menu-head">List &amp; Portfolio</div>',
                                    unsafe_allow_html=True)
                        for _label, _glyph, _key in MP_LIST_VIEWS:
                            st.button(f"{_glyph}  {_label}", key=f"mpnav_{_key}",
                                      on_click=show_view, args=(_key,), use_container_width=True,
                                      type="primary" if _MP_VIEW == _key else "secondary")
                with nav3:
                    with st.popover("Settings", use_container_width=True,
                                    key=f"mp_pop_settings_{_nav_epoch}"):
                        st.markdown('<div class="mp-menu-head">Filters, data &amp; appearance</div>',
                                    unsafe_allow_html=True)
                        for _label, _glyph, _key in MP_SETTINGS_VIEWS:
                            st.button(f"{_glyph}  {_label}", key=f"mpnav_{_key}",
                                      on_click=show_view, args=(_key,), use_container_width=True,
                                      type="primary" if _MP_VIEW == _key else "secondary")
        with actions_col:
            search_col, theme_col = st.columns([2.3, 1.0], gap="small", vertical_alignment="center")
            with search_col:
                _names = result["Company Name"].fillna("").astype(str)
                search_labels = sorted(f"{sym} · {name}" if name else str(sym)
                                       for sym, name in zip(result["Symbol"].astype(str), _names))
                st.selectbox("Search any stock", search_labels, index=None, placeholder="Search any stock…",
                             key="top_stock_search", label_visibility="collapsed", on_change=_open_stock_search)
            with theme_col:
                with st.container(key="theme-toggle"):
                    _theme_label = lambda value: "☀️" if value == "light" else "🌙"
                    try:
                        st.segmented_control("Theme", ["light", "dark"], format_func=_theme_label,
                                             key="appearance_theme", label_visibility="collapsed",
                                             help="Switch the whole app between light and dark theme")
                    except (TypeError, AttributeError):  # older Streamlit versions
                        st.radio("Theme", ["light", "dark"], format_func=_theme_label,
                                 key="appearance_theme", horizontal=True, label_visibility="collapsed")
with slot_pills:
    if not _MP_DRILL:
        ui.pills([f"<b>As of</b> {_day_label(as_of)}", f"<b>Updated</b> {_day_label(fetched_at)}, {fetched_at:%H:%M} IST",
                  f"<b>{len(result)}</b> of {n_universe} stocks rated", f"<b>{n_liquid}</b> liquid",
                  f"<b>Market breadth</b> {market_context['market_state']}"])
age_days = (datetime.now(IST).date() - as_of.date()).days
if mode == "saved" and age_days > 4:
    with slot_notice:
        st.warning(f"⚠️ This data is from {_day_label(as_of)} ({age_days} days ago). The daily job may have "
                   f"stopped - open your GitHub repository's **Actions** tab to check.")

# ---------------- Appearance, grouped sidebar and filters ----------------
custom_rules = []
if st.session_state.get("screen_tab") is None:
    st.session_state["screen_tab"] = st.session_state.get("_last_screen_tab", "Top Picks")

SIDEBAR_SCREEN_GROUPS = (
    ("Screens · Scans", (
        ("Top Picks", "★"), ("Momentum Leader", "↗"), ("Trend Template", "✓"),
        ("VCP Setup", ""), ("Darvas Box", "▣"), ("Entry Candidates", ""),
        ("Volume Breakout", "↥"), ("Pocket Pivot", "◉"), ("Stage 1 Bases", ""), ("RS Blue Dot", "●"),
    )),
    ("Screens · Lists & Portfolio", (
        ("Master List", ""), ("MF Inflow", "₹"), ("Weekly Shortlist", ""),
        ("Monthly Shortlist", ""), ("Monthly Model Portfolio", ""),
        ("Momentum Portfolio", "◭"),
    )),
    ("Screens · Research & Help", (
        ("Quant Momentum", ""), ("Breadth & Sectors", ""), ("All Stocks", ""),
        ("How to Use This Scanner", "?"),
    )),
)


def _pick_sidebar_screen(label: str) -> None:
    """Set the same screen key used by the hidden top tab strip."""
    st.session_state["screen_tab"] = label
    st.session_state["mp_view"] = "overview"


def reset_filters():
    """Return every filter widget to its default (runs as an on_click callback)."""
    defaults = {
        "filter_liquid_only": False,
        "filter_min_cap": 500,
        "filter_include_unknown": False,
        "filter_min_rs": 1,
        "filter_pref_rs": m.PREFERRED_RS,
        "filter_rsi_min": 50,
        "filter_sector": [],
        "filter_search": "",
        "custom_screen_metrics": [],
    }
    for key, value in defaults.items():
        st.session_state[key] = value
    for key in list(st.session_state):
        if key.startswith(("custom_operator_", "custom_value_",
                           "custom_lower_", "custom_upper_")):
            st.session_state.pop(key, None)


with st.sidebar:
    st.markdown(
        '<div class="side-brand"><div class="side-logo">MP</div><div>'
        '<div class="side-brand-title">MarketPulse 750</div>'
        '<div class="side-brand-sub">Nifty Total Market · Scanner</div></div></div>',
        unsafe_allow_html=True,
    )
    _current_sidebar_screen = (st.session_state.get("screen_tab")
                               or st.session_state.get("_last_screen_tab", "Top Picks"))
    with st.container(key="screen-nav"):
        for _group_title, _entries in SIDEBAR_SCREEN_GROUPS:
            st.markdown(f'<div class="side-group-title">{_group_title}</div>',
                        unsafe_allow_html=True)
            for _label, _icon in _entries:
                _slug = re.sub(r"[^a-z0-9]+", "_", _label.lower()).strip("_")
                _nav_text = f"{_icon}  {_label}" if _icon else _label
                st.button(_nav_text, key=f"side_nav_{_slug}",
                          on_click=_pick_sidebar_screen, args=(_label,),
                          use_container_width=True,
                          type="primary" if _label == _current_sidebar_screen else "secondary")

    st.markdown('<div class="side-section-title">Scan filters</div>', unsafe_allow_html=True)

    with st.container(key="side-filter-universe"):
        st.markdown('<div class="side-group-title">Universe &amp; liquidity</div>',
                    unsafe_allow_html=True)
        liquid_only = st.toggle("Liquid stocks only", value=False, key="filter_liquid_only",
                                help=f"Liquid = {LIQ_TEXT}. Applies to the stock lists. Breadth and sector "
                                     f"figures always use liquid stocks.")
        cap_ok = bool(result["Market_Cap_Cr"].notna().mean() >= 0.5)
        min_cap = st.number_input("Market cap above (₹ crore)", min_value=0, value=500, step=100,
                                  key="filter_min_cap",
                                  disabled=not cap_ok,
                                  help="Market cap = shares outstanding × latest close (Yahoo Finance). "
                                       "Set 0 to switch the filter off. Applies to the stock lists; breadth, "
                                       "sector figures don't use it.")
        incl_unknown = st.checkbox("Include unknown market cap", value=False, key="filter_include_unknown",
                                   disabled=not cap_ok,
                                   help="Stocks for which Yahoo has no share count.")
        if cap_ok:
            n_cap = int((result["Market_Cap_Cr"] > min_cap).sum())
            n_unk = int(result["Market_Cap_Cr"].isna().sum())
            st.caption(f"{n_cap} stocks above ₹{min_cap:,} cr · {n_unk} with unknown market cap")
        else:
            st.caption("⚠️ Market cap data is missing from the current data, so this filter is off. "
                       "It is usually back after the next daily update.")

    with st.container(key="side-filter-rating"):
        st.markdown('<div class="side-group-title">Rating &amp; momentum</div>',
                    unsafe_allow_html=True)
        min_rs = st.slider("Minimum RS Rating", 1, 99, 1, key="filter_min_rs")
        pref_rs = st.slider("RS for 'Top picks'", 50, 99, m.PREFERRED_RS, key="filter_pref_rs")
        rsi_min = st.slider("RSI above (Top picks)", 0, 80, 50, key="filter_rsi_min")

    with st.container(key="side-filter-sector"):
        st.markdown('<div class="side-group-title">Sector &amp; search</div>',
                    unsafe_allow_html=True)
        pick_sector = st.multiselect("Sector", sorted(result["Sector"].dropna().unique()), key="filter_sector")
        q = st.text_input("Search symbol / company", key="filter_search")

    custom_metric_fields = [
        "RS_Rating", "RS_Change", "RS_Excess_3M_%", "RS_Excess_6M_%", "Weighted_Return_%",
        "TT_Score", "RSI14", "Pct_Above_50SMA", "Pct_From_52W_High", "Vol_x_50d",
        "Up_Down_Vol_Ratio_20D", "Avg_Value_Cr", "Market_Cap_Cr", "Sector_Strength",
        "Pct_To_Pivot", "Breakout_Vol_x", "Base_Days", "Base_Depth_%",
    ]
    metric_options = {
        f"{ui.SPEC[field]['t']} · {field}": field
        for field in custom_metric_fields
        if field in result.columns and field in ui.SPEC
        and pd.api.types.is_numeric_dtype(result[field].dtype)
        and not pd.api.types.is_bool_dtype(result[field].dtype)
    }

    with st.container(key="side-filter-builder"):
        with st.expander("🧰 Custom screen builder", expanded=False):
            picked_metrics = st.multiselect(
                "Add numeric conditions",
                list(metric_options),
                max_selections=3,
                key="custom_screen_metrics",
                help="Choose up to three numeric fields. Conditions combine with AND.",
            )
            if picked_metrics:
                st.caption("All selected conditions must match. These rules affect stock-list screens only.")
            for option in picked_metrics:
                field = metric_options[option]
                values = pd.to_numeric(result[field], errors="coerce").dropna()
                if values.empty:
                    continue
                low, high = float(values.min()), float(values.max())
                step = max(0.1, (high - low) / 100)
                middle = float(values.median())
                q25, q75 = float(values.quantile(.25)), float(values.quantile(.75))
                st.markdown(f"**{ui.SPEC[field]['t']}**")
                operator = st.selectbox(
                    "Condition", ["At least", "At most", "Between"],
                    key=f"custom_operator_{field}",
                )
                if operator == "Between":
                    lower = st.number_input("From", value=q25, step=step, format="%.2f",
                                            key=f"custom_lower_{field}")
                    upper = st.number_input("To", value=q75, step=step, format="%.2f",
                                            key=f"custom_upper_{field}")
                    custom_rules.append((field, operator, lower, upper))
                else:
                    threshold = st.number_input("Value", value=middle, step=step, format="%.2f",
                                                key=f"custom_value_{field}")
                    custom_rules.append((field, operator, threshold, None))

    with st.container(key="side-filter-appearance"):
        with st.expander("🎨 Appearance", expanded=False):
            font = st.selectbox("Font", list(ui.FONTS), index=0, key="appearance_font")
            density = st.radio("Table density", ["Comfortable", "Compact"], horizontal=True,
                               key="appearance_density")
            st.caption("Use the ☀️ / 🌙 switch in the header to change the whole app's "
                       "theme instantly — including charts and tables.")

    with st.container(key="side-filter-data"):
        st.markdown('<div class="side-group-title">Data status &amp; reset</div>',
                    unsafe_allow_html=True)
        st.caption(f"Prices as of **{_day_label(as_of)}**  \nUpdated {_day_label(fetched_at)}, {fetched_at:%H:%M} IST  \n" +
                   ("Refreshed automatically every weekday evening (~5 pm IST)" if mode == "saved"
                    else f"Live calculation - refreshes every {CACHE_HOURS} hours"))
        c_reset, c_reload = st.columns(2)
        with c_reset:
            st.button("🧹 Reset filters", use_container_width=True, key="reset_filters",
                      on_click=reset_filters)
        with c_reload:
            if st.button("🔄 Reload data", use_container_width=True, key="reload_filters"):
                reload_latest_data()

if st.session_state.pop("latest_data_refresh_notice", False):
    if remote_data_error is None and mode == "saved":
        st.toast("Loaded the latest scan files from GitHub.", icon="✅")
    elif remote_data_error is not None:
        st.toast("GitHub refresh failed; showing the deployed copy if available.", icon="⚠️")
    else:
        st.toast("No saved scan found; calculating data live.", icon="ℹ️")

ui.inject_css(font)

# ---------------- Apply filters ----------------
def apply_stock_filters(frame):
    """Apply the current Filters to a current or historical scan."""
    filtered = frame
    if liquid_only and "Liquid" in filtered.columns:
        filtered = filtered[filtered["Liquid"]]
    if cap_ok and min_cap > 0 and "Market_Cap_Cr" in filtered.columns:
        keep = filtered["Market_Cap_Cr"] > min_cap
        if incl_unknown:
            keep |= filtered["Market_Cap_Cr"].isna()
        filtered = filtered[keep]
    if "RS_Rating" in filtered.columns:
        filtered = filtered[filtered["RS_Rating"] >= min_rs]
    if pick_sector and "Sector" in filtered.columns:
        filtered = filtered[filtered["Sector"].isin(pick_sector)]
    if q.strip() and {"Symbol", "Company Name"}.issubset(filtered.columns):
        search = q.strip().lower()
        filtered = filtered[
            filtered["Symbol"].fillna("").str.lower().str.contains(search, regex=False)
            | filtered["Company Name"].fillna("").str.lower().str.contains(search, regex=False)
        ]
    for field, operator, lower_or_value, upper in custom_rules:
        if field not in filtered.columns:
            return filtered.iloc[0:0]
        values = pd.to_numeric(filtered[field], errors="coerce")
        if operator == "At least":
            filtered = filtered[values >= lower_or_value]
        elif operator == "At most":
            filtered = filtered[values <= lower_or_value]
        else:
            filtered = filtered[(values >= lower_or_value) & (values <= upper)]
    return filtered


def _vcp_breakout_frame(frame):
    """Fresh VCP pivot crosses that are still trending up.

    Uses the dedicated scan columns when available. Older daily snapshots are
    approximated from the generic breakout fields, so this view never breaks
    while waiting for the first scan that writes the new columns.
    """
    if frame is None or frame.empty:
        return frame
    out = frame.copy()

    def num(col):
        return pd.to_numeric(out[col], errors="coerce") if col in out.columns else pd.Series(np.nan, index=out.index)

    if "VCP_Breakout_Days_Ago" in out.columns:
        days, vol_x, ret = (num("VCP_Breakout_Days_Ago"), num("VCP_Breakout_Vol_x"),
                            num("VCP_Breakout_Return_%"))
    else:
        vcp = out.get("VCP", pd.Series(False, index=out.index)).fillna(False).astype(bool)
        above = num("Pct_To_Pivot") < 0
        brk = out.get("Vol_Breakout", pd.Series(False, index=out.index)).fillna(False).astype(bool)
        days = num("Breakout_Days_Ago").where(vcp & above & brk)
        vol_x = num("Breakout_Vol_x")
        pivot, close = num("Pivot"), num("Close")
        ret = ((close / pivot - 1) * 100).where(pivot > 0)
    out["VCP_Breakout_Days_Ago"] = days
    out["VCP_Breakout_Vol_x"] = vol_x
    out["VCP_Breakout_Return_%"] = ret

    fresh = days.notna() & (days <= getattr(m, "VCP_BREAKOUT_RECENT", 5))
    # Pct_To_Pivot is pivot/close - 1, so a negative value means price is above the pivot.
    pivot_pct = num("Pct_To_Pivot")
    above_pivot = pivot_pct < 0 if pivot_pct.notna().any() else (num("Close") > num("Pivot"))
    stage2 = num("Stage_Num") == 2
    rs_up = out.get("RS_Line_Uptrend", pd.Series(False, index=out.index)).fillna(False).astype(bool)
    above50 = num("Pct_Above_50SMA") > 0
    out = out.assign(_rs_sort=num("RS_Rating"))
    return (out[fresh & above_pivot & stage2 & rs_up & above50]
            .sort_values(["VCP_Breakout_Days_Ago", "_rs_sort"], ascending=[True, False])
            .drop(columns="_rs_sort"))


# --- MINERVINI PRO START (rollback-safe helpers) ---
def _series_flag(series, index, default=False):
    """Interpret an optional scanner column as a boolean Series."""
    if series is None:
        return pd.Series(default, index=index)
    if pd.api.types.is_bool_dtype(series):
        return series.fillna(default).astype(bool)
    return (series.astype(str).str.strip().str.lower()
            .isin({"true", "1", "1.0", "yes"}).fillna(default))


def _vcp_contraction_stats(series):
    """Parse VCP text like '21→6→5' into (leg count, largest step ratio)."""
    def parse(value):
        try:
            levels = [int(x) for x in re.findall(r"\d+", str(value)) if int(x) > 0]
        except (TypeError, ValueError):
            levels = []
        if len(levels) < 2:
            return 0, np.nan
        return len(levels), max(b / a for a, b in zip(levels, levels[1:]))

    parsed = series.fillna("").astype(str).map(parse)
    return parsed.map(lambda x: x[0]).astype(int), parsed.map(lambda x: x[1])
# --- MINERVINI PRO END ---


# --- DARVAS BOX START (rollback-safe helpers) ---
@st.cache_data(ttl=CACHE_HOURS * 3600, show_spinner=False, max_entries=8)
def compute_darvas_scan(symbols: tuple, tickers: tuple, as_of: str) -> pd.DataFrame:
    """Fetch daily OHLCV for a bounded candidate set and compute Darvas boxes in memory.

    Nothing is written to data/, GitHub or any cache file: yfinance results stay in
    Streamlit's in-process cache for this app only.
    """
    if not symbols or not tickers:
        return pd.DataFrame()
    md = m.download_market_data(list(tickers))
    close, high = md["Close"], md["High"]
    low, volume = md["Low"], md["Volume"]
    rows = []
    for symbol, ticker in zip(symbols, tickers):
        if ticker not in close.columns:
            continue
        aligned = pd.DataFrame({
            "Close": close[ticker],
            "High": high.reindex(index=close.index)[ticker],
            "Low": low.reindex(index=close.index)[ticker],
            "Volume": volume.reindex(index=close.index)[ticker].fillna(0),
        }).dropna(subset=["Close", "High", "Low"])
        if len(aligned) < m.DARVAS_CONFIRM_DAYS * 2 + 10:
            continue
        row = m.darvas_columns(
            aligned[["Close"]].rename(columns={"Close": symbol}),
            aligned[["High"]].rename(columns={"High": symbol}),
            aligned[["Low"]].rename(columns={"Low": symbol}),
            aligned[["Volume"]].rename(columns={"Volume": symbol}),
            [symbol],
        ).iloc[0].to_dict()
        row["Symbol"] = symbol
        row["Darvas_Last_Close"] = float(aligned["Close"].iloc[-1])
        rows.append(row)
    return pd.DataFrame(rows)


def darvas_screen_frame(frame):
    """Darvas rows from saved scan columns, or from an explicit on-demand fetch."""
    idx = frame.index
    if {"Darvas_OK", "Darvas_Box_Top", "Darvas_Box_Bottom"}.issubset(frame.columns):
        out = frame[_series_flag(frame["Darvas_OK"], idx)].copy()
    else:
        scan_key = str(as_of.date())
        if st.session_state.get("darvas_scan_key") != scan_key:
            return None
        rs = pd.to_numeric(frame.get("RS_Rating", pd.Series(np.nan, index=idx)), errors="coerce")
        near = pd.to_numeric(frame.get("Pct_From_52W_High", pd.Series(np.nan, index=idx)), errors="coerce")
        candidates = frame[(rs >= getattr(m, "DARVAS_MIN_RS", 60))
                           & (near >= -getattr(m, "DARVAS_SCAN_NEAR_PCT", 10))]
        sort_cols = [c for c in ("RS_Rating", "Avg_Value_Cr") if c in candidates.columns]
        if sort_cols:
            candidates = candidates.sort_values(sort_cols, ascending=False, na_position="last")
        candidates = candidates.head(getattr(m, "DARVAS_MAX_CANDIDATES", 140))
        if candidates.empty:
            return frame.iloc[0:0].copy()
        universe = fetch_universe()
        if universe is None:
            st.warning("Could not load the NSE ticker list for the on-demand Darvas scan.")
            return frame.iloc[0:0].copy()
        ticker_by_symbol = dict(zip(universe["Symbol"].astype(str), universe["Ticker"].astype(str)))
        pairs = [(str(s), ticker_by_symbol.get(str(s), ""))
                 for s in candidates["Symbol"].astype(str)]
        pairs = [(s, t) for s, t in pairs if t]
        if not pairs:
            return frame.iloc[0:0].copy()
        computed = compute_darvas_scan(tuple(s for s, _ in pairs), tuple(t for _, t in pairs), scan_key)
        if computed.empty:
            return frame.iloc[0:0].copy()
        merged = candidates.merge(computed, on="Symbol", how="inner")
        out = merged[_series_flag(merged["Darvas_OK"], merged.index)].copy()
    if out.empty:
        return out
    days = pd.to_numeric(out.get("Darvas_Breakout_Days_Ago",
                                pd.Series(np.nan, index=out.index)), errors="coerce").fillna(9999)
    rs_sort = pd.to_numeric(out.get("RS_Rating", pd.Series(np.nan, index=out.index)),
                            errors="coerce").fillna(-1)
    out = out.assign(_darvas_sort=days, _rs_sort=rs_sort)
    return (out.sort_values(["_darvas_sort", "_rs_sort"], ascending=[True, False])
               .drop(columns=["_darvas_sort", "_rs_sort"]))
# --- DARVAS BOX END ---


ENTRY_PRESETS = {
    "Strict":   dict(rs=80, tt=7, sec=60, ext=12, brk=3, pivot=5),
    "Balanced": dict(rs=80, tt=6, sec=55, ext=15, brk=5, pivot=5),
    "Relaxed":  dict(rs=75, tt=6, sec=50, ext=18, brk=5, pivot=7),
    # --- MINERVINI PRO START (rollback-safe) ---
    "Minervini Pro": dict(rs=80, tt=8, sec=60, ext=12, brk=3, pivot=5, pro=True),
    # --- MINERVINI PRO END ---
}


def _entry_candidates(frame, preset):
    """Quality leaders at a usable entry point, scored on trend, sector, timing and risk."""
    if frame is None or frame.empty:
        return frame
    cfg = ENTRY_PRESETS.get(preset, ENTRY_PRESETS["Balanced"])
    # --- MINERVINI PRO START (rollback-safe) ---
    is_pro = bool(cfg.get("pro", False))
    # --- MINERVINI PRO END ---
    out = frame.copy()
    idx = out.index

    def num(col):
        return pd.to_numeric(out[col], errors="coerce") if col in out.columns else pd.Series(np.nan, index=idx)

    def flag(col):
        if col not in out.columns:
            return pd.Series(False, index=idx)
        series = out[col]
        if pd.api.types.is_bool_dtype(series):
            return series.fillna(False).astype(bool)
        return series.astype(str).str.strip().str.lower().isin({"true", "1", "1.0", "yes"}).fillna(False)

    # --- MINERVINI PRO START (rollback-safe) ---
    pro_extra = pd.Series(True, index=idx)
    vcp_legs, vcp_step = _vcp_contraction_stats(
        out.get("VCP_Contractions", pd.Series("", index=idx)))
    if is_pro:
        # Hard rules from the X post that can be checked with existing scan data.
        pro_extra &= num("Close") >= 30
        pro_extra &= num("Pct_From_52W_High") >= -25
        pro_extra &= num("Pct_Above_52W_Low") >= 100
        pro_extra &= num("TT_Score") >= 8
        # Prefer the new 3-month slope column when a rescan provides it; until then
        # the existing 1-month Trend Template condition is used.
        if "SMA200_Rising_63D" in out.columns:
            pro_extra &= _series_flag(out["SMA200_Rising_63D"], idx)
        else:
            pro_extra &= flag("TT3_200SMA_up")
        # 52-week high recency is additive: it is only enforced once a rescan
        # provides the column, so today's data file keeps working.
        if "High_52W_Recent_6M" in out.columns:
            pro_extra &= _series_flag(out["High_52W_Recent_6M"], idx)
    # --- MINERVINI PRO END ---

    market_ok = bool(flag("Market_Trend_OK").all()) if "Market_Trend_OK" in out.columns else True
    rs, tt, sec = num("RS_Rating"), num("TT_Score"), num("Sector_Strength")
    above50, pct = num("Pct_Above_50SMA"), num("Pct_To_Pivot")
    vol_min = getattr(m, "BREAKOUT_VOL_X", 1.5)

    # Fresh breakout: dedicated VCP cross when available, otherwise the generic volume breakout.
    vcp_days = num("VCP_Breakout_Days_Ago") if "VCP_Breakout_Days_Ago" in out.columns else pd.Series(np.nan, index=idx)
    gen_days = num("Breakout_Days_Ago")
    vol_x = num("Breakout_Vol_x").fillna(num("VCP_Breakout_Vol_x"))
    vcp_fresh = vcp_days.notna() & (vcp_days <= cfg["brk"]) & (pct < 0) & (vol_x >= vol_min)
    gen_fresh = (gen_days.notna() & (gen_days <= cfg["brk"]) & flag("Vol_Breakout")
                 & (vol_x >= vol_min) & ~(pct.notna() & (pct >= 0)))
    break_days = vcp_days.where(vcp_fresh, gen_days.where(gen_fresh))
    fresh = break_days.notna()

    # At pivot: price still below but within the pivot zone, with quiet/contracting volume.
    dry = (flag("VCP_Setup") | flag("Vol_Dry_Up") | flag("VCP") | flag("VCP_Vol_Contracting"))
    at_pivot = (pct >= 0) & (pct <= cfg["pivot"]) & dry

    quality = (flag("Liquid") & (num("Stage_Num") == 2) & (rs >= cfg["rs"]) & (tt >= cfg["tt"])
               & (sec >= cfg["sec"]) & (above50 > 0) & (above50 <= cfg["ext"]) & flag("RS_Line_Uptrend"))
    keep = quality & (fresh | at_pivot) & market_ok
    # --- MINERVINI PRO START (rollback-safe) ---
    if is_pro:
        keep &= pro_extra
    # --- MINERVINI PRO END ---

    # Transparent 0-100 score: leader quality 60, entry position 20, volume 10, RS momentum 10.
    score = pd.Series(np.select(
        [rs >= 90, rs >= 85, rs >= 80, rs >= 75], [25, 20, 15, 10], default=0), index=idx, dtype=float)
    score += pd.Series(np.select([tt >= 8, tt >= 7, tt >= 6], [20, 15, 10], default=0), index=idx)
    score += pd.Series(np.select([sec >= 80, sec >= 70, sec >= 60, sec >= 50],
                                 [15, 12, 8, 5], default=0), index=idx)

    position = pd.Series(0.0, index=idx)
    position[fresh & (break_days <= 1)] = 20
    position[fresh & (break_days > 1) & (break_days <= 3)] = 17
    position[fresh & (break_days > 3)] = 12
    position[at_pivot & (pct <= 2)] = 20
    position[at_pivot & (pct > 2) & (pct <= 3.5)] = 16
    position[at_pivot & (pct > 3.5)] = 12
    score += position

    vol_score = pd.Series(0.0, index=idx)
    vol_score[fresh & (vol_x >= 2.0)] = 10
    vol_score[fresh & (vol_x >= vol_min) & (vol_x < 2.0)] = 8
    vol_score[fresh & vol_score.eq(0)] = 4
    vol_score[at_pivot & (flag("VCP_Vol_Contracting") | flag("Vol_Dry_Up"))] = 8
    pressure = out.get("Volume_Pressure_20D", pd.Series("", index=idx)).astype(str)
    up_pressure = at_pivot & pressure.str.contains("Up-volume", na=False)
    vol_score[up_pressure] = np.maximum(vol_score[up_pressure], 6)
    score += vol_score

    hits = (flag("RS_Improving").astype(int) + (num("RS_Excess_3M_%") > 0).astype(int)
            + (num("RS_Change") > 0).astype(int))
    score += hits.map({3: 10.0, 2: 6.0, 1: 3.0, 0: 0.0}).fillna(0.0)
    # Extension risk: a stock can pass the hard limit yet still be a poor chase.
    score -= pd.Series(np.select([above50 > 15, above50 > 12, above50 > 9],
                                 [10, 6, 3], default=0), index=idx)

    # --- MINERVINI PRO START (rollback-safe) ---
    # VCP depth is a preference, not a hard filter: the X post calls 3 legs and
    # 50% tightening "ideals", so they add score instead of removing names.
    if is_pro:
        score += pd.Series(np.select([vcp_legs >= 3, vcp_legs == 2], [6, 3], default=0), index=idx)
        score += pd.Series(np.select([vcp_step <= 0.5, vcp_step <= 0.7], [5, 2], default=0), index=idx)
        score += (flag("VCP_Vol_Contracting") | flag("Vol_Dry_Up")).astype(int) * 3
        score += pressure.str.contains("Up-volume", na=False).astype(int) * 2
        score += (num("Green_Days_20D") > num("Red_Days_20D")).astype(int) * 2
    # --- MINERVINI PRO END ---

    close, pivot, sma50 = num("Close"), num("Pivot"), num("SMA50")
    stop = (pivot * 0.92).where(pivot > 0, sma50 * 0.95)
    # --- MINERVINI PRO START (rollback-safe) ---
    # Only the new preset switches to the X-post ATR stop (2 x ATR, max 10%).
    if is_pro and "ATR_Stop_Distance_%" in out.columns:
        atr_stop = close * (1 - num("ATR_Stop_Distance_%") / 100)
        stop = atr_stop.where(atr_stop.notna(), stop)
    # --- MINERVINI PRO END ---
    stop_dist = ((close - stop) / close * 100).where((close > 0) & (stop > 0)).clip(0, 25).round(1)

    reasons = []
    for sym in idx:
        bits = []
        if bool(fresh.loc[sym]):
            label = "VCP breakout" if bool(vcp_fresh.loc[sym]) else "Breakout"
            day = break_days.loc[sym]
            bits.append(f"{label} {int(day)}d ago" if pd.notna(day) else label)
            if pd.notna(vol_x.loc[sym]):
                bits.append(f"{vol_x.loc[sym]:.1f}× vol")
        else:
            gap = pct.loc[sym]
            bits.append(f"{gap:.1f}% to pivot" if pd.notna(gap) else "near pivot")
            if bool(dry.loc[sym]):
                bits.append("dry volume")
        for value, label in ((rs.loc[sym], "RS"), (tt.loc[sym], "TT"), (sec.loc[sym], "Sec")):
            if pd.notna(value):
                bits.append(f"{label} {int(value)}" + ("/8" if label == "TT" else ""))
        # --- MINERVINI PRO START (rollback-safe) ---
        if is_pro:
            bits.append("Minervini Pro")
            if int(vcp_legs.loc[sym]) >= 3:
                bits.append("3 VCP legs")
            if pd.notna(vcp_step.loc[sym]) and float(vcp_step.loc[sym]) <= 0.5:
                bits.append("50% tightening")
        # --- MINERVINI PRO END ---
        reasons.append(" · ".join(bits))

    out["Entry_Score"] = score.round().clip(0, 100).astype(int)
    out["Entry_Type"] = np.select([fresh, at_pivot], ["Fresh breakout", "At pivot"], default="")
    out["Stop_Distance_%"] = stop_dist
    out["Entry_Reason"] = reasons
    return out.loc[keep].sort_values(["Entry_Score", "RS_Rating"], ascending=[False, False])


# --- MASTER LIST START (rollback-safe helper) ---
CONFLUENCE_WEIGHTS = {
    "Top Picks": 12,
    "Momentum Leader": 10,
    "Trend Template": 10,
    "VCP Setup": 12,
    "VCP Breakout": 10,
    "Entry Candidates": 14,
    "Volume Breakout": 8,
    # --- POCKET PIVOT START (rollback-safe: Master List tag) ---
    "Pocket Pivot": 8,
    # --- POCKET PIVOT END ---
    "Stage 1 Bases": 5,
    "RS Blue Dot": 8,
    "Minervini Pro": 13,
    # --- DARVAS BOX START (rollback-safe: Master List tag) ---
    "Darvas Box": 10,
    # --- DARVAS BOX END ---
}


def _build_confluence_frame(base, sources):
    """One row per symbol, with weighted membership tags and an A/B/C tier."""
    if base is None or base.empty or "Symbol" not in base.columns:
        empty = base.iloc[0:0].copy() if base is not None else pd.DataFrame()
        for col in ("Confluence_Score", "Tier", "Filter_Count", "In_Filters"):
            empty[col] = pd.Series(dtype=object)
        return empty

    tags, weights = {}, {}
    for label, frame, weight in sources:
        if frame is None or frame.empty:
            continue
        if "Symbol" in frame.columns:
            symbols = frame["Symbol"].dropna().astype(str).unique()
        else:
            symbols = pd.Series(frame.index.dropna().astype(str)).unique()
        for sym in symbols:
            tags.setdefault(sym, []).append(label)
            weights[sym] = weights.get(sym, 0) + weight
    if not tags:
        empty = base.iloc[0:0].copy()
        for col in ("Confluence_Score", "Tier", "Filter_Count", "In_Filters"):
            empty[col] = pd.Series(dtype=object)
        return empty

    def num(col):
        return (pd.to_numeric(base[col], errors="coerce") if col in base.columns
                else pd.Series(np.nan, index=base.index))

    def flag(col):
        return _series_flag(base[col], base.index) if col in base.columns else pd.Series(False, index=base.index)

    syms = base["Symbol"].astype(str)
    rs = num("RS_Rating").fillna(0)
    tt = num("TT_Score").fillna(0)
    sec = num("Sector_Strength").fillna(0)
    quality = (rs * 0.25 + (tt / 8) * 20 + sec * 0.10
               + num("Stage_Num").eq(2).astype(int) * 5
               + flag("RS_Line_Uptrend").astype(int) * 5)
    signal = syms.map(weights).fillna(0) * 1.2
    score = (quality + np.minimum(signal, 35)).clip(0, 100).round().astype(int)
    tier = np.select([score >= 85, score >= 70], ["A", "B"], default="C")

    out = base[syms.isin(tags)].drop_duplicates(subset="Symbol", keep="first").copy()
    out_syms = out["Symbol"].astype(str)
    out["Confluence_Score"] = out_syms.map(dict(zip(syms, score))).astype(int)
    out["Tier"] = out_syms.map(dict(zip(syms, tier)))
    out["Filter_Count"] = out_syms.map({k: len(v) for k, v in tags.items()}).astype(int)
    out["In_Filters"] = out_syms.map({k: " · ".join(v) for k, v in tags.items()})
    return out.sort_values(["Confluence_Score", "RS_Rating", "Filter_Count"],
                           ascending=[False, False, False])
# --- MASTER LIST END ---

# --- WEEKLY SHORTLIST START (rollback-safe: shared engine) ---
# Import after the rolled-in helpers above so the app and the Sunday job use one
# identical Master List definition (11 tags, weights and A/B/C tiers).
from master_engine import (  # noqa: E402
    ENTRY_PRESETS, CONFLUENCE_WEIGHTS, MASTER_SOURCE_LABELS,
    _series_flag, _vcp_contraction_stats, _vcp_breakout_frame,
    _entry_candidates, _build_confluence_frame,
)
# --- WEEKLY SHORTLIST END ---


df = apply_stock_filters(result)
entry_candidates = _entry_candidates(df, st.session_state.get("entry_preset", "Balanced"))

top = df[df.TT_Pass & (df.RS_Rating >= pref_rs) & df.RS_Line_Near_High & (df.RSI14 > rsi_min)]
tt = df[df.TT_Pass]
blue = df[df.RS_Blue_Dot & (df.RS_Rating >= pref_rs)]
vcp = df[df.VCP_Setup].sort_values("Pct_To_Pivot")
brk = df[df.Vol_Breakout].sort_values(["Breakout_Days_Ago", "Breakout_Vol_x"], ascending=[True, False])
# --- POCKET PIVOT START (rollback-safe: additive screen only) ---
if "Pocket_Pivot" in df.columns:
    pp = df[_series_flag(df["Pocket_Pivot"], df.index)].copy()
    _pp_order = [c for c in ("Pocket_Pivot_Vol_Ratio", "RS_Rating") if c in pp.columns]
    if _pp_order:
        pp = pp.sort_values(_pp_order, ascending=False)
else:
    pp = df.iloc[0:0].copy()
# --- POCKET PIVOT END ---
s1 = df[df.Stage1_Base].sort_values("Base_Days", ascending=False)

# Momentum Candidates: objective daily fields narrow the universe; chart-only
# checks are shown with the screen so the rule-based output is not mistaken for
# an automatic assessment of subjective price action.
momentum_max_pivot_gap = 10.0
momentum_required = ["Pct_From_52W_High", "Pct_Above_50SMA", "Base_Forming",
                     "Base_Depth_%", "Pct_To_Pivot", "RS_Line_Near_High", "Market_Trend_OK"]
momentum_ready = all(field in df.columns for field in momentum_required)
momentum_market_ok = bool(
    result["Market_Trend_OK"].fillna(False).astype(bool).all()
) if "Market_Trend_OK" in result.columns and not result.empty else False
if momentum_ready:
    momentum_candidates = df[
        (pd.to_numeric(df["Pct_From_52W_High"], errors="coerce") >= -25)
        & (pd.to_numeric(df["Pct_Above_50SMA"], errors="coerce") >= 0)
        & df["Base_Forming"].fillna(False).astype(bool)
        & (pd.to_numeric(df["Base_Depth_%"], errors="coerce") <= 20)
        & (pd.to_numeric(df["Pct_To_Pivot"], errors="coerce") >= 0)
        & (pd.to_numeric(df["Pct_To_Pivot"], errors="coerce") <= momentum_max_pivot_gap)
        & df["RS_Line_Near_High"].fillna(False).astype(bool)
    ].copy()
    if not momentum_market_ok:
        momentum_candidates = momentum_candidates.iloc[0:0]
    momentum_candidates = momentum_candidates.sort_values(
        ["Pct_To_Pivot", "RS_Rating"], ascending=[True, False]
    )
else:
    momentum_candidates = df.iloc[0:0].copy()

# --- MASTER LIST START (rollback-safe: reads existing screens only) ---
# --- DARVAS BOX START (rollback-safe: Master List tag) ---
darvas_master = df.iloc[0:0].copy()
if {"Darvas_OK", "Darvas_Box_Top", "Darvas_Box_Bottom"}.issubset(df.columns):
    darvas_master = df[_series_flag(df["Darvas_OK"], df.index)].copy()
elif st.session_state.get("darvas_scan_key") == str(as_of.date()):
    try:
        darvas_master = darvas_screen_frame(df)
    except Exception as error:
        st.session_state["darvas_master_error"] = str(error)
# --- DARVAS BOX END ---
master_sources = [
    ("Top Picks", top, CONFLUENCE_WEIGHTS["Top Picks"]),
    ("Momentum Leader", momentum_candidates, CONFLUENCE_WEIGHTS["Momentum Leader"]),
    ("Trend Template", tt, CONFLUENCE_WEIGHTS["Trend Template"]),
    ("VCP Setup", vcp, CONFLUENCE_WEIGHTS["VCP Setup"]),
    ("VCP Breakout", _vcp_breakout_frame(df), CONFLUENCE_WEIGHTS["VCP Breakout"]),
    # --- DARVAS BOX START (rollback-safe: Master List tag) ---
    ("Darvas Box", darvas_master, CONFLUENCE_WEIGHTS["Darvas Box"]),
    # --- DARVAS BOX END ---
    ("Entry Candidates", entry_candidates, CONFLUENCE_WEIGHTS["Entry Candidates"]),
    ("Volume Breakout", brk, CONFLUENCE_WEIGHTS["Volume Breakout"]),
    # --- POCKET PIVOT START (rollback-safe: Master List tag) ---
    ("Pocket Pivot", pp, CONFLUENCE_WEIGHTS.get("Pocket Pivot", 8)),
    # --- POCKET PIVOT END ---
    ("Stage 1 Bases", s1, CONFLUENCE_WEIGHTS["Stage 1 Bases"]),
    ("RS Blue Dot", blue, CONFLUENCE_WEIGHTS["RS Blue Dot"]),
    ("Minervini Pro", _entry_candidates(df, "Minervini Pro"), CONFLUENCE_WEIGHTS["Minervini Pro"]),
]
master_list = _build_confluence_frame(df, master_sources)
# --- MASTER LIST END ---

# ---------------- KPI cards + All Scans cards (overview only) ----------------
with slot_stats:
    if not _MP_DRILL:
        ui.kpis([
            ("Top Picks", len(top), f"RS ≥ {pref_rs} · trend · RS line", ""),
            ("Trend Template", len(tt), "8 rules pass", ""),
            ("VCP Setups", len(vcp), "tight · near pivot", ""),
            ("Volume Breakouts", len(brk), f"last {m.BREAKOUT_RECENT_DAYS} days", ""),
            ("Stage 1 Bases", len(s1), "early setups", ""),
            ("RS Blue Dot", len(blue), "RS line leads", ""),
        ])
with slot_scans:
    if not _MP_DRILL:
        _scan_cards = (
            ("Top Picks", "★", "scan-top-picks", len(top)),
            ("Momentum Leader", "↗", "scan-momentum", len(momentum_candidates)),
            ("Trend Template", "✓", "scan-trend", len(tt)),
            ("VCP Setup", "◧", "scan-vcp", len(vcp)),
            ("Darvas Box", "▣", "scan-darvas", len(darvas_master)),
            ("Entry Candidates", "✦", "scan-entry", len(entry_candidates)),
            ("Volume Breakout", "↥", "scan-volume", len(brk)),
            ("Pocket Pivot", "◉", "scan-pocket", len(pp)),
            ("Stage 1 Bases", "🌱", "scan-stage1", len(s1)),
            ("RS Blue Dot", "●", "scan-bluedot", len(blue)),
        )
        st.markdown('<div class="mp-scan-head">All scans <span>Open any scan to see only its table</span></div>',
                    unsafe_allow_html=True)
        with st.container(key="mp-scan-grid"):
            for _start in range(0, len(_scan_cards), 3):
                _cols = st.columns(3, gap="small")
                for _col, (_label, _glyph, _view, _count) in zip(_cols, _scan_cards[_start:_start + 3]):
                    with _col:
                        st.button(f"{_glyph}   {_label}   ·   {_count}", key=f"mpcard_{_view}",
                                  on_click=show_view, args=(_view,), use_container_width=True)


def _reset_columns(state_key, defaults):
    st.session_state[state_key] = list(defaults)


def choose_table_columns(frame, defaults, key, label="Visible columns"):
    """Let each result table choose from the columns it can actually render."""
    available = [c for c in frame.columns if c in ui.SPEC]
    default_keys = [c for c in defaults if c in available]
    state_key = f"visible_columns_{key}"
    migration_key = f"daily_change_column_migrated_{key}"
    if state_key not in st.session_state:
        st.session_state[state_key] = default_keys
    elif not st.session_state.get(migration_key, False):
        # Add the new default daily-change column to existing sessions while
        # preserving each user's other column selections.
        if "Chg_1D_%" in default_keys and "Chg_1D_%" not in st.session_state[state_key]:
            st.session_state[state_key] = [*st.session_state[state_key], "Chg_1D_%"]
    st.session_state[migration_key] = True
    # --- MF INFLOW PANEL START (rollback-safe) ---
    mf_migration_key = f"mf_holdings_columns_migrated_{key}"
    if mf_migration_key not in st.session_state:
        extra = [c for c in default_keys
                 if (c.startswith(("MF_Shares_", "MF_Data_Month", "MFs_")) or c == "MF_Strength")
                 and c not in st.session_state[state_key]]
        if extra:
            st.session_state[state_key] = [*st.session_state[state_key], *extra]
        st.session_state[mf_migration_key] = True
    # --- MF INFLOW PANEL END ---
    # --- A/D RATING (est.) START (rollback-safe) ---
    ad_migration_key = f"ad_rating_column_migrated_{key}"
    if not st.session_state.get(ad_migration_key, False):
        if "AD_Score" in default_keys and "AD_Score" not in st.session_state[state_key]:
            st.session_state[state_key] = [*st.session_state[state_key], "AD_Score"]
        st.session_state[ad_migration_key] = True
    # --- A/D RATING (est.) END ---
    if not _view_row_columns["used"]:
        _view_row_columns["used"] = True
        column_panel = _popover(v_columns, "Customize columns", icon=":material/view_column:")
    else:  # a second table on the same screen keeps its own expander beside it
        column_panel = st.expander("⚙️ Customize columns", expanded=False)
    with column_panel:
        selected = st.multiselect(
            label,
            available,
            key=state_key,
            help="Search for fields, select the columns you want, and remove chips to hide columns.",
        )
        st.button("Reset default columns", key=f"reset_{state_key}",
                  on_click=_reset_columns, args=(state_key, default_keys))
    return selected


def stock_strength_map(frame, key):
    """Plot current stock results by cross-sectional RS rank and benchmark-relative return."""
    required = ["Symbol", "RS_Rating", "RS_Excess_3M_%"]
    if frame.empty:
        st.info("No stocks match the current filters.")
        return
    missing = [column for column in required if column not in frame.columns]
    if missing:
        st.info("The strength map will be available after the next scan adds its required fields.")
        return

    max_stocks = min(250, len(frame))
    limit = max_stocks
    if max_stocks > 25:
        limit = st.slider("Stocks to plot · highest RS first", 25, max_stocks,
                          min(100, max_stocks), key=f"map_limit_{key}")
    chart_data = frame.sort_values("RS_Rating", ascending=False).head(limit).copy()
    chart_data["RS_Rating"] = pd.to_numeric(chart_data["RS_Rating"], errors="coerce")
    chart_data["RS_Excess_3M_%"] = pd.to_numeric(chart_data["RS_Excess_3M_%"], errors="coerce")
    if "Vol_x_50d" in chart_data:
        chart_data["Chart_Volume"] = pd.to_numeric(chart_data["Vol_x_50d"], errors="coerce").fillna(1).clip(.5, 5)
    else:
        chart_data["Chart_Volume"] = 1.0
    if "Trend_State" not in chart_data:
        chart_data["Trend_State"] = "Mixed"
    chart_data = chart_data.dropna(subset=["RS_Rating", "RS_Excess_3M_%"])
    if chart_data.empty:
        st.info("The selected rows do not have enough RS data to plot.")
        return

    x_extent = max(1.0, float(chart_data["RS_Excess_3M_%"].abs().max())) * 1.08
    points = alt.Chart(chart_data).mark_circle(opacity=.82, stroke="white", strokeWidth=.5).encode(
        x=alt.X("RS_Excess_3M_%:Q", title="RS vs benchmark · 3M (%)",
                scale=alt.Scale(domain=[-x_extent, x_extent], nice=False)),
        y=alt.Y("RS_Rating:Q", title="RS Rating · rank within scan", scale=alt.Scale(domain=[1, 99])),
        size=alt.Size("Chart_Volume:Q", title="Today’s volume / 50-day avg",
                      scale=alt.Scale(range=[30, 400]), legend=None),
        color=alt.Color("Trend_State:N", title="Trend",
                        scale=alt.Scale(
                            domain=["Strong trend", "Developing", "Mixed", "Weakening"],
                            range=["#16a36a", "#3b82f6", "#9299a6", "#dc4c5a"],
                        )),
        tooltip=[
            alt.Tooltip("Symbol:N", title="Symbol"),
            alt.Tooltip("Company Name:N", title="Company") if "Company Name" in chart_data else alt.Tooltip("Symbol:N", title="Company"),
            alt.Tooltip("RS_Rating:Q", title="RS Rating", format=".0f"),
            alt.Tooltip("RS_Excess_3M_%:Q", title="RS vs benchmark · 3M (%)", format="+.1f"),
            alt.Tooltip("Trend_State:N", title="Trend"),
            alt.Tooltip("Stage:N", title="Stage") if "Stage" in chart_data else alt.Tooltip("Trend_State:N", title="Trend"),
            alt.Tooltip("Chart_Volume:Q", title="Volume / 50-day avg", format=".1f×"),
        ],
    )
    label_data = chart_data.nlargest(min(6, len(chart_data)), "RS_Rating")
    labels = alt.Chart(label_data).mark_text(dy=-10, fontSize=10, fontWeight=600).encode(
        x=alt.X("RS_Excess_3M_%:Q", scale=alt.Scale(domain=[-x_extent, x_extent], nice=False)),
        y=alt.Y("RS_Rating:Q", scale=alt.Scale(domain=[1, 99])),
        text=alt.Text("Symbol:N"),
        color=alt.Color("Trend_State:N", scale=alt.Scale(
            domain=["Strong trend", "Developing", "Mixed", "Weakening"],
            range=["#16a36a", "#3b82f6", "#9299a6", "#dc4c5a"],
        ), legend=None),
    )
    zero_line = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(
        color="#8b93a1", strokeDash=[5, 4], opacity=.75
    ).encode(x="x:Q")
    rs_line = alt.Chart(pd.DataFrame({"y": [70]})).mark_rule(
        color="#8b93a1", strokeDash=[5, 4], opacity=.75
    ).encode(y="y:Q")
    chart = (points + labels + zero_line + rs_line).properties(height=440).configure_view(
        stroke=None
    ).configure_axis(grid=True, labelFontSize=11, titleFontSize=12)
    st.altair_chart(chart, use_container_width=True)
    st.caption("Each bubble is a stock. Positive horizontal values mean outperformance versus the scan’s "
               "benchmark; vertical position is the scanner’s separate 1–99 RS Rating. Bubble size reflects "
               "today’s volume relative to its 50-day average. Hover or tap a bubble for details.")


def show(frame, name, text, keys=None, sort=("RS_Rating", -1), titles=None, scan_date=None,
         history_dates=None, history_key=None, detail_col=None, detail_state_key=None):
    _set_view_note(text, len(frame))
    if custom_rules:
        rule_labels = []
        for field, operator, lower_or_value, upper in custom_rules:
            label = ui.SPEC[field]["t"]
            rule_labels.append(
                f"{label} {lower_or_value:g}–{upper:g}" if operator == "Between"
                else f"{label} {'≥' if operator == 'At least' else '≤'} {lower_or_value:g}"
            )
        st.caption("Custom conditions (AND): " + " · ".join(rule_labels))
    with v_view:
        view = st.segmented_control("View", ["List", "Strength map"], default="List",
                                    key=f"result_view_{name}", label_visibility="collapsed")
    if view == "Strength map":
        stock_strength_map(frame, name)
    else:
        defaults = list(keys or ui.COLS_DEFAULT)
        visible = choose_table_columns(frame, defaults, name)
        if visible:
            ui.table(frame, visible, sort, font, density, titles=titles,
                     search_keys=["Symbol", "Company Name"], market_context=market_context,
                     detail_col=detail_col, detail_state_key=detail_state_key)
        else:
            st.info("Select at least one column to display this table.")
    if history_dates:
        selected_date = st.selectbox(
            "As of scan date",
            history_dates,
            index=history_dates.index(scan_date) if scan_date in history_dates else 0,
            key=history_key,
            format_func=lambda value: f"Scan ({_day_label(value)})",
            help="History is retained for the most recent 30 calendar days. The Filters are applied to the selected scan.",
        )
        st.caption(f"Results above use the {_day_label(selected_date)} scan. Header metrics still show the latest scan.")
    if not frame.empty:
        st.download_button("⬇️ Download CSV", frame.to_csv(index=False).encode("utf-8"),
                           file_name=f"totalmarket_{name}_{scan_date or as_of.date()}.csv", mime="text/csv",
                           key=f"dl_{name}")
    

# --- Render only a selected view's table, hiding the home dashboard ---
def _render_view_only(key: str):
    """Render the table for the given view key; hide KPIs, breadth, sectors."""
    # Map view key to its data and column config
    # All scan views use the full result data; lists/portfolio use their own pre-built frames
    from ui import COLS_DEFAULT, table as ui_table

    # Build a minimal frame with the columns each view typically shows
    view_map = {
        "overview": {"frame": None, "title": "All Scans overview", "desc": "Six headline cards · breadth below"},
        "scan-top-picks": {"title": "Top Picks", "desc": "RS ≥ 80 · trend · RS line"},
        "scan-momentum": {"title": "Momentum Leader", "desc": "Market gate · RS · near pivot"},
        "scan-trend": {"title": "Trend Template", "desc": "All 8 Minervini rules pass"},
        "scan-vcp": {"title": "VCP Setup", "desc": "Tight base · near pivot"},
        "scan-darvas": {"title": "Darvas Box", "desc": "Box breakout · defined risk"},
        "scan-entry": {"title": "Entry Candidates", "desc": "Ranked shortlist · RS + trend"},
        "scan-volume": {"title": "Volume Breakout", "desc": "Last 3 days · above average"},
        "scan-pocket": {"title": "Pocket Pivot", "desc": "Up day · volume above prior down-day max"},
        "scan-stage1": {"title": "Stage 1 Bases", "desc": "Early setups · flat 30-week average"},
        "scan-bluedot": {"title": "RS Blue Dot", "desc": "RS line at a new high"},
        "list-top20": {"title": "Top 20", "desc": "Weekly & monthly shortlist · 20 names"},
        "list-master": {"title": "Master List", "desc": "11 confluence tags · ranked"},
        "portfolio": {"title": "Monthly Model Portfolio", "desc": "20 equal-weight holdings · ₹10L"},
        "list-weekly": {"title": "Weekly Shortlist", "desc": "This week's filtered names"},
        "list-monthly": {"title": "Monthly Shortlist", "desc": "Monthly rotation candidates"},
        "list-mf": {"title": "MF Inflow", "desc": "Sector flows · mutual fund activity"},
        "settings-universe": {"title": "Universe & liquidity", "desc": "The pond you fish in"},
        "settings-rating": {"title": "Rating & momentum", "desc": "Relative strength, trend and momentum window"},
        "settings-sector": {"title": "Sector & search", "desc": "Narrow by group, then jump to a stock"},
        "settings-data": {"title": "Data status & reset", "desc": "Know how fresh the numbers are"},
        "settings-appearance": {"title": "Custom screens & Appearance", "desc": "Your saved ideas, theme, density and type"},
    }

    v = view_map.get(key)
    if not v:
        # Unknown key: fall back to overview
        show_view("overview")
        return

    # If this view has pre-computed data in session state, use it; otherwise show overview
    frame = st.session_state.get(f"_frame_{key}")
    if frame is None or frame.empty:
        show_view("overview")
        return

    # Render the table only
    st.title(v["title"])
    st.markdown(f'<div class="viewhead"><b>{v["title"]}</b><span class="vd">{v["desc"]}</span></div>',
                unsafe_allow_html=True)

    # Default columns for this view type
    defaults = COLS_DEFAULT
    if key.startswith("scan-"):
        defaults = ["Symbol", "Trend_State", "Company Name", "Sector", "RS_Rating"]
    elif key.startswith("list-"):
        defaults = ["Symbol", "Trend_State", "Company Name", "Sector", "RS_Rating"]
    elif key.startswith("portfolio"):
        defaults = ["Symbol", "Company Name", "Sector", "Units", "Avg_Price", "Close"]
    elif key.startswith("settings-"):
        # settings tables use their own column defaults from ui.COLS_SECTOR_STRENGTH etc.
        defaults = ["Rank", "Group", "Sector_Score", "Stocks"]

    visible = choose_table_columns(frame, defaults, key)
    if visible:
        ui_table(frame, visible, ("RS_Rating", -1), font, density,
                 search_keys=["Symbol", "Company Name"],
                 market_context=market_context)
    else:
        st.info("Select at least one column to display this table.")

    # Back to overview button
    if st.button("← Back to overview", type="secondary", use_container_width=True):
        show_view("overview")


def select_setup_scan(screen_key):
    """Choose the stored date from session state and load its snapshot."""
    state_key = f"setup_scan_date_{screen_key}"
    try:
        refresh_token = st.session_state.get("data_refresh_token", "initial")
        scans = load_scan_history_index(refresh_token)
    except Exception as error:
        st.warning(f"Could not load scan history ({error}). Showing the latest scan instead.")
        return df, None, [], state_key

    dates = [str(item.get("date", "")) for item in scans if item.get("date")]
    if not dates:
        st.info("No archived scans yet. A date selector will appear after the next successful Daily scan; showing the latest scan for now.")
        return df, None, [], state_key
    selected_date = st.session_state.get(state_key, dates[0])
    if selected_date not in dates:
        selected_date = dates[0]
        st.session_state[state_key] = selected_date
    try:
        snapshot = load_scan_history(selected_date, refresh_token)
        return apply_stock_filters(snapshot), selected_date, dates, state_key
    except Exception as error:
        st.error(f"Could not load the {_day_label(selected_date)} scan ({error}). Showing the latest scan instead.")
        return df, None, [], state_key


def rotation_chart(rotation, group_title):
    """Quadrant map of group-level relative strength and the share of members improving."""
    rotation = rotation.copy()
    # Keep the quadrant definitions tied to the two plotted axes.
    rotation["Quadrant"] = np.select(
        [
            (rotation["Median_RS_3M"] >= 0) & (rotation["Improving_Pct"] >= 50),
            (rotation["Median_RS_3M"] < 0) & (rotation["Improving_Pct"] >= 50),
            (rotation["Median_RS_3M"] >= 0) & (rotation["Improving_Pct"] < 50),
        ],
        ["Leading", "Improving", "Weakening"],
        default="Lagging",
    )
    colors = alt.Scale(
        domain=["Leading", "Improving", "Weakening", "Lagging"],
        range=["#16a36a", "#3b82f6", "#e6a323", "#dc4c5a"],
    )
    x_extent = max(1.0, float(rotation["Median_RS_3M"].abs().max())) * 1.08
    x_enc = alt.X(
        "Median_RS_3M:Q",
        title="Median RS vs benchmark · 3M (%)",
        scale=alt.Scale(domain=[-x_extent, x_extent], nice=False),
    )
    y_enc = alt.Y(
        "Improving_Pct:Q",
        title="Members with improving RS (%)",
        scale=alt.Scale(domain=[0, 100]),
    )
    points = alt.Chart(rotation).mark_circle(opacity=0.88, stroke="white", strokeWidth=0.6).encode(
        x=x_enc,
        y=y_enc,
        size=alt.Size("Stocks:Q", title="Liquid stocks", scale=alt.Scale(range=[100, 850]),
                       legend=None),
        color=alt.Color("Quadrant:N", title="Rotation", scale=colors,
                        legend=alt.Legend(orient="top", direction="horizontal")),
        tooltip=[
            alt.Tooltip("Group:N", title=group_title),
            alt.Tooltip("Quadrant:N", title="Quadrant"),
            alt.Tooltip("Median_RS_3M:Q", title="Median 3M RS vs benchmark (%)", format=".1f"),
            alt.Tooltip("Improving_Pct:Q", title="Members with improving RS (%)", format=".0f"),
            alt.Tooltip("Stocks:Q", title="Liquid stocks", format=".0f"),
        ],
    )
    label_rows = pd.concat(
        [g.sort_values("Median_RS_3M", ascending=False).head(2)
         for _, g in rotation.groupby("Quadrant")],
        ignore_index=True,
    )
    labels = alt.Chart(label_rows).mark_text(dy=-11, fontSize=10, fontWeight=600, limit=115).encode(
        x=x_enc, y=y_enc, text=alt.Text("Group:N"),
        color=alt.Color("Quadrant:N", scale=colors, legend=None),
    )
    vertical = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(
        color="#8b93a1", strokeDash=[5, 4], opacity=0.8
    ).encode(x="x:Q")
    horizontal = alt.Chart(pd.DataFrame({"y": [50]})).mark_rule(
        color="#8b93a1", strokeDash=[5, 4], opacity=0.8
    ).encode(y="y:Q")
    chart = (points + labels + vertical + horizontal).properties(height=420).configure_view(
        stroke=None
    ).configure_axis(grid=True, labelFontSize=11, titleFontSize=12)
    st.altair_chart(chart, use_container_width=True)
    return rotation


def show_breadth_and_sectors():
    b = m.market_breadth(result)
    _set_view_note(f"Every figure on this tab uses <b>liquid stocks only</b> ({LIQ_TEXT}): "
                   f"<b>{b['stocks']}</b> of {len(result)} rated stocks. Stock filters don't apply here.",
                   count=b["stocks"], count_text=f"{b['stocks']} liquid stocks analysed")
    ui.adv_dec(b["advancers"], b["decliners"], b["unchanged"])
    ui.kpis([
        ("52-week highs", b["new_52w_highs"], "closing basis", "#10b981"),
        ("52-week lows", b["new_52w_lows"], "closing basis", "#ef4444"),
        ("RS line at high", f"{b['pct_rsline_high']:.0f}%", "of liquid stocks", "#ec4899"),
        ("RS ≥ 80", f"{b['pct_rs80']:.0f}%", "market leaders", "#6366f1"),
    ])
    ui.meters([
        ("Above 50-day SMA", b["pct_above_50"], "short-term trend"),
        ("Above 150-day SMA", b["pct_above_150"], "intermediate trend"),
        ("Above 200-day SMA", b["pct_above_200"], "long-term trend"),
        ("Stage 2 · Advancing", b["pct_stage2"], "price above a rising 30-week average"),
        ("Pass Trend Template", b["pct_tt"], "all 8 Minervini conditions"),
    ])

    st.markdown("#### Sector strength")
    min_n = st.slider("Minimum liquid stocks per sector", 1, 10, 3,
                      help="Small groups give noisy scores, so they are hidden below this size.")
    groups = m.sector_strength(result, min_stocks=min_n)
    if groups.empty:
        st.info("No sectors meet the minimum size.")
        return
    liquid_groups = result[result["Liquid"] & result["Sector"].notna()].copy()
    rotation = (liquid_groups.groupby("Sector").agg(
        Median_RS_3M=("RS_Excess_3M_%", "median"),
        Improving_Pct=("RS_Improving", "mean"),
        Stocks=("Symbol", "size"),
    ).reset_index().rename(columns={"Sector": "Group"}))
    rotation["Improving_Pct"] = rotation["Improving_Pct"] * 100
    rotation = rotation[rotation["Stocks"] >= min_n].dropna(
        subset=["Median_RS_3M", "Improving_Pct"]
    )
    if not rotation.empty:
        st.markdown("#### Sector rotation map")
        ui.note("Each bubble is a group; larger bubbles contain more liquid stocks. The horizontal axis is "
                "median 3-month RS versus the benchmark. The vertical axis is the share of group members "
                "whose RS improved versus the prior 3-month period. This scanner-derived rotation map is "
                "not a classic index-based RRG chart.")
        rotation = rotation_chart(rotation, "Sector")
        quadrant_counts = rotation["Quadrant"].value_counts()
        ui.kpis([
            ("Leading", int(quadrant_counts.get("Leading", 0)), "positive RS · most members improving", "#16a36a"),
            ("Improving", int(quadrant_counts.get("Improving", 0)), "negative RS · most members improving", "#3b82f6"),
            ("Weakening", int(quadrant_counts.get("Weakening", 0)), "positive RS · fewer members improving", "#e6a323"),
            ("Lagging", int(quadrant_counts.get("Lagging", 0)), "negative RS · fewer members improving", "#dc4c5a"),
        ])
    ui.note(f"<b>{len(groups)}</b> sectors · Ranked by a blend of <b>median RS Rating (50%)</b>, "
            f"<b>share of stocks with RS ≥ 80 (25%)</b> "
            f"and <b>share passing the Trend Template (25%)</b>.")
    group_columns = choose_table_columns(groups, ui.COLS_SECTOR_STRENGTH, "sector_strength",
                                        label="Visible sector columns")
    if group_columns:
        ui.table(groups, group_columns, ("Rank", 1), font, density, titles={"Group": "Sector"},
                 search_keys=["Group"], search_label="Search sector")
    else:
        st.info("Select at least one column to display the sector table.")
    st.download_button("⬇️ Download CSV", groups.to_csv(index=False).encode("utf-8"),
                       file_name=f"totalmarket_sector_strength_{as_of.date()}.csv",
                       mime="text/csv", key="dl_group_table")
    st.markdown("#### Stocks in a sector")
    pick = st.selectbox("Choose a sector (listed by strength)", groups["Group"].tolist())
    members = result[(result["Sector"] == pick) & result["Liquid"]].sort_values(
        "RS_Rating", ascending=False)
    show(members, "sector_stocks", f"Liquid stocks in <b>{pick}</b>, sorted by RS Rating.")


def _fmt_price(value: float) -> str:
    return f"{value:,.2f}".rstrip("0").rstrip(".")


def chart_base_history(history: pd.DataFrame) -> pd.DataFrame:
    """Find completed base breakouts plus the current forming base (chart session only).

    A base starts at its left-side peak and the pivot is that peak's high. It is complete when
    price closes above the pivot within 20 sessions of the base window; it has failed when a
    later close is 8% under the pivot or below the 50-day average. Rows are newest first and
    numbered oldest first (B1 = oldest) so the numbers match the circles drawn on the chart.
    """
    frame = history.dropna(subset=["High", "Low", "Close", "Volume"]).copy()
    n = len(frame)
    if n < 55:
        return pd.DataFrame()
    highs, lows = frame["High"].to_numpy(), frame["Low"].to_numpy()
    closes, volumes = frame["Close"].to_numpy(), frame["Volume"].to_numpy()
    sma50 = pd.Series(closes).rolling(50, min_periods=50).mean().to_numpy()
    dates = frame.index
    earliest = max(0, n - 252)
    candidates = []
    for end in range(max(29, earliest), n - 1):
        for length in (15, 20, 30, 45, 60, 90, 120, 150):
            start = end - length + 1
            if start < 0:
                continue
            peak = start + int(np.argmax(highs[start:end + 1]))
            span = end - peak + 1
            if span < 15:                      # need at least ~3 weeks after the peak
                continue
            pivot = float(highs[peak])
            low = float(lows[peak:end + 1].min())
            depth = (pivot - low) / pivot if pivot > 0 else 1
            if depth < .08 or depth > (.20 if span < 25 else .35):
                continue
            if np.isfinite(sma50[peak]) and closes[peak] < sma50[peak]:
                continue                       # a base must start from strength, not a downtrend
            if abs(closes[end] / closes[peak] - 1) > .15:
                continue
            after = next((j for j in range(end + 1, min(n, end + 21)) if closes[j] > pivot), None)
            if after is None or n - 1 - after > 252:
                continue
            if np.isfinite(sma50[after]) and closes[after] < sma50[after]:
                continue
            candidates.append({"start_i": peak, "end_i": end, "breakout_i": after, "span": span,
                               "depth": depth * 100, "pivot": pivot, "low": low})
    # Several windows describe the same base: keep the longest one per breakout cluster.
    candidates.sort(key=lambda item: (item["breakout_i"], item["span"]), reverse=True)
    distinct = []
    for item in candidates:
        if any(abs(item["breakout_i"] - old["breakout_i"]) < 15
               or (item["start_i"] < old["breakout_i"] and item["breakout_i"] > old["start_i"])
               for old in distinct):
            continue
        distinct.append(item)
        if len(distinct) == 5:
            break

    bases = []
    for item in distinct:
        b, pivot = item["breakout_i"], item["pivot"]
        avg_vol = float(np.nanmean(volumes[max(0, b - 50):b])) if b > 0 else 0.0
        vol_x = float(volumes[b] / avg_vol) if avg_vol > 0 else float("nan")
        fail = next((j for j in range(b + 1, n)
                     if closes[j] < pivot * .92 or (np.isfinite(sma50[j]) and closes[j] < sma50[j])), None)
        stop = fail if fail is not None else n - 1
        best_i = b + int(np.argmax(highs[b:stop + 1]))
        best_px = float(highs[best_i])
        best = (best_px / pivot - 1) * 100
        now = float(closes[-1] / pivot - 1) * 100
        line = pivot * .92
        if fail is not None:
            close_f = float(closes[fail])
            tests = []
            if close_f < line:
                tests.append(f"below the 8%-under-pivot level ({_fmt_price(line)})")
            if np.isfinite(sma50[fail]) and close_f < sma50[fail]:
                tests.append(f"below its 50-day average ({_fmt_price(float(sma50[fail]))})")
            then, status = f"Failed {dates[fail]:%d %b %y} · best {best:+.1f}% first", "Failed"
            reason = [
                f"On {dates[fail]:%d %b %y} the stock closed at {_fmt_price(close_f)}, " + " and ".join(tests) + ". "
                "That is the first close after the breakout that broke either rule, so the base is marked Failed.",
                f"Best = the highest price after the breakout and before it failed: {_fmt_price(best_px)} on "
                f"{dates[best_i]:%d %b %y}, which is {best:+.1f}% above the pivot ({_fmt_price(pivot)}).",
                f"To check by hand: open {dates[fail]:%d %b %y} on the chart and compare that day's close with the "
                "blue 50-day line and with the level 8% under the pivot."]
        else:
            close_l, sma_l = float(closes[-1]), float(sma50[-1])
            levels = f"the 8%-under-pivot level ({_fmt_price(line)})"
            if np.isfinite(sma_l):
                levels += f" and its 50-day average ({_fmt_price(sma_l)})"
            then, status = f"Holding · best {best:+.1f}% · now {now:+.1f}%", "Holding"
            reason = [
                f"The latest close ({_fmt_price(close_l)} on {dates[-1]:%d %b %y}) is still above {levels}, so the "
                "breakout has not failed.",
                f"Best so far: {_fmt_price(best_px)} on {dates[best_i]:%d %b %y} ({best:+.1f}% vs the pivot "
                f"{_fmt_price(pivot)}). Now: {now:+.1f}% vs the pivot.",
                "It turns Failed on the first close below either level."]
        bases.append({**item, "forming": False, "vol_x": vol_x, "then": then, "status": status,
                      "best": best, "now": now, "breakout": f"{dates[b]:%d %b %y}", "reason": reason,
                      "volume": f"{vol_x:.1f}×" if np.isfinite(vol_x) else "—"})

    # Current base: the highest high since the last breakout, if price has pulled back from it.
    first = max([x["breakout_i"] for x in bases] + [n - 150]) + 1 if bases else max(0, n - 150)
    first = max(0, min(first, n - 16))
    peak = first + int(np.argmax(highs[first:]))
    span = n - peak
    if span >= 15:
        pivot = float(highs[peak])
        low = float(lows[peak:].min())
        depth = (pivot - low) / pivot * 100 if pivot > 0 else 0
        under = (pivot - closes[-1]) / pivot * 100
        if 8 <= depth <= 35 and under > 0:
            bases.append({"start_i": peak, "end_i": n - 1, "breakout_i": None, "span": span,
                          "depth": depth, "pivot": pivot, "low": low, "forming": True,
                          "then": f"Forming · {under:.1f}% under pivot", "status": "Forming",
                          "best": 0.0, "now": -under, "breakout": "–", "volume": "–",
                          "reason": [f"No close above the pivot ({_fmt_price(pivot)}) yet. The latest close is "
                                     f"{_fmt_price(float(closes[-1]))}, which is {under:.1f}% under it.",
                                     f"It counts as a breakout on a close above {_fmt_price(pivot)}. The base low so far is "
                                     f"{_fmt_price(low)} ({depth:.0f}% deep)."]})

    bases.sort(key=lambda item: item["start_i"])
    rows = []
    for number, item in enumerate(bases, 1):
        stop_i = item["breakout_i"] if item["breakout_i"] is not None else n - 1
        rows.append({
            "Base": f"B{number}", "Started": f"{dates[item['start_i']]:%d %b %y}",
            "Length": f"{max(1, round(item['span'] / 5))} wk", "Depth": f"{item['depth']:.0f}%",
            "Pivot": _fmt_price(item["pivot"]), "Breakout": item["breakout"], "Volume": item["volume"],
            "Then": item["then"],
            "_n": number, "_start": f"{dates[item['start_i']]:%Y-%m-%d}",
            "_end": f"{dates[stop_i]:%Y-%m-%d}", "_forming": bool(item["forming"]),
            "_breakout": "" if item["breakout_i"] is None else f"{dates[item['breakout_i']]:%Y-%m-%d}",
            "_pivot": float(item["pivot"]), "_low": float(item["low"]),
            "_status": item["status"], "_best": float(item["best"]), "_now": float(item["now"]),
            "_reason": list(item.get("reason", [])),
        })
    return pd.DataFrame(rows[::-1])


# --- DARVAS BOX START (rollback-safe chart helper) ---
def chart_darvas_history(history: pd.DataFrame) -> pd.DataFrame:
    """Build the chart-only Darvas box records from the same daily history as the base markers."""
    frame = history.dropna(subset=["High", "Low", "Close"]).copy()
    if frame.empty:
        return pd.DataFrame()
    volume = frame["Volume"].fillna(0) if "Volume" in frame.columns else pd.Series(0.0, index=frame.index)
    boxes = m.find_darvas_boxes(frame["High"].to_numpy(), frame["Low"].to_numpy(),
                                frame["Close"].to_numpy(), volume.to_numpy(), index=frame.index)
    rows = []
    for number, box in enumerate(boxes[-6:], 1):
        vol_text = f"{box['breakout_vol']:.2f}×" if box["breakout_vol"] is not None else "—"
        rows.append({
            "Box": f"D{number}", "Top": _fmt_price(box["top"]), "Stop": _fmt_price(box["bottom"]),
            "Height": f"{box['height_pct']:.1f}%", "Status": box["status"], "Volume": vol_text,
            "Then": box["status"],
            "_n": number, "_top_date": box["top_date"], "_bottom_date": box["bottom_date"],
            "_bottom_confirm_date": box["bottom_confirm_date"],
            "_breakout_date": box["breakout_date"], "_end_date": box["end_date"],
            "_top": float(box["top"]), "_bottom": float(box["bottom"]),
            "_height": float(box["height_pct"]), "_vol": box["breakout_vol"],
            "_breakout": bool(box["breakout_i"] is not None), "_status": box["status"],
            "_reason": box["reason"],
        })
    return pd.DataFrame(rows[::-1])
# --- DARVAS BOX END ---


# --- VCP BOX START (rollback-safe chart helper) ---
def chart_vcp_history(history: pd.DataFrame) -> pd.DataFrame:
    """Build VCP pivot boxes from the last 12 months of the same chart history as the bases.

    A detector window rolls across the in-memory history and every qualifying contraction is
    kept when its breakout falls inside the recent window. One still-building box is kept only
    when it reaches the latest bar. Overlapping windows around the same pivot/breakout are
    merged, then the newest boxes are numbered V1, V2, ... and shown newest first.
    """
    frame = history.dropna(subset=["High", "Low", "Close", "Volume"]).copy()
    n = len(frame)
    window = min(getattr(m, "VCP_LOOKBACK", 200), n)
    if window < 40:
        return pd.DataFrame()
    recent = min(getattr(m, "VCP_BOX_HISTORY_RECENT", 252), n)
    max_boxes = int(getattr(m, "VCP_BOX_HISTORY_MAX", 6))
    cluster_days = int(getattr(m, "VCP_BOX_CLUSTER_DAYS", 10))
    cluster_pct = float(getattr(m, "VCP_BOX_CLUSTER_PCT", 5.0))

    close = frame["Close"].to_numpy(float)
    high = frame["High"].to_numpy(float)
    low = frame["Low"].to_numpy(float)
    volume = frame["Volume"].to_numpy(float)
    dates = frame.index
    avg50 = pd.Series(volume).shift(1).rolling(50).mean().to_numpy(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        vol_ratio = np.where(avg50 > 0, volume / avg50, 0.0)

    def stamp(i):
        try:
            return pd.Timestamp(dates[i]).strftime("%Y-%m-%d")
        except (TypeError, ValueError, IndexError):
            return str(dates[i]) if 0 <= i < n else ""

    candidates = []
    earliest = max(window - 1, n - recent)
    for end in range(earliest, n):
        start = end - window + 1
        box = m.find_vcp_box(close[start:end + 1], high[start:end + 1], volume[start:end + 1],
                             low=low[start:end + 1], index=dates[start:end + 1],
                             vol_ratio=vol_ratio[start:end + 1])
        if box is None:
            continue
        left_i, low_i, right_i = start + box["left_i"], start + box["low_i"], start + box["right_i"]
        breakout_i = start + box["breakout_i"] if box["breakout_i"] is not None else None
        if breakout_i is None:
            if end != n - 1:      # only the current unfinished box is still useful
                continue
            anchor_i = right_i
        else:
            if n - 1 - breakout_i >= recent:
                continue
            anchor_i = breakout_i

        pivot = float(box["pivot"])
        bottom = float(box["box_low"])
        now = float(close[-1])
        pct = (now / pivot - 1) * 100 if pivot > 0 else 0.0
        last_depth = box["depths"][-1] if box["depths"] else 0
        left_date, low_date = stamp(left_i), stamp(low_i)
        right_date, breakout_date = stamp(right_i), stamp(breakout_i) if breakout_i is not None else ""
        vol_text = f"{box['breakout_vol']:.2f}×" if box["breakout_vol"] is not None else "—"
        status = f"Breakout · now {pct:+.1f}%" if breakout_date else f"Building · now {pct:+.1f}%"
        facts = [
            f"Left edge {left_date}: the final pullback's high ({_fmt_price(pivot)}) is the VCP pivot.",
            f"Bottom {_fmt_price(bottom)} on {low_date}: the lowest low inside that final pullback ({last_depth}% deep).",
            f"Right edge {right_date}: " + (
                f"the first later close above the pivot on {vol_text} volume ({breakout_date})."
                if breakout_date else "the latest bar because no qualifying close above the pivot has happened yet."),
            f"Pullbacks {', '.join(str(x) + '%' for x in box['depths'])}; each one is tighter than the previous one.",
        ]
        candidates.append({
            "Left": left_date, "Right": right_date,
            "Pivot": _fmt_price(pivot), "Bottom": _fmt_price(bottom),
            "Depth": f"{last_depth}%", "Pullbacks": "→".join(map(str, box["depths"])),
            "Breakout": breakout_date or "—", "Volume": vol_text, "Status": status,
            "_left": left_date, "_right": right_date, "_low": low_date,
            "_pivot": pivot, "_bottom": bottom, "_breakout": breakout_date,
            "_vol": box["breakout_vol"], "_breakout_flag": bool(breakout_date),
            "_pullbacks": "→".join(map(str, box["depths"])), "_reason": facts,
            "_anchor_i": int(anchor_i), "_pullback_count": len(box["depths"]),
        })

    distinct = []
    candidates.sort(key=lambda item: (item["_anchor_i"], item["_pullback_count"]), reverse=True)
    for item in candidates:
        duplicate = any(
            abs(item["_anchor_i"] - old["_anchor_i"]) <= cluster_days
            and abs(item["_pivot"] - old["_pivot"]) / max(old["_pivot"], 1e-9) * 100 <= cluster_pct
            for old in distinct)
        if not duplicate:
            distinct.append(item)
    for number, item in enumerate(distinct[:max_boxes], 1):
        label = f"V{number}"
        item["Box"] = label
        item["_n"] = label
    return pd.DataFrame(distinct[:max_boxes])
# --- VCP BOX END ---


def fetch_chart_payload(symbol: str, period: str) -> dict:
    """Fetch and calculate chart-only data in memory; no disk or repository writes."""
    history = load_chart_history(symbol, period)
    relative = history["Close"] / history["Benchmark_Close"].replace(0, np.nan)
    relative = relative / relative.dropna().iloc[0] * 100 if relative.notna().any() else relative
    base_history = chart_base_history(history)
    # --- VCP BOX START (rollback-safe chart payload) ---
    vcp_history = chart_vcp_history(history)
    # --- VCP BOX END ---
    # --- DARVAS BOX START (rollback-safe chart payload) ---
    darvas_history = chart_darvas_history(history)
    # --- DARVAS BOX END ---
    return {
        "symbol": symbol, "period": period,
        "benchmark": history.attrs.get("benchmark", "Unavailable"),
        "bars": [{
            "date": day.strftime("%Y-%m-%d"),
            "timestamp": int(pd.Timestamp(day).tz_localize(IST).timestamp() * 1000),
            "open": float(row.Open), "high": float(row.High), "low": float(row.Low),
            "close": float(row.Close), "volume": int(row.Volume) if pd.notna(row.Volume) else 0,
            "rs": float(relative.loc[day]) if pd.notna(relative.loc[day]) else None,
        } for day, row in history.iterrows()],
        "dates": [day.strftime("%Y-%m-%d") for day in history.index],
        "base_history": base_history.to_dict("records"),
        # --- VCP BOX START (rollback-safe chart payload) ---
        "vcp_history": vcp_history.to_dict("records"),
        # --- VCP BOX END ---
        # --- DARVAS BOX START (rollback-safe chart payload) ---
        "darvas_history": darvas_history.to_dict("records"),
        # --- DARVAS BOX END ---
    }


@st.cache_data(ttl=1800, max_entries=24, show_spinner=False)
def _cached_chart_payload(symbol: str, period: str) -> dict:
    """Cache the chart-only computation so Previous/Next and re-picks redraw instantly."""
    return fetch_chart_payload(symbol, period)


def _clear_chart_request() -> None:
    st.session_state.pop("_symbol_chart_request", None)
    st.session_state.pop("symbol_chart_dialog_data", None)
    # Reset the switcher so the next ⓘ click starts from its own table/list.
    st.session_state.pop("_chart_last_request", None)
    st.session_state.pop("_chart_view_symbol", None)
    st.session_state.pop("_chart_context_symbols", None)
    st.session_state.pop("_chart_context_label", None)


_DIALOG_HAS_DISMISS = True


_DIALOG_CSS = """<style>
/* The stock name now lives in the chart header; hide the fixed dialog title. */
[data-testid="stDialog"] section[role="dialog"] h2{position:absolute!important;width:1px;height:1px;
 padding:0;margin:-1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap;border:0}
[data-testid="stDialog"] section[role="dialog"] > button{z-index:20;top:10px}
[data-testid="stDialog"] section[role="dialog"] > div:last-child{padding:10px 16px 12px}
[data-testid="stDialog"] [data-testid="stVerticalBlock"]{gap:.28rem}
[data-testid="stDialog"] [data-testid="stElementContainer"]:has(.mp-dcss){display:none}
/* Compact chart toolbar (frees header room for fundamentals) */
.st-key-chart-toolbar{padding-right:34px}
.st-key-chart-toolbar [data-testid="stSelectbox"]{margin-bottom:0}
.st-key-chart-toolbar [data-baseweb="select"]>div{min-height:34px!important;padding-top:2px!important;padding-bottom:2px!important;font-size:.86rem!important}
.st-key-chart-toolbar [data-baseweb="select"] input{font-size:.86rem!important}
.st-key-chart-toolbar .stButton>button{min-height:32px!important;height:32px!important;padding:0 .2rem!important;font-size:.95rem!important;line-height:1!important;border-radius:8px!important}
.st-key-chart-toolbar [class*="st-key-mpf_open_"] button[data-testid="stBaseButton-tertiary"]{width:32px!important;height:32px!important;min-width:32px!important}
@media(max-width:640px){
 [data-testid="stDialog"] section[role="dialog"] > div:last-child{padding:8px 8px 10px}
 .st-key-chart-toolbar{padding-right:28px}
 .st-key-chart-toolbar .stButton>button{min-height:30px!important;height:30px!important}
}
</style><span class="mp-dcss"></span>"""


_BASE_TABLE_CSS = """<style>
.mp-bt{border:1px solid var(--mp-line);border-radius:10px;padding:8px 12px 8px;margin-bottom:16px;color:var(--mp-text)}
.mp-bt h4{margin:0 0 4px;font-size:.94rem;font-weight:800;line-height:1.3;padding:0;color:var(--mp-text)}
.mp-bt h4 small{font-weight:700;opacity:1;color:var(--mp-muted);margin-left:6px;font-size:.76rem}
.mp-bt table{width:100%;border-collapse:collapse;font-size:.83rem;line-height:1.2;border:0;margin:0}
.mp-bt th,.mp-bt td{border-left:0;border-right:0;background:transparent;color:var(--mp-text)}
.mp-bt th{border-top:0;border-bottom:1px solid var(--mp-line);font-weight:800;text-align:right;
padding:3px 8px;font-size:.76rem;white-space:nowrap;opacity:1}
.mp-bt td{padding:4px 8px;text-align:right;border-top:1px solid var(--mp-line);white-space:nowrap;font-variant-numeric:tabular-nums;font-weight:600}
.mp-bt tbody tr:first-child td{border-top:0}
.mp-bt th:first-child,.mp-bt td:first-child{text-align:left;font-weight:800}
.mp-bt th:last-child,.mp-bt td:last-child{text-align:left;white-space:normal}
.mp-bt .i{position:relative;display:inline-block;width:13px;height:13px;margin-left:4px;border:1px solid var(--mp-line);
border-radius:50%;font:italic 800 9px/11px Georgia,serif;text-align:center;vertical-align:1px;cursor:pointer;outline:0;opacity:1;color:var(--mp-accent)}
.mp-bt .i:hover,.mp-bt .i:focus{opacity:1;background:var(--mp-surface2)}
.mp-bt .tip{display:none;position:absolute;top:calc(100% + 7px);left:50%;transform:translateX(-50%);width:232px;padding:7px 9px;border-radius:8px;
background:#1f2937;color:#f3f4f6;font:400 .72rem/1.4 system-ui,-apple-system,"Segoe UI",sans-serif;font-style:normal;text-align:left;white-space:normal;
z-index:60;box-shadow:0 6px 18px rgba(0,0,0,.3);cursor:default}
.mp-bt .i:hover .tip,.mp-bt .i:focus .tip{display:block}
.mp-bt th:first-child .tip{left:-6px;transform:none}
.mp-bt td{position:relative}
.mp-bt .tip.wide{width:min(330px,86vw);left:auto;right:-6px;transform:none;top:auto;bottom:calc(100% + 7px)}
.mp-bt .tip .ln{display:block;margin-top:5px}.mp-bt .tip b{display:block;font-size:.76rem;color:#fff}
.mp-bt th:last-child .tip{left:auto;right:-6px;transform:none}
.mp-bt .fail{color:var(--mp-bad);font-weight:800}.mp-bt .form{color:var(--mp-accent);font-weight:800}.mp-bt .hold{color:var(--mp-good);font-weight:800}
.mp-bt .vcpnote{margin:0 0 8px;padding:7px 10px;border-left:3px solid var(--mp-accent);border-radius:6px;
background:var(--mp-surface2);color:var(--mp-text);font-size:.78rem;font-weight:600;line-height:1.4}
.mp-bt .vcpnote b{color:var(--mp-accent);font-weight:800}
.mp-bt .note{margin:6px 0 0;font-size:.74rem;opacity:1;line-height:1.4;color:var(--mp-text);font-weight:600}
.mp-bt .note b{color:var(--mp-text);font-weight:800}
.mp-bt .mob{display:none}
@media(max-width:640px){
 .mp-bt thead{display:none}.mp-bt table,.mp-bt tbody{display:block}
 .mp-bt tr{display:grid;grid-template-columns:repeat(4,1fr);gap:1px 8px;padding:5px 0;border-top:1px solid var(--mp-line)}
 .mp-bt tbody tr:first-child{border-top:0}
 .mp-bt td{display:block;border:0 !important;padding:0;text-align:left;white-space:normal;font-size:.76rem;line-height:1.2}
 .mp-bt td::before{content:attr(data-l);display:block;font-size:.6rem;font-weight:800;opacity:1;color:var(--mp-muted);line-height:1.05}
 .mp-bt td:first-child::before{content:none}.mp-bt td:first-child{font-size:.95rem;align-self:end}
 .mp-bt td:last-child{grid-column:1/-1}
 .mp-bt .mob{display:block}
 .mp-bt td:last-child .i{position:static}
 .mp-bt td:last-child .tip.wide{left:0;right:0;width:auto;top:auto;bottom:auto;margin-top:6px}
}
</style>"""


def _base_table_html(records, vcp_pivot=None, vcp_contractions="") -> str:
    """The 'Base history' card: one row per base, newest first (numbers match the chart circles)."""
    rows = []
    for r in records:
        if not r.get("Base"):
            continue
        then = _esc(str(r["Then"]))
        word, _, rest = then.partition(" ")
        cls = {"Failed": "fail", "Forming": "form", "Holding": "hold"}.get(word, "")
        then_html = f'<span class="{cls}">{word}</span> {rest}' if cls else then
        lines = "".join(f'<span class="ln">{_esc(str(x))}</span>' for x in (r.get("_reason") or []))
        if lines:
            then_html += (f' <span class="i" tabindex="0">i<span class="tip wide"><b>Why {_esc(word)}?</b>{lines}</span></span>')
        rows.append(
            f'<tr><td data-l="Base">{_esc(str(r["Base"]))}</td><td data-l="Started">{_esc(str(r["Started"]))}</td>'
            f'<td data-l="Length">{_esc(str(r["Length"]))}</td><td data-l="Depth">{_esc(str(r["Depth"]))}</td>'
            f'<td data-l="Base pivot">{_esc(str(r["Pivot"]))}</td><td data-l="Breakout">{_esc(str(r["Breakout"]))}</td>'
            f'<td data-l="Volume">{_esc(str(r["Volume"]))}</td><td data-l="Then">{then_html}</td></tr>')
    if not rows:
        return ""
    def tip(text: str, first: bool = False) -> str:
        return f'<span class="i" tabindex="0">i<span class="tip">{text}</span></span>'

    head = ('<thead><tr><th>Base' + tip("A pause in the uptrend before the next advance. B-numbers match the circles on the chart "
                                        "(B1 is the oldest). Started is the date of the base's left-side high.") + '</th>'
            '<th>Started</th><th>Length</th><th>Depth</th>'
            '<th>Base pivot' + tip("The base history's highest price and buy point. A close above it is the breakout. "
                                   "This is separate from the VCP pivot shown in the chart header and VCP screen: the "
                                   "VCP pivot is the high of the last tightening leg and can be lower.") + '</th>'
            '<th>Breakout</th>'
            '<th>Volume' + tip("Breakout-day volume divided by the 50-day average volume (2.0× means twice the usual volume). "
                               "Strong breakouts are usually 1.5× or more; below 1× lacked volume support.") + '</th>'
            '<th>Then' + tip("What happened after the breakout. Click the i on a row for the exact reason and the numbers to check on the chart.") + '</th></tr></thead>')
    vcp_note = ""
    if vcp_pivot is not None:
        legs = f" · pullbacks {_esc(str(vcp_contractions))}" if vcp_contractions else ""
        vcp_note = (f'<p class="vcpnote"><b>VCP pivot {_fmt_price(float(vcp_pivot))}{legs}</b> '
                    'is from the VCP scan’s last tightening leg. The <b>Base pivot</b> column below is the broader '
                    'chart base high. They are different measurements, so both are shown separately.</p>')
    return (_BASE_TABLE_CSS + '<div class="mp-bt"><h4>Base history<small>last 12 months · newest first</small></h4>'
            + vcp_note +
            f'<table>{head}<tbody>{"".join(rows)}</tbody></table>'
            '<p class="note mob">Base pivot = the base high (the breakout level). Volume = breakout-day volume vs its 50-day average.</p>'
            '<p class="note"><b>Forming</b> = no close above the base pivot yet. <b>Holding</b> = since the breakout, price has not closed '
            '8% under the base pivot or below its 50-day average. <b>Failed</b> = it did, on the date shown (the first such close). '
            '<b>Best</b> = the highest price after the breakout (before any failure) vs the base pivot. Click the i beside a result '
            'for the exact numbers. Bases follow the chart\'s Bases indicator. History, not a forecast.</p></div>')


# --- DARVAS BOX START (rollback-safe details card) ---
def _darvas_table_html(records) -> str:
    """Darvas-only details card. Separate from Base history, with its own (i) explanations."""
    rows = []
    for record in records or []:
        box = str(record.get("Box", "") or "")
        if not box:
            continue
        reason = str(record.get("_reason", "") or "")
        facts = [
            f"Top {record.get('Top', '—')} on {record.get('_top_date', '—')}. No session exceeded it for "
            f"{getattr(m, 'DARVAS_CONFIRM_DAYS', 3)} sessions.",
            f"Bottom / stop {record.get('Stop', '—')} on {record.get('_bottom_date', '—')}, the lowest low "
            f"that then held for {getattr(m, 'DARVAS_CONFIRM_DAYS', 3)} sessions.",
            f"Box height {record.get('Height', '—')}; boxes above "
            f"{getattr(m, 'DARVAS_MAX_BOX_HEIGHT_PCT', 20):.0f}% are skipped.",
            f"Breakout: {record.get('_breakout_date') or 'not yet'} on "
            f"{record.get('Volume', '—')} breakout volume.",
            f"Stop / cancel level: close below {record.get('Stop', '—')} cancels the box.",
        ]
        if reason:
            facts.append(reason)
        lines = "".join(f'<span class="ln">{_esc(fact)}</span>' for fact in facts)
        status = _esc(str(record.get("Status", "") or ""))
        info = f'<span class="i" tabindex="0">i<span class="tip wide"><b>Why {box}?</b>{lines}</span></span>'
        rows.append(
            f'<tr><td data-l="Box">{_esc(box)}</td><td data-l="Top date">{_esc(str(record.get("_top_date", "")))}</td>'
            f'<td data-l="Top">{_esc(str(record.get("Top", "")))}</td>'
            f'<td data-l="Stop date">{_esc(str(record.get("_bottom_date", "")))}</td>'
            f'<td data-l="Stop">{_esc(str(record.get("Stop", "")))}</td>'
            f'<td data-l="Height">{_esc(str(record.get("Height", "")))}</td>'
            f'<td data-l="Breakout vol">{_esc(str(record.get("Volume", "")))}</td>'
            f'<td data-l="Status">{status} {info}</td></tr>')
    if not rows:
        return ""
    head = ('<thead><tr><th>Box' + '<span class="i" tabindex="0">i<span class="tip">D-numbers match the purple '
            'Darvas boxes on the chart, newest first.</span></span>' + '</th>'
            '<th>Top date</th><th>Box top</th><th>Stop date</th><th>Box bottom / stop</th><th>Height</th>'
            '<th>Breakout volume</th>'
            '<th>Status' + '<span class="i" tabindex="0">i<span class="tip">Click the i on a row for the top date, '
            'bottom date, confirmation sessions, breakout date, volume multiple and stop/cancel level.</span></span>'
            '</th></tr></thead>')
    return (_BASE_TABLE_CSS + '<div class="mp-bt"><h4>Darvas boxes<small>automatic · newest first</small></h4>'
            f'<table>{head}<tbody>{"".join(rows)}</tbody></table>'
            '<p class="note"><b>Box top</b> = a high within 5% of the trailing 52-week high that was not exceeded '
            'for 3 sessions. <b>Box bottom / stop</b> = the lowest later low that held for 3 sessions. A close '
            'above the top ends the box; a close below the bottom cancels it. The <b>Darvas boxes</b> chip on the '
            'chart toggles only this overlay; <b>Base markers</b> stays independent.</p></div>')
# --- DARVAS BOX END ---


# --- VCP BOX START (rollback-safe details card) ---
def _vcp_table_html(records) -> str:
    """VCP box card: newest boxes first, using the same detector as the VCP scanner."""
    rows = []
    for record in records or []:
        box = str(record.get("Box", "") or "")
        if not box:
            continue
        facts = [str(x) for x in (record.get("_reason") or [])]
        lines = "".join(f'<span class="ln">{_esc(fact)}</span>' for fact in facts)
        info = f'<span class="i" tabindex="0">i<span class="tip wide"><b>Why {_esc(box)}?</b>{lines}</span></span>'
        rows.append(
            f'<tr><td data-l="Box">{_esc(box)}</td><td data-l="Left">{_esc(str(record.get("Left", "")))}</td>'
            f'<td data-l="Right">{_esc(str(record.get("Right", "")))}</td>'
            f'<td data-l="Pivot">{_esc(str(record.get("Pivot", "")))}</td>'
            f'<td data-l="Bottom">{_esc(str(record.get("Bottom", "")))}</td>'
            f'<td data-l="Depth">{_esc(str(record.get("Depth", "")))}</td>'
            f'<td data-l="Pullbacks">{_esc(str(record.get("Pullbacks", "")))}</td>'
            f'<td data-l="Breakout">{_esc(str(record.get("Breakout", "")))} · '
            f'{_esc(str(record.get("Volume", "")))}</td>'
            f'<td data-l="Status">{_esc(str(record.get("Status", "")))} {info}</td></tr>')
    if not rows:
        return ""
    head = ('<thead><tr><th>Box' + '<span class="i" tabindex="0">i<span class="tip">V1 is the newest '
            'VCP pullback detected by the same rule as the scanner. Up to six boxes from the last '
            '12 months are shown, newest first, each with a teal box on the chart.</span></span>' + '</th>'
            '<th>Left' + '<span class="i" tabindex="0">i<span class="tip">Left edge = the high where the final '
            'tightening pullback starts. That high is the VCP pivot.</span></span>' + '</th>'
            '<th>Right' + '<span class="i" tabindex="0">i<span class="tip">Right edge = the qualifying close above '
            'the pivot on at least 1.5× average volume, or the latest bar while the box is still building.</span></span>' + '</th>'
            '<th>Pivot</th><th>Bottom</th><th>Depth</th><th>Pullbacks</th>'
            '<th>Breakout' + '<span class="i" tabindex="0">i<span class="tip">Date and volume of the first close '
            'above the pivot after the final low. The chart marks it with a labelled arrow.</span></span>' + '</th>'
            '<th>Status' + '<span class="i" tabindex="0">i<span class="tip">Click the i on the row for the exact '
            'left, bottom, right and breakout numbers.</span></span>' + '</th></tr></thead>')
    return (_BASE_TABLE_CSS + '<div class="mp-bt"><h4>VCP pivot boxes<small>last 12 months · newest first</small></h4>'
            f'<table>{head}<tbody>{"".join(rows)}</tbody></table>'
            '<p class="note"><b>Left</b> = final pullback high / VCP pivot. <b>Bottom</b> = lowest low of that '
            'pullback. <b>Right</b> = breakout close or the latest bar while building. These boxes are separate '
            'from the broader <b>Base history</b> pivots and the <b>Darvas</b> tops. The <b>VCP pivot boxes</b> '
            'chip toggles only the teal boxes; Base markers and Darvas boxes stay independent.</p></div>')
# --- VCP BOX END ---


def _num(row, key, default=None):
    """Read a numeric field from a scan row, returning `default` for missing / NaN values."""
    try:
        value = float(row.get(key))
    except (TypeError, ValueError):
        return default
    return default if value != value else value


def _chart_info(symbol, row, bars, benchmark) -> dict:
    """Header details for the chart (symbol, price, RS, stage, sector, RS-line changes)."""
    latest = bars[-1]
    prior = bars[-2]["close"] if len(bars) > 1 else latest["close"]
    info = {"symbol": symbol, "company": "", "sector": "", "sectorBadge": "",
            "price": latest["close"], "change": (latest["close"] / prior - 1) * 100 if prior else 0.0,
            "asOf": latest["date"], "rs": None, "rsChange": 0, "stage": "", "adScore": None,
            "ttScore": None, "ttPass": False, "sectorStrength": None,
            "vcpPivot": None, "vcpContractions": "",
            "benchmark": {"^CRSLDX": "Nifty 500", "^NSEI": "Nifty 50"}.get(benchmark, "index")}
    if row is not None:
        company, sector = str(row.get("Company Name", "") or ""), str(row.get("Sector", "") or "")
        info["company"] = "" if company == "nan" else company
        info["sector"] = "" if sector == "nan" else sector
        rank, strength = _num(row, "Sector_Rank"), _num(row, "Sector_Strength")
        if rank is not None:
            info["sectorBadge"] = f"Sector #{int(rank)}"
        info["sectorStrength"] = None if strength is None else int(strength)
        rs, change = _num(row, "RS_Rating"), _num(row, "RS_Change", 0)
        info["rs"] = None if rs is None else int(rs)
        ad_sc = _num(row, "AD_Score")
        info["adScore"] = None if ad_sc is None else int(round(ad_sc))
        info["rsChange"] = int(change or 0)
        tt_score, tt_pass = _num(row, "TT_Score"), bool(row.get("TT_Pass", False))
        info["ttScore"] = None if tt_score is None else int(tt_score)
        info["ttPass"] = tt_pass
        stage = str(row.get("Stage", "") or "")
        info["stage"] = "" if stage == "nan" else stage
        vcp_flag = str(row.get("VCP", False)).strip().lower() in {"true", "1", "yes"}
        if vcp_flag:
            vcp_pivot = _num(row, "Pivot")
            info["vcpPivot"] = None if vcp_pivot is None else round(vcp_pivot, 2)
            contractions = str(row.get("VCP_Contractions", "") or "")
            info["vcpContractions"] = "" if contractions == "nan" else contractions
    series = [b["rs"] for b in bars]
    periods = []
    # Shortest first so the eye reads latest momentum → longer trend left to right.
    for label, lookback in (("Today", 1), ("5D", 5), ("15D", 15), ("1M", 21),
                            ("3M", 63), ("6M", 126), ("12M", 252)):
        old, now = series[max(0, len(series) - 1 - lookback)], series[-1]
        periods.append([label, (now / old - 1) * 100 if old and now else None])
    info["rsPeriods"] = periods
    # --- A/D RATING (est.) START (header fallback from already-loaded chart bars) ---
    if info.get("adScore") is None and len(bars) >= 25:
        try:
            import ad_rating as _ad_rating
            import pandas as _pd
            _b = _pd.DataFrame(bars)
            _s = _ad_rating.compute_ad_series(_b["close"], _b["high"], _b["low"], _b["volume"])
            _v = _s.iloc[-1]
            if _pd.notna(_v):
                info["adScore"] = int(round(float(_v)))
        except Exception:
            pass
    # --- A/D RATING (est.) END ---
    return info


def _prepare_chart_context(symbol: str) -> None:
    """Seed the in-dialog switcher from the table/list the ⓘ button was clicked in."""
    valid = result["Symbol"].dropna().astype(str)
    valid_set = set(valid)
    context = [s for s in st.session_state.get("_chart_context_symbols", []) if s in valid_set]
    if context:
        label = "Top 20" if _MP_VIEW == "list-top20" else selected_screen
    else:
        context = sorted(valid_set)
        label = "All rated stocks"
    if symbol not in context:  # defensive: never lose the clicked stock
        context = sorted(valid_set)
        label = "All rated stocks"
    st.session_state["_chart_context_symbols"] = context
    st.session_state["_chart_context_label"] = label
    st.session_state["_chart_view_symbol"] = symbol
    st.session_state["_chart_symbol_pick"] = symbol


def _chart_pick_changed() -> None:
    """Search box inside the chart dialog: redraw the same dialog for the picked stock."""
    picked = str(st.session_state.get("_chart_symbol_pick") or "").strip()
    if not picked:
        return
    st.session_state["_chart_view_symbol"] = picked
    context = st.session_state.get("_chart_context_symbols") or []
    if picked not in context:
        # The user jumped outside the originating list; walk all rated stocks from here.
        st.session_state["_chart_context_symbols"] = sorted(
            result["Symbol"].dropna().astype(str).unique())
        st.session_state["_chart_context_label"] = "All rated stocks"


def _chart_step(delta: int) -> None:
    """Previous / Next inside the chart dialog, following the originating list order."""
    symbol = str(st.session_state.get("_chart_view_symbol") or "")
    context = st.session_state.get("_chart_context_symbols") or []
    if symbol not in context:
        return
    index = context.index(symbol) + int(delta)
    if 0 <= index < len(context):
        symbol = context[index]
        st.session_state["_chart_view_symbol"] = symbol
        st.session_state["_chart_symbol_pick"] = symbol


def _chart_prev(context=None) -> None:
    _chart_step(-1)


def _chart_next(context=None) -> None:
    _chart_step(1)


def _toggle_watchlist_symbol(symbol: str) -> None:
    items, added = wl.toggle_symbol(symbol)
    st.session_state["watchlist_symbols"] = items
    st.session_state["_watchlist_toast"] = f"{'Added' if added else 'Removed'} {str(symbol).upper()} {'to' if added else 'from'} watchlist"


def _show_symbol_chart_dialog(symbol: str) -> None:
    # The dialog stays open while the user switches stocks, so prefer the live
    # session symbol over the argument captured when it first opened.
    symbol = str(st.session_state.get("_chart_view_symbol") or symbol).strip().upper()
    st.markdown(_DIALOG_CSS, unsafe_allow_html=True)   # compact toolbar and spacing for this dialog
    _wl_toast = st.session_state.pop("_watchlist_toast", None)
    if _wl_toast:
        st.toast(_wl_toast)

    # --- CHART STOCK SWITCHER START (presentation only) ---
    rated_symbols = sorted(result["Symbol"].dropna().astype(str).unique())
    names = dict(zip(result["Symbol"].astype(str),
                     result["Company Name"].fillna("").astype(str)))
    def _chart_option(sym: str) -> str:
        name = names.get(sym, "")
        return f"{sym} · {name}" if name and name.lower() != "nan" else sym
    if symbol not in rated_symbols:
        rated_symbols = sorted(rated_symbols + [symbol])
    rated_set = set(rated_symbols)
    if st.session_state.get("_chart_symbol_pick") not in rated_set:
        st.session_state["_chart_symbol_pick"] = symbol
    context = [s for s in (st.session_state.get("_chart_context_symbols") or [])
               if s in rated_set]
    if symbol not in context:
        context = rated_symbols
        st.session_state["_chart_context_symbols"] = context
        st.session_state["_chart_context_label"] = "All rated stocks"
    index = context.index(symbol)
    context_label = st.session_state.get("_chart_context_label") or "Rated stocks"
    # Top row controls removed from view; symbol+fundamentals moved into chart toolbar.
    # Keep selectbox/launcher + hidden prev/next in DOM so chart toolbar icons / keyboard can trigger them.
    st.markdown("""<style>
    /* Hidden launchers (symbol/fundamentals triggered by chart toolbar icons). No extra visible search header. */
    div.st-key-chart-toolbar:not(.mp-show){position:fixed!important;left:-99999px!important;top:0!important;width:520px!important;height:auto!important;overflow:hidden!important;opacity:0!important;pointer-events:auto!important;z-index:1!important;}
    div.st-key-chart-toolbar.mp-show{position:fixed!important;left:50%!important;top:72px!important;transform:translateX(-50%)!important;width:min(520px,92vw)!important;height:auto!important;overflow:visible!important;opacity:1!important;pointer-events:auto!important;margin:0 !important;padding:10px 12px !important;z-index:1000002!important;background:#fff!important;border:1px solid #d6deea!important;border-radius:12px!important;box-shadow:0 10px 28px rgba(15,23,42,.18)!important;}
    div.st-key-chart-toolbar.mp-show [data-testid="stSelectbox"]{max-width:none!important;}
    /* Hide nav/fund launchers in symbol picker popup (triggered by chart icons). */
    div.st-key-chart-toolbar.mp-show [class*="st-key-mpf_open_"]{display:none!important;}
    div.st-key-chart-toolbar div.st-key-chart-nav{display:none !important;}
    </style>""", unsafe_allow_html=True)
    with st.container(key="chart-toolbar"):
        st.selectbox("Switch stock", rated_symbols, key="_chart_symbol_pick",
                     format_func=_chart_option, label_visibility="collapsed",
                     placeholder="Search symbol/company...", on_change=_chart_pick_changed)
        fp.render_launcher(symbol, context="chart_dialog", inline=True)
        with st.container(key="chart-nav"):
            nav_cols = st.columns(2)
            with nav_cols[0]:
                st.button("< Prev", key="chart_prev", width="stretch",
                          disabled=(index == 0), on_click=_chart_prev, kwargs={"context": context})
            with nav_cols[1]:
                st.button("Next >", key="chart_next", width="stretch",
                          disabled=(index >= len(context) - 1), on_click=_chart_next, kwargs={"context": context})
    # compact searchable switcher above chart; nav/fundamentals triggered programmatically too
    # Bridge: chart iframe posts messages / keyboard nav triggers hidden prev-next buttons.
    components.html("""
    <script>
    (function(){
      const P = window.parent;
      function clickNav(which){
        try{
          const doc = P.document;
          const btns = [...doc.querySelectorAll('div.st-key-chart-nav button')];
          const wantPrev = which === 'prev';
          const btn = btns.find(b=>{
            const t=(b.innerText||b.getAttribute('aria-label')||'').replace(/[ \t\n\r]+/g,' ').trim().toLowerCase();
            return wantPrev ? (t.includes('prev') || t==='<' || t==='‹') : (t.includes('next') || t==='>' || t==='›');
          });
          if(btn){ btn.click(); return true; }
        }catch(e){}
        return false;
      }
      function focusSymbol(){
        try{
          const doc = P.document;
          const dialog = doc.querySelector('[data-testid="stDialog"]') || doc;
          const bar = doc.querySelector('div.st-key-chart-toolbar');
          if(bar){
            bar.classList.add('mp-show'); bar.classList.remove('mp-hidden');
            bar.style.cssText = 'position:fixed!important;left:50%!important;top:72px!important;transform:translateX(-50%)!important;width:min(520px,92vw)!important;height:auto!important;overflow:visible!important;opacity:1!important;pointer-events:auto!important;margin:0!important;padding:10px 12px!important;z-index:1000002!important;background:#fff!important;border:1px solid #d6deea!important;border-radius:12px!important;box-shadow:0 10px 28px rgba(15,23,42,.18)!important;display:block!important;';
          }
          // Find the Switch stock combobox specifically
          const combo = (bar && bar.querySelector('input[role="combobox"]'))
            || dialog.querySelector('[aria-label="Switch stock"] input[role="combobox"]')
            || [...dialog.querySelectorAll('input[role="combobox"]')].find(i=> (i.getAttribute('aria-label')||'').toLowerCase().includes('switch stock'))
            || dialog.querySelector('input[role="combobox"]');
          // Find the Open button associated with switch stock (inside same toolbar/dialog area)
          const scope = (bar && bar.contains(combo)) ? bar : (combo ? combo.closest('[data-testid="stSelectbox"]')?.parentElement || dialog : dialog);
          const openBtn = [...(scope||dialog).querySelectorAll('button')].find(b=>{
            const t=(b.getAttribute('aria-label')||b.innerText||'').replace(/[ \t\n\r]+/g,' ').trim().toLowerCase();
            if(t !== 'open') return false;
            const r=b.getBoundingClientRect();
            return r.width>0 && r.height>0;
          }) || [...dialog.querySelectorAll('button')].find(b=>{
            const t=(b.getAttribute('aria-label')||b.innerText||'').replace(/[ \t\n\r]+/g,' ').trim().toLowerCase();
            return t==='open' && b.getBoundingClientRect().width>0;
          });
          if(openBtn){ realClick(openBtn); setTimeout(()=>{ try{ if(combo){ combo.focus(); combo.click(); } }catch(e){} }, 120); return true; }
          if(combo){ realClick(combo); combo.focus(); combo.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowDown',bubbles:true})); return true; }
          return false;
        }catch(e){ return false; }
      }
      P.__mpChartBridgeVersion = 5;
      function clickFundamental(){
        try{
          const doc = P.document;
          const dialog = doc.querySelector('[data-testid="stDialog"]') || doc;
          // Click visible Fundamentals button in chart dialog
          const btns = [...dialog.querySelectorAll('button')].filter(b=>{
            const t=(b.innerText||b.getAttribute('aria-label')||b.title||'').replace(/[ \t\n\r]+/g,' ').trim().toLowerCase();
            if(!t.includes('fundamental')) return false;
            if(b.closest('div.st-key-chart-nav')) return false;
            const r=b.getBoundingClientRect();
            return r.width>0 && r.height>0;
          });
          // prefer explicit "Fundamentals" text button
          const btn = btns.find(b=>((b.innerText||b.getAttribute('aria-label')||'').replace(/[ \t\n\r]+/g,' ').trim().toLowerCase())==='fundamentals') || btns[0];
          if(btn){ return realClick(btn); }
          // fallback: click fundamentals launcher even if hidden offscreen
          const any = [...dialog.querySelectorAll('button')].find(b=>{
            const t=(b.innerText||b.getAttribute('aria-label')||b.title||'').replace(/[ \t\n\r]+/g,' ').trim().toLowerCase();
            return t.includes('fundamental') && !b.closest('div.st-key-chart-nav');
          });
          if(any){ try{ any.click(); }catch(e){} return true; }
        }catch(e){}
        return false;
      }
      // Expose direct-call hooks for chart iframe (same-origin).
      P.__mpChartFocusSymbol = focusSymbol;
      P.__mpChartOpenFundamentals = clickFundamental;
      P.__mpChartNav = clickNav;
      // Always (re)bind latest handlers so old bridge versions don't block fixes.
      if (P.__mpChartBridgeHandler) P.removeEventListener('message', P.__mpChartBridgeHandler);
      P.__mpChartBridgeHandler = (ev)=>{
        const d = ev && ev.data || {};
        if(d.type !== 'mpChartAction') return;
        if(d.action === 'prev') clickNav('prev');
        if(d.action === 'next') clickNav('next');
        if(d.action === 'symbol') focusSymbol();
        if(d.action === 'fundamentals') clickFundamental();
      };
      P.addEventListener('message', P.__mpChartBridgeHandler);
      // keep toolbar hidden by default (only shown when symbol icon asks)
      try{
        const bar=P.document.querySelector('div.st-key-chart-toolbar');
        if(bar && !bar.classList.contains('mp-show')) {
          bar.classList.add('mp-hidden');
          bar.style.position='fixed'; bar.style.left='-99999px'; bar.style.top='0'; bar.style.width='1px'; bar.style.height='1px'; bar.style.opacity='0'; bar.style.overflow='hidden'; bar.style.pointerEvents='auto';
        }
      }catch(e){}
      if (!P.__mpChartBridgeKeyInstalled) {
        P.__mpChartBridgeKeyInstalled = true;
        P.document.addEventListener('keydown', (e)=>{
          if(e.altKey || e.ctrlKey || e.metaKey) return;
          const tag=((e.target&&e.target.tagName)||'').toLowerCase();
          if(tag==='input' || tag==='textarea' || tag==='select' || (e.target&&e.target.isContentEditable)) return;
          const hasDialog = !!P.document.querySelector('div.st-key-chart-toolbar');
          if(!hasDialog) return;
          if(e.key==='ArrowLeft') { e.preventDefault(); clickNav('prev'); }
          if(e.key==='ArrowRight') { e.preventDefault(); clickNav('next'); }
        }, true);
      }
    })();
    </script>
    """, height=0)
    # --- CHART STOCK SWITCHER END ---

    period = "5y"  # fetched once; D/W/M and the range buttons work in the browser
    try:
        with st.spinner(f"Loading chart for {symbol}…"):
            payload = _cached_chart_payload(symbol, period)
    except Exception as exc:
        st.error(f"Could not load chart history: {exc}")
        if not _DIALOG_HAS_DISMISS and st.button("Close", key=f"close_chart_error_{symbol}"):
            _clear_chart_request()
            st.rerun()
        return
    bars = payload["bars"]
    if not bars:
        st.info("No daily history is available for this symbol.")
        return
    row_match = result[result["Symbol"].astype(str) == symbol]
    row = row_match.iloc[0] if not row_match.empty else None
    info = _chart_info(symbol, row, bars, payload["benchmark"])
    # --- VCP BOX START (header fallback for older saved scans) ---
    vcp_records = payload.get("vcp_history", [])
    if vcp_records and info.get("vcpPivot") is None:
        info["vcpPivot"] = round(float(vcp_records[0].get("_pivot", 0) or 0), 2) or None
        info["vcpContractions"] = str(vcp_records[0].get("_pullbacks", "") or "")
    # --- VCP BOX END ---
    # --- FUNDAMENTALS PANEL START (rollback-safe) ---
    company_name = str(row.get("Company Name", "")) if row is not None else ""
    # --- FUNDAMENTALS PANEL END ---
    as_of = datetime.strptime(payload["dates"][-1], "%Y-%m-%d").date()
    footer = (f"Chart and indicators: end-of-day data as of {_day_label(as_of)} · NSE / Yahoo Finance · "
              "may contain errors · research and education only")

    chart_slot = st.container()   # filled below the auto-detected base table
    table_html = _base_table_html(payload["base_history"], vcp_pivot=info.get("vcpPivot"),
                                  vcp_contractions=info.get("vcpContractions", ""))
    if table_html:
        st.markdown(table_html, unsafe_allow_html=True)
    else:
        st.info("No completed or forming bases matching the rolling history rule were found.")
    # --- VCP BOX START (rollback-safe details) ---
    vcp_table = _vcp_table_html(vcp_records)
    if vcp_table:
        st.markdown(vcp_table, unsafe_allow_html=True)
    else:
        st.info("No VCP pivot box was found in the last 12 months of daily history.")
    # --- VCP BOX END ---
    # --- DARVAS BOX START (rollback-safe details) ---
    darvas_table = _darvas_table_html(payload.get("darvas_history", []))
    if darvas_table:
        st.markdown(darvas_table, unsafe_allow_html=True)
    else:
        st.info("No confirmed Darvas boxes in the recent daily history.")
    # --- DARVAS BOX END ---

    # Charts are fully automatic: only the scanner's detected bases are drawn.
    with chart_slot:
        ui.chart_explorer(bars, symbol, "", "", 0.0,
                          payload["base_history"], visible_window="1Y", info=info, footer=footer,
                          # --- VCP BOX START (rollback-safe chart overlay) ---
                          vcp_history=vcp_records,
                          # --- VCP BOX END ---
                          # --- DARVAS BOX START (rollback-safe chart overlay) ---
                          darvas_history=payload.get("darvas_history", [])
                          # --- DARVAS BOX END ---
                          )
    # --- FUNDAMENTALS PANEL START (rollback-safe) ---
    fp.render_if_requested(symbol, company_name)
    # --- FUNDAMENTALS PANEL END ---
    if not _DIALOG_HAS_DISMISS and st.button("Close chart", key=f"close_chart_dialog_{symbol}"):
        _clear_chart_request()
        st.rerun()


def show_symbol_chart_dialog(symbol: str) -> None:
    """Open the chart dialog; the in-dialog search/Prev/Next then redraw it for other stocks."""
    global _DIALOG_HAS_DISMISS
    title = "Stock chart"
    try:
        decorator = st.dialog(title, width="large", on_dismiss=_clear_chart_request)
        _DIALOG_HAS_DISMISS = True
    except TypeError:  # older Streamlit without on_dismiss: the dialog shows its own Close button
        decorator = st.dialog(title, width="large")
        _DIALOG_HAS_DISMISS = False
    decorator(_show_symbol_chart_dialog)(symbol)


# --- MF INFLOW PANEL START (rollback-safe popup) ---
def _clear_mf_detail_request():
    st.session_state.pop("_mf_detail_symbol", None)


def _show_mf_detail_dialog(symbol):
    """Fund-wise 3-month Trendlyne MF shareholding table for one stock."""
    detail = mf.load_holdings_detail(symbol)
    if not detail:
        st.warning(f"Fund-level shareholding data for {symbol} is not available yet. "
                   "Run the GitHub Action 'MF holdings 3M' to refresh the saved tables.")
        if st.button("Close", key="mf_detail_close_missing"):
            _clear_mf_detail_request()
            st.rerun()
        return

    months = list(detail.get("months") or ["M1", "M2", "M3"])[:3]
    funds, total = mf.holdings_detail_frame(detail)
    meta = str(detail.get("meta") or "").strip()
    link = str(detail.get("url") or "").strip()

    if meta:
        st.caption(meta)
    if link:
        st.markdown(f"[Open this table on Trendlyne ↗]({link})")

    if total and len(total) >= 4:
        cols = st.columns(3)
        for idx, month in enumerate(months[:3]):
            value = total[3 + idx * 2] if 3 + idx * 2 < len(total) else "-"
            with cols[idx]:
                st.metric(f"{month} total MF shares", value)

    if funds is not None and not funds.empty:
        numeric_cols = [c for c in funds.columns if c.endswith(("Shares Held", "Month Change"))]
        cfg = {c: st.column_config.NumberColumn(format="%,d") for c in numeric_cols}
        if "AUM (Cr)" in funds.columns:
            cfg["AUM (Cr)"] = st.column_config.NumberColumn(format="%.2f")
        st.dataframe(funds, use_container_width=True, hide_index=True, height=520,
                     column_config=cfg)
        st.caption(f"{len(funds)} mutual funds · {', '.join(months)} · Source: Trendlyne monthly MF shareholding")
        st.download_button("⬇️ Download fund table CSV", funds.to_csv(index=False).encode("utf-8"),
                           file_name=f"mf_holdings_{symbol}_{months[0]}.csv", mime="text/csv",
                           key=f"mf_detail_dl_{symbol}")
    else:
        st.info("No fund-level rows were published for this stock.")

    if st.button("Close", key="mf_detail_close"):
        _clear_mf_detail_request()
        st.rerun()


def show_mf_detail_dialog(symbol):
    try:
        decorator = st.dialog(f"{symbol} · MF shareholding", width="large",
                              on_dismiss=_clear_mf_detail_request)
    except TypeError:
        decorator = st.dialog(f"{symbol} · MF shareholding", width="large")
    decorator(_show_mf_detail_dialog)(symbol)
# --- MF INFLOW PANEL END ---


SCREEN_TABS = {
    "Top Picks": "top",
    "Momentum Leader": "momentum",
    "Trend Template": "trend",
    "VCP Setup": "vcp",
    # --- DARVAS BOX START (rollback-safe screen) ---
    "Darvas Box": "darvas",
    # --- DARVAS BOX END ---
    "Entry Candidates": "entry",
    "Volume Breakout": "breakouts",
    "Pocket Pivot": "pocket",
    "Stage 1 Bases": "bases",
    "RS Blue Dot": "blue_dot",
    # --- WATCHLIST START (rollback-safe screen) ---
    "Watchlist": "watchlist",
    # --- WATCHLIST END ---
    # --- MASTER LIST START (rollback-safe) ---
    "Master List": "master",
    # --- MASTER LIST END ---
    # --- MF INFLOW PANEL START (rollback-safe) ---
    "MF Inflow": "mf_inflow",
    # --- MF INFLOW PANEL END ---
    # --- WEEKLY SHORTLIST START (rollback-safe screen) ---
    "Weekly Shortlist": "weekly",
    # --- WEEKLY SHORTLIST END ---
    # --- MONTHLY SHORTLIST START (rollback-safe screen) ---
    "Monthly Shortlist": "monthly",
    # --- MONTHLY SHORTLIST END ---
    # --- MODEL PORTFOLIO START (rollback-safe screen) ---
    "Monthly Model Portfolio": "portfolio",
    # --- MODEL PORTFOLIO END ---
    # --- MOMENTUM PORTFOLIO START (rollback-safe screen) ---
    "Momentum Portfolio": "mport",
    # --- MOMENTUM PORTFOLIO END ---
    # --- QUANT MOMENTUM PANEL START (rollback-safe screen) ---
    "Quant Momentum": "quant",
    # --- QUANT MOMENTUM PANEL END ---
    "Breadth & Sectors": "market",
    "All Stocks": "all",
    "How to Use This Scanner": "guide",
}
SCREEN_DESCRIPTIONS = {
    "top": "A focused shortlist of high-RS stocks passing the trend and RS-line checks.",
    "momentum": "A staged shortlist near a possible breakout, with explicit market, trend, base, RS and chart-review checks.",
    "trend": "Stocks meeting all eight Minervini Trend Template conditions.",
    "vcp": "Tightening bases with quieter volume and price near a possible pivot.",
    # --- DARVAS BOX START (rollback-safe screen) ---
    "darvas": "Automatic Darvas boxes: a high near the 52-week high holds as the top, the lowest later low that holds becomes the stop, and a close above the top ends the box.",
    # --- DARVAS BOX END ---
    "entry": "Quality leaders at a usable entry point, scored on trend, sector, timing and risk.",
    "breakouts": "Recent price breakouts supported by elevated volume.",
    "pocket": "Pocket pivots: an up day whose volume exceeds the largest down-day volume of the prior 10 sessions, near or reclaiming the 10/50-day average.",
    "bases": "Early sideways bases around a flat long-term moving average.",
    "blue_dot": "Stocks whose relative-strength line leads price to a 52-week high.",
    # --- WATCHLIST START (rollback-safe screen) ---
    "watchlist": "Your saved stocks (local watchlist.json). Add/remove from chart or this screen; survives app restart/logout on this machine.",
    # --- WATCHLIST END ---
    # --- MASTER LIST START (rollback-safe) ---
    "master": "One deduplicated list of every stock found by the other screens, with a weighted Confluence Score and A/B/C tier.",
    # --- MASTER LIST END ---
    # --- MF INFLOW PANEL START (rollback-safe) ---
    "mf_inflow": "Full stock universe + 3-month MF shareholdings, MF Strength (0-100) and MF Month Chg %.",
    # --- MF INFLOW PANEL END ---
    # --- WEEKLY SHORTLIST START (rollback-safe screen) ---
    "weekly": "Sunday 5 PM snapshot of the top 20 names from all 11 scanner filters, with price gain since selection and added / removed changes.",
    # --- WEEKLY SHORTLIST END ---
    # --- MONTHLY SHORTLIST START (rollback-safe screen) ---
    "monthly": "First-of-month 5 PM snapshot of the top 20 names from all 11 scanner filters, with price gain since selection and added / removed changes.",
    # --- MONTHLY SHORTLIST END ---
    # --- MODEL PORTFOLIO START (rollback-safe screen) ---
    "portfolio": "A paper 20-stock equal-weight portfolio rebalanced from the Monthly Shortlist, with holdings, trade log and monthly NAV history.",
    # --- MODEL PORTFOLIO END ---
    # --- MOMENTUM PORTFOLIO START (rollback-safe screen) ---
    "mport": "A separate paper momentum portfolio: 20 equal-weight names from a top-40 rank buffer, ranked by risk-adjusted 6-1 / 12-1 momentum and rebalanced on the first trading day of each month.",
    # --- MOMENTUM PORTFOLIO END ---
    # --- QUANT MOMENTUM PANEL START (rollback-safe screen) ---
    "quant": "Book-style Quantitative Momentum: 12-1 return, top momentum decile, then the smoothest FIP half (max 50 names).",
    # --- QUANT MOMENTUM PANEL END ---
    "market": "Market participation, group strength, and the new rotation map.",
    "chart": "Search a stock and inspect daily candles, volume, moving averages, auto-detected bases and optional drawing tools.",
    "all": "The full rated universe, with the current Filters applied.",
    "guide": "Definitions and a practical workflow for reading scanner results.",
}
def _keep_screen_tab():
    """A tab cannot be switched off: clicking the active tab again keeps it selected."""
    if st.session_state.get("screen_tab") is None:
        st.session_state["screen_tab"] = st.session_state.get("_last_screen_tab", "Top Picks")


_drill_screen = MP_VIEW_SCREENS.get(_MP_VIEW)
if _drill_screen:
    # Reuse the existing screen branch so the real table, columns, sorting and
    # data behaviour are untouched; only the dashboard chrome is hidden.
    selected_screen = _drill_screen
    st.session_state["screen_tab"] = _drill_screen
    st.session_state["_last_screen_tab"] = _drill_screen
else:
    with slot_tabs:
        with st.container(key="screen-tabs"):
            tab_args = dict(key="screen_tab", label_visibility="collapsed", on_change=_keep_screen_tab)
            try:
                picked_tab = st.segmented_control("Screens", list(SCREEN_TABS), required=True, **tab_args)
            except TypeError:  # older Streamlit: no `required`; the callback above keeps one tab selected
                picked_tab = st.segmented_control("Screens", list(SCREEN_TABS), **tab_args)
    selected_screen = picked_tab or st.session_state.get("_last_screen_tab", "Top Picks")
    if selected_screen not in SCREEN_TABS:  # e.g. a session that still remembers the removed tab
        selected_screen = "Top Picks"
    st.session_state["_last_screen_tab"] = selected_screen
active_screen = SCREEN_TABS[selected_screen]

if active_screen != "chart":
    # Chart candles and derived bases are discarded when the user leaves this view.
    st.session_state.pop("chart_explorer_data", None)
view_title_slot = v_title.empty()


def _set_view_note(note: str = "", count=None, count_text=None, title=None, desc=None) -> None:
    """Title row: view name + result count + description, plus an (i) with the full rules."""
    badge = ""
    if count is not None:
        label = count_text or f"{count} stocks currently match"
        badge = f'<span class="cnt">({label})</span>'
    heading = title or selected_screen
    description = SCREEN_DESCRIPTIONS[active_screen] if desc is None else desc
    info = ""
    if note:
        paragraphs = note if isinstance(note, (list, tuple)) else [note]
        body = "".join(f'<span class="ln">{p}</span>' for p in paragraphs)
        found = f'<span class="ln"><b>{count}</b> stocks currently match.</span>' if count is not None else ""
        info = (f'<span class="i" tabindex="0">i<span class="tip"><span class="th">{heading} · how it works</span>'
                f'{body}{found}</span></span>')
    view_title_slot.markdown(
        f'<div class="viewhead"><b>{heading}</b>{badge}'
        f'<span class="vd">{description}</span>{info}</div>',
        unsafe_allow_html=True)


_set_view_note()


def _render_top20_view():
    """Top 20 ranked list: reuses the stored weekly/monthly shortlists as-is."""
    refresh_token = st.session_state.get("data_refresh_token", "initial")
    mode = st.segmented_control(
        "Top 20 list", ["Monthly", "Weekly"], default="Monthly",
        key="mp_top20_mode", label_visibility="collapsed",
    ) or "Monthly"
    loader = load_monthly_shortlist if mode == "Monthly" else load_weekly_shortlist
    try:
        data = loader(refresh_token)
    except Exception as error:
        st.warning(f"Could not load the Top 20 list ({error}). Run the shortlist workflow once.")
        data = {"snapshots": []}
    snapshots = [s for s in data.get("snapshots", []) if str(s.get("date", ""))[:10]]
    if not snapshots:
        _set_view_note("No ranked snapshot is stored yet.",
                       title="Top 20", desc="Weekly & monthly shortlist · 20 names")
        st.info(f"No {mode.lower()} Top 20 snapshot yet. Run **Actions → "
                f"{'Monthly' if mode == 'Monthly' else 'Weekly'} shortlist → Run workflow** once.")
        return
    dates = [str(s["date"])[:10] for s in snapshots]
    chosen = st.selectbox(
        "Top 20 list", dates, index=0,
        format_func=_day_label,
        key=f"mp_top20_date_{mode}",
    )
    snap = snapshots[dates.index(chosen)]
    rows = snap.get("rows", [])
    if not rows:
        st.info("This snapshot has no names.")
        return
    frame = pd.DataFrame(rows)
    _set_view_note(
        f"<b>{mode} Top 20</b> ranked from the {_day_label(snap.get('scan_date', as_of.date()))} scan, "
        f"priced at the {_day_label(snap.get('price_date') or snap.get('scan_date', as_of.date()))} day-end close. "
        "This is the stored ranked shortlist; it is not a new calculation.",
        count=len(frame), title="Top 20", desc="Weekly & monthly shortlist · 20 names",
    )
    defaults = ["Symbol", "Confluence_Score", "Tier", "Filter_Count", "In_Filters",
                "RS_Rating", "AD_Score", "TT_Score", "Close", "Selection_Date", "Sector", "Company Name"]
    defaults = [c for c in defaults if c in frame.columns]
    visible = choose_table_columns(frame, defaults, "mp_top20")
    if visible:
        ui.table(frame, visible, ("Confluence_Score", -1), font, density,
                 search_keys=["Symbol", "Company Name"], market_context=market_context,
                 titles={"Confluence_Score": "Confluence", "Filter_Count": "# filters",
                         "In_Filters": "In filters"})
    else:
        st.info("Select at least one column to display this table.")


def _render_settings_view(key: str):
    """Read-only settings summary. The live controls stay in the existing sidebar."""
    meta = {
        "settings-universe": ("Universe & liquidity", "The pond you fish in, before any scan rule is applied."),
        "settings-rating": ("Rating & momentum", "Relative strength, trend and the momentum window."),
        "settings-sector": ("Sector & search", "Narrow by group, then jump straight to a stock."),
        "settings-data": ("Data status & reset", "Know how fresh the numbers are, then start clean."),
        "settings-appearance": ("Custom screens & Appearance", "Your saved ideas, theme, density and type."),
    }
    title, desc = meta.get(key, ("Settings", "Filters and presentation."))
    _set_view_note(desc, title=title, desc=desc)

    if key == "settings-universe":
        rows = [
            ("Universe", "Nifty Total Market"),
            ("Liquid stocks only", "On" if liquid_only else "Off"),
            ("Market cap above", f"₹{min_cap:,} crore" if cap_ok else "Unavailable"),
            ("Include unknown cap", "On" if incl_unknown else "Off"),
            ("Rated stocks", f"{len(result)} of {n_universe}"),
            ("Liquid stocks", f"{n_liquid}"),
        ]
    elif key == "settings-rating":
        rows = [
            ("Minimum RS Rating", min_rs),
            ("RS for Top Picks", pref_rs),
            ("RSI above (Top Picks)", rsi_min),
            ("Momentum window", "12 months, skipping the latest month"),
            ("Market gate", "Passed" if market_context.get("market_state") == "Risk-on" else market_context.get("market_state", "—")),
        ]
    elif key == "settings-sector":
        rows = [
            ("Sector filter", ", ".join(pick_sector) if pick_sector else "All sectors"),
            ("Search text", q.strip() if q.strip() else "—"),
            ("Sectors available", len(result["Sector"].dropna().unique()) if "Sector" in result else 0),
            ("Rows after filters", len(df)),
        ]
    elif key == "settings-data":
        rows = [
            ("Prices as of", _day_label(as_of)),
            ("Last updated", _day_label(fetched_at) + f", {fetched_at:%H:%M} IST"),
            ("Data mode", "Saved daily scan" if mode == "saved" else "Live calculation"),
            ("Coverage", f"{len(result)} of {n_universe} stocks rated"),
            ("Liquid universe", f"{n_liquid} stocks"),
            ("Age", f"{age_days} day{'s' if age_days != 1 else ''}"),
        ]
    else:
        rows = [
            ("Theme", ui.active_theme().title()),
            ("Table density", density),
            ("Font", font),
            ("Custom screens", f"{len(st.session_state.get('custom_screen_metrics', []))} metrics selected"),
            ("Saved tables", "Column choices are kept for this session"),
        ]

    row_html = "".join(
        f'<div class="mp-set-row"><span>{_esc(str(label))}</span><b>{_esc(str(value))}</b></div>'
        for label, value in rows
    )
    st.markdown(
        f'<div class="mp-set-grid"><div class="mp-set-card">'
        f'<div class="mp-set-title">{_esc(title)}</div>'
        f'<div class="mp-set-sub">{_esc(desc)}</div>{row_html}</div></div>',
        unsafe_allow_html=True,
    )
    if key == "settings-data":
        c_reset, c_reload = st.columns(2)
        with c_reset:
            st.button("🧹 Reset filters", use_container_width=True, key="mp_set_reset",
                      on_click=reset_filters)
        with c_reload:
            if st.button("🔄 Reload data", use_container_width=True, key="mp_set_reload"):
                reload_latest_data()
    st.caption("These values come from the sidebar filters and update automatically. "
               "Open the sidebar to change them; calculations and data are untouched.")


# --- MF INFLOW PANEL START (rollback-safe popup trigger) ---
requested_mf_detail = st.session_state.get("_mf_detail_symbol")
if requested_mf_detail:
    show_mf_detail_dialog(str(requested_mf_detail))
# --- MF INFLOW PANEL END ---
requested_chart_symbol = st.session_state.get("_symbol_chart_request")
if requested_chart_symbol:
    valid_symbols = set(result["Symbol"].dropna().astype(str))
    requested_symbol = str(requested_chart_symbol).strip().upper()
    if requested_symbol in valid_symbols:
        # A fresh ⓘ click (re)seeds the list the chart should step through.
        if st.session_state.get("_chart_last_request") != requested_symbol:
            st.session_state["_chart_last_request"] = requested_symbol
            _prepare_chart_context(requested_symbol)
        show_symbol_chart_dialog(st.session_state.get("_chart_view_symbol") or requested_symbol)
    else:
        st.warning("That symbol is not in the current scanner universe.")

if _MP_VIEW == "list-top20":
    _render_top20_view()
elif _MP_VIEW.startswith("settings-"):
    _render_settings_view(_MP_VIEW)
elif active_screen == "top":
    show(top, "top_picks", f"Passes all 8 Trend Template conditions, <b>RS ≥ {pref_rs}</b>, RS line within 5% "
                           f"of its 52-week high and <b>RSI &gt; {rsi_min}</b>.")
elif active_screen == "momentum":
    _set_view_note([
        "A rule-based shortlist for chart review. It does not confirm a breakout or issue a trade signal.",
        "<b>1. Market gate:</b> the scan benchmark (Nifty 500; Nifty 50 fallback) closes above its 10-day and 20-day "
        "averages. This is an end-of-day check. If either fails, the candidate list is paused.",
        "<b>2. Near the high:</b> within 25% of the 52-week closing high.",
        "<b>3. Above the 50-day average:</b> price is at or above its 50-day SMA.",
        "<b>4. Base:</b> detected base depth is 20% or less, and price is 0–10% below its pivot.",
        "<b>5. RS line:</b> within 5% of its 52-week high.",
        "<b>Review the chart before keeping a name:</b> check for a first leg of roughly 40% or more, with stronger up "
        "candles, above-average volume and little hesitation; a tight base that holds the 10- and 20-day averages "
        "without a large down day or heavy-volume rejection; and smooth, constructive price action. These "
        "chart-quality checks are not calculated by this screen. The breakout is the final live check.",
    ], len(momentum_candidates) if momentum_ready and momentum_market_ok else None)
    if not momentum_ready:
        st.warning("This deployment’s saved scan does not include the market trend gate yet. Push the code, then run **Daily scan** once to regenerate data.")
    else:
        market10 = bool(result["Market_Above_10SMA"].fillna(False).astype(bool).all())
        market20 = bool(result["Market_Above_20SMA"].fillna(False).astype(bool).all())
        if market10 and market20:
            st.success("Market gate passed: the scan benchmark is above both its 10-day and 20-day averages.")
        else:
            st.warning("Market gate failed: the scan benchmark is below its 10-day or 20-day average. New candidates are paused.")
        if momentum_market_ok:
            defaults = ["Symbol", "RS_Rating", "Pct_To_Pivot", "Pct_From_52W_High",
                        "Pct_Above_50SMA", "Base_Depth_%", "Chg_1D_%", "RS_Line_New_High",
                        "RS_Line_Near_High", "Up_Down_Vol_Ratio_20D", "Sector"]
            visible = choose_table_columns(momentum_candidates, defaults, "momentum_candidates")
            if visible:
                ui.table(momentum_candidates, visible, ("Pct_To_Pivot", 1), font, density,
                         search_keys=["Symbol", "Company Name"], market_context=market_context)
            else:
                st.info("Select at least one column to display this table.")
            if not momentum_candidates.empty:
                st.download_button(
                    "⬇️ Download CSV", momentum_candidates.to_csv(index=False).encode("utf-8"),
                    file_name=f"marketpulse_momentum_candidates_{as_of.date()}.csv",
                    mime="text/csv", key="dl_momentum_candidates",
                )
        elif momentum_market_ok is False:
            st.info("No candidates are shown while the market gate is below either moving average.")
elif active_screen == "chart":
    st.markdown("### 📈 Chart Explorer")
    st.caption("On-demand daily chart for research. History is held temporarily in this browser session and is not saved to project files.")
    choices = (result[["Symbol", "Company Name"]].dropna(subset=["Symbol"])
               .drop_duplicates("Symbol").sort_values("Symbol"))
    names = dict(zip(choices["Symbol"].astype(str), choices["Company Name"].fillna("").astype(str)))
    with st.form("chart_explorer_load"):
        c1, c2, c3 = st.columns([1.2, .7, .65])
        with c1:
            chart_symbol = st.selectbox(
                "Search NSE symbol or company", choices["Symbol"].astype(str).tolist(),
                format_func=lambda s: f"{s} · {names.get(s, '')}".strip(" ·"),
                key="chart_explorer_symbol",
            )
        with c2:
            chart_period = st.selectbox("History", ["1y", "2y", "5y"], index=1, key="chart_explorer_period")
        with c3:
            load_chart = st.form_submit_button("Load chart", type="primary", use_container_width=True)
    if load_chart:
        try:
            with st.spinner(f"Fetching {chart_period} of daily history for {chart_symbol}…"):
                history = load_chart_history(chart_symbol, chart_period)
            relative = history["Close"] / history["Benchmark_Close"].replace(0, np.nan)
            relative = relative / relative.dropna().iloc[0] * 100 if relative.notna().any() else relative
            base_history = chart_base_history(history)
            # --- VCP BOX START (rollback-safe chart payload) ---
            vcp_history = chart_vcp_history(history)
            # --- VCP BOX END ---
            # --- DARVAS BOX START (rollback-safe chart payload) ---
            darvas_history = chart_darvas_history(history)
            # --- DARVAS BOX END ---
            st.session_state["chart_explorer_data"] = {
                "symbol": chart_symbol, "period": chart_period,
                "benchmark": history.attrs.get("benchmark", "Unavailable"),
                "bars": [{
                    "date": day.strftime("%Y-%m-%d"),
                    "timestamp": int(pd.Timestamp(day).tz_localize(IST).timestamp() * 1000),
                    "open": float(row.Open), "high": float(row.High), "low": float(row.Low),
                    "close": float(row.Close), "volume": int(row.Volume) if pd.notna(row.Volume) else 0,
                    "rs": float(relative.loc[day]) if pd.notna(relative.loc[day]) else None,
                } for day, row in history.iterrows()],
                "dates": [day.strftime("%Y-%m-%d") for day in history.index],
                "base_history": base_history.to_dict("records"),
                # --- VCP BOX START (rollback-safe chart payload) ---
                "vcp_history": vcp_history.to_dict("records"),
                # --- VCP BOX END ---
                # --- DARVAS BOX START (rollback-safe chart payload) ---
                "darvas_history": darvas_history.to_dict("records"),
                # --- DARVAS BOX END ---
            }
        except Exception as exc:
            st.error(f"Could not load chart history: {exc}")
    loaded = st.session_state.get("chart_explorer_data")
    if loaded and loaded["symbol"] == chart_symbol and loaded["period"] == chart_period and loaded["bars"]:
        last_day = datetime.strptime(loaded["dates"][-1], "%Y-%m-%d").date()
        stock_row = result[result["Symbol"].astype(str) == chart_symbol]
        stock_row = stock_row.iloc[0] if not stock_row.empty else None
        info = _chart_info(chart_symbol, stock_row, loaded["bars"], loaded["benchmark"])
        # --- VCP BOX START (header fallback for older saved scans) ---
        vcp_records = loaded.get("vcp_history", [])
        if vcp_records and info.get("vcpPivot") is None:
            info["vcpPivot"] = round(float(vcp_records[0].get("_pivot", 0) or 0), 2) or None
            info["vcpContractions"] = str(vcp_records[0].get("_pullbacks", "") or "")
        # --- VCP BOX END ---
        visible_window = "1Y"  # default visible window 1Y; the chart has its own range buttons
        # --- FUNDAMENTALS PANEL START (rollback-safe) ---
        fp.render_launcher(chart_symbol, context="chart_explorer")
        # --- FUNDAMENTALS PANEL END ---
        # RS Rating + RS-line changes live in the chart header, so both chart views match.
        ui.chart_explorer(loaded["bars"], chart_symbol, "", "", 0.0,
                          loaded.get("base_history", []), visible_window=visible_window, info=info,
                          # --- VCP BOX START (rollback-safe chart overlay) ---
                          vcp_history=vcp_records,
                          # --- VCP BOX END ---
                          # --- DARVAS BOX START (rollback-safe chart overlay) ---
                          darvas_history=loaded.get("darvas_history", [])
                          # --- DARVAS BOX END ---
                          )
        # --- FUNDAMENTALS PANEL START (rollback-safe) ---
        fp.render_if_requested(chart_symbol, str(names.get(chart_symbol, "") or ""))
        # --- FUNDAMENTALS PANEL END ---
        page_table = _base_table_html(loaded.get("base_history", []), vcp_pivot=info.get("vcpPivot"),
                                      vcp_contractions=info.get("vcpContractions", ""))
        if page_table:
            st.markdown(page_table, unsafe_allow_html=True)
        else:
            st.info("No completed or forming bases matching the rolling history rule were found in this chart data.")
        # --- VCP BOX START (rollback-safe details) ---
        vcp_page = _vcp_table_html(vcp_records)
        if vcp_page:
            st.markdown(vcp_page, unsafe_allow_html=True)
        else:
            st.info("No VCP pivot box was found in the last 12 months of this chart data.")
        # --- VCP BOX END ---
        # --- DARVAS BOX START (rollback-safe details) ---
        darvas_page = _darvas_table_html(loaded.get("darvas_history", []))
        if darvas_page:
            st.markdown(darvas_page, unsafe_allow_html=True)
        else:
            st.info("No confirmed Darvas boxes were found in this chart data.")
        # --- DARVAS BOX END ---
        st.caption(f"{len(loaded['bars'])} daily candles · prices through {last_day:%d %b %Y} · source: Yahoo Finance. Chart history, RS series, base records, VCP pivot boxes and Darvas boxes are session-only and are not saved to project files.")
    elif loaded:
        st.info("Choose the loaded symbol and history range above, or load a new chart.")
elif active_screen == "trend":
    show(tt, "trend_template", "All 8 Minervini conditions: price above the 50/150/200 SMA, 150 &gt; 200 SMA, "
                               "200 SMA rising, 30% above the 52-week low, within 25% of the 52-week high, "
                               "RS ≥ 70.")
elif active_screen == "vcp":
    with v_title:
        vcp_mode = st.segmented_control(
            "VCP view", ["Setups", "Recent breakouts"], key="vcp_screen_mode", default="Setups",
            label_visibility="collapsed",
            help="Setups = stocks sitting at their pivot. Recent breakouts = VCP pivot crossed on strong volume.",
        )
    scan_frame, selected_scan_date, history_dates, history_key = select_setup_scan("vcp")
    if vcp_mode == "Recent breakouts":
        SCREEN_DESCRIPTIONS["vcp"] = "Fresh VCP pivot crosses that are still holding above the pivot in an uptrend."
        historical_vcp = _vcp_breakout_frame(scan_frame)
        if historical_vcp.empty:
            st.info("No fresh VCP breakouts in this scan. Check **Setups** for stocks sitting at their pivot.")
        show(historical_vcp, "vcp_breakouts",
             "<b>Fresh VCP breakouts</b>: the stock closed above its detected <b>VCP pivot</b> on at least "
             f"<b>{m.BREAKOUT_VOL_X}× the 50-day average volume</b> within the last {m.VCP_BREAKOUT_RECENT} "
             "sessions, and is still <b>above that pivot</b>, in <b>Stage 2</b>, with a rising RS line and price "
             "above its 50-day average. Sorted by most recent breakout first. Raise <b>Minimum RS Rating</b> in "
             "Filters to keep only top-ranked leaders.",
             ui.COLS_VCP_BREAKOUT, ("VCP_Breakout_Days_Ago", 1),
             titles={"Pivot": "VCP pivot"},
             scan_date=selected_scan_date, history_dates=history_dates, history_key=history_key)
    else:
        SCREEN_DESCRIPTIONS["vcp"] = "Tightening bases with quieter volume and price near a possible pivot."
        historical_vcp = scan_frame[scan_frame.get("VCP_Setup", pd.Series(False, index=scan_frame.index))
                                    .fillna(False).astype(bool)].sort_values("Pct_To_Pivot")
        show(historical_vcp, "vcp_setups",
             "<b>Stage 2</b> stocks with 2+ successively tighter pullbacks (last one ≤ 10%), volume dried up over the "
             f"last 10 days (≤ {int(m.VOL_DRYUP_RATIO * 100)}% of the 50-day average) and price "
             f"0-{m.VCP_NEAR_PIVOT:.0f}% below the <b>pivot</b>. Watch for a close above the pivot on heavy "
             "volume. Closest to pivot first.", ui.COLS_PATTERN, ("Pct_To_Pivot", 1),
             titles={"Pivot": "VCP pivot", "Pct_To_Pivot": "To VCP pivot"},
             scan_date=selected_scan_date, history_dates=history_dates, history_key=history_key)
# --- DARVAS BOX START (rollback-safe screen) ---
elif active_screen == "darvas":
    darvas_note = (
        "<b>Darvas Box</b> uses the original box idea mechanically: a high within 5% of the trailing "
        "52-week high whose level is not exceeded for 3 sessions becomes the <b>box top</b>; the lowest "
        "later low that holds for 3 sessions becomes the <b>box bottom / stop</b>. The first close above "
        "the top ends the box; a close below the bottom cancels it. Boxes over 20% tall are skipped, "
        "and breakout volume is shown as confirmation, not a hard filter."
    )
    scan_key = str(as_of.date())
    saved_has_darvas = {"Darvas_OK", "Darvas_Box_Top", "Darvas_Box_Bottom"}.issubset(df.columns)
    if not saved_has_darvas:
        with v_title:
            run_darvas = st.button(
                "Run Darvas scan", key="darvas_run_scan", icon=":material/play_arrow:",
                help=f"Fetch up to {getattr(m, 'DARVAS_MAX_CANDIDATES', 140)} stronger, near-high stocks once for this scan date. Results stay in this session.",
            )
        if run_darvas:
            st.session_state["darvas_scan_key"] = scan_key
        st.caption("The saved scan predates Darvas columns. Run the on-demand scan once to calculate boxes from "
                   "daily OHLCV in this session; no data file or GitHub update is written. Matching stocks also gain "
                   "a Darvas Box tag in Master List and MF Inflow.")
    if saved_has_darvas or st.session_state.get("darvas_scan_key") == scan_key:
        with st.spinner("Reading Darvas boxes…"):
            darvas_view = darvas_screen_frame(df)
        if darvas_view is None or darvas_view.empty:
            show(df.iloc[0:0], "darvas",
                 darvas_note + " No current candidates matched after the on-demand calculation.",
                 ui.COLS_DARVAS, ("RS_Rating", -1), scan_date=None)
        else:
            # The first render happens before the on-demand fetch, when Darvas fields
            # do not exist yet. Switch this table to its own defaults once they do.
            if (not st.session_state.get("darvas_columns_migrated", False)
                    and "Darvas_Status" not in st.session_state.get("visible_columns_darvas", [])):
                st.session_state["visible_columns_darvas"] = [
                    c for c in ui.COLS_DARVAS if c in darvas_view.columns]
                st.session_state["darvas_columns_migrated"] = True
            show(darvas_view, "darvas",
                 darvas_note + " Fresh breakouts sort first, then stocks still inside a valid box.",
                 ui.COLS_DARVAS,
                 ("Darvas_Breakout_Days_Ago", 1),
                 titles={"Darvas_Box_Top": "Box top", "Darvas_Box_Bottom": "Box bottom / stop",
                         "Darvas_Breakout_Vol_x": "Breakout vol",
                         "Darvas_Status": "Darvas status", "Darvas_Reason": "Box details"},
                 scan_date=None)
    else:
        show(df.iloc[0:0], "darvas", darvas_note, ui.COLS_DARVAS, ("RS_Rating", -1), scan_date=None)
# --- DARVAS BOX END ---
elif active_screen == "entry":
    with v_title:
        entry_preset = st.segmented_control(
            "Entry preset", list(ENTRY_PRESETS), key="entry_preset", default="Balanced",
            label_visibility="collapsed",
            help="Strict = highest quality and tightest timing. Relaxed = more names, looser quality and risk limits. "
                 "Minervini Pro = X-post rules: ₹30+, 100% above 52-week low, full 8/8 Trend Template.",
        )
    cfg = ENTRY_PRESETS[entry_preset]
    # --- MINERVINI PRO START (rollback-safe) ---
    pro_note = (" <b>Minervini Pro</b> adds ₹30+, ≥100% above the 52-week low, a full 8/8 Trend Template, "
                "a 3-month rising 200 SMA and a recent 52-week high when those scan columns are available. "
                "Three VCP legs and 50% tightening add score rather than removing names.") \
        if entry_preset == "Minervini Pro" else ""
    # --- MINERVINI PRO END ---
    market_gate = (bool(result["Market_Trend_OK"].fillna(False).astype(bool).all())
                   if "Market_Trend_OK" in result.columns else True)
    if not market_gate:
        st.warning("Market gate failed: the scan benchmark is below its 10-day or 20-day average. "
                   "New entry candidates are paused until it recovers.")
    show(entry_candidates, "entry_candidates",
         f"<b>Entry Candidates</b> combines leader quality, sector strength, a fresh entry point and extension risk "
         f"into one ranked shortlist. Preset: <b>{entry_preset}</b> — RS ≥ {cfg['rs']}, Trend Template ≥ {cfg['tt']}/8, "
         f"sector strength ≥ {cfg['sec']}, no more than {cfg['ext']}% above the 50-day average, and either within "
         f"{cfg['pivot']}% of the pivot or a breakout no older than {cfg['brk']} sessions. "
         "Score = leader quality 60 + entry position 20 + volume 10 + RS momentum 10, less an extension penalty. "
         f"{pro_note} Continue sorting by score, then confirm on the chart.",
         ui.COLS_ENTRY, ("Entry_Score", -1),
         titles={"Pivot": "Entry pivot", "Pct_To_Pivot": "To pivot",
                 "Stop_Distance_%": "Stop %", "Entry_Reason": "Why"},
         scan_date=None)
elif active_screen == "breakouts":
    scan_frame, selected_scan_date, history_dates, history_key = select_setup_scan("breakouts")
    historical_breakouts = scan_frame[
        scan_frame.get("Vol_Breakout", pd.Series(False, index=scan_frame.index)).fillna(False).astype(bool)
    ].sort_values(["Breakout_Days_Ago", "Breakout_Vol_x"], ascending=[True, False])
    show(historical_breakouts, "volume_breakouts",
         f"Closed above the prior {m.BREAKOUT_LOOKBACK}-session high on <b>≥ {m.BREAKOUT_VOL_X}× the 50-day average "
         f"volume</b> in the last {m.BREAKOUT_RECENT_DAYS} sessions, after a base no deeper than "
         f"{int(m.MAX_BASE_DEPTH * 100)}%, closing in the upper half of the day's range.",
         ui.COLS_PATTERN, ("Breakout_Days_Ago", 1), scan_date=selected_scan_date,
         history_dates=history_dates, history_key=history_key)
elif active_screen == "pocket":
    # --- POCKET PIVOT START (rollback-safe: additive screen only) ---
    scan_frame, selected_scan_date, history_dates, history_key = select_setup_scan("pocket")
    # Older archived scans (saved before this feature) do not contain Pocket Pivot columns.
    # Fall back to the latest computed scan so the screen works immediately after deploy.
    if "Pocket_Pivot" not in scan_frame.columns and "Pocket_Pivot" in df.columns:
        scan_frame = df
        selected_scan_date = None
        history_dates, history_key = [], "pocket"
        st.info("Pocket Pivot was added after the selected archived scan was saved. Showing the latest computed scan instead.")
    if "Pocket_Pivot" in scan_frame.columns:
        historical_pocket = scan_frame[_series_flag(scan_frame["Pocket_Pivot"], scan_frame.index)].copy()
    else:
        historical_pocket = scan_frame.iloc[0:0].copy()
        st.warning("This scan data was generated before Pocket Pivot was added, so Pocket Pivot can't be evaluated for this date. Run the Daily scan / rebuild `latest.csv` with the updated code (or wait for the next scheduled Daily scan) to populate Pocket Pivot results.")
    _hp_order = [c for c in ("Pocket_Pivot_Vol_Ratio", "RS_Rating") if c in historical_pocket.columns]
    if _hp_order:
        historical_pocket = historical_pocket.sort_values(_hp_order, ascending=False)
    show(historical_pocket, "pocket_pivots",
         f"<b>Pocket Pivot</b>: an up day whose volume exceeds the largest down-day volume of the prior "
         f"{m.POCKET_PIVOT_LOOKBACK} sessions, with the day's low within 2% of the 10/50-day average, "
         f"close above the 50-day average, upper half of the day's range, and not more than "
         f"{m.POCKET_PIVOT_MAX_EXT_50:g}% above the 50-day average. Confirm the base on the chart.",
         ui.COLS_POCKET, ("Pocket_Pivot_Vol_Ratio", -1), scan_date=selected_scan_date,
         history_dates=history_dates, history_key=history_key)
    # --- POCKET PIVOT END ---
elif active_screen == "bases":
    show(s1, "stage1_bases",
         "<b>Stage 1</b> = price around a flat 150-day (30-week) average after a decline, with a sideways base of "
         f"{m.BASE_WINDOWS[0]}+ sessions forming (depth ≤ {int(m.MAX_BASE_DEPTH * 100)}%). Early candidates: "
         "they only become buyable after a breakout into Stage 2. Longest bases first.",
         ui.COLS_PATTERN, ("Base_Days", -1))
elif active_screen == "blue_dot":
    show(blue, "blue_dot", f"RS line at a 52-week high while price is still more than 2% below its own high "
                           f"(RS ≥ {pref_rs}).")
# --- MASTER LIST START (rollback-safe screen) ---

# ---------------- Watchlist (local, rollback-safe) ----------------
elif active_screen == "watchlist":
    st.session_state.setdefault("watchlist_symbols", wl.load_watchlist())
    if not st.session_state.get("_watchlist_loaded_once"):
        st.session_state["watchlist_symbols"] = wl.load_watchlist()
        st.session_state["_watchlist_loaded_once"] = True

    wl_syms = list(dict.fromkeys([str(s).strip().upper() for s in (st.session_state.get("watchlist_symbols") or []) if str(s).strip()]))
    _set_view_note(
        "Saved locally in watchlist.json (single shared file for now). Add from chart toolbar or below; remove with the checkbox/action.",
        count=len(wl_syms),
        count_text=f"{len(wl_syms)} saved symbols",
        title="Watchlist",
    )

    c1, c2, c3 = st.columns([2.2, 1, 1], vertical_alignment="bottom")
    with c1:
        add_sym = st.selectbox("Add symbol to watchlist", [""] + sorted(df["Symbol"].dropna().astype(str).unique().tolist()), key="watchlist_add_symbol")
    with c2:
        if st.button("Add to watchlist", key="watchlist_add_btn", use_container_width=True, disabled=not bool(add_sym)):
            st.session_state["watchlist_symbols"] = wl.add_symbol(add_sym)
            st.toast(f"Added {str(add_sym).upper()} to watchlist")
            st.rerun()
    with c3:
        if st.button("Reload from file", key="watchlist_reload_btn", use_container_width=True):
            st.session_state["watchlist_symbols"] = wl.load_watchlist()
            st.rerun()

    if not wl_syms:
        st.info("No stocks in watchlist yet. Open a chart and click ?, or add a symbol above.")
    else:
        wl_df = df[df["Symbol"].astype(str).str.upper().isin(set(wl_syms))].copy()
        found = set(wl_df["Symbol"].astype(str).str.upper()) if not wl_df.empty else set()
        missing = [s for s in wl_syms if s not in found]
        if not wl_df.empty:
            wl_df["_wl_order"] = wl_df["Symbol"].astype(str).str.upper().map({s:i for i,s in enumerate(wl_syms)})
            wl_df = wl_df.sort_values("_wl_order").drop(columns=["_wl_order"], errors="ignore")
        if missing:
            st.caption("Not in latest scan data (still saved): " + ", ".join(missing))

        remove_pick = st.multiselect("Remove symbols", wl_syms, key="watchlist_remove_pick")
        if st.button("Remove selected", key="watchlist_remove_btn", disabled=not remove_pick):
            cur = wl_syms
            for sym in remove_pick:
                cur = wl.remove_symbol(sym)
            st.session_state["watchlist_symbols"] = cur
            st.rerun()

        if not wl_df.empty:
            show(wl_df, "watchlist", "Your saved watchlist symbols (local file).", sort=("RS_Rating", -1))
        else:
            st.warning("Saved symbols are not present in the currently loaded scan universe.")
elif active_screen == "master":
    show(master_list, "master",
         "<b>Master List</b> combines every stock found by Top Picks, Momentum Leader, Trend Template, VCP Setup, "
         "VCP breakouts, Entry Candidates, Volume Breakout, Stage 1 Bases, RS Blue Dot and Minervini Pro. "
         "Each symbol appears once; <b>In filters</b> keeps every source tag. "
         # --- DARVAS BOX START (rollback-safe: Master List note) ---
         "<b>Darvas Box</b> is added as another tag from the saved daily scan (or the one-click fallback for "
         "older snapshots); it counts in <b># filters</b> and the Confluence Score for that stock. "
         # --- DARVAS BOX END ---
         "<b>Confluence Score</b> = quality (RS 25 + Trend Template 20 + sector 10 + Stage 2 5 + RS line 5) "
         "+ weighted filter membership up to 35. "
         "Tier: <b>A ≥ 85</b>, <b>B 70–84</b>, <b>C &lt; 70</b>. Sorted by score, then RS Rating.",
         ui.COLS_MASTER, ("Confluence_Score", -1),
         titles={"Confluence_Score": "Confluence", "In_Filters": "In filters",
                 "Filter_Count": "# filters", "Tier": "Tier"},
         scan_date=None)
# --- MASTER LIST END ---
# --- MF INFLOW PANEL START (rollback-safe screen) ---
elif active_screen == "mf_inflow":
    with v_title:
        refresh_public = st.button(
            "Refresh public feed", key="mf_inflow_refresh", icon=":material/refresh:",
            help="Reload the saved CSV and try Trendlyne's public screener again. You can also upload the final CSV below.",
        )

    with st.spinner("Loading Trendlyne MF inflow rows…"):
        public_frame, fetched_at, fetch_error, source_label = mf.load_month_change_with_source(
            force_refresh=refresh_public
        )

    uploaded = st.file_uploader(
        "Upload the final Trendlyne CSV (session only)",
        type=["csv"], key="mf_inflow_csv",
        help="Optional override with 'NSE Symbol' and 'Month Change %' columns. It is read in memory and is not saved to the app, repository, cache or database.",
    )

    source_text = ""
    inflow = public_frame
    if uploaded is not None:
        try:
            inflow = mf.parse_uploaded_csv(uploaded)
            source_text = f"Uploaded CSV: {uploaded.name}"
        except Exception as error:
            st.error(f"Could not read that CSV: {error}")
            inflow = mf._empty_result()
            source_text = "Uploaded CSV could not be read"
    elif fetch_error:
        if inflow.empty:
            st.warning(f"{fetch_error} Upload the final CSV below to use this page.")
        else:
            st.caption(fetch_error)
    elif fetched_at is not None and source_label:
        source_text = (
            f"{source_label} · {_day_label(fetched_at.astimezone(IST))}, "
            f"{fetched_at.astimezone(IST):%H:%M} IST"
        )

    if not inflow.empty:
        st.caption(
            f"Source: {source_text} · {len(inflow)} Trendlyne rows have MF holding change > 0 and Month Chg % > 0. "
            "The saved feed is refreshed by GitHub Actions; an uploaded CSV stays in this browser session only."
        )
    holdings = mf.load_holdings_3m()
    if not holdings.empty:
        m1, m2, m3 = mf.holdings_months()
        st.caption(
            f"3-month MF shareholdings: {len(holdings)} stocks · {m1}, {m2}, {m3} · "
            "refreshed by the 'MF holdings 3M' GitHub Action. "
            "<b>MF Strength (0-100)</b> ranks persistent, broad MF accumulation using "
            "1M & 3M share-growth percentiles (60%), net fund breadth (25%) and "
            "2-month consistency (15%). "
            "Click any <b>MF Month Chg %</b> cell to open that stock's fund-wise Trendlyne table."
        )
    else:
        m1, m2, m3 = "M1", "M2", "M3"
    merged = mf.merge_holdings_3m(result, inflow, holdings, master=master_list)
    show(merged, "mf_inflow",
         "<b>MF Inflow</b> covers the <b>entire filtered universe</b> (not just Master List), "
         "adding <b>MF Strength (0-100)</b>, <b>MF Month Chg %</b>, the last 3 months of MF shares "
         "held, monthly share changes, 3-month net change, % change, and MFs buying / selling / "
         "holding. Master List tags (<b>In filters</b>, <b># filters</b>, <b>Confluence</b>, "
         "<b>Tier</b>) are attached where available. "
         "Click any <b>MF Month Chg %</b> cell to open the fund-wise Trendlyne shareholding table, "
         "or click a symbol's ⓘ to open its chart.",
         ui.COLS_MF_INFLOW, ("MF_Strength", -1),
         titles={"MF_Strength": "MF Strength (0-100)", "MF_Month_Chg_%": "MF Month Chg %",
                 "Confluence_Score": "Confluence",
                 "In_Filters": "In filters", "Filter_Count": "# filters", "Tier": "Tier",
                 "MF_Shares_M1": f"{m1} shares", "MF_Shares_M2": f"{m2} shares",
                 "MF_Shares_M3": f"{m3} shares", "MF_Shares_Chg_M1": f"{m1} chg",
                 "MF_Shares_Chg_M2": f"{m2} chg", "MF_Shares_Chg_%": f"{m1} chg %",
                 "MF_Shares_Chg_3M": "3M shares chg", "MF_Shares_3M_Chg_%": "3M shares %",
                 "MF_Data_Month": "MF month", "MF_Data_Month_2": "MF month 2",
                 "MF_Data_Month_3": "MF month 3"},
         scan_date=None, detail_col="MF_Month_Chg_%", detail_state_key="_mf_detail_symbol")
# --- MF INFLOW PANEL END ---
# --- WEEKLY SHORTLIST START (rollback-safe screen) ---
elif active_screen == "weekly":
    refresh_token = st.session_state.get("data_refresh_token", "initial")
    try:
        weekly_data = load_weekly_shortlist(refresh_token)
    except Exception as error:
        st.warning(f"Could not load the Weekly Shortlist ({error}). Run the Sunday workflow once to create it.")
        weekly_data = {"snapshots": []}
    snapshots = [s for s in weekly_data.get("snapshots", []) if str(s.get("date", ""))[:10]]
    if not snapshots:
        st.info("No Weekly Shortlist yet. The Sunday 5 PM IST job creates the first snapshot after a successful "
                "Daily scan. You can also run **Actions → Weekly shortlist → Run workflow** now.")
    else:
        week_dates = [str(s["date"])[:10] for s in snapshots]
        selected_week = st.selectbox(
            "Weekly list", week_dates, index=0,
            format_func=_day_label,
            key="weekly_shortlist_date",
        )
        week_index = week_dates.index(selected_week)
        snap = snapshots[week_index]
        previous = snapshots[week_index + 1] if week_index + 1 < len(snapshots) else None
        previous_rows = previous.get("rows", []) if previous else []
        previous_symbols = {str(r.get("Symbol", "")) for r in previous_rows}

        shown_symbols = {str(r.get("Symbol", "")) for r in snap.get("rows", [])} | previous_symbols
        live_closes = {}
        try:
            live_closes = load_day_end_closes(tuple(sorted(s for s in shown_symbols if s)))
        except Exception:
            live_closes = {}
        current_close = {}
        if {"Symbol", "Close"}.issubset(result.columns):
            for _, row in result.iterrows():
                current_close[str(row["Symbol"])] = pd.to_numeric(row["Close"], errors="coerce")
        for symbol, mark in live_closes.items():
            if mark.get("price") is not None:
                current_close[symbol] = float(mark["price"])
        live_dates = [str(mark.get("date", ""))[:10] for mark in live_closes.values() if mark.get("date")]
        latest_close_date = max(live_dates) if live_dates else str(
            snap.get("price_date") or snap.get("scan_date") or "")[:10]

        # Legacy snapshots saved before the day-end fix hold a scan close as their
        # selection price. Restate those from the snapshot date's day-end close.
        legacy_symbols = tuple(sorted({str(r.get("Symbol", "")).upper() for r in snap.get("rows", [])
                                       if str(r.get("Symbol", "")) and not r.get("Price_Date")}))
        selection_closes = {}
        if legacy_symbols:
            try:
                selection_closes = load_day_end_closes_asof(legacy_symbols, str(snap.get("date", ""))[:10])
            except Exception:
                selection_closes = {}

        def _selected(row):
            stored = pd.to_numeric(row.get("Close_At_Selection", row.get("Close")), errors="coerce")
            mark = selection_closes.get(str(row.get("Symbol", "")).upper(), {})
            if not row.get("Price_Date") and mark.get("price") is not None:
                return float(mark["price"])
            return stored

        def _gain(row):
            selected = _selected(row)
            now = current_close.get(str(row.get("Symbol", "")))
            if pd.isna(selected) or pd.isna(now) or float(selected) <= 0:
                return None
            return round((float(now) / float(selected) - 1) * 100, 2)

        def _weeks_held(symbol):
            held = 1
            for older in snapshots[week_index + 1:]:
                if symbol in {str(r.get("Symbol", "")) for r in older.get("rows", [])}:
                    held += 1
                else:
                    break
            return held

        def _weekly_frame(rows, removed=False):
            records = []
            for row in rows:
                symbol = str(row.get("Symbol", ""))
                if removed:
                    change = "Removed"
                elif previous is None:
                    change = "Added"
                elif symbol in previous_symbols:
                    change = "Held"
                else:
                    change = "Added"
                records.append({
                    "Symbol": symbol,
                    "Company Name": row.get("Company Name", ""),
                    "Sector": row.get("Sector", ""),
                    "Confluence_Score": row.get("Confluence_Score"),
                    "Tier": row.get("Tier", ""),
                    "Filter_Count": row.get("Filter_Count"),
                    "In_Filters": row.get("In_Filters", ""),
                    "RS_Rating": row.get("RS_Rating"),
                    "RS_Excess_3M_%": row.get("RS_Excess_3M_%"),
                    "Vol_x_50d": row.get("Vol_x_50d"),
                    "TT_Score": row.get("TT_Score"),
                    "Stage": row.get("Stage", ""),
                    "Close": current_close.get(symbol, row.get("Close")),
                    "Price_Date": str(live_closes.get(symbol.upper(), {}).get("date")
                                      or snap.get("price_date") or "")[:10],
                    "Selected_Close": _selected(row),
                    "Gain_Since_Selection_%": _gain(row),
                    "Selection_Date": str(row.get("Selection_Date", snap.get("date", "")))[:10],
                    "Weeks_Held": _weeks_held(symbol),
                    "Change": change,
                })
            return pd.DataFrame(records)

        weekly_frame = _weekly_frame(snap.get("rows", []))
        removed_symbols = [s for s in previous_symbols
                           if s not in set(weekly_frame["Symbol"].astype(str))] if previous else []
        removed_by_symbol = {str(r.get("Symbol", "")): r for r in previous_rows}
        removed_frame = _weekly_frame([removed_by_symbol[s] for s in removed_symbols], removed=True)

        weekly_gains = pd.to_numeric(weekly_frame["Gain_Since_Selection_%"], errors="coerce").dropna() \
            if not weekly_frame.empty else pd.Series(dtype=float)
        added_count = int((weekly_frame["Change"] == "Added").sum()) if not weekly_frame.empty else 0
        ui.kpis([
            ("Weekly lists", len(snapshots), "≈ 3 months retained", ""),
            ("Names this week", len(weekly_frame), selected_week, ""),
            ("Added this week", added_count, "vs previous Sunday", ""),
            ("Average gain", f"{weekly_gains.mean():+.1f}%" if not weekly_gains.empty else "–",
             f"vs {_day_label(latest_close_date)} close" if latest_close_date else "vs latest close", ""),
        ])
        st.caption(f"Selected from the {_day_label(snap.get('scan_date', as_of.date()))} scan · "
                   f"selection and gain prices use the day-end close "
                   f"({_day_label(latest_close_date) if latest_close_date else 'latest session'}) · "
                   f"generated {str(snap.get('generated_at', ''))[:19].replace('T', ' ')} IST · "
                   f"stored in data/weekly (13 Sunday snapshots max).")

        show(weekly_frame, "weekly_shortlist",
             "<b>Weekly Shortlist</b> is created every Sunday at 5 PM IST from the saved daily scan. "
             "It ranks the same <b>Master List</b> built from all 11 scanner filters by Confluence Score, "
             "RS Rating and # filters, then stores the top 20 at the day-end close. "
             "<b>Gain since selection</b> compares that day-end close with the latest day-end close. "
             "<b>Added / Removed</b> compares this Sunday with the previous Sunday. "
             "Thirteen snapshots (about three months) are kept.",
             ui.COLS_WEEKLY, ("Confluence_Score", -1),
             titles={"Confluence_Score": "Confluence", "In_Filters": "In filters",
                     "Filter_Count": "# filters", "Tier": "Tier",
                     "Change": "Added / Removed", "Gain_Since_Selection_%": "Gain since selection",
                     "Selected_Close": "Close at selection", "Price_Date": "Close date"},
             scan_date=None)

        if not removed_frame.empty:
            st.markdown("#### Removed from this week's list")
            st.caption("These names were on the previous Sunday list but not on the selected list.")
            ui.table(removed_frame, [c for c in ui.COLS_WEEKLY if c in removed_frame.columns],
                     ("Change", 1), font, density,
                     titles={"Confluence_Score": "Confluence", "In_Filters": "In filters",
                             "Filter_Count": "# filters", "Tier": "Tier",
                             "Change": "Added / Removed", "Gain_Since_Selection_%": "Gain since selection",
                             "Selected_Close": "Close at selection", "Price_Date": "Close date"},
                     search_keys=["Symbol", "Company Name"])
            st.download_button("⬇️ Download removed CSV",
                               removed_frame.to_csv(index=False).encode("utf-8"),
                               file_name=f"totalmarket_weekly_removed_{selected_week}.csv",
                               mime="text/csv", key="dl_weekly_removed")
# --- WEEKLY SHORTLIST END ---
# --- MONTHLY SHORTLIST START (rollback-safe screen) ---
elif active_screen == "monthly":
    refresh_token = st.session_state.get("data_refresh_token", "initial")
    try:
        monthly_data = load_monthly_shortlist(refresh_token)
    except Exception as error:
        st.warning(f"Could not load the Monthly Shortlist ({error}). Run the first-of-month workflow once to create it.")
        monthly_data = {"snapshots": []}
    snapshots = [s for s in monthly_data.get("snapshots", []) if str(s.get("date", ""))[:10]]
    if not snapshots:
        st.info("No Monthly Shortlist yet. The first-of-month 5 PM IST job creates the first snapshot after a "
                "successful Daily scan. You can also run **Actions → Monthly shortlist → Run workflow** now.")
    else:
        month_dates = [str(s["date"])[:10] for s in snapshots]
        selected_month = st.selectbox(
            "Monthly list", month_dates, index=0,
            format_func=_day_label,
            key="monthly_shortlist_date",
        )
        month_index = month_dates.index(selected_month)
        snap = snapshots[month_index]
        previous = snapshots[month_index + 1] if month_index + 1 < len(snapshots) else None
        previous_rows = previous.get("rows", []) if previous else []
        previous_symbols = {str(r.get("Symbol", "")) for r in previous_rows}

        shown_symbols = {str(r.get("Symbol", "")) for r in snap.get("rows", [])} | previous_symbols
        live_closes = {}
        try:
            live_closes = load_day_end_closes(tuple(sorted(s for s in shown_symbols if s)))
        except Exception:
            live_closes = {}
        current_close = {}
        if {"Symbol", "Close"}.issubset(result.columns):
            for _, row in result.iterrows():
                current_close[str(row["Symbol"])] = pd.to_numeric(row["Close"], errors="coerce")
        for symbol, mark in live_closes.items():
            if mark.get("price") is not None:
                current_close[symbol] = float(mark["price"])
        live_dates = [str(mark.get("date", ""))[:10] for mark in live_closes.values() if mark.get("date")]
        latest_close_date = max(live_dates) if live_dates else str(
            snap.get("price_date") or snap.get("scan_date") or "")[:10]

        # Legacy snapshots saved before the day-end fix hold a scan close as their
        # selection price. Restate those from the snapshot date's day-end close.
        legacy_symbols = tuple(sorted({str(r.get("Symbol", "")).upper() for r in snap.get("rows", [])
                                       if str(r.get("Symbol", "")) and not r.get("Price_Date")}))
        selection_closes = {}
        if legacy_symbols:
            try:
                selection_closes = load_day_end_closes_asof(legacy_symbols, str(snap.get("date", ""))[:10])
            except Exception:
                selection_closes = {}

        def _selected(row):
            stored = pd.to_numeric(row.get("Close_At_Selection", row.get("Close")), errors="coerce")
            mark = selection_closes.get(str(row.get("Symbol", "")).upper(), {})
            if not row.get("Price_Date") and mark.get("price") is not None:
                return float(mark["price"])
            return stored

        def _gain(row):
            selected = _selected(row)
            now = current_close.get(str(row.get("Symbol", "")))
            if pd.isna(selected) or pd.isna(now) or float(selected) <= 0:
                return None
            return round((float(now) / float(selected) - 1) * 100, 2)

        def _months_held(symbol):
            held = 1
            for older in snapshots[month_index + 1:]:
                if symbol in {str(r.get("Symbol", "")) for r in older.get("rows", [])}:
                    held += 1
                else:
                    break
            return held

        def _monthly_frame(rows, removed=False):
            records = []
            for row in rows:
                symbol = str(row.get("Symbol", ""))
                if removed:
                    change = "Removed"
                elif previous is None:
                    change = "Added"
                elif symbol in previous_symbols:
                    change = "Held"
                else:
                    change = "Added"
                records.append({
                    "Symbol": symbol,
                    "Company Name": row.get("Company Name", ""),
                    "Sector": row.get("Sector", ""),
                    "Confluence_Score": row.get("Confluence_Score"),
                    "Tier": row.get("Tier", ""),
                    "Filter_Count": row.get("Filter_Count"),
                    "In_Filters": row.get("In_Filters", ""),
                    "RS_Rating": row.get("RS_Rating"),
                    "RS_Excess_3M_%": row.get("RS_Excess_3M_%"),
                    "Vol_x_50d": row.get("Vol_x_50d"),
                    "TT_Score": row.get("TT_Score"),
                    "Stage": row.get("Stage", ""),
                    "Close": current_close.get(symbol, row.get("Close")),
                    "Price_Date": str(live_closes.get(symbol.upper(), {}).get("date")
                                      or snap.get("price_date") or "")[:10],
                    "Selected_Close": _selected(row),
                    "Gain_Since_Selection_%": _gain(row),
                    "Selection_Date": str(row.get("Selection_Date", snap.get("date", "")))[:10],
                    "Months_Held": _months_held(symbol),
                    "Change": change,
                })
            return pd.DataFrame(records)

        monthly_frame = _monthly_frame(snap.get("rows", []))
        removed_symbols = [s for s in previous_symbols
                           if s not in set(monthly_frame["Symbol"].astype(str))] if previous else []
        removed_by_symbol = {str(r.get("Symbol", "")): r for r in previous_rows}
        removed_frame = _monthly_frame([removed_by_symbol[s] for s in removed_symbols], removed=True)

        monthly_gains = pd.to_numeric(monthly_frame["Gain_Since_Selection_%"], errors="coerce").dropna() \
            if not monthly_frame.empty else pd.Series(dtype=float)
        added_count = int((monthly_frame["Change"] == "Added").sum()) if not monthly_frame.empty else 0
        ui.kpis([
            ("Monthly lists", len(snapshots), "≈ 1 year retained", ""),
            ("Names this month", len(monthly_frame), selected_month, ""),
            ("Added this month", added_count, "vs previous month", ""),
            ("Average gain", f"{monthly_gains.mean():+.1f}%" if not monthly_gains.empty else "–",
             f"vs {_day_label(latest_close_date)} close" if latest_close_date else "vs latest close", ""),
        ])
        st.caption(f"Selected from the {_day_label(snap.get('scan_date', as_of.date()))} scan · "
                   f"selection and gain prices use the day-end close "
                   f"({_day_label(latest_close_date) if latest_close_date else 'latest session'}) · "
                   f"generated {str(snap.get('generated_at', ''))[:19].replace('T', ' ')} IST · "
                   f"stored in data/monthly (13 monthly snapshots max).")

        show(monthly_frame, "monthly_shortlist",
             "<b>Monthly Shortlist</b> is created on the 1st of every month at 5 PM IST from the saved daily scan. "
             "It ranks the same <b>Master List</b> built from all 11 scanner filters by Confluence Score, "
             "RS Rating and # filters, then stores the top 20 at the day-end close. "
             "<b>Gain since selection</b> compares that day-end close with the latest day-end close. "
             "<b>Added / Removed</b> compares this month with the previous month. "
             "Thirteen snapshots (about one year) are kept.",
             ui.COLS_MONTHLY, ("Confluence_Score", -1),
             titles={"Confluence_Score": "Confluence", "In_Filters": "In filters",
                     "Filter_Count": "# filters", "Tier": "Tier",
                     "Change": "Added / Removed", "Gain_Since_Selection_%": "Gain since selection",
                     "Selected_Close": "Close at selection", "Months_Held": "Months held",
                     "Price_Date": "Close date"},
             scan_date=None)

        if not removed_frame.empty:
            st.markdown("#### Removed from this month's list")
            st.caption("These names were on the previous month's list but not on the selected list.")
            ui.table(removed_frame, [c for c in ui.COLS_MONTHLY if c in removed_frame.columns],
                     ("Change", 1), font, density,
                     titles={"Confluence_Score": "Confluence", "In_Filters": "In filters",
                             "Filter_Count": "# filters", "Tier": "Tier",
                             "Change": "Added / Removed", "Gain_Since_Selection_%": "Gain since selection",
                             "Selected_Close": "Close at selection", "Months_Held": "Months held",
                             "Price_Date": "Close date"},
                     search_keys=["Symbol", "Company Name"])
            st.download_button("⬇️ Download removed CSV",
                               removed_frame.to_csv(index=False).encode("utf-8"),
                               file_name=f"totalmarket_monthly_removed_{selected_month}.csv",
                               mime="text/csv", key="dl_monthly_removed")
# --- MONTHLY SHORTLIST END ---
# --- MODEL PORTFOLIO START (rollback-safe screen) ---
elif active_screen == "portfolio":
    refresh_token = st.session_state.get("data_refresh_token", "initial")
    try:
        model_state = load_model_portfolio(refresh_token)
    except Exception as error:
        st.warning(f"Could not load the Monthly Model Portfolio ({error}).")
        model_state = {}
    if not model_state or not model_state.get("holdings"):
        st.info("No Monthly Model Portfolio yet. Run **Actions → Model portfolio → Run workflow** once. "
                "It buys the current Monthly Shortlist in equal weight at the rebalance-day day-end close "
                "(Yahoo Finance). After that it rebalances automatically in the first week of each month.")
    else:
        holding_symbols = tuple(sorted(str(h.get("symbol", "")) for h in model_state.get("holdings", []) if h.get("symbol")))
        try:
            live_closes = load_day_end_closes(holding_symbols)
        except Exception:
            live_closes = {}
        prices = portfolio.state_price_map(model_state, result, closes=live_closes)
        totals = portfolio.summary(model_state, prices)
        holdings = portfolio.holdings_frame(model_state, prices)
        trades = portfolio.trades_frame(model_state)
        start_capital = totals["start_capital"]
        inception = str(model_state.get("inception", ""))[:10]
        last_rebalance = str(model_state.get("last_rebalance", ""))[:10]
        last_snapshot = (model_state.get("snapshots") or [{}])[-1]
        scan_date = str(last_snapshot.get("scan_date", ""))[:10] or as_of.date().isoformat()
        price_date = portfolio.latest_price_date(prices, scan_date) or scan_date

        history = portfolio.nav_frame(model_state)
        # Show the latest day-end mark as an extra NAV point until the next rebalance,
        # so the history does not stop at the previous month's rebalance date.
        if price_date:
            last_date = str(history["Date"].astype(str).iloc[-1])[:10] if not history.empty else ""
            if price_date > last_date:
                history = pd.concat([history, pd.DataFrame([{
                    "Date": price_date,
                    "Portfolio_Value": totals["nav"],
                    "Return_%": totals["return_pct"],
                    "Cash": totals["cash"],
                    "Names": totals["names"],
                    "Price_Date": price_date,
                    "Scan_Date": scan_date,
                }])], ignore_index=True)

        ui.kpis([
            ("Portfolio value", portfolio.inr(totals['nav']), f"paper · started {inception}", ""),
            ("Total return", f"{totals['return_pct']:+.1f}%", f"vs {portfolio.inr(start_capital)}", ""),
            ("Invested", f"{totals['invested_pct']:.1f}%", f"{portfolio.inr(totals['holdings_value'])} in stocks", ""),
            ("Cash", portfolio.inr(totals['cash']), "rounding residual", ""),
            ("Holdings", f"{totals['names']} / {portfolio.MAX_HOLDINGS}", f"rebalanced {last_rebalance}", ""),
        ])
        st.caption(f"Paper portfolio, no real money · equal weight at each rebalance · latest rebalance {last_rebalance} · "
                   f"values at the {_day_label(price_date)} day-end close (Yahoo Finance) · "
                   f"no brokerage, slippage or taxes.")

        if len(history) >= 2:
            chart_data = history.dropna(subset=["Return_%"])
            line = alt.Chart(chart_data).mark_line(point=True, color="#3b82f6").encode(
                x=alt.X("Date:T", title=None),
                y=alt.Y("Return_%:Q", title="Return %"),
                tooltip=[alt.Tooltip("Date:T", title="Date"),
                         alt.Tooltip("Return_%:Q", title="Return %", format="+.1f"),
                         alt.Tooltip("Portfolio_Value:Q", title="Value", format=",.0f")],
            ).properties(height=220)
            st.altair_chart(line, use_container_width=True)
        else:
            st.caption("The NAV chart appears after the second monthly rebalance.")

        st.markdown("#### Current holdings")
        ui.table(holdings, ui.COLS_PORTFOLIO, ("Position_Value", -1), font, density,
                 titles={"Avg_Price": "Avg price", "Price_Date": "Close date",
                         "Position_Value": "Position value",
                         "Weight_%": "Weight", "P&L_%": "P&L", "Days_Held": "Days held"},
                 search_keys=["Symbol", "Company Name"])
        st.download_button("⬇️ Download holdings CSV",
                           holdings.to_csv(index=False).encode("utf-8"),
                           file_name=f"model_portfolio_holdings_{last_rebalance}.csv",
                           mime="text/csv", key="dl_portfolio_holdings")

        st.markdown("#### Trade log")
        trade_months = sorted({str(d)[:7] for d in trades.get("Trade_Date", [])}) if not trades.empty else []
        month_choice = st.selectbox(
            "Trade log month", ["All months"] + list(reversed(trade_months)),
            format_func=lambda value: value if value == "All months"
            else datetime.strptime(value, "%Y-%m").strftime("%b %Y"),
            key="portfolio_trade_month",
        )
        trade_view = trades if month_choice == "All months" else \
            trades[trades["Trade_Date"].astype(str).str[:7] == month_choice]
        ui.table(trade_view, ui.COLS_TRADES, ("Trade_Date", -1), font, density,
                 empty="No trades in this month.",
                 titles={"Trade_Date": "Date", "Trade_Price": "Price", "Trade_Value": "Value",
                         "Cash_After": "Cash after"},
                 search_keys=["Symbol", "Company Name"])
        st.download_button("⬇️ Download trade log CSV",
                           trades.to_csv(index=False).encode("utf-8"),
                           file_name="model_portfolio_trades.csv",
                           mime="text/csv", key="dl_portfolio_trades")

        st.markdown("#### NAV history")
        st.caption("Monthly rebalance rows plus the latest day-end mark in the current month.")
        ui.table(history, ui.COLS_PORTFOLIO_HISTORY, ("Date", -1), font, density,
                 titles={"Portfolio_Value": "Portfolio value", "Return_%": "Return",
                         "Names": "Holdings", "Price_Date": "Day-end close",
                         "Scan_Date": "Scan date"},
                 search_keys=["Date"])
# --- MODEL PORTFOLIO END ---
# --- MOMENTUM PORTFOLIO START (rollback-safe screen) ---
elif active_screen == "mport":
    refresh_token = st.session_state.get("data_refresh_token", "initial")
    try:
        mom_state = load_momentum_portfolio(refresh_token)
    except Exception as error:
        st.warning(f"Could not load the Momentum Portfolio ({error}).")
        mom_state = {}
    if not mom_state or not mom_state.get("holdings"):
        st.info("No Momentum Portfolio yet. Run **Actions → Momentum portfolio → Run workflow** once "
                "(or `python momentum_portfolio.py --start`). It ranks the eligible universe on "
                "risk-adjusted 6-1 / 12-1 momentum, buys the top 20 at 5% each from Rs 5,00,000, "
                "and rebalances on the first trading day of every month.")
    else:
        # Roll the stored marks forward to the latest completed session so the screen does
        # not lag between the 3:30 pm close and the evening workflow run. The live rebuild is
        # in memory only; the scheduled job still writes the saved state.
        held_tickers = [str(h.get("ticker") or f"{h.get('symbol', '')}.NS")
                        for h in mom_state.get("holdings", [])]
        try:
            live_prices = momentum_prices(tuple(sorted(set(held_tickers + list(momentum.BENCHMARKS)))))
            if live_prices is not None and not live_prices.empty:
                live_date = str(pd.Timestamp(live_prices.index.max()).date())
                mom_state = momentum.refresh_portfolio(mom_state, live_prices, as_of=live_date)
        except Exception:
            pass
        totals = momentum.summary(mom_state)
        holdings = momentum.holdings_frame(mom_state)
        candidates = momentum.candidates_frame(mom_state)
        monthly = momentum.monthly_log_frame(mom_state)
        trades = momentum.trades_frame(mom_state)
        sectors = momentum.sector_frame(mom_state)
        history = momentum.nav_frame(mom_state)
        stats = momentum.performance(mom_state)
        start_capital = totals["start_capital"]
        inception = str(mom_state.get("inception", ""))[:10]
        last_rebalance = str(mom_state.get("last_rebalance", ""))[:10]
        last_month = str(mom_state.get("last_rebalance_month") or "")[:7]
        mark_date = str(totals.get("mark_date") or last_rebalance)[:10]
        today = datetime.now(IST).date()
        next_rebalance = (
            momentum.first_business_day(today)
            if last_month < today.strftime("%Y-%m")
            else momentum.next_rebalance_date(today)
        )
        regime = mom_state.get("regime") or {}
        regime_on = bool(mom_state.get("regime_enabled"))
        if not regime_on:
            regime_text = "Off"
        elif regime.get("risk_off"):
            regime_text = "Risk-off · 50% equity"
        else:
            regime_text = "Risk-on · fully invested"

        ui.kpis([
            ("Portfolio value", momentum.inr(totals["nav"]), f"paper · started {inception}", ""),
            ("Total return", f"{totals['return_pct']:+.1f}%", f"vs {momentum.inr(start_capital)}", ""),
            ("Invested", f"{totals['invested_pct']:.1f}%", f"{momentum.inr(totals['holdings_value'])} in stocks", ""),
            ("Cash", momentum.inr(totals["cash"]), "whole-share residual", ""),
            ("Holdings", f"{totals['names']} / {momentum.MAX_HOLDINGS}", f"next rebalance {next_rebalance.strftime('%d-%m-%Y')}", ""),
        ])
        st.caption(f"Paper portfolio, no real money · 5% equal weight at rebalance · rank buffer keeps a name while "
                   f"it stays in the top {momentum.POOL_SIZE} · sector cap {momentum.SECTOR_CAP} of {momentum.MAX_HOLDINGS} · "
                   f"last rebalance {last_rebalance} · values marked at the {mark_date} day-end close "
                   f"(Yahoo Finance) · no brokerage, slippage or taxes.")

        reg_col, next_col = st.columns(2)
        with reg_col:
            st.markdown(f"**Market regime:** {regime_text}")
            if regime_on and regime.get("benchmark_close") is not None:
                st.caption(f"Nifty 500 {regime.get('benchmark_close'):,.0f} vs 200-DMA "
                           f"{regime.get('benchmark_ma200'):,.0f} · {regime.get('below_200_streak', 0)} "
                           f"of {momentum.REGIME_CONFIRM_DAYS} sessions below.")
            elif not regime_on:
                st.caption("Optional switch, off by default. When on, five consecutive month-end closes below the "
                           "Nifty 500 200-DMA cut the portfolio to the top 10 at 5% plus 50% cash.")
        with next_col:
            st.markdown(f"**Next rebalance:** {next_rebalance.strftime('%d-%m-%Y')}")
            st.caption("Ranks use the last trading day of the prior month; trades execute at the first trading "
                       "day's close. A missed month catches up on the next run in the same month.")

        st.markdown("#### Performance")
        ui.kpis([
            ("Total return", f"{stats['total_return_pct']:+.1f}%", "since inception", ""),
            ("CAGR", f"{stats['cagr_pct']:+.1f}%", "annualised", ""),
            ("Max drawdown", f"{stats['max_drawdown_pct']:.1f}%", "peak to trough", ""),
            ("Volatility", f"{stats['volatility_pct']:.1f}%", "annualised daily", ""),
            ("Sharpe", f"{stats['sharpe']:.2f}", "zero risk-free rate", ""),
        ])
        ui.kpis([
            ("Turnover", f"{stats['turnover_x']:.2f}x", "traded / average NAV since inception", ""),
            ("Win rate", "-" if stats.get("win_rate_pct") is None else f"{stats['win_rate_pct']:.0f}%",
             "closed round-trips", ""),
            ("Avg holding", "-" if stats.get("avg_holding_days") is None else f"{stats['avg_holding_days']:.0f} days",
             "closed positions", ""),
            ("Benchmark", "-" if totals.get("benchmark_return_pct") is None
             else f"{totals['benchmark_return_pct']:+.1f}%", "Nifty 500 since inception", ""),
            ("Candidates", f"{len(candidates)}", f"top {momentum.POOL_SIZE} pool", ""),
        ])

        if len(history) >= 2:
            chart_data = history.dropna(subset=["Return_%"])
            base = alt.Chart(chart_data).encode(
                x=alt.X("Date:T", title=None),
                tooltip=[alt.Tooltip("Date:T", title="Date"),
                         alt.Tooltip("Portfolio_Value:Q", title="Portfolio", format=",.0f"),
                         alt.Tooltip("Benchmark_Value:Q", title="Nifty 500", format=",.0f"),
                         alt.Tooltip("Return_%:Q", title="Return %", format="+.1f"),
                         alt.Tooltip("Benchmark_Return_%:Q", title="Benchmark %", format="+.1f")],
            )
            portfolio_line = base.mark_line(color="#3b82f6").encode(
                y=alt.Y("Return_%:Q", title="Return %"))
            bench_data = chart_data.dropna(subset=["Benchmark_Return_%"])
            bench_line = alt.Chart(bench_data).mark_line(color="#94a3b8", strokeDash=[4, 3]).encode(
                x=alt.X("Date:T", title=None),
                y=alt.Y("Benchmark_Return_%:Q", title="Return %"),
                tooltip=[alt.Tooltip("Date:T", title="Date"),
                         alt.Tooltip("Benchmark_Return_%:Q", title="Benchmark %", format="+.1f")],
            )
            st.altair_chart((portfolio_line + bench_line).properties(height=240), use_container_width=True)
            st.caption("Blue: portfolio return since inception. Dashed grey: Nifty 500 over the same window.")
        else:
            st.caption("The NAV chart appears once at least two sessions of forward history have been recorded.")

        st.markdown("#### Current holdings")
        ui.table(holdings, ui.COLS_MOMENTUM_HOLDINGS, ("Position_Value", -1), font, density,
                 titles={"Momentum_Rank": "Momentum #", "Avg_Price": "Avg price",
                         "Position_Value": "Position value", "Weight_%": "Weight", "P&L_%": "P&L",
                         "Days_Held": "Days held", "Entry_Date": "Entry date"},
                 search_keys=["Symbol", "Company Name"])
        st.download_button("⬇️ Download holdings CSV",
                           holdings.to_csv(index=False).encode("utf-8"),
                           file_name=f"momentum_portfolio_holdings_{last_rebalance}.csv",
                           mime="text/csv", key="dl_momentum_holdings")

        st.markdown(f"#### Top {momentum.POOL_SIZE} candidates")
        st.caption("Ranked on the risk-adjusted score. Status shows held names, new entries, names kept in the "
                   "rank buffer, and blocked names (sector cap or price above the 5% affordability cap).")
        ui.table(candidates, ui.COLS_MOMENTUM_POOL, ("Momentum_Rank", 1), font, density,
                 titles={"Momentum_Rank": "Momentum #", "Momentum_Score": "Score",
                         "Return_6M_%": "6-1 return", "Return_12M_%": "12-1 return",
                         "Std_Dev_%": "12m std dev", "Z_6M": "Z 6m", "Z_12M": "Z 12m",
                         "RS_Rating": "RS Rating"},
                 search_keys=["Symbol", "Company Name"])
        st.download_button("⬇️ Download candidates CSV",
                           candidates.to_csv(index=False).encode("utf-8"),
                           file_name=f"momentum_portfolio_candidates_{last_rebalance}.csv",
                           mime="text/csv", key="dl_momentum_candidates")

        st.markdown("#### Monthly rebalance log")
        ui.table(monthly, ui.COLS_MOMENTUM_MONTHLY, ("Month", -1), font, density,
                 titles={"Rebalance_Date": "Rebalance", "Portfolio_Value": "Portfolio value",
                         "Return_%": "Return", "Scan_Date": "Price scan"},
                 empty="The first monthly rebalance is due on the first trading day of next month.",
                 search_keys=["Month"])

        st.markdown("#### Sector exposure")
        ui.table(sectors, ui.COLS_MOMENTUM_SECTORS, ("Weight_%", -1), font, density,
                 titles={"Position_Value": "Position value", "Weight_%": "Weight", "Limit": "Sector limit"},
                 search_keys=["Sector"])

        st.markdown("#### Trade log")
        ui.table(trades, ui.COLS_TRADES, ("Trade_Date", -1), font, density,
                 empty="No trades yet.",
                 titles={"Trade_Date": "Date", "Trade_Price": "Price", "Trade_Value": "Value",
                         "Cash_After": "Cash after"},
                 search_keys=["Symbol", "Company Name"])

        st.markdown("#### Daily NAV history")
        ui.table(history, ui.COLS_MOMENTUM_NAV, ("Date", -1), font, density,
                 empty="NAV history starts with the next marked session.",
                 titles={"Portfolio_Value": "Portfolio value", "Return_%": "Return",
                         "Benchmark_Value": "Nifty 500 value", "Benchmark_Return_%": "Nifty 500 return",
                         "Names": "Holdings"},
                 search_keys=["Date"])
# --- MOMENTUM PORTFOLIO END ---
# --- QUANT MOMENTUM PANEL START (rollback-safe screen) ---
elif active_screen == "quant":
    qm_source = result.copy()
    if "Ticker" not in qm_source.columns and "Symbol" in qm_source.columns:
        # Older saved scans store only the NSE symbol; Yahoo uses the .NS suffix.
        qm_source["Ticker"] = qm_source["Symbol"].astype(str).str.strip() + ".NS"
    if "Ticker" not in qm_source.columns:
        st.error("The current scan has no symbol or Yahoo ticker column, so the Quant Momentum screen "
                 "cannot run. Run a fresh Daily scan and reload the data.")
    else:
        qm_universe = qm_source.dropna(subset=["Ticker"]).drop_duplicates("Ticker")
        qm_tickers = tuple(qm_universe["Ticker"].astype(str).tolist())

        qm_run = st.button("🚀 Run Quant Momentum screen", type="primary",
                           use_container_width=True, key="qm_run_screen")

        if qm_run:
            with st.spinner(f"Downloading adjusted prices for {len(qm_tickers)} Nifty Total Market stocks…"):
                try:
                    qm_scores = compute_quant_momentum_scores(qm_tickers)
                    st.session_state["qm_frame"] = qm.attach_metadata(qm_scores, qm_universe)
                    st.session_state["qm_error"] = ""
                except Exception as exc:
                    st.session_state["qm_error"] = str(exc)
            st.rerun()

        if st.session_state.get("qm_error"):
            st.error(f"Quant Momentum could not be calculated: {st.session_state['qm_error']}")

        if "qm_frame" not in st.session_state:
            st.info(
                "This screen is run on demand so it never slows down the rest of the app. "
                "It uses the full Nifty Total Market universe from the current scan and Yahoo Finance "
                "adjusted closes. Click **Run Quant Momentum screen** to calculate the book model: "
                "12-month return skipping the latest month, top momentum decile, then the smoothest "
                "half by FIP (maximum 50 names). Results are cached in memory for 12 hours, so repeat "
                "clicks do not fetch Yahoo again. Price history is not saved — no CSV, JSON, cache "
                "folder or GitHub data file is written."
            )
        else:
            qm_frame = st.session_state["qm_frame"]
            if qm_frame is None or qm_frame.empty:
                st.info("No stocks had enough clean Yahoo history for a 12-1 momentum score. "
                        "Try again after the 12-hour cache expires.")
            else:
                def _qm_pct(value):
                    try:
                        return f"{float(value):+.1f}%"
                    except (TypeError, ValueError):
                        return "–"

                leader = qm_frame.iloc[0]
                best_fip = pd.to_numeric(qm_frame.get("FIP"), errors="coerce").min()
                qm_dates = pd.to_datetime(qm_frame.get("QM_As_Of"), errors="coerce").dropna()
                qm_as_of = _day_label(qm_dates.max()) if not qm_dates.empty else "–"
                ui.kpis([
                    ("QM names", len(qm_frame), f"from {len(qm_tickers)} Nifty Total Market stocks", "", "📈"),
                    ("Top 12-1", f"{leader.get('Symbol', '–')}", _qm_pct(leader.get("QM_12_1_%")), "", "⚡"),
                    ("Smoothest FIP", f"{best_fip:.3f}" if pd.notna(best_fip) else "–",
                     "lower is smoother", "", "🧊"),
                    ("QM prices as of", qm_as_of, "Yahoo adjusted close", "", "🗓️"),
                ])
                st.caption(
                    "Book rebalance months are February, May, August and November. This table shows the "
                    "current signal; it is not a trade schedule. Global Filters do not change this "
                    "book-faithful universe."
                )
                show(
                    qm_frame, "quant_momentum",
                    "<b>Quantitative Momentum</b> follows Gray &amp; Vogel: rank the full Nifty Total "
                    "Market by <b>12-month adjusted return skipping the latest month</b>, keep the "
                    "<b>top 10%</b>, then calculate <b>FIP = sign(return) × (% down days − % up days)</b> "
                    "over the last 252 sessions. Keep the <b>smoothest half</b> (maximum 50 names); "
                    "lower FIP is better. Yahoo history stays in this session only.",
                    ui.COLS_QUANT_MOMENTUM, ("QM_Rank", 1),
                    titles={
                        "QM_Rank": "QM #", "QM_12_1_%": "12-1 momentum %",
                        "FIP": "FIP (lower = smoother)", "Momentum_Rank": "Momentum #",
                        "FIP_Rank": "FIP #", "QM_Quality": "QM quality",
                        "QM_Pos_Days_%": "Up days %", "QM_Neg_Days_%": "Down days %",
                        "QM_History": "Price days", "QM_As_Of": "QM as of",
                    },
                    scan_date=None,
                )
# --- QUANT MOMENTUM PANEL END ---
elif active_screen == "market":
    show_breadth_and_sectors()
elif active_screen == "all":
    show(df.sort_values("RS_Rating", ascending=False), "all",
         "Every rated stock" + (" (liquid only)" if liquid_only else "") +
         (f" with market cap above ₹{min_cap:,} cr" if cap_ok and min_cap > 0 else "") +
         ". <b>Click any column header to sort.</b>")

else:
    st.markdown("""
    <style>
    .guide-hero{position:relative;overflow:hidden;padding:28px 30px;border-radius:20px;margin:4px 0 18px;
      background:linear-gradient(120deg,color-mix(in srgb,var(--mp-accent) 16%,var(--mp-surface)),var(--mp-surface2) 56%,color-mix(in srgb,var(--mp-accent2) 12%,var(--mp-surface)));
      border:1px solid color-mix(in srgb,var(--mp-accent) 30%,var(--mp-line));box-shadow:0 14px 34px var(--mp-shadow)}
    .guide-hero:after{content:"";position:absolute;right:-60px;top:-90px;width:260px;height:260px;border-radius:50%;
      background:radial-gradient(circle,var(--mp-glow),transparent 70%);pointer-events:none}
    .guide-eyebrow{text-transform:uppercase;letter-spacing:.14em;font-size:.72rem;font-weight:800;
      color:var(--mp-accent);margin-bottom:9px}
    .guide-hero h2{margin:0 0 9px;font-size:1.72rem;letter-spacing:-.02em}
    .guide-hero p{margin:0;max-width:920px;line-height:1.62;color:var(--mp-muted);font-weight:500}
    .guide-new{display:flex;flex-wrap:wrap;gap:8px;margin-top:15px}
    .guide-new span{padding:5px 10px;border-radius:999px;font-size:.75rem;font-weight:700;
      color:var(--mp-accent);background:color-mix(in srgb,var(--mp-accent) 10%,var(--mp-surface));
      border:1px solid color-mix(in srgb,var(--mp-accent) 22%,var(--mp-line))}
    .guide-sec{display:flex;align-items:center;gap:10px;margin:22px 0 12px}
    .guide-sec .badge{width:29px;height:29px;flex:none;border-radius:9px;display:inline-flex;align-items:center;justify-content:center;
      background:linear-gradient(135deg,var(--mp-accent),var(--mp-accent2));color:#fff;font-weight:800;font-size:.8rem;
      box-shadow:0 4px 12px color-mix(in srgb,var(--mp-accent) 30%,transparent)}
    .guide-sec h3{margin:0;font-size:1.08rem;letter-spacing:-.01em}
    .guide-card{position:relative;border:1px solid var(--mp-line);border-radius:15px;padding:17px 18px;
      min-height:158px;margin:0 0 12px;background:var(--mp-surface);box-shadow:0 6px 18px var(--mp-shadow);
      transition:transform .15s,border-color .15s}
    .guide-card:hover{transform:translateY(-2px);border-color:color-mix(in srgb,var(--mp-accent) 45%,var(--mp-line))}
    .guide-card .gicon{width:35px;height:35px;border-radius:11px;display:inline-flex;align-items:center;justify-content:center;
      font-size:1.15rem;margin-bottom:10px;background:color-mix(in srgb,var(--mp-accent) 12%,var(--mp-surface2));
      color:var(--mp-accent)}
    .guide-card h4{margin:0 0 7px;font-size:1rem;letter-spacing:-.01em}
    .guide-card p{margin:0;font-size:.9rem;line-height:1.56;color:var(--mp-muted)}
    .guide-step{position:relative;border:1px solid var(--mp-line);border-radius:13px;padding:12px 14px 12px 17px;
      margin:9px 0;background:var(--mp-surface);box-shadow:0 5px 14px var(--mp-shadow)}
    .guide-step:before{content:"";position:absolute;left:0;top:11px;bottom:11px;width:3px;border-radius:99px;
      background:linear-gradient(180deg,var(--mp-accent),var(--mp-accent2))}
    .guide-step b{font-size:.98rem}
    .guide-step p{margin:4px 0 0;line-height:1.55;color:var(--mp-muted)}
    .guide-callout,.guide-good{padding:15px 17px;border-radius:13px;line-height:1.6;margin:11px 0;
      color:var(--mp-text);box-shadow:0 5px 16px var(--mp-shadow)}
    .guide-callout{background:color-mix(in srgb,#f59e0b 11%,var(--mp-surface));
      border:1px solid color-mix(in srgb,#f59e0b 30%,var(--mp-line))}
    .guide-good{background:color-mix(in srgb,var(--mp-good) 11%,var(--mp-surface));
      border:1px solid color-mix(in srgb,var(--mp-good) 30%,var(--mp-line))}
    .guide-step .gl{color:var(--mp-accent);font-weight:800}
    .guide-step .gok{color:var(--mp-good);font-weight:800}
    .guide-card code,.guide-callout code{color:var(--mp-accent);font-weight:700}
    @media (max-width:760px){
      .guide-hero{padding:22px 20px;border-radius:16px;margin:2px 0 14px}
      .guide-hero h2{font-size:1.42rem}
      .guide-hero p{font-size:.93rem}
      .guide-sec{margin:18px 0 10px}
      .guide-sec h3{font-size:1rem}
      .guide-card{min-height:0;padding:15px 16px;border-radius:13px}
      .guide-card h4{font-size:.95rem}
      .guide-step{padding:11px 13px 11px 16px}
      .guide-callout,.guide-good{padding:13px 14px;font-size:.92rem}
    }
    </style>
    <div class="guide-hero">
      <div class="guide-eyebrow">A practical walkthrough · refreshed for the current build</div>
      <h2>How to use this scanner</h2>
      <p>Use the scan to shortlist stocks with relative strength, a constructive trend and a possible setup.
      Then confirm the structure on the in-app chart and decide whether the risk fits your own plan. No single score confirms a trade.</p>
      <div class="guide-new"><span>✏ Chart drawing tools</span><span>Entry Candidates presets</span><span>VCP recent breakouts</span><span>RS Δ in chart header</span><span>Light / dark theme</span></div>
    </div>
    """, unsafe_allow_html=True)

    def _gsec(num: str, title: str) -> None:
        st.markdown(f'<div class="guide-sec"><span class="badge">{num}</span><h3>{title}</h3></div>',
                    unsafe_allow_html=True)

    _gsec("01", "The three-step workflow")
    g1, g2, g3 = st.columns(3)
    with g1:
        st.markdown("""<div class="guide-card"><div class="gicon">🧭</div><h4>Market first</h4>
        <p>Open <b>Breadth & sectors</b>. Check participation and the rotation map before focusing on individual leaders.</p></div>""",
                    unsafe_allow_html=True)
    with g2:
        st.markdown("""<div class="guide-card"><div class="gicon">💪</div><h4>Find relative strength</h4>
        <p>Prefer a higher <b>RS Rating</b>, positive <b>RS Δ</b> and strong <b>Sector strength</b>. These answer different questions—see below.</p></div>""",
                    unsafe_allow_html=True)
    with g3:
        st.markdown("""<div class="guide-card"><div class="gicon">🔎</div><h4>Inspect the setup</h4>
        <p>Check trend, volume and base context. Open the stock chart for auto-marked bases, the VCP pivot and optional drawing tools.</p></div>""",
                    unsafe_allow_html=True)

    _gsec("02", "Start with the right meaning of RS")
    rs1, rs2 = st.columns(2)
    with rs1:
        st.markdown("""<div class="guide-card"><h4>RS Rating · rank within this universe</h4>
        <p>A 1–99 percentile-style score based on weighted 3-, 6-, 9- and 12-month returns
        (40%, 20%, 20%, 20%). Higher means stronger against the other scanned stocks—not against an index.</p></div>""",
                    unsafe_allow_html=True)
    with rs2:
        st.markdown("""<div class="guide-card"><h4>RS Δ · performance against the benchmark</h4>
        <p>The chart header now shows <b>RS Δ vs benchmark</b> for Today, 5D, 15D, 1M, 3M, 6M and 12M.
        Positive means outperformance. The <b>RS line</b> tracks the stock-to-index ratio; blue dots mark new highs.</p></div>""",
                    unsafe_allow_html=True)
    st.markdown("""<div class="guide-callout"><b>Benchmark currently used:</b> Nifty 500 (<code>^CRSLDX</code>),
    with Nifty 50 (<code>^NSEI</code>) as fallback. The chart header, RS line and “RS vs Nifty” columns use the
    benchmark series returned by the scan. The saved table does not record which fallback was used.</div>""",
                unsafe_allow_html=True)

    _gsec("03", "Read from broad context to one stock")
    steps = [
        ("A", "Breadth & sectors", "Use advancing/declining stocks and the share above the 50-, 150- and 200-day averages to judge market participation. The rotation map compares each group’s median 3-month benchmark-relative return with the share of its stocks whose RS is improving. It is a scanner-derived view, not a classic index-based RRG."),
        ("B", "RS Rating and RS Δ", "Prefer a high or improving RS Rating for leaders, then check the chart header’s RS Δ vs benchmark and whether the RS line is near a high. These are complementary signals, not guarantees."),
        ("C", "Trend Template (score / 8)", "Open the Trend Template tab or the stock’s ⓘ details. Review each condition, not just the total. A full 8/8 means all eight rules pass on the latest data; it does not mean the stock is automatically a buy."),
        ("D", "Trend, volume and setup", "Strong trend / Developing / Weakening are rule-based summaries. Volume pressure compares volume on up days with down days over 20 sessions; it is not delivery data. VCP, base and breakout labels are pattern candidates that need chart confirmation."),
        ("E", "Confirm on the in-app chart", "Click the symbol to open the KLine chart. Auto-detected bases, scanner VCP pivot boxes from the last 12 months, Darvas boxes, sector strength and the Trend Template pill are all available; the small pencil opens optional drawing tools when you want to annotate."),
    ]
    for letter, title, description in steps:
        st.markdown(f'<div class="guide-step"><b><span class="gl">{letter}</span> · {title}</b><p>{description}</p></div>',
                    unsafe_allow_html=True)

    _gsec("04", "Trend Template: what 8/8 means")
    st.caption("The score counts how many of these rules pass for a stock on the latest scan date.")
    tt_rules = [
        "Price is above both the 150-day and 200-day averages.",
        "The 150-day average is above the 200-day average.",
        "The 200-day average is rising versus about one month ago.",
        "The 50-day average is above both the 150-day and 200-day averages.",
        "Price is above the 50-day average.",
        "Price is at least 30% above its 52-week closing low.",
        "Price is within 25% of its 52-week closing high.",
        f"RS Rating is at least {m.MIN_RS_TT}.",
    ]
    tt_left, tt_right = st.columns(2)
    for i, rule in enumerate(tt_rules):
        with (tt_left if i < 4 else tt_right):
            st.markdown(f'<div class="guide-step"><b><span class="gok">✓ {i + 1}</span></b><p>{rule}</p></div>',
                        unsafe_allow_html=True)

    _gsec("05", "Setup tabs at a glance")
    s1, s2 = st.columns(2)
    with s1:
        st.markdown(f"""<div class="guide-card"><h4>VCP setups</h4><p>Switch between <b>Setups</b> and
        <b>Recent breakouts</b> inside the tab. Auto-marked charts show teal <b>VCP pivot boxes</b> from the last
        12 months with true left/right boundaries and labelled breakout arrows, separate from the broader
        <b>Base pivots</b> and the purple <b>Darvas boxes</b>. The three chips are independent. A pivot is a level
        to watch; wait for chart confirmation rather than treating proximity as a signal.</p></div>
        <div class="guide-card"><h4>Entry candidates</h4><p>A ranked shortlist combining RS, Trend Template, sector
        strength, a fresh pivot/breakout, volume and extension risk. Use <b>Strict</b>, <b>Balanced</b>,
        <b>Relaxed</b> or <b>Minervini Pro</b> to control selectivity; Balanced is the default.
        Minervini Pro adds the stricter X-post rules without changing the other presets.
        Confirm the chart and risk level before acting.</p></div>
        <div class="guide-card"><h4>Master List</h4><p>One clean list built from every screen. Duplicate symbols are
        removed; <b>In filters</b> shows where each stock came from, including <b>Darvas Box</b> after its scan.
        The <b>Confluence Score</b> rewards quality plus multiple confirmations, with tiers <b>A ≥ 85</b>,
        <b>B 70–84</b> and <b>C &lt; 70</b>. Use it as a shortlist map, not as an automatic buy signal.</p></div>
        <div class="guide-card"><h4>Weekly Shortlist</h4><p>Every Sunday at 5 PM IST the job saves the top 20 names from
        the 11-filter Master List, their day-end close at selection and the added / removed changes versus the
        previous Sunday. Gain since selection compares two day-end closes. Thirteen weekly lists are retained.</p></div>
        <div class="guide-card"><h4>Monthly Shortlist</h4><p>On the 1st of every month at 5 PM IST the job saves the top
        20 names from the same 11-filter Master List, their day-end close at selection and the added / removed changes
        versus the previous month. Gain since selection compares two day-end closes. Thirteen monthly lists are
        retained.</p></div>
        <div class="guide-card"><h4>Monthly Model Portfolio</h4><p>A paper portfolio that buys the Monthly Shortlist in equal
        weight (20 names, about 5% each) and rebalances in the first week of each month. Every trade and valuation uses
        the day-end close (Yahoo Finance), whole shares are used, and the leftover cash stays in the portfolio. The tab
        shows holdings, the BUY / SELL trade log and the monthly NAV history. It is a learning record, not a real money
        account, and no brokerage, slippage or taxes are applied.</p></div>
        <div class="guide-card"><h4>Stage 1 bases</h4><p>Stocks around a flat 150-day average with a sideways base.
        These are early watch-list candidates; the scanner does not call a base a confirmed uptrend.</p></div>""",
                    unsafe_allow_html=True)
    with s2:
        st.markdown(f"""<div class="guide-card"><h4>Breakouts</h4><p>Recent close above the prior
        {m.BREAKOUT_LOOKBACK}-session high, with volume at least {m.BREAKOUT_VOL_X}× the 50-day average and
        other range/base checks. Review the candle, volume and nearby resistance yourself.</p></div>
        <div class="guide-card"><h4>RS blue dot</h4><p>The RS line reaches a 52-week high while the stock price
        remains more than 2% below its own 52-week high. It highlights relative strength leading price; it is
        a watch signal, not a forecast.</p></div>
        <!-- --- DARVAS BOX START (rollback-safe guide) --- -->
        <div class="guide-card"><h4>Darvas boxes</h4><p>A high near the 52-week high that holds for three sessions
        becomes the box top; the lowest later low that holds becomes the stop. A close above the top ends the box.
        Boxes are calculated in the daily scan and saved with the results; the chart draws them automatically and the
        <b>Darvas boxes</b> chip is independent of <b>Base markers</b>.</p></div>
        <!-- --- DARVAS BOX END --- -->""",
                    unsafe_allow_html=True)

    _gsec("06", "Learn from a live example")
    st.caption("This small table uses the current scan data to illustrate how the columns fit together. It is an example for learning, not a recommendation.")
    guide_cols = [c for c in ["Symbol", "Trend_State", "RS_Rating", "RS_Excess_3M_%", "RS_Excess_6M_%",
                              "TT_Score", "Volume_Pressure_20D", "Stage"] if c in result.columns]
    guide_example = result.sort_values(["RS_Rating", "Weighted_Return_%"], ascending=False).head(5)
    if not guide_example.empty:
        ui.table(guide_example, guide_cols, ("RS_Rating", -1), font, "Compact",
                 search_keys=["Symbol", "Company Name"])
    else:
        st.info("A live example will appear when scan results are available.")

    _gsec("07", "Filters, details and charts")
    f1, f2 = st.columns(2)
    with f1:
        st.markdown("""<div class="guide-card"><h4>Keep the first pass broad</h4>
        <p>Start with the symbol/company search, sector filter and a modest minimum RS. Then narrow to liquid
        stocks or raise the RS threshold if the list is still large. Use <b>Custom screen builder</b> inside the
        <b>Filters</b> button to add up to three numeric conditions. Filters affect stock-list screens; the
        Breadth & sectors calculations use the liquid universe independently.</p></div>""", unsafe_allow_html=True)
    with f2:
        st.markdown("""<div class="guide-card"><h4>Open details, then the chart</h4>
        <p>Use the small <b>ⓘ</b> button beside a symbol for the in-app summary. Click the symbol itself to open
        its KLine chart, then use the subtle pencil button for optional drawings. Switch between <b>List</b> and
        <b>Strength map</b> to compare current RS signals; the map is not a historical price chart. Sort tables by
        clicking a heading and download them as CSV.</p></div>""",
                    unsafe_allow_html=True)

    _gsec("08", "Know the limits")
    st.markdown("""<div class="guide-good"><b>Best practice:</b> treat this app as a discovery and comparison tool.
    Confirm signals on the chart, consider liquidity and downside risk, and use your own rules. Scores, pattern
    labels and market context are based on historical data; they can be delayed, incomplete or wrong and do not
    predict future returns. Optional drawings stay in your browser only and never change scan results.</div>""",
                unsafe_allow_html=True)
    st.caption(f"Data as of {as_of:%d %b %Y}. RS ratings require sufficient price history; calculated scan coverage is {len(result)} stocks.")

with st.expander("Notes & limitations"):
    st.markdown(
        f"- **Data:** calculated once every weekday evening (about 5 pm IST, after the market closes) and saved "
        f"to the app's `data/` folder. The app reads those bundled CSV files first; it only uses a remote dataset "
        f"when `MARKETPULSE_DATA_URL` is configured. The shortlist and portfolio screens also fetch cached day-end "
        f"closes from Yahoo Finance so paper trades and valuations use the same close you see on Yahoo.\n"
        f"- **Universe:** the Nifty Total Market list from NSE (Nifty 500 + Nifty Microcap 250, about 750 stocks). "
        f"Placeholder `DUMMY…` rows are ignored; a few REIT units are included as NSE lists them.\n"
        f"- **RS Rating** ranks every rated stock in this universe (1-99). Stocks with less than 12 months of "
        f"price history, or with no Yahoo Finance data, are not rated.\n"
        f"- **Momentum context:** 3- and 6-month relative returns compare each stock with the Nifty 500. "
        f"**RS Δ vs benchmark** in the chart header compares stock and benchmark returns over each listed lookback; "
        f"it is not a true RS rating recalculated by timeframe. "
        f"The 20-day up/down volume ratio compares volume on rising and falling sessions; ≥1.25 is "
        f"up-volume dominant and ≤0.80 is down-volume dominant. This is not delivery or participant-flow data.\n"
        f"- **Trend status and extension labels are screening heuristics, not forecasts.** Strong trend requires "
        f"Stage 2, TT score ≥6/8, RS ≥80, and positive, improving 3-month relative strength. Developing uses "
        f"Stage 2, TT ≥5/8, RS ≥70, and positive 3-month relative strength. Weakening marks Stage 4, or "
        f"negative 3-month relative strength combined with TT ≤3 or down-volume dominance. Extended means price is at least "
        f"{m.EXTENSION_WARN_PCT:.0f}% above its 50-day SMA. Market breadth is Supportive at ≥60% above both "
        f"the 50- and 200-day SMAs, Weak when fewer than 40% are above either, and Mixed otherwise.\n"
        f"- **Liquid** = {LIQ_TEXT} (close × volume). The *Liquid stocks only* switch filters the stock lists; "
        f"breadth and sector figures always use liquid stocks.\n"
        f"- **Sectors** are NSE's 22 sectors, taken from the NSE index constituent list.\n"
        f"- **Market cap** = shares outstanding (Yahoo Finance, cached for a week) × the latest close, in ₹ crore. "
        f"Yahoo's share counts are occasionally stale or off for small companies, so treat borderline cases with care.\n"
        f"- 52-week high/low use closing prices, not intraday extremes.\n"
        f"- **Stages** use the 150-day SMA (about the 30-week average): Stage 2 = price above a rising average, "
        f"Stage 4 = below a falling one; Stage 1/3 = flat average after a decline/advance.\n"
        f"- **VCP, bases and breakouts are rule-based approximations** computed on daily closes/highs/lows. "
        f"They will flag some patterns a human would reject and miss others, so always confirm on the chart.\n"
        f"- **Drawing tools** are optional browser-side overlays saved per symbol and timeframe. Delete removes the "
        f"last drawing and Clear all removes every drawing for that symbol/timeframe only; they never affect scan "
        f"data, screens or other charts.\n"
        f"- RS Line is measured against the Nifty 500 index (Yahoo Finance); Yahoo data can have gaps.\n"
        f"- Educational tool, not investment advice."
    )

with st.expander("Disclaimer & data sources"):
    st.markdown("""
    <style>
    .policy-wrap{border:1px solid var(--mp-line);border-radius:14px;background:var(--mp-surface);
      padding:18px 20px;box-shadow:0 6px 18px var(--mp-shadow);margin:2px 0 12px}
    .policy-kicker{text-transform:uppercase;letter-spacing:.12em;font-size:.7rem;font-weight:800;
      color:var(--mp-accent);margin-bottom:8px}
    .policy-wrap h4{margin:0 0 9px;font-size:1.05rem;letter-spacing:-.01em}
    .policy-wrap p,.policy-wrap li{margin:0 0 9px;color:var(--mp-muted);line-height:1.62;font-size:.92rem}
    .policy-wrap a{color:var(--mp-accent);text-decoration:none;font-weight:700}
    .policy-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:11px;margin:13px 0}
    .policy-item{border:1px solid var(--mp-line);border-radius:12px;padding:13px 14px;
      background:color-mix(in srgb,var(--mp-accent) 5%,var(--mp-surface2))}
    .policy-item b{display:block;margin-bottom:4px;color:var(--mp-text);font-size:.9rem}
    .policy-item span{color:var(--mp-muted);font-size:.88rem;line-height:1.55}
    .policy-note{border-left:3px solid var(--mp-accent);padding:11px 14px;border-radius:0 10px 10px 0;
      background:color-mix(in srgb,var(--mp-accent) 8%,var(--mp-surface));color:var(--mp-text);line-height:1.62;font-size:.92rem}
    @media(max-width:700px){.policy-wrap{padding:15px 16px}.policy-wrap h4{font-size:.98rem}
      .policy-wrap p,.policy-wrap li,.policy-note{font-size:.89rem}}
    </style>
    <div class="policy-wrap">
      <div class="policy-kicker">Website policy</div>
      <h4>Track-750 — stock screening, charting and market analytics for Indian equities</h4>
      <p>This website is operated by <a href="mailto:momd.shakeel@gmail.com">momd.shakeel@gmail.com</a>
      and is hosted at <a href="https://track-750-refined.streamlit.app/">track-750-refined.streamlit.app</a>.</p>
      <p>Track-750 is for education and research only. It is not investment advice, a research report, or a
      recommendation to buy, sell or hold any security or fund. We are not registered with SEBI as an investment
      adviser or research analyst.</p>
      <div class="policy-grid">
        <div class="policy-item"><b>Charts</b><span>Technical charts are built with KLineChart, used under the Apache License 2.0.</span></div>
        <div class="policy-item"><b>Prices</b><span>Daily price data is provided by Yahoo Finance. This is not a live market feed.</span></div>
        <div class="policy-item"><b>Universe &amp; sectors</b><span>NSE Nifty Total Market constituent list and NSE basic-industry classification.</span></div>
        <div class="policy-item"><b>Index history</b><span>niftyindices.com index history is used for benchmark context where available.</span></div>
      </div>
      <div class="policy-note"><b>Data &amp; performance notice:</b> data is end-of-day, updated after each market close,
      and is not live. It may be delayed or contain errors, so verify prices and corporate actions with the exchange
      or another official source before acting. Rankings, screens and backtests are mechanical outputs of rules applied
      to historical data. Past and backtested performance does not guarantee future results, and backtests carry known
      limitations such as missing delisted companies, idealised fills, and no taxes or costs.</div>
      <p style="margin-top:12px"><b>Markets carry risk of loss.</b> Do your own research and consult a SEBI-registered
      investment adviser before making investment decisions.</p>
    </div>
    """, unsafe_allow_html=True)
