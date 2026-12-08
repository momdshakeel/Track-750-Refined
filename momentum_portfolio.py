"""Monthly Momentum Portfolio engine for MarketPulse 750.

Strategy (confirmed by the user):
  * 20 holdings, 5% target weight each, Rs 5,00,000 paper capital.
  * Rank the full eligible universe with the risk-adjusted cross-sectional score:
        momentum ratio = return / 12-month daily-return standard deviation
        z-scores across the eligible universe, sample std (n-1)
        weighted z = (1/3) * z(6-1) + (2/3) * z(12-1)
        normalised score = min-max scaling of the weighted z
    12-1 and 6-1 skip the most recent 21 sessions; RS Rating is a tie-breaker only.
  * Top 40 pool, hold the top 20, keep a holding while it remains in the top 40,
    fill vacancies from the highest-ranked names in the top 40 (rank buffer).
  * Monthly rebalance: rank on the last trading day of the previous month and
    execute at the close of the first trading day of the new month.
  * Eligibility: average traded value >= Rs 10 cr, market cap >= Rs 500 cr,
    12+ months of history, price above the 200-DMA, 50-DMA above the 200-DMA,
    not BE/T2T, not a penny stock, and affordable at 5% of the portfolio.
  * Sector cap: at most 5 of 20 in one sector.
  * Optional market-regime switch (default off): Nifty 500 below its 200-DMA for
    five consecutive sessions at month-end -> 50% equity (top 10 at 5% + cash).
  * No brokerage, slippage, STT or taxes; adjusted Yahoo closes are used so splits
    and dividends do not create fake momentum signals.

The module has no Streamlit dependency, so the app and the CLI run the exact same
maths. State lives in data/portfolio/momentum_portfolio.json. The existing Monthly
Model Portfolio is not read or written by this module.
"""
from __future__ import annotations

import copy
import json
import math
import os
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

try:  # yfinance is already in requirements.txt; failure is surfaced at fetch time.
    import yfinance as yf
except Exception:  # pragma: no cover
    yf = None


# ------------------------------------------------------------------ settings
DATA_DIR = "data"
OUT_DIR = os.path.join(DATA_DIR, "portfolio")
OUT_FILE = os.path.join(OUT_DIR, "momentum_portfolio.json")
IST = timezone(timedelta(hours=5, minutes=30))

START_CAPITAL = 500_000.0        # Rs 5 lakh paper capital
MAX_HOLDINGS = 20                # 20 names at 5% each
POOL_SIZE = 40                   # rank buffer
SECTOR_CAP = 5                   # at most 25% in one sector
TARGET_WEIGHT = 0.05
WEIGHT_TOLERANCE = 0.01          # 4.5% - 5.5% band at rebalance

LOOKBACK_12M = 252
LOOKBACK_6M = 126
SKIP_SESSIONS = 21               # skip the most recent month (12-1 / 6-1)
MIN_HISTORY = LOOKBACK_12M + SKIP_SESSIONS + 1
MIN_LIQUIDITY_CR = 10.0
MIN_MCAP_CR = 500.0
MIN_PRICE = 20.0
EXCLUDED_SERIES = {"BE", "T2T"}

BENCHMARKS = ("^CRSLDX", "^NSEI")   # Nifty 500, fallback Nifty 50
BENCHMARK_NAME = "Nifty 500"
BENCHMARK_PERIOD = "2y"
BATCH_SIZE = 80
FETCH_RETRIES = 1

REGIME_MA = 200
REGIME_CONFIRM_DAYS = 5
RISK_OFF_EQUITY = 0.50

SCORE_COLUMNS = [
    "Momentum_Rank", "Symbol", "Company Name", "Sector", "Ticker", "Close",
    "Return_6M_%", "Return_12M_%", "Std_Dev_%", "Ratio_6M", "Ratio_12M",
    "Z_6M", "Z_12M", "Weighted_Z", "Momentum_Score", "RS_Rating",
    "Avg_Value_Cr", "Market_Cap_Cr", "Affordable", "Eligible_Note",
]


# ------------------------------------------------------------------ small helpers
def _clean_number(value, digits=2):
    if value is None or pd.isna(value):
        return None
    return round(float(value), digits)


