"""Local watchlist persistence (single shared watchlist file).

Rollback-safe: isolated module, no scan/portfolio logic changes.
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from typing import List

WATCHLIST_FILE = os.path.join(os.path.dirname(__file__), "watchlist.json")


def _normalize(symbol: str) -> str:
    return str(symbol or "").strip().upper()


def _empty() -> dict:
    return {"version": 1, "updated_at": "", "symbols": []}


def load_watchlist() -> List[str]:
    path = WATCHLIST_FILE
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        raw = data.get("symbols", []) if isinstance(data, dict) else []
        out = []
        seen = set()
        for s in raw:
            sym = _normalize(s)
            if not sym or sym in seen:
                continue
            seen.add(sym)
            out.append(sym)
        return out
    except Exception:
        return []


def save_watchlist(symbols: List[str]) -> List[str]:
    clean = []
    seen = set()
    for s in symbols or []:
        sym = _normalize(s)
        if not sym or sym in seen:
            continue
        seen.add(sym)
        clean.append(sym)
    payload = {
        "version": 1,
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "symbols": clean,
    }
    tmp = WATCHLIST_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    os.replace(tmp, WATCHLIST_FILE)
    return clean


def is_saved(symbol: str, symbols: List[str] | None = None) -> bool:
    sym = _normalize(symbol)
    if not sym:
        return False
    items = load_watchlist() if symbols is None else symbols
    return sym in {_normalize(s) for s in (items or [])}


def add_symbol(symbol: str) -> List[str]:
    sym = _normalize(symbol)
    items = load_watchlist()
    if sym and sym not in items:
        items.append(sym)
    return save_watchlist(items)


def remove_symbol(symbol: str) -> List[str]:
    sym = _normalize(symbol)
    items = [s for s in load_watchlist() if _normalize(s) != sym]
    return save_watchlist(items)


def toggle_symbol(symbol: str) -> tuple[List[str], bool]:
    sym = _normalize(symbol)
    items = load_watchlist()
    if sym in items:
        items = [s for s in items if s != sym]
        return save_watchlist(items), False
    if sym:
        items.append(sym)
    return save_watchlist(items), True
