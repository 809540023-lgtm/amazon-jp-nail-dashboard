# Amazon JP 茶葉追蹤器 🍵

長期、雲端、零伺服器地追蹤 **amazon.co.jp 茶葉商品**，並用線上儀表板看走勢、比價、看新上架。

## 架構（全免費，無需自架伺服器）

```
GitHub Actions（定時排程）
   └─ python scraper/run.py
        └─ 呼叫 Apify junglee/amazon-crawler 抓 amazon.co.jp 搜尋結果
        └─ 正規化 + 與上次比較（漲跌 / 新上架 / 下架）
        └─ 寫入 docs/data/*.json
   └─ git commit 把資料推回 repo
GitHub Pages（靜態儀表板）
   └─ docs/index.html 讀同源的 docs/data/*.json 顯示
```

你只付 **Apify 抓取費**（按結果計價），GitHub Actions 與 Pages 在公開 repo 都免費。

## 一次性設定

### 1. 申請 Apify token
- 到 <https://console.apify.com/account/integrations> 取得 **Personal API token**。
- 第一個 actor 試跑通常有免費額度；之後按用量付費。

### 2. 建立 GitHub repo 並推上去
```bash
cd ~/Desktop/amazon-jp-tea-tracker
git init && git add -A && git commit -m "init: Amazon JP 茶葉追蹤器"
gh repo create amazon-jp-tea-tracker --public --source=. --push
```

### 3. 設定 Secret
Repo → **Settings → Secrets and variables → Actions → New repository secret**
- Name: `APIFY_TOKEN`
- Value: 你的 Apify token

### 4. 開啟 GitHub Pages
Repo → **Settings → Pages**
- Source: **Deploy from a branch**
- Branch: `main` / 資料夾選 **`/docs`** → Save
- 幾分鐘後儀表板會在 `https://<你的帳號>.github.io/amazon-jp-tea-tracker/`

### 5. 跑第一次
Repo → **Actions → Scrape Amazon JP Tea → Run workflow**（手動觸發）。
跑完它會把 `docs/data/` 的 JSON commit 回來，儀表板就有資料了。

之後每天台灣時間 09:00 會自動跑（`.github/workflows/scrape.yml` 的 cron，UTC 01:00）。

## 自訂抓什麼

這是**多品類**追蹤器。編輯 [`config.json`](config.json) 的 `datasets`，每個品類一個區塊：

```json
{
  "datasets": {
    "tea":            { "name": "🍵 茶葉",     "scheduled": true,  "keywords": ["緑茶", "抹茶", ...], ... },
    "monitor-24inch": { "name": "🖥 24吋螢幕", "scheduled": false, "keywords": ["モニター 24インチ"], ... }
  }
}
```

| 欄位 | 說明 |
|---|---|
| `name` | 儀表板下拉選單顯示的名稱 |
| `scheduled` | `true` = 每天排程自動抓；`false` = 只有手動才抓（不增加每日費用） |
| `keywords` | 搜尋關鍵字（**日文最準**，中文常抓不到），每個各抓一次 |
| `maxItemsPerKeyword` | 每關鍵字最多幾筆（越多越貴） |
| `maxSearchPages` | 每關鍵字翻幾頁 |
| `domain` | 預設 `https://www.amazon.co.jp` |

新增品類：在 `datasets` 加一個區塊即可，儀表板會自動多一個可切換選項。改完 commit 推上去就生效。

## 成本控制
費用 ≈ `scheduled 品類的關鍵字總數 × maxItemsPerKeyword × 每日次數 × Apify 單價`。
- 想省錢：把某品類設 `scheduled: false`（需要時才手動抓）、減少關鍵字、把 cron 改成每週（`0 1 * * 1`）、降低 `maxItemsPerKeyword`。

## 本機開發 / 乾跑（不花錢）

```bash
pip install -r requirements.txt
MOCK=1 python scraper/run.py             # 假資料，驗證流程與儀表板
python scraper/run.py                    # 真抓：只跑 scheduled=true 的品類（讀 .env 的 token）
python scraper/run.py monitor-24inch     # 真抓：只跑指定品類
python scraper/run.py --all              # 真抓：跑全部品類
```

用瀏覽器開 `docs/index.html`（或 `python -m http.server -d docs`）即可預覽儀表板，右上下拉切換品類。

## 檔案地圖
- `config.json` — 多品類抓取設定（`datasets`）
- `scraper/apify.py` — 呼叫 Apify、正規化（含 MOCK 模式）
- `scraper/report.py` — 摘要統計與比價漲跌
- `scraper/store.py` — 寫 `docs/data/<品類>/`（latest / summary / history）＋ `datasets.json` 清單
- `scraper/run.py` — 主流程（依品類抓取）
- `docs/` — GitHub Pages 靜態儀表板（品類切換）
- `.github/workflows/scrape.yml` — 排程

## 資料結構
```
docs/data/
├── datasets.json              品類清單（前端切換選單用）
├── tea/                       🍵 茶葉
│   ├── latest.json            最新完整清單
│   ├── summary.json           最新摘要＋與上次比較
│   └── history/index.json     走勢時間序列
└── monitor-24inch/            🖥 24吋螢幕（同上結構）
```

> 僅供研究參考。請自行確認用途符合 Amazon 服務條款與當地法規。
