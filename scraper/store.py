"""資料儲存層：每個品類(dataset)各自存一個資料夾，GitHub Pages 直接讀同源檔案。

檔案配置（<ds> = 品類 id，例如 tea / monitor-24inch）
- docs/data/datasets.json                品類清單（給前端切換用）
- docs/data/<ds>/latest.json             該品類最新一次的完整商品清單
- docs/data/<ds>/summary.json            該品類最新一次的摘要 + 與上次比較
- docs/data/<ds>/history/<runId>.json    每次抓取的摘要（保留歷史）
- docs/data/<ds>/history/index.json      歷史索引（給走勢圖用的精簡時間序列）
"""

from __future__ import annotations

import json
import os

BASE_DATA = os.path.join(os.path.dirname(__file__), "..", "docs", "data")


def _dataset_dir(dataset: str) -> str:
    return os.path.join(BASE_DATA, dataset)


def _write_json(path: str, obj) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def _read_json(path: str, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return default


def load_previous_items(dataset: str) -> list[dict]:
    """讀某品類上一次的 latest.json（沒有就回空清單）。"""
    doc = _read_json(os.path.join(_dataset_dir(dataset), "latest.json"), {})
    return doc.get("items", []) if isinstance(doc, dict) else []


def save(dataset: str, items: list[dict], summary: dict, run_id: str, timestamp: str) -> None:
    ds_dir = _dataset_dir(dataset)
    history_dir = os.path.join(ds_dir, "history")

    # 1) 最新完整清單
    _write_json(
        os.path.join(ds_dir, "latest.json"),
        {"runId": run_id, "timestamp": timestamp, "count": len(items), "items": items},
    )

    # 2) 最新摘要
    _write_json(os.path.join(ds_dir, "summary.json"), summary)

    # 3) 本次歷史摘要
    _write_json(os.path.join(history_dir, f"{run_id}.json"), summary)

    # 4) 更新歷史索引（給走勢圖：每點只留關鍵指標）
    index = _read_json(os.path.join(history_dir, "index.json"), [])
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
    index = index[-365:]  # 只保留最近 365 筆
    _write_json(os.path.join(history_dir, "index.json"), index)


def write_manifest(datasets: dict) -> None:
    """產生 docs/data/datasets.json：列出所有品類給前端切換選單用。
    不管 scheduled 與否，只要在 config 裡就會出現（前端能看歷史抓過的品類）。"""
    manifest = [{"id": ds_id, "name": cfg.get("name", ds_id)} for ds_id, cfg in datasets.items()]
    _write_json(os.path.join(BASE_DATA, "datasets.json"), manifest)
