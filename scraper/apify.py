"""Apify 抓取層：呼叫 junglee/amazon-crawler 抓 amazon.co.jp 搜尋結果並正規化。

設計重點
- 每個關鍵字各跑一次 run-sync-get-dataset-items，回傳後替每筆資料標上來源關鍵字。
- 把 Apify 各種可能的欄位格式（price 可能是物件或數字）統一成乾淨的 dict。
- 支援 MOCK 模式（環境變數 MOCK=1）：不呼叫 API、改用假資料，方便本機乾跑。
"""

from __future__ import annotations

import os
import json
import time
import urllib.parse
from typing import Any

import requests

ACTOR = "junglee~amazon-crawler"
ENDPOINT = "https://api.apify.com/v2/acts/{actor}/run-sync-get-dataset-items"


def _search_url(domain: str, keyword: str) -> str:
    """組出 amazon.co.jp 的搜尋網址。"""
    return f"{domain.rstrip('/')}/s?k=" + urllib.parse.quote(keyword)


def _to_number(value: Any) -> float | None:
    """把各種價格表示法（dict / str / number）轉成 float。"""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, dict):
        # Apify 常見格式：{"value": 1280, "currency": "JPY"}
        return _to_number(value.get("value"))
    if isinstance(value, str):
        cleaned = "".join(ch for ch in value if ch.isdigit() or ch == ".")
        try:
            return float(cleaned) if cleaned else None
        except ValueError:
            return None
    return None


def _rating(raw: dict) -> float | None:
    """真實平均評分。

    junglee/amazon-crawler 的 `stars` 欄位在搜尋結果頁不可靠（常整排回 5），
    但 `starsBreakdown`（各星級佔比）是準的，用它算加權平均才對。
    沒有 breakdown 時才退回 `stars`。
    """
    bd = raw.get("starsBreakdown")
    if isinstance(bd, dict):
        weights = {"5star": 5, "4star": 4, "3star": 3, "2star": 2, "1star": 1}
        total = sum(_to_number(bd.get(k)) or 0 for k in weights)
        if total > 0:
            score = sum(w * (_to_number(bd.get(k)) or 0) for k, w in weights.items())
            return round(score / total, 2)
    return _to_number(raw.get("stars") or raw.get("rating"))


def normalize(raw: dict, keyword: str) -> dict:
    """把單筆 Apify 結果正規化成儀表板要用的扁平結構。"""
    price = _to_number(raw.get("price"))
    list_price = _to_number(raw.get("listPrice") or raw.get("priceList"))
    return {
        "asin": raw.get("asin") or raw.get("ASIN"),
        "title": (raw.get("title") or "").strip(),
        "url": raw.get("url") or raw.get("link"),
        "image": raw.get("thumbnailImage") or raw.get("image") or raw.get("thumbnail"),
        "brand": raw.get("brand") or raw.get("manufacturer"),
        "seller": (raw.get("seller") or {}).get("name") if isinstance(raw.get("seller"), dict) else raw.get("seller"),
        "price": price,
        "listPrice": list_price,
        "currency": raw.get("currency") or (raw.get("price") or {}).get("currency") if isinstance(raw.get("price"), dict) else raw.get("currency"),
        "stars": _rating(raw),
        "reviews": int(_to_number(raw.get("reviewsCount") or raw.get("reviews")) or 0),
        "inStock": raw.get("inStock"),
        "keyword": keyword,
    }


def _call_actor(token: str, run_input: dict) -> list[dict]:
    url = ENDPOINT.format(actor=ACTOR)
    resp = requests.post(
        url,
        params={"token": token},
        json=run_input,
        timeout=600,
    )
    resp.raise_for_status()
    return resp.json()


def fetch(config: dict) -> list[dict]:
    """依 config 抓取所有關鍵字，回傳正規化後的扁平清單。"""
    if os.environ.get("MOCK") == "1":
        return _mock(config)

    token = os.environ.get("APIFY_TOKEN")
    if not token:
        raise RuntimeError("缺少 APIFY_TOKEN 環境變數（GitHub Actions 請設成 Secret）")

    domain = config["domain"]
    results: list[dict] = []
    for keyword in config["keywords"]:
        run_input = {
            "categoryOrProductUrls": [{"url": _search_url(domain, keyword)}],
            "maxItemsPerStartUrl": config.get("maxItemsPerKeyword", 100),
            "maxSearchPagesPerStartUrl": config.get("maxSearchPages", 5),
            "language": config.get("language", "ja"),
            "proxyCountry": config.get("proxyCountry", "JP"),
        }
        print(f"[apify] 抓取關鍵字：{keyword}")
        raw_items = _call_actor(token, run_input)
        for raw in raw_items:
            if not isinstance(raw, dict):
                continue
            results.append(normalize(raw, keyword))
        # 對 Apify 友善一點，避免連續打太快
        time.sleep(1)

    return results


def _mock(config: dict) -> list[dict]:
    """本機乾跑用的假資料，數值隨關鍵字與索引變化以便看出走勢/比價。"""
    items: list[dict] = []
    for ki, keyword in enumerate(config["keywords"]):
        for i in range(8):
            base = 800 + ki * 250 + i * 60
            items.append(
                normalize(
                    {
                        "asin": f"MOCK{ki:02d}{i:02d}",
                        "title": f"{keyword} 商品 #{i + 1}（測試資料）",
                        "url": f"https://www.amazon.co.jp/dp/MOCK{ki:02d}{i:02d}",
                        "thumbnailImage": "",
                        "brand": f"Brand{ki}",
                        "seller": f"Seller{i % 3}",
                        "price": {"value": base, "currency": "JPY"},
                        "listPrice": base + 200,
                        "stars": 3.5 + (i % 5) * 0.3,
                        "reviewsCount": 10 + i * 7 + ki * 5,
                        "inStock": True,
                    },
                    keyword,
                )
            )
    return items


if __name__ == "__main__":
    cfg = json.load(open(os.path.join(os.path.dirname(__file__), "..", "config.json"), encoding="utf-8"))
    data = fetch(cfg)
    print(f"共 {len(data)} 筆")
    print(json.dumps(data[:2], ensure_ascii=False, indent=2))