def inr(value):
    """Indian-grouped rupee text, e.g. 500000 -> Rs 5,00,000."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "-"
    sign = "-" if number < 0 else ""
    text = f"{abs(number):.0f}"
    if len(text) > 3:
        head, tail = text[:-3], text[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        text = ",".join(groups) + "," + tail
    return f"{sign}₹{text}"


def _load_json(path):
    try:
        with open(path, encoding="utf-8") as handle:
            loaded = json.load(handle)
        return loaded if isinstance(loaded, dict) else {}
    except (OSError, ValueError):
        return {}


def load_state(path=OUT_FILE):
    return _load_json(path)


def _jsonable(value):
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        number = float(value)
        return None if math.isnan(number) or math.isinf(number) else number
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d")
    if value is pd.NaT:
        return None
    return value


def save_state(state, path=OUT_FILE):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    temp_file = path + ".tmp"
    with open(temp_file, "w", encoding="utf-8") as handle:
        json.dump(_jsonable(state), handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    os.replace(temp_file, path)


def _clean_index(index):
    idx = pd.to_datetime(index)
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_localize(None)
    return pd.DatetimeIndex(idx).normalize()


def _close_frame(data, batch):
    if data is None or not hasattr(data, "get"):
        raise RuntimeError("Yahoo Finance returned no data.")
    close = data.get("Close")
    if close is None:
        raise RuntimeError("Yahoo Finance response had no Close field.")
    if isinstance(close, pd.Series):
        return close.to_frame(str(batch[0]))
    if isinstance(close.columns, pd.MultiIndex):
        levels = [list(level) for level in close.columns.levels]
        price_level = None
        for pos, values in enumerate(levels):
            if any(str(v).strip().lower() == "close" for v in values):
                price_level = pos
                break
        if price_level is None:
            raise RuntimeError("Unexpected Yahoo Finance column layout.")
        close = close.xs("Close", axis=1, level=price_level)
        if isinstance(close, pd.Series):
            return close.to_frame(str(batch[0]))
    frame = close.copy()
    frame.columns = [str(c) for c in frame.columns]
    return frame


def download_adjusted_close(tickers, period=BENCHMARK_PERIOD):
    """Batch-download adjusted daily closes. Returns a DataFrame only."""
    if yf is None:
        raise RuntimeError("yfinance is not installed. Add it to requirements.txt.")
    tickers = [str(t).strip() for t in tickers if str(t).strip()]
    if not tickers:
        raise RuntimeError("No tickers were supplied.")

    frames = []
    failed = []
    last_error = None
    for start in range(0, len(tickers), BATCH_SIZE):
        batch = tickers[start:start + BATCH_SIZE]
        last_error = None
        for attempt in range(FETCH_RETRIES + 1):
            try:
                data = yf.download(
                    batch, period=period, interval="1d", auto_adjust=True,
                    progress=False, threads=True, timeout=30,
                )
                frame = _close_frame(data, batch)
                if not frame.empty:
                    frames.append(frame)
                last_error = None
                break
            except Exception as error:  # one bad batch should not kill the run
                last_error = error
                if attempt < FETCH_RETRIES:
                    time.sleep(1.5 * (attempt + 1))
        if last_error is not None:
            failed.extend(batch)

    if not frames:
        raise RuntimeError(f"Yahoo Finance download failed ({last_error}).")
    close = pd.concat(frames, axis=1)
    close = close.loc[:, ~close.columns.duplicated()]
    close.index = _clean_index(close.index)
    close = close.sort_index().dropna(axis=1, how="all")
    if close.empty:
        raise RuntimeError("Yahoo Finance returned only empty price series.")
    close.attrs["failed_tickers"] = failed
    return close


def pick_benchmark(prices):
    """Return (symbol, series) for Nifty 500, falling back to Nifty 50."""
    for symbol in BENCHMARKS:
        if symbol in prices.columns:
            series = prices[symbol].dropna()
            if not series.empty:
                return symbol, series
    return None, pd.Series(dtype=float)


# ------------------------------------------------------------------ metadata
def tickers_from_frame(frame):
    """Yahoo tickers for every stock in the saved scan."""
    if frame is None or frame.empty or "Symbol" not in frame.columns:
        return []
    if "Ticker" in frame.columns:
        raw = frame["Ticker"].astype(str)
    else:
        raw = frame["Symbol"].astype(str).str.strip() + ".NS"
    return sorted({t.strip() for t in raw if t.strip() and t.strip().lower() != "nan"})


def universe_tickers(frame):
    """Tickers that pass the static liquidity, market-cap and series filters.

    This only trims the Yahoo download; the full eligibility test still runs in
    compute_scores(), including the point-in-time trend and history checks.
    """
    meta = scan_meta(frame)
    tickers = []
    for ticker in tickers_from_frame(frame):
        info = _lookup(meta, ticker)
        if not info:
            continue
        if info["series"] in EXCLUDED_SERIES:
            continue
        liquidity = info["liquidity"]
        mcap = info["mcap"]
        if pd.isna(liquidity) or float(liquidity) < MIN_LIQUIDITY_CR:
            continue
        if pd.isna(mcap) or float(mcap) < MIN_MCAP_CR:
            continue
        tickers.append(ticker)
    return sorted(set(tickers))


def scan_meta(frame):
    """Map Yahoo ticker -> scan metadata. Also keys plain NSE symbols."""
    meta = {}
    if frame is None or frame.empty or "Symbol" not in frame.columns:
        return meta
    for _, row in frame.iterrows():
        symbol = str(row.get("Symbol", "")).strip()
        if not symbol:
            continue
        ticker = str(row.get("Ticker", "") or "").strip()
        if not ticker or ticker.lower() == "nan":
            ticker = f"{symbol}.NS"
        sector = str(row.get("Sector", "") or "").strip() or "Unknown"
        record = {
            "symbol": symbol,
            "ticker": ticker,
            "company": str(row.get("Company Name", "") or "").strip(),
            "sector": sector,
            "rs": pd.to_numeric(row.get("RS_Rating"), errors="coerce"),
            "liquidity": pd.to_numeric(row.get("Avg_Value_Cr"), errors="coerce"),
            "mcap": pd.to_numeric(row.get("Market_Cap_Cr"), errors="coerce"),
            "series": str(row.get("Series", "") or "").strip().upper(),
        }
        meta[ticker] = record
        meta.setdefault(symbol, record)
    return meta


def _lookup(meta, ticker, symbol=""):
    if ticker in meta:
        return meta[ticker]
    if symbol and symbol in meta:
        return meta[symbol]
    plain = str(ticker).replace(".NS", "")
    return meta.get(plain)


# ------------------------------------------------------------------ scoring
def compute_scores(prices, meta, as_of=None, nav=None):
    """Rank the eligible universe with the confirmed 6-1 / 12-1 risk-adjusted score."""
    columns = list(SCORE_COLUMNS)
    if prices is None or prices.empty:
        return pd.DataFrame(columns=columns)

    frame = prices
    if as_of is not None:
        frame = frame.loc[:pd.Timestamp(as_of)]
    if frame.empty:
        return pd.DataFrame(columns=columns)

    records = []
    for ticker in frame.columns:
        series = frame[ticker].dropna()
        if len(series) < MIN_HISTORY:
            continue
        close = float(series.iloc[-1])
        if not np.isfinite(close) or close < MIN_PRICE:
            continue
        ma50 = float(series.iloc[-50:].mean())
        ma200 = float(series.iloc[-200:].mean())
        if not (np.isfinite(ma50) and np.isfinite(ma200)):
            continue
        if not (close > ma200 and ma50 > ma200):
            continue

        info = _lookup(meta, str(ticker))
        if not info:
            continue
        if info["series"] in EXCLUDED_SERIES:
            continue
        liquidity = info["liquidity"]
        mcap = info["mcap"]
        if pd.isna(liquidity) or float(liquidity) < MIN_LIQUIDITY_CR:
            continue
        if pd.isna(mcap) or float(mcap) < MIN_MCAP_CR:
            continue

        p_lag = float(series.iloc[-1 - SKIP_SESSIONS])
        p_6 = float(series.iloc[-1 - SKIP_SESSIONS - LOOKBACK_6M])
        p_12 = float(series.iloc[-1 - SKIP_SESSIONS - LOOKBACK_12M])
        if min(p_lag, p_6, p_12) <= 0:
            continue
        ret6 = p_lag / p_6 - 1.0
        ret12 = p_lag / p_12 - 1.0
        daily = series.pct_change().iloc[-LOOKBACK_12M:]
        std = float(daily.std(ddof=1))
        if not np.isfinite(std) or std <= 0:
            continue

        affordable = True if nav is None else bool(close <= float(nav) * TARGET_WEIGHT)
        records.append({
            "Symbol": info["symbol"],
            "Company Name": info["company"],
            "Sector": info["sector"],
            "Ticker": str(ticker),
            "Close": round(close, 2),
            "Return_6M_%": round(ret6 * 100.0, 2),
            "Return_12M_%": round(ret12 * 100.0, 2),
            "Std_Dev_%": round(std * 100.0, 2),
            "Ratio_6M": round(ret6 / std, 4),
            "Ratio_12M": round(ret12 / std, 4),
            "RS_Rating": _clean_number(info["rs"], 0),
            "Avg_Value_Cr": _clean_number(liquidity, 1),
            "Market_Cap_Cr": _clean_number(mcap, 0),
            "Affordable": affordable,
            "Eligible_Note": "Eligible",
        })

    if not records:
        return pd.DataFrame(columns=columns)

    ranked = pd.DataFrame(records)
    z6_std = ranked["Ratio_6M"].std(ddof=1)
    z12_std = ranked["Ratio_12M"].std(ddof=1)
    ranked["Z_6M"] = ((ranked["Ratio_6M"] - ranked["Ratio_6M"].mean()) / z6_std).round(4) \
        if z6_std and np.isfinite(z6_std) else 0.0
    ranked["Z_12M"] = ((ranked["Ratio_12M"] - ranked["Ratio_12M"].mean()) / z12_std).round(4) \
        if z12_std and np.isfinite(z12_std) else 0.0
    ranked["Weighted_Z"] = (ranked["Z_6M"] / 3.0 + ranked["Z_12M"] * 2.0 / 3.0).round(4)

    low = float(ranked["Weighted_Z"].min())
    high = float(ranked["Weighted_Z"].max())
    ranked["Momentum_Score"] = ((ranked["Weighted_Z"] - low) / (high - low)).round(4) \
        if high > low else 0.5

    ranked["RS_Rating"] = pd.to_numeric(ranked["RS_Rating"], errors="coerce").fillna(0)
    ranked = ranked.sort_values(
        ["Weighted_Z", "RS_Rating", "Symbol"], ascending=[False, False, True], kind="stable"
    ).reset_index(drop=True)
    ranked["Momentum_Rank"] = np.arange(1, len(ranked) + 1)
    return ranked[columns]


# ------------------------------------------------------------------ target selection
def select_targets(ranked, holdings, nav, risk_off=False, sector_cap=SECTOR_CAP):
    """Keep top-40 holdings and fill vacancies from the next-best top-40 names."""
    slots = 10 if risk_off else MAX_HOLDINGS
    if ranked is None or ranked.empty:
        return [], pd.DataFrame(columns=SCORE_COLUMNS), {}, {}

    pool = ranked.head(POOL_SIZE).copy()
    pool_rows = {str(row["Symbol"]): row for _, row in pool.iterrows()}
    held = {str(h.get("symbol", "")) for h in holdings}
    dropped = set()

    kept = [row for _, row in pool.iterrows() if str(row["Symbol"]) in held]
    counts = Counter(str(row["Sector"]) for row in kept)
    for sector, count in list(counts.items()):
        if count <= sector_cap:
            continue
        candidates = sorted(
            [row for row in kept if str(row["Sector"]) == sector],
            key=lambda row: int(row["Momentum_Rank"]), reverse=True,
        )
        for row in candidates[:count - sector_cap]:
            dropped.add(str(row["Symbol"]))
    kept = [row for row in kept if str(row["Symbol"]) not in dropped]

    if len(kept) > slots:  # regime risk-off reduces the equity sleeve to 10 names
        kept = sorted(kept, key=lambda row: int(row["Momentum_Rank"]))
        for row in kept[slots:]:
            dropped.add(str(row["Symbol"]))
        kept = kept[:slots]

    counts = Counter(str(row["Sector"]) for row in kept)
    targets = list(kept)
    target_syms = {str(row["Symbol"]) for row in targets}
    blocked = {}

    for _, row in pool.iterrows():
        if len(targets) >= slots:
            break
        symbol = str(row["Symbol"])
        if symbol in target_syms or symbol in held:
            continue
        sector = str(row["Sector"])
        if counts.get(sector, 0) >= sector_cap:
            blocked[symbol] = "Sector cap (max 5)"
            continue
        if not bool(row.get("Affordable", True)):
            blocked[symbol] = "Price above 5% cap"
            continue
        targets.append(row)
        target_syms.add(symbol)
        counts[sector] += 1

    status = {}
    for _, row in pool.iterrows():
        symbol = str(row["Symbol"])
        if symbol in target_syms:
            status[symbol] = "Held" if symbol in held else "New entry"
        elif symbol in held:
            if symbol in dropped:
                status[symbol] = "Exit · sector cap"
            elif risk_off:
                status[symbol] = "Exit · regime risk-off"
            else:
                status[symbol] = "Exit · rebalance"
        elif symbol in blocked:
            status[symbol] = f"Blocked · {blocked[symbol]}"
        else:
            status[symbol] = "Pool · rank buffer"

    exit_reasons = {}
    for symbol in held:
        if symbol in target_syms:
            continue
        if symbol in dropped:
            exit_reasons[symbol] = "Sector cap (max 5)"
        elif symbol not in pool_rows:
            exit_reasons[symbol] = "Dropped out of top 40"
        elif risk_off:
            exit_reasons[symbol] = "Regime risk-off"
        else:
            exit_reasons[symbol] = "Rebalance exit"
    for symbol in held:
        if symbol not in pool_rows:
            status[symbol] = "Exit · outside top 40"

    return targets, pool, status, exit_reasons


# ------------------------------------------------------------------ prices
def _price_on(prices, symbol, date, fallback=None):
    if prices is None or symbol not in prices.columns:
        return fallback
    series = prices[symbol].dropna()
    if series.empty:
        return fallback
    series = series.loc[:pd.Timestamp(date)]
    if series.empty:
        return fallback
    value = float(series.iloc[-1])
    return value if np.isfinite(value) and value > 0 else fallback


def _holding_price(holding, prices, date, fallback=True):
    ticker = str(holding.get("ticker") or f"{holding.get('symbol', '')}.NS")
    value = _price_on(prices, ticker, date)
    if value is None:
        value = _price_on(prices, str(holding.get("symbol", "")), date)
    if value is None and fallback:
        value = float(holding.get("last_price") or holding.get("avg_price") or 0)
    return value


# ------------------------------------------------------------------ regime
def compute_regime(benchmark, as_of=None):
    series = benchmark.dropna() if benchmark is not None else pd.Series(dtype=float)
    if as_of is not None:
        series = series.loc[:pd.Timestamp(as_of)]
    info = {
        "enabled": True,
        "risk_off": False,
        "benchmark_close": None,
        "benchmark_ma200": None,
        "below_200_streak": 0,
        "as_of": str(pd.Timestamp(as_of).date()) if as_of is not None else None,
    }
    if len(series) < REGIME_MA + REGIME_CONFIRM_DAYS:
        return info
    ma200 = series.rolling(REGIME_MA).mean()
    below = (series < ma200).iloc[-REGIME_CONFIRM_DAYS:]
    info.update({
        "benchmark_close": round(float(series.iloc[-1]), 2),
        "benchmark_ma200": round(float(ma200.iloc[-1]), 2) if pd.notna(ma200.iloc[-1]) else None,
        "below_200_streak": int(below.sum()),
        "risk_off": bool(below.all()),
    })
    return info


# ------------------------------------------------------------------ rebalance
def _new_state(trade_date):
    return {
        "version": 1,
        "strategy": "Monthly Momentum Portfolio",
        "start_capital": START_CAPITAL,
        "inception": trade_date,
        "cash": START_CAPITAL,
        "holdings": [],
        "trades": [],
        "monthly_snapshots": [],
        "monthly_rankings": [],
        "nav_history": [],
        "last_rebalance": None,
        "last_rebalance_month": None,
        "last_refresh": None,
        "last_mark_date": None,
        "regime_enabled": False,
        "regime": {},
    }


def rebalance(state, ranked, prices, trade_date, scan_date="", ranked_as_of=None,
              risk_off=False, regime_info=None, regime_enabled=False):
    """Rebalance to the target list and return the new state. No transaction costs."""
    trade_date = str(pd.Timestamp(trade_date).date())
    month = trade_date[:7]
    state = copy.deepcopy(state) if state else _new_state(trade_date)
    state.setdefault("trades", [])
    state.setdefault("monthly_snapshots", [])
    state.setdefault("monthly_rankings", [])

    holdings = {str(h["symbol"]): dict(h) for h in state.get("holdings", []) or []}
    cash = float(state.get("cash", state.get("start_capital", START_CAPITAL)) or 0)

    def execution_price(symbol, ticker=""):
        ticker = ticker or f"{symbol}.NS"
        value = _price_on(prices, ticker, trade_date)
        if value is None:
            value = _price_on(prices, symbol, trade_date)
        return value

    nav_before = cash
    for symbol, holding in holdings.items():
        price = _holding_price(holding, prices, trade_date)
        nav_before += float(holding.get("units", 0)) * price

    targets, pool, status, exit_reasons = select_targets(
        ranked, holdings.values(), nav_before, risk_off=risk_off
    )
    target_syms = {str(row["Symbol"]) for row in targets}
    target_value = nav_before * TARGET_WEIGHT

    trades = []

    def add_trade(symbol, action, units, price, reason, company="", rank=None):
        trades.append({
            "date": trade_date,
            "action": action,
            "symbol": symbol,
            "company": company,
            "units": int(units),
            "price": _clean_number(price),
            "value": _clean_number(units * price),
            "reason": reason,
            "cash_after": _clean_number(cash),
            "rank": int(rank) if rank is not None else None,
        })

    # Exit names that are no longer in the target portfolio.
    for symbol in list(holdings):
        if symbol in target_syms:
            continue
        holding = holdings[symbol]
        price = _holding_price(holding, prices, trade_date)
        if price <= 0:
            continue
        units = float(holding.get("units", 0))
        proceeds = units * price
        cash += proceeds
        holdings.pop(symbol)
        add_trade(symbol, "SELL", units, price,
                  exit_reasons.get(symbol, "Rebalance exit"), holding.get("company", ""))

    entries = 0
    exits = sum(1 for trade in trades if trade["action"] == "SELL")

    # Round to the nearest whole share so a high-priced name is not left at half
    # weight. Kept names are only traded when they leave the 4.5%-5.5% band.
    plans = []
    for _, row in sorted(enumerate(targets), key=lambda item: int(item[1]["Momentum_Rank"])):
        row = row if isinstance(row, pd.Series) else targets[row]
        symbol = str(row["Symbol"])
        ticker = str(row.get("Ticker", "") or f"{symbol}.NS")
        price = execution_price(symbol, ticker)
        if price is None or price <= 0:
            status[symbol] = "Blocked · no execution price"
            continue
        desired = max(1, int(round(target_value / price)))
        plans.append({
            "row": row,
            "symbol": symbol,
            "ticker": ticker,
            "price": price,
            "desired": desired,
            "holding": holdings.get(symbol),
        })

    for plan in plans:
        holding = plan["holding"]
        if not holding:
            continue
        symbol = plan["symbol"]
        price = plan["price"]
        held = int(holding.get("units", 0))
        weight = (held * price / nav_before) if nav_before else 0.0
        if weight > TARGET_WEIGHT + WEIGHT_TOLERANCE and held > plan["desired"]:
            sold = held - plan["desired"]
            cash += sold * price
            holding["units"] = plan["desired"]
            holding["cost"] = _clean_number(plan["desired"] * float(holding.get("avg_price", price)))
            if holding["units"] <= 0:
                holdings.pop(symbol, None)
            add_trade(symbol, "SELL", sold, price, "Trim to 5% weight",
                      holding.get("company", ""), plan["row"].get("Momentum_Rank"))
        elif weight < TARGET_WEIGHT - WEIGHT_TOLERANCE and held < plan["desired"]:
            affordable = int(max(0.0, cash) // price)
            bought = min(plan["desired"] - held, affordable)
            if bought > 0:
                cost = bought * price
                cash -= cost
                total = held + bought
                holding["avg_price"] = ((held * float(holding.get("avg_price", price))) + cost) / total
                holding["units"] = total
                holding["cost"] = _clean_number(total * holding["avg_price"])
                add_trade(symbol, "BUY", bought, price, "Top-up to 5% weight",
                          holding.get("company", ""), plan["row"].get("Momentum_Rank"))
        holding["last_price"] = _clean_number(price)
        holding["last_price_date"] = trade_date

    # New entries: keep at least one share each, then trim the largest planned
    # allocations until the whole basket is affordable with the available cash.
    new_plans = [plan for plan in plans if plan["holding"] is None]
    total_new_cost = sum(plan["desired"] * plan["price"] for plan in new_plans)
    while total_new_cost > cash and any(plan["desired"] > 1 for plan in new_plans):
        candidate = max(
            (plan for plan in new_plans if plan["desired"] > 1),
            key=lambda plan: plan["desired"] * plan["price"],
        )
        candidate["desired"] -= 1
        total_new_cost -= candidate["price"]

    for plan in new_plans:
        symbol = plan["symbol"]
        price = plan["price"]
        units = min(plan["desired"], int(max(0.0, cash) // price))
        if units <= 0:
            status[symbol] = "Blocked · not enough cash"
            continue
        cost = units * price
        cash -= cost
        holdings[symbol] = {
            "symbol": symbol,
            "ticker": plan["ticker"],
            "company": str(plan["row"].get("Company Name", "") or ""),
            "sector": str(plan["row"].get("Sector", "") or "Unknown"),
            "units": units,
            "avg_price": _clean_number(price),
            "cost": _clean_number(cost),
            "buy_date": trade_date,
            "entry_rank": int(plan["row"].get("Momentum_Rank", 0)),
            "last_price": _clean_number(price),
            "last_price_date": trade_date,
        }
        entries += 1
        add_trade(symbol, "BUY", units, price,
                  f"New entry (rank {int(plan['row'].get('Momentum_Rank', 0))})",
                  plan["row"].get("Company Name", ""), plan["row"].get("Momentum_Rank"))

    # Put leftover cash to work one share at a time, always to the most underweight
    # name and never above the 5.5% upper band.
    for _ in range(200):
        candidates = []
        for plan in plans:
            holding = holdings.get(plan["symbol"])
            if not holding:
                continue
            units = int(holding.get("units", 0))
            price = plan["price"]
            if cash < price:
                continue
            if nav_before and (units + 1) * price / nav_before > TARGET_WEIGHT + WEIGHT_TOLERANCE:
                continue
            gap = target_value - units * price
            if gap <= 0:
                continue
            candidates.append((gap, plan, holding))
        if not candidates:
            break
        _, plan, holding = max(candidates, key=lambda item: item[0])
        price = plan["price"]
        units = int(holding.get("units", 0))
        cash -= price
        total = units + 1
        holding["avg_price"] = ((units * float(holding.get("avg_price", price))) + price) / total
        holding["units"] = total
        holding["cost"] = _clean_number(total * holding["avg_price"])
        add_trade(plan["symbol"], "BUY", 1, price, "Extra share from cash",
                  holding.get("company", ""), plan["row"].get("Momentum_Rank"))

    holdings_value = 0.0
    for symbol, holding in holdings.items():
        price = _holding_price(holding, prices, trade_date)
        holding["last_price"] = _clean_number(price)
        holding["last_price_date"] = trade_date
        holdings_value += float(holding.get("units", 0)) * price

    nav = cash + holdings_value
    start = float(state.get("start_capital") or START_CAPITAL)
    snapshot = {
        "date": trade_date,
        "month": month,
        "nav": _clean_number(nav),
        "cash": _clean_number(cash),
        "holdings_value": _clean_number(holdings_value),
        "return_pct": _clean_number((nav / start - 1) * 100 if start else 0),
        "names": len(holdings),
        "scan_date": str(scan_date or trade_date)[:10],
        "regime": "Risk-off" if risk_off else "Invested",
        "entries": entries,
        "exits": exits,
        "ranked_as_of": str(pd.Timestamp(ranked_as_of).date()) if ranked_as_of is not None else trade_date,
    }

    ranking_rows = []
    for _, row in pool.iterrows():
        symbol = str(row["Symbol"])
        record = {key: row.get(key) for key in SCORE_COLUMNS if key in row.index}
        record["Status"] = status.get(symbol, "Pool · rank buffer")
        record["Reason"] = status.get(symbol, "")
        ranking_rows.append(record)

    ranking = {
        "date": trade_date,
        "month": month,
        "as_of": snapshot["ranked_as_of"],
        "universe": int(len(ranked)) if ranked is not None else 0,
        "eligible": int(len(ranked)) if ranked is not None else 0,
        "rows": ranking_rows,
    }

    state["cash"] = _clean_number(cash)
    state["holdings"] = sorted(holdings.values(), key=lambda h: str(h.get("symbol", "")))
    state["trades"] = (state.get("trades", []) or []) + trades
    state["monthly_snapshots"] = [
        item for item in state.get("monthly_snapshots", []) if str(item.get("date", ""))[:10] != trade_date
    ] + [snapshot]
    state["monthly_snapshots"].sort(key=lambda item: str(item.get("date", "")))
    state["monthly_rankings"] = [
        item for item in state.get("monthly_rankings", []) if str(item.get("month")) != month
    ] + [ranking]
    state["monthly_rankings"].sort(key=lambda item: str(item.get("month", "")))
    state["last_rebalance"] = trade_date
    state["last_rebalance_month"] = month
    state["regime_enabled"] = bool(regime_enabled)
    state["regime"] = regime_info or {}
    state["last_refresh"] = trade_date
    state["last_mark_date"] = trade_date
    state["nav_history"] = build_nav_history(state, prices, as_of=trade_date)
    return state


# ------------------------------------------------------------------ NAV history
def build_nav_history(state, prices, as_of=None):
    """Reconstruct a daily NAV from the trade log and adjusted closes."""
    trades = sorted(
        state.get("trades", []) or [],
        key=lambda trade: (str(trade.get("date", ""))[:10],
                           0 if trade.get("action") == "SELL" else 1),
    )
    if not trades or prices is None or prices.empty:
        return []

    start = float(state.get("start_capital") or START_CAPITAL)
    inception = str(state.get("inception") or trades[0].get("date", ""))[:10]
    if not inception:
        return []
    as_of = str(pd.Timestamp(as_of).date()) if as_of is not None else str(prices.index.max().date())

    benchmark_symbol, benchmark = pick_benchmark(prices)
    idx = pd.DatetimeIndex(prices.index)
    idx = idx[(idx >= pd.Timestamp(inception)) & (idx <= pd.Timestamp(as_of))]
    if len(idx) == 0:
        return []

    cash = start
    positions = defaultdict(float)
    trade_index = 0
    history = []
    benchmark_start = None

    for date in idx:
        while trade_index < len(trades):
            trade = trades[trade_index]
            trade_date = pd.Timestamp(str(trade.get("date", ""))[:10])
            if trade_date > date:
                break
            symbol = str(trade.get("symbol", ""))
            units = float(trade.get("units", 0) or 0)
            price = float(trade.get("price", 0) or 0)
            if trade.get("action") == "BUY":
                cash -= units * price
                positions[symbol] += units
            else:
                cash += units * price
                positions[symbol] -= units
                if positions[symbol] <= 1e-9:
                    positions.pop(symbol, None)
            trade_index += 1

        holdings_value = 0.0
        for symbol, units in positions.items():
            price = _price_on(prices, symbol, date)
            if price is None:
                price = _price_on(prices, f"{symbol}.NS", date, fallback=0.0)
            holdings_value += units * float(price or 0.0)

        nav = cash + holdings_value
        bench_value = None
        bench_return = None
        if not benchmark.empty:
            bench_series = benchmark.loc[:date].dropna()
            if len(bench_series):
                if benchmark_start is None:
                    # The first NAV date is inception; use that session's benchmark
                    # close so the comparison runs from the same starting point.
                    benchmark_start = float(bench_series.iloc[-1])
                if benchmark_start:
                    bench_value = start * float(bench_series.iloc[-1]) / benchmark_start
                    bench_return = (bench_value / start - 1) * 100

        history.append({
            "Date": date.strftime("%Y-%m-%d"),
            "Portfolio_Value": _clean_number(nav),
            "Return_%": _clean_number((nav / start - 1) * 100 if start else 0),
            "Cash": _clean_number(cash),
            "Names": len(positions),
            "Benchmark_Symbol": benchmark_symbol,
            "Benchmark_Value": _clean_number(bench_value) if bench_value is not None else None,
            "Benchmark_Return_%": _clean_number(bench_return) if bench_return is not None else None,
        })
    return history


def refresh_portfolio(state, prices, as_of=None):
    """Refresh marks and NAV history without trading."""
    if not state:
        return state
    state = copy.deepcopy(state)
    as_of = str(pd.Timestamp(as_of).date()) if as_of is not None else str(pd.Timestamp.today().date())
    for holding in state.get("holdings", []) or []:
        price = _holding_price(holding, prices, as_of, fallback=False)
        if price is not None:
            holding["last_price"] = _clean_number(price)
            holding["last_price_date"] = as_of
    state["nav_history"] = build_nav_history(state, prices, as_of=as_of)
    state["last_refresh"] = as_of
    state["last_mark_date"] = as_of
    return state


# ------------------------------------------------------------------ reporting
def summary(state, prices=None, as_of=None):
    cash = float(state.get("cash", 0) or 0)
    holdings = state.get("holdings", []) or []
    value = 0.0
    for holding in holdings:
        price = _holding_price(holding, prices, as_of) if prices is not None else \
            float(holding.get("last_price") or holding.get("avg_price") or 0)
        value += float(holding.get("units", 0)) * price
    nav = cash + value
    start = float(state.get("start_capital") or START_CAPITAL)
    history = state.get("nav_history", []) or []
    benchmark_return = history[-1].get("Benchmark_Return_%") if history else None
    mark_date = history[-1].get("Date") if history else state.get("last_mark_date")
    return {
        "cash": _clean_number(cash),
        "holdings_value": _clean_number(value),
        "nav": _clean_number(nav),
        "start_capital": _clean_number(start),
        "return_pct": _clean_number((nav / start - 1) * 100 if start else 0),
        "benchmark_return_pct": benchmark_return,
        "invested_pct": _clean_number(value / nav * 100 if nav else 0),
        "names": len(holdings),
        "mark_date": mark_date,
    }


def holdings_frame(state, prices=None, as_of=None):
    today = pd.Timestamp(as_of).date() if as_of is not None else datetime.now(IST).date()
    latest_rank = {}
    rankings = state.get("monthly_rankings", []) or []
    if rankings:
        for row in rankings[-1].get("rows", []) or []:
            latest_rank[str(row.get("Symbol", ""))] = row.get("Momentum_Rank")
    totals = summary(state, prices, as_of)
    nav = float(totals.get("nav") or 0)
    records = []
    for holding in state.get("holdings", []) or []:
        symbol = str(holding.get("symbol", ""))
        price = _holding_price(holding, prices, as_of) if prices is not None else \
            float(holding.get("last_price") or holding.get("avg_price") or 0)
        units = float(holding.get("units", 0))
        value = units * price
        avg_price = float(holding.get("avg_price") or 0)
        buy_date = str(holding.get("buy_date", ""))[:10]
        try:
            days = (today - datetime.fromisoformat(buy_date).date()).days
        except ValueError:
            days = None
        records.append({
            "Symbol": symbol,
            "Company Name": holding.get("company", ""),
            "Sector": holding.get("sector", ""),
            "Momentum_Rank": latest_rank.get(symbol),
            "Units": int(units),
            "Avg_Price": _clean_number(avg_price),
            "Close": _clean_number(price),
            "Position_Value": _clean_number(value),
            "Weight_%": _clean_number(value / nav * 100 if nav else 0),
            "P&L_%": _clean_number((price / avg_price - 1) * 100 if avg_price else None),
            "Days_Held": days,
            "Entry_Date": buy_date,
        })
    frame = pd.DataFrame(records)
    if not frame.empty:
        frame = frame.sort_values("Momentum_Rank", na_position="last", kind="stable")
    return frame


def candidates_frame(state):
    rankings = state.get("monthly_rankings", []) or []
    if not rankings:
        return pd.DataFrame()
    rows = rankings[-1].get("rows", []) or []
    if not rows:
        return pd.DataFrame()
    frame = pd.DataFrame(rows)
    wanted = ["Momentum_Rank", "Symbol", "Company Name", "Sector", "Momentum_Score",
              "Return_6M_%", "Return_12M_%", "Std_Dev_%", "Z_6M", "Z_12M",
              "RS_Rating", "Close", "Status"]
    return frame[[c for c in wanted if c in frame.columns]]


def monthly_log_frame(state):
    records = []
    for snap in state.get("monthly_snapshots", []) or []:
        records.append({
            "Month": str(snap.get("month", ""))[:7],
            "Rebalance_Date": str(snap.get("date", ""))[:10],
            "Portfolio_Value": snap.get("nav"),
            "Return_%": snap.get("return_pct"),
            "Cash": snap.get("cash"),
            "Names": snap.get("names"),
            "Entries": snap.get("entries"),
            "Exits": snap.get("exits"),
            "Regime": snap.get("regime"),
            "Scan_Date": str(snap.get("scan_date", ""))[:10],
        })
    frame = pd.DataFrame(records)
    if not frame.empty:
        frame = frame.sort_values("Month", ascending=False, kind="stable")
    return frame


def trades_frame(state):
    records = []
    for trade in state.get("trades", []) or []:
        records.append({
            "Trade_Date": str(trade.get("date", ""))[:10],
            "Action": trade.get("action", ""),
            "Symbol": trade.get("symbol", ""),
            "Company Name": trade.get("company", ""),
            "Units": trade.get("units"),
            "Trade_Price": trade.get("price"),
            "Trade_Value": trade.get("value"),
            "Reason": trade.get("reason", ""),
            "Cash_After": trade.get("cash_after"),
        })
    frame = pd.DataFrame(records)
    if not frame.empty:
        frame = frame.sort_values("Trade_Date", ascending=False, kind="stable")
    return frame


def nav_frame(state):
    records = []
    for point in state.get("nav_history", []) or []:
        records.append({
            "Date": str(point.get("Date", ""))[:10],
            "Portfolio_Value": point.get("Portfolio_Value"),
            "Return_%": point.get("Return_%"),
            "Benchmark_Value": point.get("Benchmark_Value"),
            "Benchmark_Return_%": point.get("Benchmark_Return_%"),
            "Cash": point.get("Cash"),
            "Names": point.get("Names"),
        })
    frame = pd.DataFrame(records)
    if not frame.empty:
        frame = frame.sort_values("Date")
    return frame


def sector_frame(state, prices=None, as_of=None):
    holdings = holdings_frame(state, prices, as_of)
    if holdings.empty:
        return pd.DataFrame()
    grouped = holdings.groupby("Sector", dropna=False).agg(
        Stocks=("Symbol", "count"), Position_Value=("Position_Value", "sum"),
    ).reset_index()
    total = float(grouped["Position_Value"].sum())
    grouped["Weight_%"] = (grouped["Position_Value"] / total * 100).round(2) if total else 0.0
    grouped["Limit"] = SECTOR_CAP
    return grouped.sort_values("Weight_%", ascending=False, kind="stable")


def _trade_stats(trades):
    lots = defaultdict(list)
    wins = losses = 0
    holding_days = []
    ordered = sorted(trades, key=lambda trade: str(trade.get("date", ""))[:10])
    for trade in ordered:
        symbol = str(trade.get("symbol", ""))
        units = float(trade.get("units", 0) or 0)
        price = float(trade.get("price", 0) or 0)
        date = pd.Timestamp(str(trade.get("date", ""))[:10])
        if trade.get("action") == "BUY":
            lots[symbol].append([units, price, date])
            continue
        remaining = units
        while remaining > 1e-9 and lots[symbol]:
            lot = lots[symbol][0]
            take = min(remaining, lot[0])
            pnl = (price - lot[1]) * take
            if pnl > 0:
                wins += 1
            elif pnl < 0:
                losses += 1
            holding_days.append((date - lot[2]).days)
            lot[0] -= take
            remaining -= take
            if lot[0] <= 1e-9:
                lots[symbol].pop(0)
    total = wins + losses
    return {
        "win_rate": round(wins / total * 100, 1) if total else None,
        "avg_holding_days": round(float(np.mean(holding_days)), 0) if holding_days else None,
        "closed_trades": total,
    }


def performance(state):
    frame = nav_frame(state)
    trades = state.get("trades", []) or []
    if frame.empty or len(frame) < 2:
        stats = _trade_stats(trades)
        return {
            "total_return_pct": 0.0, "cagr_pct": 0.0, "max_drawdown_pct": 0.0,
            "volatility_pct": 0.0, "sharpe": 0.0, "turnover_x": 0.0,
            "win_rate_pct": stats["win_rate"], "avg_holding_days": stats["avg_holding_days"],
        }
    values = pd.to_numeric(frame["Portfolio_Value"], errors="coerce").dropna()
    dates = pd.to_datetime(frame["Date"], errors="coerce")
    if len(values) < 2 or values.iloc[0] <= 0:
        return {
            "total_return_pct": 0.0, "cagr_pct": 0.0, "max_drawdown_pct": 0.0,
            "volatility_pct": 0.0, "sharpe": 0.0, "turnover_x": 0.0,
            "win_rate_pct": None, "avg_holding_days": None,
        }
    daily = values.pct_change().dropna()
    total = values.iloc[-1] / values.iloc[0] - 1
    days = max((dates.iloc[-1] - dates.iloc[0]).days, 1)
    cagr = (values.iloc[-1] / values.iloc[0]) ** (365.0 / days) - 1
    drawdown = float((values / values.cummax() - 1).min())
    volatility = float(daily.std(ddof=1) * math.sqrt(252)) if len(daily) > 1 else 0.0
    sharpe = float(daily.mean() / daily.std(ddof=1) * math.sqrt(252)) \
        if len(daily) > 1 and daily.std(ddof=1) > 0 else 0.0
    traded = sum(abs(float(t.get("value", 0) or 0)) for t in trades)
    average_nav = float(values.mean()) or 1.0
    turnover = traded / average_nav
    stats = _trade_stats(trades)
    return {
        "total_return_pct": round(total * 100, 2),
        "cagr_pct": round(cagr * 100, 2),
        "max_drawdown_pct": round(drawdown * 100, 2),
        "volatility_pct": round(volatility * 100, 2),
        "sharpe": round(sharpe, 2),
        "turnover_x": round(turnover, 2),
        "win_rate_pct": stats["win_rate"],
        "avg_holding_days": stats["avg_holding_days"],
    }


# ------------------------------------------------------------------ dates / scheduling
# NSE stays closed on these fixed dates every year (variable festivals are not
# listed; execution always uses the first real session found in the price data).
NSE_FIXED_HOLIDAYS = {(1, 1), (1, 26), (5, 1), (8, 15), (10, 2), (12, 25)}


def _next_trading_day(day):
    stamp = pd.Timestamp(day)
    while stamp.weekday() >= 5 or (stamp.month, stamp.day) in NSE_FIXED_HOLIDAYS:
        stamp += pd.Timedelta(days=1)
    return stamp.date()


def first_business_day(day):
    first = pd.Timestamp(day).replace(day=1)
    return _next_trading_day(first)


def next_rebalance_date(day):
    first = pd.Timestamp(day).replace(day=1)
    next_month = first + pd.offsets.MonthBegin(1)
    return _next_trading_day(next_month)


def rebalance_due(state, today):
    if not state or not state.get("holdings"):
        return False, None
    month = today.strftime("%Y-%m")
    if str(state.get("last_rebalance_month") or "") == month:
        return False, None
    if today < first_business_day(today):
        return False, None
    return True, today.isoformat()


def first_session_in_month(prices, day):
    day = pd.Timestamp(day)
    start = day.replace(day=1)
    idx = pd.DatetimeIndex(prices.index)
    candidates = idx[(idx >= start) & (idx <= day)]
    return candidates.min() if len(candidates) else None


def last_session_before_month(prices, day):
    start = pd.Timestamp(day).replace(day=1)
    idx = pd.DatetimeIndex(prices.index)
    candidates = idx[idx < start]
    return candidates.max() if len(candidates) else None


def symbols_for_refresh(state):
    symbols = set(BENCHMARKS)
    for holding in state.get("holdings", []) or []:
        ticker = str(holding.get("ticker", "") or "").strip()
        if not ticker:
            ticker = f"{holding.get('symbol', '')}.NS"
        symbols.add(ticker)
    for trade in state.get("trades", []) or []:
        symbol = str(trade.get("symbol", "")).strip()
        if symbol:
            symbols.add(f"{symbol}.NS")
    return sorted(s for s in symbols if s and s.lower() != "nan")


# ------------------------------------------------------------------ high-level runs
def start_portfolio(frame, prices, today=None, regime_enabled=False, start_date=None):
    """Create the initial 20-name portfolio, optionally back-dated to start_date.

    With an explicit start date the ranking uses only prices up to the previous
    session (the prior month-end for a first-trading-day start), buys at the
    start date's close, and then marks the portfolio forward to today.
    """
    today = pd.Timestamp(today).date() if today is not None else datetime.now(IST).date()
    if prices is None or prices.empty:
        raise RuntimeError("No price history was downloaded.")
    benchmark_symbol, benchmark = pick_benchmark(prices)
    if benchmark.empty:
        raise RuntimeError("No Nifty 500 / Nifty 50 benchmark history was downloaded.")

    idx = pd.DatetimeIndex(prices.index)
    if start_date is not None:
        target = pd.Timestamp(start_date).normalize()
        candidates = idx[(idx >= target) & (idx <= pd.Timestamp(today))]
        if len(candidates) == 0:
            raise RuntimeError(
                f"No Yahoo trading session exists on or after {target.date()} and on or before today."
            )
        exec_stamp = candidates.min()
        exec_date = exec_stamp.date()
        previous = idx[idx < exec_stamp]
        ranked_as_of = previous.max().date() if len(previous) else exec_date
    else:
        exec_stamp = idx.max()
        exec_date = exec_stamp.date()
        if exec_date > today:
            exec_date = today
            usable = idx[idx <= pd.Timestamp(today)]
            if len(usable):
                exec_date = usable.max().date()
                exec_stamp = usable.max()
        ranked_as_of = exec_date

    meta = scan_meta(frame)
    ranked = compute_scores(prices, meta, as_of=ranked_as_of, nav=START_CAPITAL)
    if ranked.empty:
        raise RuntimeError("No stocks passed the momentum eligibility filters.")

    regime = compute_regime(benchmark, as_of=ranked_as_of) if regime_enabled else {}
    risk_off = bool(regime.get("risk_off")) if regime_enabled else False
    scan_date = ""
    if frame is not None and "As_Of" in frame.attrs:
        scan_date = str(frame.attrs["As_Of"])[:10]
    state = _new_state(str(exec_date))
    state["inception"] = str(exec_date)
    state = rebalance(
        state, ranked, prices, exec_date, scan_date=scan_date, ranked_as_of=ranked_as_of,
        risk_off=risk_off, regime_info=regime, regime_enabled=regime_enabled,
    )
    state["regime_enabled"] = bool(regime_enabled)

    # Mark the new portfolio forward from inception to the latest available close.
    mark_stamp = min(idx.max(), pd.Timestamp(today))
    if pd.Timestamp(exec_date) < mark_stamp:
        state = refresh_portfolio(state, prices, as_of=mark_stamp)
    return state


def run_monthly_rebalance(frame, state, prices, today=None, regime_enabled=False):
    """Rank on the prior month-end and execute at the first trading day's close."""
    today = pd.Timestamp(today).date() if today is not None else datetime.now(IST).date()
    if prices is None or prices.empty:
        raise RuntimeError("No price history was downloaded.")
    benchmark_symbol, benchmark = pick_benchmark(prices)
    if benchmark.empty:
        raise RuntimeError("No Nifty 500 / Nifty 50 benchmark history was downloaded.")

    exec_date = first_session_in_month(prices, today)
    if exec_date is None or pd.isna(exec_date):
        raise RuntimeError("No trading session found in the current month.")
    exec_date = pd.Timestamp(exec_date).date()
    ranked_as_of = last_session_before_month(prices, today)
    if ranked_as_of is None or pd.isna(ranked_as_of):
        ranked_as_of = exec_date
    ranked_as_of = pd.Timestamp(ranked_as_of).date()

    current_nav = summary(state, prices, as_of=exec_date).get("nav") or START_CAPITAL
    meta = scan_meta(frame)
    ranked = compute_scores(prices, meta, as_of=ranked_as_of, nav=current_nav)
    if ranked.empty:
        raise RuntimeError("No stocks passed the momentum eligibility filters.")

    regime = compute_regime(benchmark, as_of=ranked_as_of) if regime_enabled else {}
    risk_off = bool(regime.get("risk_off")) if regime_enabled else False
    scan_date = ""
    if frame is not None and "As_Of" in frame.attrs:
        scan_date = str(frame.attrs["As_Of"])[:10]
    return rebalance(
        state, ranked, prices, exec_date, scan_date=scan_date, ranked_as_of=ranked_as_of,
        risk_off=risk_off, regime_info=regime, regime_enabled=regime_enabled,
    )


