"""主流程：依品類(dataset)抓取 → 比較 → 計算摘要 → 寫檔。

用法
- 排程/預設（只跑 config 裡 scheduled=true 的品類）：python scraper/run.py
- 指定品類（可多個）：                              python scraper/run.py tea monitor-24inch
- 全部品類：                                        python scraper/run.py --all
- 本機乾跑（假資料、不花錢）：                       MOCK=1 python scraper/run.py
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone

import apify
import report
import store

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "config.json")
ENV_PATH = os.path.join(os.path.dirname(__file__), "..", ".env")


def _load_env() -> None:
    """本機跑時自動讀取 .env（GitHub Actions 用 Secret，不會有這個檔，直接略過）。
    不覆蓋已存在的環境變數，所以 GitHub Actions 的 APIFY_TOKEN 仍優先。"""
    if not os.path.exists(ENV_PATH):
        return
    with open(ENV_PATH, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key, value = key.strip(), value.strip().strip('"').strip("'")
            if key and value and key not in os.environ:
                os.environ[key] = value


def _select_datasets(datasets: dict, argv: list[str]) -> list[str]:
    """決定這次要跑哪些品類。"""
    args = [a for a in argv if not a.startswith("-")]
    if "--all" in argv:
        return list(datasets)
    if args:
        unknown = [a for a in args if a not in datasets]
        if unknown:
            raise SystemExit(f"未知的品類：{unknown}；可用：{list(datasets)}")
        return args
    return [ds_id for ds_id, cfg in datasets.items() if cfg.get("scheduled")]


def _dedup(items: list[dict]) -> list[dict]:
    """多關鍵字會抓到重複商品，依 asin 去重（保留第一筆）。沒有 asin 的保留。"""
    seen: set[str] = set()
    out: list[dict] = []
    for it in items:
        a = it.get("asin")
        if a and a in seen:
            continue
        if a:
            seen.add(a)
        out.append(it)
    return out


def run_dataset(ds_id: str, ds_cfg: dict) -> None:
    now = datetime.now(timezone.utc)
    run_id = now.strftime("%Y%m%dT%H%M%SZ")
    timestamp = now.isoformat()

    print(f"[{ds_id}] 開始抓取，關鍵字={ds_cfg['keywords']}")
    items = _dedup(apify.fetch(ds_cfg))
    print(f"[{ds_id}] 抓到 {len(items)} 筆（去重後）")

    if not items:
        print(f"[{ds_id}] 沒有抓到任何資料，跳過寫檔（避免覆蓋好的歷史）")
        return

    previous = store.load_previous_items(ds_id)
    summary = report.build_summary(items, previous, run_id, timestamp)
    store.save(ds_id, items, summary, run_id, timestamp)

    o, c = summary["overall"], summary["comparison"]
    print(
        f"[{ds_id}] 完成：商品 {o['count']}、均價 {o['avgPrice']}、均評 {o['avgRating']}；"
        f"新上架 {c['newCount']}、下架 {c['droppedCount']}、變價 {c['priceChangedCount']}"
    )


def main() -> None:
    _load_env()
    with open(CONFIG_PATH, encoding="utf-8") as f:
        config = json.load(f)
    datasets = config["datasets"]

    # 永遠更新品類清單，讓前端切換選單能看到所有品類
    store.write_manifest(datasets)

    targets = _select_datasets(datasets, sys.argv[1:])
    if not targets:
        print("沒有要跑的品類（沒有 scheduled=true 的品類，也沒指定）。")
        return

    print(f"[run] 本次品類：{targets}")
    for ds_id in targets:
        run_dataset(ds_id, datasets[ds_id])


if __name__ == "__main__":
    main()
