"""Paper model portfolio built from the Monthly Shortlist.

Reads the first-of-month shortlist (data/monthly/monthly_shortlist.json) and the
saved daily scan, then rebalances a paper portfolio to equal weight across the
top 20 names (5% each, whole shares, cash kept for the rounding residual).
The trade log and monthly NAV history live in data/portfolio/model_portfolio.json.

Every trade and mark uses the *day-end close* of the rebalance/valuation session
(Yahoo Finance) - never a stale scan snapshot or an intraday quote. The saved
scan still supplies the company/sector metadata and a fallback price if Yahoo is
unavailable.

No Streamlit dependency, so the GitHub Action and the app use the exact same maths.
"""
import json
import os
from datetime import datetime, timedelta, timezone

import pandas as pd

import market_prices

DATA_DIR = "data"
MONTHLY_FILE = os.path.join(DATA_DIR, "monthly", "monthly_shortlist.json")
OUT_DIR = os.path.join(DATA_DIR, "portfolio")
OUT_FILE = os.path.join(OUT_DIR, "model_portfolio.json")
IST = timezone(timedelta(hours=5, minutes=30))

DEFAULT_CAPITAL = 1_000_000.0   # ₹10 lakh paper capital; override with MODEL_PORTFOLIO_CAPITAL
MAX_HOLDINGS = 20               # 20 names at 5% each
FIRST_WEEK_DAY_LIMIT = 7        # a scheduled run is accepted only in the first week


# ------------------------------------------------------------------ helpers
def _number(value):
    if value is None or pd.isna(value):
        return None
    return round(float(value), 2)


def _money(value):
    return round(float(value), 2)


