"""
Quantitative Momentum screener engine for MarketPulse 750.

Rollback: delete this file and remove every `QUANT MOMENTUM PANEL` block in
app.py / ui.py. Nothing in this module changes VCP, Darvas, RS, Master List,
Weekly Shortlist or chart logic.

Book-faithful rules (Gray & Vogel, Quantitative Momentum):
1. Universe: the app's Nifty Total Market constituents (passed in by app.py).
2. Generic momentum: 12-month adjusted total return, skipping the latest month.
3. Momentum quality: FIP = sign(12-1 return) x (% negative days - % positive days)
   over the last 252 sessions. More negative FIP is smoother / better.
4. Keep the top 10% by generic momentum, then the smoothest half by FIP,
   capped at 50 names (the book's concentrated portfolio size).
5. Yahoo Finance adjusted prices are used on demand. Raw OHLCV is never saved
   to a file, cache folder, database or Git repository; only the computed
   DataFrame is returned to the caller session.
"""
from __future__ import annotations

import math
import time
from typing import Iterable, Sequence

import numpy as np
import pandas as pd

try:  # yfinance is already in requirements.txt; keep import failure explicit.
    import yfinance as yf
except Exception:  # pragma: no cover - surfaced by download_adjusted_close()
    yf = None


# --- Book parameters ---
QM_LOOKBACK_SESSIONS = 252       # 12 months of daily returns for FIP
QM_SKIP_SESSIONS = 21            # skip the most recent month for 12-1 return
QM_MIN_HISTORY = QM_LOOKBACK_SESSIONS + 1
QM_TOP_FRACTION = 0.10           # top decile of generic momentum
QM_SMOOTH_FRACTION = 0.50        # keep the smoother half of that decile
QM_MAX_HOLDINGS = 50             # book's concentrated portfolio size

# --- Download settings (isolated from the app's existing Yahoo calls) ---
QM_HISTORY_PERIOD = "18mo"
QM_BATCH_SIZE = 80
QM_RETRIES = 1

QM_SCORE_COLUMNS = [
    "Ticker", "QM_Rank", "QM_12_1_%", "FIP", "Momentum_Rank", "FIP_Rank",
    "QM_Pos_Days_%", "QM_Neg_Days_%", "QM_Quality", "QM_History", "QM_As_Of",
]


def _clean_daily_index(index) -> pd.DatetimeIndex:
    idx = pd.to_datetime(index)
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_localize(None)
    return pd.DatetimeIndex(idx).normalize()


def _close_frame(data, batch: Sequence[str]) -> pd.DataFrame:
    """Pull a ticker-columned Close frame out of several yfinance layouts."""
    if data is None or not hasattr(data, "get"):
        raise RuntimeError("Yahoo Finance returned no data for this batch.")
    close = data.get("Close")
    if close is None:
        raise RuntimeError("Yahoo Finance response had no Close field.")

    if isinstance(close, pd.Series):
        return close.to_frame(batch[0])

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
            return close.to_frame(batch[0])

    frame = close.copy()
    frame.columns = [str(col) for col in frame.columns]
    return frame


def download_adjusted_close(tickers: Sequence[str]):
    """Download adjusted daily closes in small batches. Returns a DataFrame only."""
    if yf is None:
        raise RuntimeError("yfinance is not installed. Add it to requirements.txt.")
    tickers = [str(t) for t in tickers if str(t).strip()]
    if not tickers:
        raise RuntimeError("No tickers were supplied to the Quant Momentum screen.")

    frames = []
    failed = []
    for start in range(0, len(tickers), QM_BATCH_SIZE):
        batch = tickers[start:start + QM_BATCH_SIZE]
        last_error = None
        for attempt in range(QM_RETRIES + 1):
            try:
                data = yf.download(
                    batch,
                    period=QM_HISTORY_PERIOD,
                    interval="1d",
                    auto_adjust=True,
                    progress=False,
                    threads=True,
                )
                frame = _close_frame(data, batch)
                if not frame.empty:
                    frames.append(frame)
                last_error = None
                break
            except Exception as error:  # one bad ticker should not kill the screen
                last_error = error
                if attempt < QM_RETRIES:
                    time.sleep(1.5 * (attempt + 1))
        if last_error is not None:
            failed.extend(batch)

    if not frames:
        raise RuntimeError(f"Yahoo Finance download failed ({last_error}). Try Refresh.")

    close = pd.concat(frames, axis=1)
    close = close.loc[:, ~close.columns.duplicated()]
    close.index = _clean_daily_index(close.index)
    close = close.sort_index().dropna(axis=1, how="all")
    if close.empty:
        raise RuntimeError("Yahoo Finance returned only empty price series.")

    # Drop delisted / suspended symbols with no recent observation.
    last_valid = close.apply(lambda series: series.last_valid_index())
    usable = last_valid.dropna()
    if not usable.empty:
        cutoff = usable.max() - pd.Timedelta(days=10)
        stale = last_valid[last_valid < cutoff].index
        if len(stale):
            close = close.drop(columns=list(stale))
    if close.empty:
        raise RuntimeError("Every downloaded symbol looked stale on Yahoo Finance.")
    close.attrs["failed_tickers"] = failed
    return close


