"""報告計算層：把一次抓取的扁平清單算成摘要指標，並和上一次比較。"""

from __future__ import annotations

import statistics
from typing import Any


def _prices(items: list[dict]) -> list[float]:
    return [it["price"] for it in items if isinstance(it.get("price"), (int, float))]


def _agg(items: list[dict]) -> dict:
    """單一群組（全部或某關鍵字）的統計。"""
    prices = _prices(items)
    ratings = [it["stars"] for it in items if isinstance(it.get("stars"), (int, float))]
    reviews = [it["reviews"] for it in items if isinstance(it.get("reviews"), int)]
    return {
        "count": len(items),
        "avgPrice": round(statistics.mean(prices), 1) if prices else None,
        "medianPrice": round(statistics.median(prices), 1) if prices else None,
        "minPrice": min(prices) if prices else None,
        "maxPrice": max(prices) if prices else None,
        "avgRating": round(statistics.mean(ratings), 2) if ratings else None,
        "totalReviews": sum(reviews) if reviews else 0,
    }


def _by_asin(items: list[dict]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for it in items:
        asin = it.get("asin")
        if asin:
            out[asin] = it
    return out


def compare(current: list[dict], previous: list[dict]) -> dict:
    """和上一次比較：新上架、下架、價格漲跌。"""
    cur = _by_asin(current)
    prev = _by_asin(previous)

    new_asins = [cur[a] for a in cur if a not in prev]
    dropped_asins = [prev[a] for a in prev if a not in cur]

    changes: list[dict] = []
    for asin, it in cur.items():
        if asin not in prev:
            continue
        old_price = prev[asin].get("price")
        new_price = it.get("price")
        if isinstance(old_price, (int, float)) and isinstance(new_price, (int, float)) and old_price != new_price:
            diff = new_price - old_price
            changes.append(
                {
                    "asin": asin,
                    "title": it.get("title"),
                    "url": it.get("url"),
                    "keyword": it.get("keyword"),
                    "oldPrice": old_price,
                    "newPrice": new_price,
                    "diff": round(diff, 1),
                    "pct": round(diff / old_price * 100, 1) if old_price else None,
                }
            )

    risers = sorted([c for c in changes if c["diff"] > 0], key=lambda c: c["diff"], reverse=True)[:10]
    fallers = sorted([c for c in changes if c["diff"] < 0], key=lambda c: c["diff"])[:10]

    return {
        "hasPrevious": bool(previous),
        "newCount": len(new_asins),
        "droppedCount": len(dropped_asins),
        "priceChangedCount": len(changes),
        "newItems": new_asins[:20],
        "topRisers": risers,
        "topFallers": fallers,
    }


def build_summary(items: list[dict], previous: list[dict], run_id: str, timestamp: str) -> dict:
    """產出 summary.json 的內容。"""
    by_keyword: dict[str, Any] = {}
    for it in items:
        by_keyword.setdefault(it["keyword"], []).append(it)

    keyword_stats = {kw: _agg(group) for kw, group in by_keyword.items()}

    # 賣家熱度（出現商品數前 10）
    seller_count: dict[str, int] = {}
    for it in items:
        s = it.get("seller")
        if s:
            seller_count[s] = seller_count.get(s, 0) + 1
    top_sellers = sorted(seller_count.items(), key=lambda x: x[1], reverse=True)[:10]

    return {
        "runId": run_id,
        "timestamp": timestamp,
        "overall": _agg(items),
        "byKeyword": keyword_stats,
        "topSellers": [{"seller": s, "count": c} for s, c in top_sellers],
        "comparison": compare(items, previous),
    }
