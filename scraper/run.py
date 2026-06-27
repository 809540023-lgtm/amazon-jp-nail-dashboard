"""主流程：抓取 → 比較 → 計算摘要 → 寫檔。

由 GitHub Actions 排程呼叫：python scraper/run.py
本機乾跑（不花錢、不需 token）：MOCK=1 python scraper/run.py
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone

import apify
import report
import store

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "config.json")


def main() -> None:
    with open(CONFIG_PATH, encoding="utf-8") as f:
        config = json.load(f)

    now = datetime.now(timezone.utc)
    run_id = now.strftime("%Y%m%dT%H%M%SZ")
    timestamp = now.isoformat()

    print(f"[run] runId={run_id} 關鍵字={config['keywords']}")

    items = apify.fetch(config)
    print(f"[run] 抓到 {len(items)} 筆")

    if not items:
        print("[run] 沒有抓到任何資料，跳過寫檔（避免覆蓋掉好的歷史）")
        return

    previous = store.load_previous_items()
    summary = report.build_summary(items, previous, run_id, timestamp)
    store.save(items, summary, run_id, timestamp)

    o = summary["overall"]
    c = summary["comparison"]
    print(
        f"[run] 完成：商品 {o['count']}、均價 {o['avgPrice']}、均評 {o['avgRating']}；"
        f"新上架 {c['newCount']}、下架 {c['droppedCount']}、變價 {c['priceChangedCount']}"
    )


if __name__ == "__main__":
    main()