def inr(value):
    """Indian-grouped rupee text, e.g. 1000000 -> ₹10,00,000."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "–"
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


def save_state(state, path=OUT_FILE):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    temp_file = path + ".tmp"
    with open(temp_file, "w", encoding="utf-8") as handle:
        json.dump(state, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    os.replace(temp_file, path)


def price_map(frame):
    """{symbol: {price, company, sector}} from the saved daily scan."""
    prices = {}
    if frame is None or frame.empty or "Symbol" not in frame.columns:
        return prices
    for _, row in frame.iterrows():
        symbol = str(row.get("Symbol", "")).strip()
        price = pd.to_numeric(row.get("Close"), errors="coerce")
        if not symbol or pd.isna(price) or float(price) <= 0:
            continue
        prices[symbol] = {
            "price": float(price),
            "company": str(row.get("Company Name", "") or ""),
            "sector": str(row.get("Sector", "") or ""),
        }
    return prices


def day_end_price_map(frame, symbols, as_of=None, fallback=None, closes=None):
    """Price map using the day-end close on/before `as_of` (Yahoo Finance).

    Company and sector still come from the saved scan. When Yahoo does not return
    a symbol, the saved scan close (or a previously stored mark) is used so the
    workflow never fails on a single missing ticker.
    """
    base = price_map(frame)
    stored = dict(fallback or {})
    wanted = []
    seen = set()
    for value in symbols or []:
        symbol = str(value or "").strip().upper()
        if symbol and symbol not in seen:
            wanted.append(symbol)
            seen.add(symbol)

    if closes is None:
        try:
            closes = market_prices.download_day_end_closes(wanted, as_of=as_of)
        except Exception:  # noqa: BLE001 - fall back to the saved scan / stored mark
            closes = {}

    prices = {}
    for symbol in wanted:
        meta = base.get(symbol, {})
        old = stored.get(symbol, {})
        mark = closes.get(symbol, {})
        price = mark.get("price")
        if price is None:
            price = old.get("price") or meta.get("price")
        if not price:
            continue
        prices[symbol] = {
            "price": float(price),
            "company": meta.get("company") or old.get("company", ""),
            "sector": meta.get("sector") or old.get("sector", ""),
            "date": str(mark.get("date") or old.get("date", ""))[:10],
            "source": "Yahoo day-end" if mark.get("price") is not None else "saved fallback",
        }
    return prices


def state_price_map(state, frame=None, as_of=None, closes=None):
    """Live day-end price map for an existing portfolio state (used by the app)."""
    holdings = state.get("holdings", []) or []
    stored = {
        str(h.get("symbol", "")).upper(): {
            "price": h.get("last_price"),
            "company": h.get("company", ""),
            "sector": h.get("sector", ""),
            "date": str(h.get("last_price_date", ""))[:10],
        }
        for h in holdings if h.get("symbol")
    }
    return day_end_price_map(frame, list(stored), as_of=as_of, fallback=stored, closes=closes)


def latest_price_date(prices, default=""):
    """Latest day-end date across a price map."""
    dates = [str(info.get("date") or "")[:10] for info in (prices or {}).values()]
    dates = [value for value in dates if value]
    return max(dates) if dates else str(default or "")[:10]


def latest_monthly_snapshot(path=MONTHLY_FILE):
    history = _load_json(path)
    snapshots = [s for s in history.get("snapshots", []) if s.get("rows")]
    if not snapshots:
        raise RuntimeError("No Monthly Shortlist found; run the Monthly shortlist job first.")
    snapshots.sort(key=lambda s: str(s.get("date", "")), reverse=True)
    return snapshots[0]


def is_first_weekday(day):
    """True when `day` is a weekday and no weekday came before it this month."""
    if day.weekday() >= 5:
        return False
    return all(day.replace(day=i).weekday() >= 5 for i in range(1, day.day))


# ------------------------------------------------------------------ valuation
def _holding_price(holding, prices):
    info = prices.get(holding.get("symbol"))
    if info and info.get("price"):
        return float(info["price"])
    return float(holding.get("last_price") or holding.get("avg_price") or 0)


def summary(state, prices):
    cash = float(state.get("cash", 0) or 0)
    holdings = state.get("holdings", []) or []
    value = sum(float(h.get("units", 0)) * _holding_price(h, prices) for h in holdings)
    nav = cash + value
    start = float(state.get("start_capital") or DEFAULT_CAPITAL)
    return {
        "cash": _money(cash),
        "holdings_value": _money(value),
        "nav": _money(nav),
        "start_capital": _money(start),
        "return_pct": round((nav / start - 1) * 100, 2) if start else 0.0,
        "invested_pct": round(value / nav * 100, 2) if nav else 0.0,
        "names": len(holdings),
    }


def holdings_frame(state, prices, today=None):
    today = today or datetime.now(IST).date()
    records = []
    total = 0.0
    for holding in state.get("holdings", []) or []:
        info = prices.get(holding.get("symbol"), {})
        price = _holding_price(holding, prices)
        price_date = str(info.get("date") or holding.get("last_price_date", ""))[:10]
        units = float(holding.get("units", 0))
        value = units * price
        total += value
        avg_price = float(holding.get("avg_price") or 0)
        buy_date = str(holding.get("buy_date", ""))[:10]
        try:
            days = (today - datetime.fromisoformat(buy_date).date()).days
        except ValueError:
            days = None
        records.append({
            "Symbol": holding.get("symbol", ""),
            "Company Name": holding.get("company", ""),
            "Sector": holding.get("sector", ""),
            "Units": int(units),
            "Avg_Price": _number(avg_price),
            "Close": _number(price),
            "Price_Date": price_date,
            "Position_Value": _money(value),
            "Weight_%": None,
            "P&L_%": round((price / avg_price - 1) * 100, 2) if avg_price else None,
            "Days_Held": days,
        })
    frame = pd.DataFrame(records)
    if not frame.empty and total > 0:
        frame["Weight_%"] = (frame["Position_Value"] / total * 100).round(2)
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
            "Trade_Price": _number(trade.get("price")),
            "Trade_Value": _number(trade.get("value")),
            "Reason": trade.get("reason", ""),
            "Cash_After": _number(trade.get("cash_after")),
        })
    frame = pd.DataFrame(records)
    if not frame.empty:
        frame = frame.sort_values(["Trade_Date"], ascending=False, kind="stable")
    return frame


def nav_frame(state):
    records = [{
        "Date": str(s.get("date", ""))[:10],
        "Portfolio_Value": _number(s.get("nav")),
        "Return_%": _number(s.get("return_pct")),
        "Cash": _number(s.get("cash")),
        "Names": s.get("names"),
        "Scan_Date": str(s.get("scan_date", ""))[:10],
        "Price_Date": str(s.get("price_date") or s.get("scan_date") or "")[:10],
    } for s in state.get("snapshots", []) or []]
    frame = pd.DataFrame(records)
    if not frame.empty:
        frame = frame.sort_values("Date")
    return frame


# ------------------------------------------------------------------ rebalance
def rebalance(state, monthly_snapshot, prices, trade_date, scan_date="", price_date=""):
    """Rebalance to equal weight on the shortlist names and return the new state."""
    trade_date = str(trade_date)[:10]
    month = trade_date[:7]
    rows = monthly_snapshot.get("rows", []) or []
    targets = []
    seen = set()
    for row in rows:
        symbol = str(row.get("Symbol", "")).strip()
        if not symbol or symbol in seen or symbol not in prices:
            continue
        seen.add(symbol)
        targets.append(symbol)
        if len(targets) >= MAX_HOLDINGS:
            break
    if not targets:
        raise RuntimeError("None of the Monthly Shortlist names has a usable day-end close or saved price.")

    if not state:
        capital = float(os.environ.get("MODEL_PORTFOLIO_CAPITAL", DEFAULT_CAPITAL))
        state = {
            "start_capital": capital,
            "inception": trade_date,
            "cash": capital,
            "holdings": [],
            "trades": [],
            "snapshots": [],
            "last_rebalance": None,
            "last_rebalance_month": None,
        }

    holdings = {h["symbol"]: dict(h) for h in state.get("holdings", []) or []}
    cash = float(state.get("cash", 0) or 0)

    def current_price(symbol):
        return _holding_price(holdings[symbol], prices)

    nav_before = cash + sum(float(h.get("units", 0)) * current_price(s) for s, h in holdings.items())
    target_value = nav_before / len(targets)
    target_set = set(targets)
    trades = []

    def add_trade(symbol, action, units, price, reason):
        company = prices.get(symbol, {}).get("company") or holdings.get(symbol, {}).get("company", "")
        trades.append({
            "date": trade_date,
            "action": action,
            "symbol": symbol,
            "company": company,
            "units": int(units),
            "price": _money(price),
            "value": _money(units * price),
            "reason": reason,
            "cash_after": _money(cash),
            "price_date": str(price_date or trade_date)[:10],
        })

    # Exit names that dropped out of the monthly shortlist.
    for symbol in list(holdings):
        if symbol in target_set:
            continue
        holding = holdings[symbol]
        price = _holding_price(holding, prices)
        holdings.pop(symbol)
        proceeds = float(holding.get("units", 0)) * price
        cash += proceeds
        add_trade(symbol, "SELL", float(holding.get("units", 0)), price,
                  "Dropped from monthly shortlist")

    # Re-weight the fresh list to the same rupee value per name.
    for symbol in targets:
        price = prices[symbol]["price"]
        target_units = int(target_value / price)
        holding = holdings.get(symbol)
        held = int(holding.get("units", 0)) if holding else 0
        delta = target_units - held
        if delta > 0:
            affordable = int(max(0.0, cash) / price)
            delta = min(delta, affordable)
            if delta <= 0:
                continue
            cost = delta * price
            cash -= cost
            if holding:
                total_units = held + delta
                holding["avg_price"] = ((held * float(holding.get("avg_price", price))) + cost) / total_units
                holding["units"] = total_units
                holding["cost"] = _money(total_units * holding["avg_price"])
                reason = "Top-up to equal weight"
            else:
                holding = {
                    "symbol": symbol,
                    "company": prices[symbol].get("company", ""),
                    "sector": prices[symbol].get("sector", ""),
                    "units": delta,
                    "avg_price": price,
                    "cost": _money(cost),
                    "buy_date": trade_date,
                }
                holdings[symbol] = holding
                reason = "New monthly entry"
            holding["last_price"] = _money(price)
            holding["last_price_date"] = str(price_date or scan_date or trade_date)[:10]
            add_trade(symbol, "BUY", delta, price, reason)
        elif delta < 0:
            sold = -delta
            proceeds = sold * price
            cash += proceeds
            holding["units"] = held - sold
            holding["cost"] = _money(holding["units"] * float(holding.get("avg_price", price)))
            holding["last_price"] = _money(price)
            holding["last_price_date"] = str(price_date or scan_date or trade_date)[:10]
            add_trade(symbol, "SELL", sold, price, "Trim to equal weight")
            if holding["units"] <= 0:
                holdings.pop(symbol, None)

    # Refresh the mark for every remaining name.
    for symbol, holding in holdings.items():
        price = _holding_price(holding, prices)
        holding["last_price"] = _money(price)
        holding["last_price_date"] = str(price_date or scan_date or trade_date)[:10]

    holdings_value = sum(float(h.get("units", 0)) * _holding_price(h, prices) for h in holdings.values())
    nav = cash + holdings_value
    start = float(state.get("start_capital") or DEFAULT_CAPITAL)
    snapshot = {
        "date": trade_date,
        "month": month,
        "nav": _money(nav),
        "cash": _money(cash),
        "holdings_value": _money(holdings_value),
        "return_pct": round((nav / start - 1) * 100, 2) if start else 0.0,
        "names": len(holdings),
        "scan_date": str(scan_date or trade_date)[:10],
        "price_date": str(price_date or scan_date or trade_date)[:10],
        "price_basis": "Yahoo Finance day-end close",
    }

    state["cash"] = _money(cash)
    state["holdings"] = sorted(holdings.values(), key=lambda h: h.get("symbol", ""))
    state["trades"] = (state.get("trades", []) or []) + trades
    state["snapshots"] = [s for s in state.get("snapshots", []) or []
                          if str(s.get("date", ""))[:10] != trade_date] + [snapshot]
    state["snapshots"].sort(key=lambda s: str(s.get("date", "")))
    state["last_rebalance"] = trade_date
    state["last_rebalance_month"] = month
    return state


# ------------------------------------------------------------------ entry point
def main():
    import nse500_rs_rating as m

    today = datetime.now(IST).date()
    force = os.environ.get("MODEL_PORTFOLIO_FORCE", "").lower() in {"1", "true", "yes"}
    state = load_state()

    if state and state.get("last_rebalance_month") == today.strftime("%Y-%m") and not force:
        print(f"Portfolio already rebalanced for {today.strftime('%Y-%m')}; nothing to do.")
        return
    if state and not force and today.day > FIRST_WEEK_DAY_LIMIT:
        print(f"{today} is not in the first week of the month; scheduled rebalance skipped.")
        return

    frame, info = m.load_saved_results(DATA_DIR)
    snapshot = latest_monthly_snapshot()
    if state and str(snapshot.get("date", ""))[:7] != today.strftime("%Y-%m"):
        print(f"Latest Monthly Shortlist is {str(snapshot.get('date', ''))[:10]}, not this month; "
              "run the Monthly shortlist job first. Rebalance skipped.")
        return
    scan_date = str(info.get("as_of", ""))[:10]
    symbols = [row.get("Symbol") for row in snapshot.get("rows", [])]
    symbols += [h.get("symbol") for h in (state or {}).get("holdings", [])]
    stored = {
        str(h.get("symbol", "")).upper(): {
            "price": h.get("last_price"),
            "company": h.get("company", ""),
            "sector": h.get("sector", ""),
            "date": str(h.get("last_price_date", ""))[:10],
        }
        for h in (state or {}).get("holdings", []) if h.get("symbol")
    }
    prices = day_end_price_map(frame, symbols, as_of=today.isoformat(), fallback=stored)
    price_date = latest_price_date(prices, scan_date)
    state = rebalance(state, snapshot, prices, today.isoformat(), scan_date, price_date=price_date)
    save_state(state)

    buys = sum(1 for t in state["trades"] if t.get("date") == today.isoformat() and t["action"] == "BUY")
    sells = sum(1 for t in state["trades"] if t.get("date") == today.isoformat() and t["action"] == "SELL")
    print(f"Model portfolio {today}: {len(state['holdings'])} holdings, "
          f"NAV ₹{state['snapshots'][-1]['nav']:,.2f}, {buys} buys, {sells} sells, "
          f"cash ₹{state['cash']:,.2f}, day-end prices as of {price_date or 'n/a'}.")


if __name__ == "__main__":
    main()