def compute_scores(tickers: Iterable[str]) -> pd.DataFrame:
    """Return the book-faithful shortlist, one row per selected ticker."""
    prices = download_adjusted_close(list(tickers))
    records = []

    for ticker in prices.columns:
        series = prices[ticker].dropna()
        if len(series) < QM_MIN_HISTORY:
            continue
        start = float(series.iloc[-QM_MIN_HISTORY])
        lagged = float(series.iloc[-(QM_SKIP_SESSIONS + 1)])
        if not np.isfinite(start) or not np.isfinite(lagged) or start <= 0:
            continue

        momentum = (lagged / start - 1.0) * 100.0
        if not np.isfinite(momentum):
            continue

        daily = series.pct_change().iloc[-QM_LOOKBACK_SESSIONS:]
        pos_share = float((daily > 0).mean()) if len(daily) else 0.0
        neg_share = float((daily < 0).mean()) if len(daily) else 0.0
        sign = 1.0 if momentum > 0 else (-1.0 if momentum < 0 else 0.0)
        fip = sign * (neg_share - pos_share)

        records.append({
            "Ticker": str(ticker),
            "QM_12_1_%": round(momentum, 2),
            "FIP": round(fip, 4),
            "QM_Pos_Days_%": round(pos_share * 100, 1),
            "QM_Neg_Days_%": round(neg_share * 100, 1),
            "QM_History": int(len(series)),
            "QM_As_Of": series.index[-1].strftime("%Y-%m-%d"),
        })

    columns = QM_SCORE_COLUMNS[:-4] + ["QM_Neg_Days_%", "QM_Quality", "QM_History", "QM_As_Of"]
    if not records:
        return pd.DataFrame(columns=columns)

    scores = pd.DataFrame(records).set_index("Ticker")
    scores["Momentum_Rank"] = scores["QM_12_1_%"].rank(ascending=False, method="min").astype(int)

    n_valid = len(scores)
    n_top = max(1, min(n_valid, math.ceil(n_valid * QM_TOP_FRACTION)))
    top = scores.nsmallest(n_top, "Momentum_Rank").copy()
    top["FIP_Rank"] = top["FIP"].rank(ascending=True, method="min").astype(int)

    n_keep = min(max(1, math.ceil(n_top * QM_SMOOTH_FRACTION)), QM_MAX_HOLDINGS)
    keep = top.nsmallest(n_keep, "FIP_Rank").copy()
    keep = keep.sort_values(["FIP_Rank", "Momentum_Rank"], ascending=[True, False])
    keep["QM_Rank"] = np.arange(1, len(keep) + 1)
    keep["QM_Quality"] = "Smooth momentum"
    keep["QM_Quality"] = keep["QM_Quality"].astype(str)

    return keep.reset_index()[columns].sort_values("QM_Rank").reset_index(drop=True)


def attach_metadata(scores: pd.DataFrame, universe: pd.DataFrame) -> pd.DataFrame:
    """Join the computed scores back to the app's Nifty Total Market metadata."""
    if scores is None or scores.empty:
        return pd.DataFrame(columns=QM_SCORE_COLUMNS)

    wanted = ["Ticker", "Symbol", "Company Name", "Sector", "Close", "RS_Rating",
              "Stage", "TT_Score", "Market_Cap_Cr", "Liquid"]
    meta_cols = [c for c in wanted if c in universe.columns]
    if "Ticker" not in meta_cols:
        return scores.copy()

    meta = universe[meta_cols].drop_duplicates("Ticker")
    out = scores.merge(meta, on="Ticker", how="left")
    front = [c for c in QM_SCORE_COLUMNS if c in out.columns]
    rest = [c for c in out.columns if c not in front]
    return out[front + rest]
