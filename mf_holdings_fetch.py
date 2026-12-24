"""Fetch 3-month mutual-fund shareholdings for all ~750 MarketPulse stocks.

Run by .github/workflows/mf_holdings.yml. For every symbol in data/latest.csv
this resolves Trendlyne's stock id/slug via the public autocomplete endpoint,
then parses the public monthly-mutual-fund-share-holding page:

  * summary chart JSON: 6 months of total MF shares held, monthly share changes,
    and the number of MFs holding / buying / selling
  * fund-level table: each MF's AUM, AUM %, shares held and month changes for
    the last 3 months, plus the Total row

Outputs:
  data/mf_holdings_3m.csv         one summary row per symbol (for the result table)
  data/mf_holdings_detail.json.gz fund-level tables for the MF Inflow popup
  data/mf_holdings_ids.json       symbol -> Trendlyne id/slug cache
"""
from __future__ import annotations

import argparse
import gzip
import html
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

try:
    from curl_cffi import requests as http
except ImportError:
    import requests as http

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
LATEST = DATA / "latest.csv"
IDS_PATH = DATA / "mf_holdings_ids.json"
DETAIL_PATH = DATA / "mf_holdings_detail.json.gz"
CSV_PATH = DATA / "mf_holdings_3m.csv"

SEARCH_URL = "https://trendlyne.com/member/api/ac_snames/stock/"
PAGE_URL = "https://trendlyne.com/equity/monthly-mutual-fund-share-holding/{sid}/{sym}/latest/{slug}/"
_BROWSER = bool(sys.modules.get("curl_cffi"))
_HEADERS = {"X-Requested-With": "XMLHttpRequest", "Referer": "https://trendlyne.com/"}
SESSION = None


def _session():
    global SESSION
    if SESSION is None:
        SESSION = http.Session(impersonate="chrome124") if _BROWSER else http.Session()
    return SESSION


