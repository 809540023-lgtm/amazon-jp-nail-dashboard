"use strict";

const yen = (n) =>
  typeof n === "number" ? "¥" + Math.round(n).toLocaleString("ja-JP") : "—";
const num = (n) => (typeof n === "number" ? n.toLocaleString() : "—");

let allItems = [];
let sortKey = "price"; // 預設依價格排序
let sortDir = 1; // 1 = 由低到高（最便宜的排前面）
let trendChart = null;

async function getJSON(path) {
  const res = await fetch(path, { cache: "no-store" });
  if (!res.ok) throw new Error(`${path} → ${res.status}`);
  return res.json();
}

function showError(msg) {
  const el = document.getElementById("error");
  el.textContent = "⚠️ " + msg;
  el.classList.remove("hidden");
}
function clearError() {
  document.getElementById("error").classList.add("hidden");
}

function renderCards(summary) {
  const o = summary.overall;
  const c = summary.comparison;
  const cards = [
    { label: "商品總數", value: num(o.count) },
    { label: "平均價格", value: yen(o.avgPrice) },
    { label: "中位價格", value: yen(o.medianPrice) },
    { label: "平均評分", value: o.avgRating != null ? o.avgRating + " ★" : "—" },
    {
      label: "本次變價",
      value: num(c.priceChangedCount),
      sub: `新上架 ${c.newCount} · 下架 ${c.droppedCount}`,
    },
  ];
  document.getElementById("cards").innerHTML = cards
    .map(
      (k) => `<div class="card">
        <div class="label">${k.label}</div>
        <div class="value">${k.value}</div>
        ${k.sub ? `<div class="sub muted">${k.sub}</div>` : ""}
      </div>`
    )
    .join("");
}

function renderTrend(history) {
  const ctx = document.getElementById("trendChart");
  if (trendChart) trendChart.destroy(); // 切換品類時先銷毀舊圖，避免重疊/報錯
  if (!history.length) return;
  trendChart = new Chart(ctx, {
    type: "line",
    data: {
      labels: history.map((h) => h.timestamp.slice(0, 16).replace("T", " ")),
      datasets: [
        {
          label: "平均價格 (¥)",
          data: history.map((h) => h.avgPrice),
          borderColor: "#2f9e6e",
          backgroundColor: "rgba(47,158,110,0.15)",
          yAxisID: "y",
          tension: 0.25,
        },
        {
          label: "商品數",
          data: history.map((h) => h.count),
          borderColor: "#5b9bd5",
          yAxisID: "y1",
          tension: 0.25,
        },
      ],
    },
    options: {
      responsive: true,
      interaction: { mode: "index", intersect: false },
      plugins: { legend: { labels: { color: "#e6edf3" } } },
      scales: {
        x: { ticks: { color: "#8b98a9", maxTicksLimit: 8 }, grid: { color: "#2a3441" } },
        y: { position: "left", ticks: { color: "#2f9e6e" }, grid: { color: "#2a3441" } },
        y1: { position: "right", ticks: { color: "#5b9bd5" }, grid: { drawOnChartArea: false } },
      },
    },
  });
}

function changeRow(c, isUp) {
  const cls = isUp ? "delta-up" : "delta-down";
  const sign = c.diff > 0 ? "+" : "";
  return `<div class="change">
    <a href="${c.url}" target="_blank" rel="noopener" title="${c.title || ""}">${c.titleZh || c.title || c.asin}</a>
    <span class="${cls}">${yen(c.oldPrice)} → ${yen(c.newPrice)} (${sign}${c.pct ?? "?"}%)</span>
  </div>`;
}

function newRow(it) {
  return `<div class="change">
    <a href="${it.url}" target="_blank" rel="noopener" title="${it.title || ""}">${it.titleZh || it.title || it.asin}</a>
    <span class="muted">${it.keyword} · ${yen(it.price)}</span>
  </div>`;
}

