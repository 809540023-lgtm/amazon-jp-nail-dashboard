"""資料儲存層：把結果寫進 docs/data/（GitHub Pages 直接讀同源檔案）。

檔案配置
- docs/data/latest.json           最新一次的完整商品清單
- docs/data/summary.json          最新一次的摘要 + 與上次比較
- docs/data/history/<runId>.json  每次抓取的摘要（保留歷史）
- docs/data/history/index.json    歷史索引（給走勢圖用的精簡時間序列）
"""

from __future__ import annotations

import json
import os

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "docs", "data")
HISTORY_DIR = os.path.join(DATA_DIR, "history")


def _write_json(path: str, obj) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def load_previous_items() -> list[dict]:
    """讀上一次的 latest.json（沒有就回空清單）。"""
    path = os.path.join(DATA_DIR, "latest.json")
    if not os.path.exists(path):
        return []
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
        return doc.get("items", [])
    except (json.JSONDecodeError, OSError):
        return []


def _load_index() -> list[dict]:
    path = os.path.join(HISTORY_DIR, "index.json")
    if not os.path.exists(path):
        return []
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return []


def save(items: list[dict], summary: dict, run_id: str, timestamp: str) -> None:
    # 1) 最新完整清單
    _write_json(
        os.path.join(DATA_DIR, "latest.json"),
        {"runId": run_id, "timestamp": timestamp, "count": len(items), "items": items},
    )

    # 2) 最新摘要
    _write_json(os.path.join(DATA_DIR, "summary.json"), summary)

    # 3) 本次歷史摘要
    _write_json(os.path.join(HISTORY_DIR, f"{run_id}.json"), summary)

    # 4) 更新歷史索引（給走勢圖：每點只留關鍵指標）
    index = _load_index()
    overall = summary["overall"]
    index.append(
        {
            "runId": run_id,
            "timestamp": timestamp,
            "count": overall["count"],
            "avgPrice": overall["avgPrice"],
            "medianPrice": overall["medianPrice"],
            "avgRating": overall["avgRating"],
        }
    )
    # 只保留最近 365 筆，避免無限長
    index = index[-365:]
    _write_json(os.path.join(HISTORY_DIR, "index.json"), index)