def _get(url, params=None, retries=3):
    last = None
    for attempt in range(retries):
        try:
            if _BROWSER:
                r = _session().get(url, params=params, headers=_HEADERS, timeout=30)
            else:
                r = _session().get(
                    url, params=params,
                    headers={**_HEADERS, "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                             "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"},
                    timeout=30,
                )
            waf = str(r.headers.get("x-amzn-waf-action", "")).lower() == "captcha" or "Human Verification" in r.text[:2000]
            if r.status_code in (403, 405, 429) or waf:
                last = RuntimeError(f"Trendlyne WAF block (HTTP {r.status_code})")
                print(f"  WAF on attempt {attempt + 1}; backing off", flush=True)
                time.sleep(3 * (attempt + 1))
                continue
            r.raise_for_status()
            return r
        except Exception as error:
            last = error
            print(f"  Request failed ({error}); retry {attempt + 1}/{retries}", flush=True)
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Request blocked after {retries} attempts: {last}")


def _num(value):
    if value is None:
        return None
    s = str(value).replace(",", "").replace("%", "").strip()
    if s in ("", "-", "--", "nan", "None"):
        return None
    try:
        n = float(s)
        return int(n) if n.is_integer() else n
    except ValueError:
        return None


def resolve_symbol(symbol, id_cache):
    if symbol in id_cache and id_cache[symbol].get("sid") and id_cache[symbol].get("slug"):
        return id_cache[symbol]
    data = _get(SEARCH_URL, params={"term": symbol}).json()
    matches = [x for x in data if str(x.get("NSEcode", "")).upper() == symbol.upper()]
    if not matches:
        raise ValueError(f"No Trendlyne NSE match for {symbol}")
    x = matches[0]
    entry = {"sid": str(x["k"]), "slug": str(x["slugname"])}
    id_cache[symbol] = entry
    return entry


def _chart_data(soup):
    out = {}
    for el in soup.select("[data-chartdata]"):
        try:
            obj = json.loads(html.unescape(el["data-chartdata"]))
        except ValueError:
            continue
        co = obj.get("chart_options", {})
        names = co.get("series_names") or []
        key = "shares" if "MF share holdings" in names else "counts" if "Holders" in names else None
        if key:
            out[key] = {"months": co.get("x_labels") or [], "data": obj.get("chart_data") or []}
    return out


def parse_page(symbol, page_html):
    soup = BeautifulSoup(page_html, "lxml")
    charts = _chart_data(soup)
    shares, counts = charts.get("shares"), charts.get("counts")
    if not shares or len(shares["months"]) < 3 or len(shares["data"]) < 2:
        raise ValueError("MF shareholding chart data missing")

    # Chart arrays are chronological (oldest -> newest); store latest first.
    months = shares["months"][-3:][::-1]
    holdings = [_num(x) for x in shares["data"][0][-3:][::-1]]
    changes = [_num(x) for x in shares["data"][1][-3:][::-1]]
    cnt_months = counts["months"][-1] if counts and counts["months"] else months[0]
    holders, bought, sold = ((counts["data"][i][-1] if counts and len(counts["data"]) > i else None)
                             for i in range(3))

    table = soup.select_one("div.mf-shareholding-table table")
    funds, total = [], []
    if table:
        for tr in table.select("tbody tr"):
            cells = [td.get_text(" ", strip=True) for td in tr.find_all(["td", "th"])]
            if len(cells) >= 10:
                funds.append(cells[:10])
        for tr in table.select("tfoot tr"):
            cells = [th.get_text(" ", strip=True) for th in tr.find_all(["th", "td"])]
            if len(cells) >= 10:
                total = cells[:10]

    meta = soup.find("meta", attrs={"name": "description"})
    summary = {
        "Symbol": symbol,
        "MF_Data_Month": months[0],
        "MF_Data_Month_2": months[1],
        "MF_Data_Month_3": months[2],
        "MF_Shares_M1": holdings[0],
        "MF_Shares_M2": holdings[1],
        "MF_Shares_M3": holdings[2],
        "MF_Shares_Chg_M1": changes[0],
        "MF_Shares_Chg_M2": changes[1],
    }
    m1, m2, m3 = holdings
    summary["MF_Shares_Chg_%"] = round((m1 - m2) / m2 * 100, 2) if m1 is not None and m2 else None
    summary["MF_Shares_Chg_3M"] = (m1 - m3) if m1 is not None and m3 is not None else None
    summary["MF_Shares_3M_Chg_%"] = round((m1 - m3) / m3 * 100, 2) if m1 is not None and m3 else None
    summary["MFs_Holders"] = holders
    summary["MFs_Bought"] = bought
    summary["MFs_Sold"] = sold

    return {
        "summary": summary,
        "detail": {
            "symbol": symbol,
            "months": months,
            "funds": funds,
            "total": total,
            "holders": holders,
            "bought": bought,
            "sold": sold,
            "count_month": cnt_months,
            "meta": html.unescape(meta["content"]).strip() if meta and meta.get("content") else "",
            "url": "",
        },
    }


def _month_key(label):
    try:
        m = re.match(r"([A-Za-z]{3})-(\d{4})", str(label or ""))
        if not m:
            return (0, 0)
        month = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"].index(m.group(1).title()) + 1
        return (int(m.group(2)), month)
    except (ValueError, IndexError):
        return (0, 0)


def _load_cache():
    detail = {}
    if DETAIL_PATH.exists():
        try:
            with gzip.open(DETAIL_PATH, "rt", encoding="utf-8") as f:
                detail = json.load(f)
        except Exception as error:
            print(f"Could not read detail cache ({error}); starting fresh", flush=True)
    ids = {}
    if IDS_PATH.exists():
        try:
            ids = json.loads(IDS_PATH.read_text(encoding="utf-8"))
        except Exception:
            ids = {}
    return detail, ids


def _save_cache(detail, ids):
    DATA.mkdir(parents=True, exist_ok=True)
    with gzip.open(DETAIL_PATH, "wt", encoding="utf-8", compresslevel=6) as f:
        json.dump(detail, f, ensure_ascii=False, separators=(",", ":"))
    IDS_PATH.write_text(json.dumps(ids, ensure_ascii=False, indent=0), encoding="utf-8")


def _write_csv(detail):
    rows = [v["summary"] for k, v in sorted(detail.items()) if v.get("summary")]
    frame = pd.DataFrame(rows)
    frame.to_csv(CSV_PATH, index=False)
    return frame


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="Stop after N symbols (for testing)")
    ap.add_argument("--force", action="store_true", help="Refetch even cached symbols")
    ap.add_argument("--symbols", default="", help="Comma-separated subset of symbols")
    args = ap.parse_args()

    detail, ids = _load_cache()
    all_symbols = pd.read_csv(LATEST)["Symbol"].astype(str).str.strip().tolist()
    if args.symbols:
        wanted = {s.strip().upper() for s in args.symbols.split(",") if s.strip()}
        all_symbols = [s for s in all_symbols if s.upper() in wanted]
    if args.limit:
        all_symbols = all_symbols[:args.limit]

    cached_month = ids.get("_published_month", "")
    print(f"Cached symbols: {len(detail)}; published month: {cached_month or 'none'}", flush=True)

    # One live probe per run detects whether Trendlyne published a newer month.
    if all_symbols:
        try:
            probe = all_symbols[0]
            entry = resolve_symbol(probe, ids)
            url = PAGE_URL.format(sid=entry["sid"], sym=probe, slug=entry["slug"])
            parsed = parse_page(probe, _get(url).text)
            parsed["detail"]["url"] = url
            detail[probe] = parsed
            new_month = parsed["detail"]["months"][0]
            print(f"Published month check: {cached_month or 'none'} -> {new_month}", flush=True)
            if _month_key(new_month) > _month_key(cached_month):
                ids["_published_month"] = new_month
                stale = [k for k, v in detail.items()
                         if k != probe and _month_key(v.get("detail", {}).get("months", [""])[0]) < _month_key(new_month)]
                for k in stale:
                    detail.pop(k, None)
                print(f"Invalidated {len(stale)} stale month caches", flush=True)
            time.sleep(0.45)
        except Exception as error:
            print(f"Month probe failed ({error}); using cached data", flush=True)
            if not detail:
                raise

    done, errors = 0, []
    for symbol in all_symbols:
        cached = detail.get(symbol)
        if cached and not args.force and cached.get("detail", {}).get("months"):
            done += 1
            continue
        try:
            entry = resolve_symbol(symbol, ids)
            url = PAGE_URL.format(sid=entry["sid"], sym=symbol, slug=entry["slug"])
            parsed = parse_page(symbol, _get(url).text)
            parsed["detail"]["url"] = url
            detail[symbol] = parsed
            done += 1
            if done % 20 == 0:
                _save_cache(detail, ids)
                _write_csv(detail)
                print(f"Progress: {done}/{len(all_symbols)} checked, {len(detail)} cached", flush=True)
        except Exception as error:
            errors.append((symbol, str(error)))
            print(f"  {symbol}: {error}", flush=True)
            if "WAF" in str(error):
                print("WAF blocked; stopping this run and keeping cached data", flush=True)
                break
        time.sleep(0.45)

    _save_cache(detail, ids)
    frame = _write_csv(detail)
    print(
        f"Finished {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC: "
        f"{len(frame)} summary rows, {len(detail)} detail caches, {len(errors)} errors",
        flush=True,
    )
    if errors and not detail:
        raise RuntimeError("No symbols fetched")
    if errors:
        print(f"::warning::{len(errors)} symbols failed in this run; cached data kept", flush=True)


if __name__ == "__main__":
    main()