# ------------------------------------------------------------------ CLI
def main():
    import argparse

    import nse500_rs_rating as scanner

    parser = argparse.ArgumentParser(description="Monthly Momentum Portfolio")
    parser.add_argument("--start", action="store_true", help="start the paper portfolio now")
    parser.add_argument("--start-date", metavar="YYYY-MM-DD",
                        help="back-date inception to this date (ranks on the previous session)")
    parser.add_argument("--rebalance", action="store_true", help="force a monthly rebalance")
    parser.add_argument("--refresh", action="store_true", help="only refresh marks")
    parser.add_argument("--regime", action="store_true", help="enable the market-regime switch")
    args = parser.parse_args()

    today = datetime.now(IST).date()
    frame, info = scanner.load_saved_results(DATA_DIR)
    frame.attrs["As_Of"] = info.get("as_of", "")
    state = load_state()

    # Decide the action before downloading: a plain daily run only needs the held
    # names and the benchmark, not the whole universe.
    if args.refresh and state:
        mode = "refresh"
    elif args.start or args.start_date or not state:
        mode = "start"
    elif args.rebalance or rebalance_due(state, today)[0]:
        mode = "rebalance"
    else:
        mode = "refresh"

    if mode == "refresh":
        prices_symbols = symbols_for_refresh(state)
    else:
        prices_symbols = universe_tickers(frame) + list(BENCHMARKS)

    print(f"Downloading {len(prices_symbols)} Yahoo series…")
    prices = download_adjusted_close(prices_symbols, period=BENCHMARK_PERIOD)

    if mode == "start":
        state = start_portfolio(frame, prices, today=today,
                                regime_enabled=args.regime or bool(state.get("regime_enabled")),
                                start_date=args.start_date)
        action = "started"
    elif mode == "rebalance":
        state = run_monthly_rebalance(frame, state, prices, today=today,
                                      regime_enabled=args.regime or bool(state.get("regime_enabled")))
        action = "rebalanced"
    else:
        state = refresh_portfolio(state, prices, as_of=today)
        action = "refreshed"

    save_state(state)
    totals = summary(state, prices, as_of=today)
    print(f"Momentum portfolio {action}: {totals['names']} holdings, "
          f"NAV {inr(totals['nav'])}, cash {inr(totals['cash'])}, "
          f"return {totals['return_pct']:+.2f}%, marks {totals['mark_date']}.")


if __name__ == "__main__":
    main()