function renderComparison(summary) {
  const c = summary.comparison;
  const risers = document.getElementById("risers");
  const fallers = document.getElementById("fallers");
  const news = document.getElementById("newItems");

  risers.innerHTML = c.topRisers.length
    ? c.topRisers.map((x) => changeRow(x, true)).join("")
    : `<p class="muted">${c.hasPrevious ? "本次沒有漲價" : "首次抓取，尚無比較基準"}</p>`;
  fallers.innerHTML = c.topFallers.length
    ? c.topFallers.map((x) => changeRow(x, false)).join("")
    : `<p class="muted">${c.hasPrevious ? "本次沒有降價" : "首次抓取，尚無比較基準"}</p>`;
  news.innerHTML = c.newItems.length
    ? c.newItems.map(newRow).join("")
    : `<p class="muted">${c.hasPrevious ? "本次無新上架" : "首次抓取，全部視為新資料"}</p>`;
}

function renderTable() {
  const kw = document.getElementById("kwFilter").value;
  const q = document.getElementById("search").value.trim().toLowerCase();

  let rows = allItems.filter((it) => {
    if (kw && it.keyword !== kw) return false;
    if (q) {
      const hay = ((it.titleZh || "") + " " + (it.title || "") + " " + (it.brand || "")).toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  rows.sort((a, b) => {
    let va = a[sortKey], vb = b[sortKey];
    if (va == null) return 1;
    if (vb == null) return -1;
    if (typeof va === "string") return va.localeCompare(vb) * sortDir;
    return (va - vb) * sortDir;
  });

  const tbody = document.querySelector("#products tbody");
  tbody.innerHTML = rows
    .map(
      (it) => `<tr>
        <td><a href="${it.url}" target="_blank" rel="noopener" title="${it.title || ""}">${it.titleZh || it.title || it.asin}</a></td>
        <td>${it.keyword}</td>
        <td class="num">${yen(it.price)}</td>
        <td class="num">${it.stars != null ? it.stars : "—"}</td>
        <td class="num">${num(it.reviews)}</td>
      </tr>`
    )
    .join("");
  document.getElementById("rowCount").textContent = `顯示 ${rows.length} / ${allItems.length} 筆`;
}

function wireTableControls() {
  document.getElementById("kwFilter").addEventListener("change", renderTable);
  document.getElementById("search").addEventListener("input", renderTable);
  document.querySelectorAll("#products th[data-sort]").forEach((th) => {
    th.addEventListener("click", () => {
      const key = th.dataset.sort;
      if (sortKey === key) sortDir *= -1;
      else { sortKey = key; sortDir = key === "title" || key === "keyword" ? 1 : -1; }
      renderTable();
    });
  });
}

function fillKeywordFilter() {
  const kws = [...new Set(allItems.map((it) => it.keyword))].sort();
  const sel = document.getElementById("kwFilter");
  sel.innerHTML = '<option value="">全部關鍵字</option>';
  kws.forEach((kw) => {
    const opt = document.createElement("option");
    opt.value = kw;
    opt.textContent = kw;
    sel.appendChild(opt);
  });
}

async function loadDataset(dsId) {
  try {
    const base = `./data/${dsId}`;
    const [summary, latest, history] = await Promise.all([
      getJSON(`${base}/summary.json`),
      getJSON(`${base}/latest.json`),
      getJSON(`${base}/history/index.json`).catch(() => []),
    ]);
    clearError();

    document.getElementById("updated").textContent =
      "最後更新：" + new Date(summary.timestamp).toLocaleString("zh-TW");

    allItems = latest.items || [];
    document.getElementById("search").value = "";
    renderCards(summary);
    renderComparison(summary);
    renderTrend(history);
    fillKeywordFilter();
    renderTable();
  } catch (e) {
    showError(
      `讀取品類「${dsId}」資料失敗：${e.message}。若這個品類還沒抓過，請先跑一次抓取。`
    );
  }
}

async function init() {
  wireTableControls();
  let datasets;
  try {
    datasets = await getJSON("./data/datasets.json");
  } catch (e) {
    showError("讀取品類清單失敗：" + e.message + "。若是剛部署、還沒跑過抓取，請先觸發一次 workflow。");
    return;
  }

  const sel = document.getElementById("dsFilter");
  sel.innerHTML = datasets.map((d) => `<option value="${d.id}">${d.name}</option>`).join("");
  sel.addEventListener("change", () => loadDataset(sel.value));

  if (datasets.length) loadDataset(datasets[0].id);
}

init();
