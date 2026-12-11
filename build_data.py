"""
Daily job: downloads prices, calculates everything and saves the results to data/.
Run by GitHub Actions every weekday evening (see .github/workflows/daily_scan.yml),
or by hand:   python build_data.py
Creates: data/latest.csv (scan table, including Darvas box columns), data/meta.json
(timestamps), data/shares.csv (cache).
If the data looks bad (Yahoo outage / throttling) the script exits with an error and the
previous good data stays in place.
"""
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import pandas as pd

import nse500_rs_rating as m
import scan_guard

OUT = "data"
IST = timezone(timedelta(hours=5, minutes=30))
SHARES_REFRESH_DAYS = 7          # share counts rarely change - re-download weekly
MIN_PRICE_COVERAGE = 0.70        # fail if Yahoo returned prices for fewer than 70% of the universe
MAX_DATA_AGE_DAYS = 5            # fail if the newest price is older than this (weekend + holidays ok)


def get_shares(tickers):
    """Shares outstanding, cached in data/shares.csv: only missing / stale / unknown rows are re-fetched."""
    path = os.path.join(OUT, "shares.csv")
    today = pd.Timestamp(datetime.now(IST).date())
    cols = ["Ticker", "Shares", "Updated"]
    old = pd.read_csv(path) if os.path.exists(path) else pd.DataFrame(columns=cols)
    old["Updated"] = pd.to_datetime(old["Updated"], errors="coerce")
    fresh = old[old["Shares"].notna() & (old["Updated"] >= today - pd.Timedelta(days=SHARES_REFRESH_DAYS))]
    todo = [t for t in tickers if t not in set(fresh["Ticker"])]
    print(f"Shares outstanding: {len(fresh)} cached, fetching {len(todo)}")
    if todo:
        new = m.download_shares(todo)
        add = pd.DataFrame({"Ticker": new.index, "Shares": new.values, "Updated": today})
        fresh = pd.concat([fresh[cols], add[cols]], ignore_index=True)
    fresh = fresh.drop_duplicates("Ticker", keep="last")
    fresh.to_csv(path, index=False)
    return fresh.set_index("Ticker")["Shares"].reindex(tickers)


def main():
    os.makedirs(OUT, exist_ok=True)
    t0 = time.time()
    meta = m.load_universe()
    if meta is None:
        sys.exit("ERROR: could not load the Nifty Total Market list from NSE.")
    print(f"Universe: {len(meta)} stocks")

    for attempt in range(1, 4):                       # Yahoo sometimes throttles: retry a few times
        md = m.download_market_data(meta["Ticker"].tolist())
        if md["Close"].shape[1] >= MIN_PRICE_COVERAGE * len(meta):
            break
        print(f"Only {md['Close'].shape[1]} of {len(meta)} stocks returned prices (attempt {attempt}/3).")
        if attempt < 3:
            time.sleep(90)
    else:
        sys.exit("ERROR: Yahoo Finance returned too little data - keeping the previous results.")
    # A scan run while the market is open would store Yahoo's LIVE price as that day's close. Keep completed sessions only.
    md, dropped_bar = scan_guard.drop_unfinished_session(md)
    if dropped_bar:
        print(f"Dropped the unfinished {dropped_bar} bar (run before {scan_guard.CLOSE_CUTOFF:%H:%M} IST): the scan "
              "uses the last completed session.")
    prices = md["Close"]
    # Stocks whose final bar is not posted yet would silently carry yesterday's close forward: list them so no job trades them.
    ticker_symbol = dict(zip(meta["Ticker"], meta["Symbol"])) if "Symbol" in meta.columns else {}
    stale_symbols = sorted(ticker_symbol.get(t, scan_guard.ticker_to_symbol(t)) for t in scan_guard.stale_last_bar(md))
    if stale_symbols:
        print(f"{len(stale_symbols)} stocks have no final bar for {prices.index[-1].date()} yet (flagged as stale).")

    age = (datetime.now(IST).date() - prices.index[-1].date()).days
    if age > MAX_DATA_AGE_DAYS:
        sys.exit(f"ERROR: newest price is {age} days old - keeping the previous results.")

    bench = m.get_benchmark()
    shares = get_shares(prices.columns.tolist())
    result, as_of = m.build_table(prices, bench, meta, ohlcv=md, shares=shares)
    # --- DARVAS BOX START (rollback-safe: daily-job output) ---
    # build_table() already computes Darvas boxes from the same in-memory OHLCV
    # (Close/High/Low/Volume) used for VCP and bases. Confirm the columns are in
    # the final table before save_results() writes latest.csv / history snapshots.
    darvas_required = {"Darvas_OK", "Darvas_Box_Top", "Darvas_Box_Bottom"}
    missing_darvas = darvas_required.difference(result.columns)
    if missing_darvas:
        print(f"WARNING: Darvas columns missing from scan output: {sorted(missing_darvas)}")
    else:
        darvas_matches = int(result["Darvas_OK"].fillna(False).astype(bool).sum())
        darvas_fields = sum(1 for c in result.columns if str(c).startswith("Darvas_"))
        print(f"Darvas boxes: {darvas_matches} matches; {darvas_fields} fields saved to latest.csv")
    # --- DARVAS BOX END ---
    # --- VCP BOX START (rollback-safe: daily-job output) ---
    vcp_required = {"VCP_Base_Start", "VCP_Base_End", "VCP_Box_Low"}
    missing_vcp = vcp_required.difference(result.columns)
    if missing_vcp:
        print(f"WARNING: VCP box columns missing from scan output: {sorted(missing_vcp)}")
    else:
        vcp_matches = int(result["VCP_Base_Start"].fillna("").astype(str).ne("").sum())
        print(f"VCP pivot boxes: {vcp_matches} saved with left/right boundaries")
    # --- VCP BOX END ---
    if len(result) < 0.5 * len(meta):
        sys.exit(f"ERROR: only {len(result)} stocks could be rated - keeping the previous results.")

    info = m.save_results(result, as_of, OUT, extra={
        "universe": int(len(meta)), "prices": int(prices.shape[1]),
        "market_cap_known": int(result["Market_Cap_Cr"].notna().sum()),
        "stale_prices": stale_symbols, "intraday_bar_dropped": bool(dropped_bar),
        "seconds": int(time.time() - t0)})
    print(f"Saved {OUT}/latest.csv: {info['rated']} stocks rated, {info['liquid']} liquid, "
          f"prices as of {info['as_of']} ({info['seconds']}s)")


if __name__ == "__main__":
    main()
