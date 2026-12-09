"""Day-end close prices from Yahoo Finance.

Every shortlist, portfolio trade and portfolio mark in MarketPulse uses the
*day-end* close for the relevant session - never an intraday quote and never a
stale scan snapshot. This module is the single place that fetches those closes.

The plain Yahoo ``Close`` column is used (``auto_adjust=False``). That is the
same price Yahoo Finance shows on its daily chart: it is split-adjusted but not
dividend-adjusted, so a paper trade matches the visible day-end close.

Public API
----------
download_day_end_closes(symbols, as_of=None) -> {SYMBOL: {"price", "date"}}
    Last daily close on or before ``as_of`` (NSE symbol, with or without .NS).
    ``as_of=None`` uses the latest completed session.
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

import pandas as pd

try:  # yfinance is in requirements.txt; callers handle the "missing" case.
    import yfinance as yf
except Exception:  # pragma: no cover
    yf = None

IST = timezone(timedelta(hours=5, minutes=30))

BATCH_SIZE = 80
LOOKBACK_DAYS = 15          # calendar days fetched before the requested date
FETCH_RETRIES = 1
# NSE closes at 15:30 IST. Before ~15:45 the current daily bar is not final, so
# "latest" means the previous completed session.
MARKET_CLOSE_MINUTES = 15 * 60 + 45


def normalise_symbol(value):
    """Return the bare NSE symbol (strip whitespace and a .NS / .BO suffix)."""
    text = str(value or "").strip().upper()
    if text.endswith(".NS") or text.endswith(".BO"):
        text = text[:-3]
    return text


def _clean_index(index):
    idx = pd.to_datetime(index)
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_localize(None)
    return pd.DatetimeIndex(idx).normalize()


def _close_frame(data, batch):
    """Pull the Close panel out of a yfinance download, whatever its layout."""
    if data is None or not hasattr(data, "get") or getattr(data, "empty", False):
        raise RuntimeError("Yahoo Finance returned no data.")
    close = None
    try:
        close = data.get("Close")
    except Exception:
        close = None
    if close is None or (isinstance(close, pd.DataFrame) and close.empty):
        # Ticker-first MultiIndex layout.
        if isinstance(data.columns, pd.MultiIndex):
            for level in range(data.columns.nlevels):
                values = [str(v).strip().lower() for v in data.columns.get_level_values(level)]
                if "close" in values:
                    close = data.xs("Close", axis=1, level=level)
                    break
    if close is None:
        raise RuntimeError("Yahoo Finance response had no Close field.")
    if isinstance(close, pd.Series):
        return close.to_frame(str(batch[0]))
    frame = close.copy()
    frame.columns = [str(c) for c in frame.columns]
    return frame


def _download(tickers, start, end, period):
    kwargs = dict(
        interval="1d", auto_adjust=False, progress=False, threads=True, timeout=30,
    )
    if start and end:
        kwargs.update(start=start, end=end)
    else:
        kwargs["period"] = period or "1mo"

    last_error = None
    for attempt in range(FETCH_RETRIES + 1):
        try:
            data = yf.download(list(tickers), **kwargs)
            return _close_frame(data, tickers)
        except Exception as error:  # noqa: BLE001 - retry, then let caller fall back
            last_error = error
            if attempt < FETCH_RETRIES:
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Yahoo Finance download failed ({last_error}).")


def _cutoff(as_of):
    """Latest session whose day-end close may be used.

    A request for today before the session is final falls back to the previous
    completed session, so an intraday quote is never stored as a day-end close.
    """
    now = datetime.now(IST)
    today = pd.Timestamp(now.date())
    before_close = now.hour * 60 + now.minute < MARKET_CLOSE_MINUTES
    if as_of is not None and str(as_of).strip():
        cutoff = pd.Timestamp(as_of).normalize()
        if cutoff == today and before_close:
            return today - pd.Timedelta(days=1)
        return cutoff
    if before_close:
        return today - pd.Timedelta(days=1)
    return today


def _extract(frame, symbols, tickers, cutoff):
    out = {}
    if frame is None or frame.empty:
        return out
    frame = frame.copy()
    frame.index = _clean_index(frame.index)
    frame = frame.sort_index()
    for symbol, ticker in zip(symbols, tickers):
        column = None
        for candidate in (ticker, symbol):
            if candidate in frame.columns:
                column = candidate
                break
        if column is None:
            continue
        series = pd.to_numeric(frame[column], errors="coerce").dropna()
        if cutoff is not None:
            series = series[series.index <= cutoff]
        if series.empty:
            continue
        last_price = float(series.iloc[-1])
        if last_price <= 0:
            continue
        out[symbol] = {
            "price": round(last_price, 2),
            "date": series.index[-1].strftime("%Y-%m-%d"),
        }
    return out


def download_day_end_closes(symbols, as_of=None, lookback_days=LOOKBACK_DAYS):
    """Return {SYMBOL: {"price": float, "date": "YYYY-MM-DD"}} using day-end closes.

    Uses the last available session on or before ``as_of`` (a Sunday run therefore
    uses Friday's close). Tries the NSE ticker first and falls back to BSE per
    missing symbol. A network failure returns an empty dict so callers can fall
    back to a stored close instead of crashing.
    """
    if yf is None:
        return {}

    clean, seen = [], set()
    for value in symbols or []:
        symbol = normalise_symbol(value)
        if symbol and symbol not in seen:
            clean.append(symbol)
            seen.add(symbol)
    if not clean:
        return {}

    cutoff = _cutoff(as_of)
    if as_of is not None and str(as_of).strip():
        start = (cutoff - pd.Timedelta(days=lookback_days)).strftime("%Y-%m-%d")
        end = (cutoff + pd.Timedelta(days=3)).strftime("%Y-%m-%d")
        period = None
    else:
        start = end = None
        period = "1mo"

    result = {}
    tickers = [f"{symbol}.NS" for symbol in clean]
    for position in range(0, len(tickers), BATCH_SIZE):
        batch_symbols = clean[position:position + BATCH_SIZE]
        batch_tickers = tickers[position:position + BATCH_SIZE]
        try:
            frame = _download(batch_tickers, start, end, period)
            result.update(_extract(frame, batch_symbols, batch_tickers, cutoff))
        except Exception:  # noqa: BLE001 - one bad batch should not kill the run
            continue

    # BSE fallback for symbols Yahoo's NSE feed did not return.
    missing = [symbol for symbol in clean if symbol not in result]
    for symbol in missing:
        ticker = f"{symbol}.BO"
        try:
            frame = _download([ticker], start, end, period)
            result.update(_extract(frame, [symbol], [ticker], cutoff))
        except Exception:  # noqa: BLE001
            continue
    return result
