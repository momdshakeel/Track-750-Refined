"""A/D Rating (est.) — transparent accumulation/distribution estimate.

MarketPulse estimate based on price and volume (and optional NSE delivery fraction).
NOT MarketSmith's proprietary A/D rating. Separate from RS Rating, MF Strength, and
Volume_Pressure_20D.

Design goals (verified on 1-year NSE universe):
- Split/bonus safe: uses auto_adjust=True OHLCV (Yahoo back-adjusts Close and Volume).
- Bounded and stable: pressure in [-1,1], damped volume weight, finite 63-session window.
- Deterministic: no seed drift, no daily quintiles, fixed letter thresholds.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

AD_WINDOW = 63
AD_HALF_LIFE = 63.0
AD_MIN_SESSIONS = 20
AD_W_DQ = 0.0          # 0.0 = pure price/volume (default). 0.35 = delivery blend.
AD_CENTER = -0.030     # calibrated for pure PV (delivery blend candidate: -0.032)
AD_KPOS = 440.0
AD_KNEG = 195.0
AD_COL = "AD_Score"
AD_NOTE = ("A/D Rating (est.) is a MarketPulse estimate from price and volume. "
           "Not MarketSmith's proprietary rating.")

_GRADE_CUTS = [
    (55, "A+"), (45, "A"), (35, "A-"),
    (25, "B+"), (15, "B"), (5, "B-"),
    (0, "C+"), (-5, "C"), (-10, "C-"),
    (-15, "D+"), (-20, "D"), (-30, "D-"),
]


def score_to_grade(score):
    """Map numeric score to fixed MarketSmith-style letter grade."""
    if score is None or (isinstance(score, float) and np.isnan(score)) or pd.isna(score):
        return None
    try:
        s = float(score)
    except Exception:
        return None
    if np.isnan(s):
        return None
    s = int(np.clip(round(s), -100, 100))
    for cut, lab in _GRADE_CUTS:
        if s >= cut:
            return lab
    return "E"


def grade_bucket(grade):
    """Good / Fair / Poor bucket for a letter grade."""
    if not grade:
        return None
    g = str(grade).upper()
    if g.startswith("A") or g.startswith("B"):
        return "Good"
    if g.startswith("C"):
        return "Fair"
    if g.startswith("D") or g == "E":
        return "Poor"
    return None


def _ema_skipnan(arr, span=3):
    arr = np.asarray(arr, dtype=float)
    out = np.full_like(arr, np.nan)
    alpha = 2.0 / (span + 1.0)
    e = np.nan
    for i, x in enumerate(arr):
        if np.isnan(x):
            out[i] = e
            continue
        e = x if np.isnan(e) else alpha * x + (1.0 - alpha) * e
        out[i] = e
    return out


def _as_f64(x):
    if isinstance(x, pd.Series):
        s = pd.to_numeric(x, errors="coerce")
    else:
        s = pd.to_numeric(pd.Series(np.asarray(x, dtype=object).ravel()), errors="coerce")
    return s.to_numpy(dtype=float, na_value=np.nan)


def _compute_flow_1d(close, high, low, volume, d_frac=None):
    """Return AD_Score array aligned to input bars (same length)."""
    c = _as_f64(close)
    h = _as_f64(high)
    l = _as_f64(low)
    v = _as_f64(volume)
    n = len(c)
    score = np.full(n, np.nan)

    pc = np.roll(c, 1)
    pc[0] = np.nan
    hl = h - l
    with np.errstate(divide="ignore", invalid="ignore"):
        inter = np.clip((c / pc - 1.0) / 0.04, -1.0, 1.0)
        clv = np.where((hl == 0) | np.isnan(hl), 0.0,
                       np.clip(((c - l) - (h - c)) / np.where(hl == 0, 1.0, hl), -1.0, 1.0))
        p_raw = np.where(np.isnan(pc) | (pc <= 0) | np.isnan(v) | (v <= 0), np.nan,
                         0.5 * inter + 0.5 * clv)

    p_sm = _ema_skipnan(p_raw, span=3)

    v20 = pd.Series(v).shift(1).rolling(20, min_periods=5).mean().to_numpy()
    with np.errstate(divide="ignore", invalid="ignore"):
        rel_v = v / v20
    rel_v = np.where(np.isnan(rel_v) | (rel_v <= 0), np.nan, rel_v)
    w_base = np.minimum(rel_v, 3.0) ** 0.25

    if d_frac is None:
        d_arr = np.full(n, np.nan)
    else:
        d_arr = _as_f64(d_frac)
        if len(d_arr) != n:
            d_arr = np.full(n, np.nan)

    ages = np.arange(AD_WINDOW)[::-1].astype(float)
    decay = 0.5 ** (ages / AD_HALF_LIFE)

    for t in range(n):
        t0 = max(0, t - AD_WINDOW + 1)
        k = t - t0 + 1
        dec = decay[-k:]
        p = p_sm[t0:t + 1]
        w = w_base[t0:t + 1]
        ok = (~np.isnan(p)) & (~np.isnan(w))
        if ok.sum() < AD_MIN_SESSIONS:
            continue
        wok = np.where(ok, w * dec, 0.0)
        den_v = wok.sum()
        if den_v <= 0:
            continue
        fpv = float(np.where(ok, p * w * dec, 0.0).sum() / den_v)

        fdq = np.nan
        if AD_W_DQ > 0:
            dv = d_arr[t0:t + 1]
            okd = ok & (~np.isnan(dv))
            w_valid_d = np.where(okd, w * dec, 0.0).sum()
            wokd = np.where(okd, w * dv * dec, 0.0)
            den_d = wokd.sum()
            if (den_v > 0) and (w_valid_d >= 0.5 * den_v) and (den_d > 0):
                fdq = float(np.where(okd, p * wokd, 0.0).sum() / den_d)

        flow = fpv if np.isnan(fdq) else (1.0 - AD_W_DQ) * fpv + AD_W_DQ * fdq
        diff = flow - AD_CENTER
        raw = (AD_KPOS if diff >= 0 else AD_KNEG) * diff
        score[t] = int(np.clip(round(raw), -100, 100))

    return score


def compute_ad_series(close, high, low, volume, d_frac=None, index=None):
    """Compute A/D Rating (est.) score series for a single symbol."""
    idx = index if index is not None else getattr(close, "index", None)
    vals = _compute_flow_1d(close, high, low, volume, d_frac=d_frac)
    if idx is None:
        return pd.Series(vals, dtype="float64", name=AD_COL)
    return pd.Series(vals, index=idx, dtype="float64", name=AD_COL)


def ad_table(ohlcv, idx, d_store=None):
    """Vectorized A/D table for all symbols in idx.

    ohlcv: mapping with keys Close/High/Low/Volume (DataFrames, columns=symbols).
    idx: iterable of symbol columns to compute.
    d_store: optional DataFrame indexed by date with symbol columns of delivery fraction (0-1).
    """
    close = ohlcv["Close"].reindex(columns=idx)
    high = ohlcv["High"].reindex(columns=idx)
    low = ohlcv["Low"].reindex(columns=idx)
    vol = ohlcv["Volume"].reindex(columns=idx)

    # Align delivery store to price index if provided
    d_aligned = None
    if d_store is not None and AD_W_DQ > 0:
        try:
            ds = d_store.copy()
            ds.index = pd.to_datetime(ds.index).tz_localize(None).normalize()
            ds = ds.reindex(close.index)
            d_aligned = ds.reindex(columns=idx)
        except Exception:
            d_aligned = None

    out = {}
    for col in close.columns:
        try:
            dcol = None if d_aligned is None or col not in d_aligned.columns else d_aligned[col]
            vals = _compute_flow_1d(close[col], high[col], low[col], vol[col], d_frac=dcol)
            out[col] = vals[-1] if len(vals) else np.nan
        except Exception:
            out[col] = np.nan

    s = pd.Series(out, dtype="Int64", name=AD_COL)
    s.index.name = close.columns.name
    return pd.DataFrame({AD_COL: s})
