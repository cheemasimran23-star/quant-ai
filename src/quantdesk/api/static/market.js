"use strict";

const get = id => document.getElementById(id);
const featureNames = {
  rsi_14: "RSI · 14", ema_20: "EMA · 20", atr_14: "ATR · 14",
  candle_vwap_20: "Candle VWAP · 20", momentum_10: "Momentum · 10",
  volatility_20: "Volatility · 20", volume: "Last bar volume",
  book_imbalance_5: "Book imbalance · 5"
};
const number = new Intl.NumberFormat(undefined, { maximumFractionDigits: 4 });
const percent = new Intl.NumberFormat(undefined, { style: "percent", maximumFractionDigits: 3 });
let generation = 0;
let chartBars = [];

function fmt(value, formatter = number) {
  return value == null ? "—" : formatter.format(value);
}

function metric(label, value) {
  const item = document.createElement("div");
  const term = document.createElement("dt");
  const detail = document.createElement("dd");
  term.textContent = label;
  detail.textContent = value;
  item.append(term, detail);
  return item;
}

function draw() {
  const canvas = get("chart");
  const { width, height } = canvas.getBoundingClientRect();
  const scale = window.devicePixelRatio || 1;
  canvas.width = width * scale;
  canvas.height = height * scale;
  const ctx = canvas.getContext("2d");
  ctx.scale(scale, scale);
  ctx.strokeStyle = "#263742";
  for (let row = 0; row <= 4; row++) {
    ctx.beginPath();
    ctx.moveTo(0, 10 + row * (height - 20) / 4);
    ctx.lineTo(width, 10 + row * (height - 20) / 4);
    ctx.stroke();
  }
  if (!chartBars.length) return;
  const prices = chartBars.map(bar => bar.data.close);
  const low = Math.min(...prices);
  const high = Math.max(...prices);
  const start = chartBars[0].event_ms;
  const span = chartBars.at(-1).event_ms - start;
  ctx.strokeStyle = "#65e3ba";
  ctx.fillStyle = "#65e3ba";
  ctx.lineWidth = 2;
  ctx.beginPath();
  chartBars.forEach((bar, index) => {
    const x = span ? 4 + (bar.event_ms - start) / span * (width - 8) : width / 2;
    const y = high === low ? height / 2 : height - 10 - (bar.data.close - low) / (high - low) * (height - 20);
    if (index === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
    if (index === chartBars.length - 1) {
      ctx.fillRect(x - 2, y - 2, 4, 4);
    }
  });
  ctx.stroke();
}

function render(state, historical) {
  const { quote, book, trade, features, candles, as_of_ms: cutoff } = state;
  const bid = quote?.data.bid?.price;
  const ask = quote?.data.ask?.price;
  const observed = [quote, book, trade, candles.at(-1)].filter(Boolean);
  const lastReceived = Math.max(...observed.map(event => event.received_ms));
  get("status").textContent = historical
    ? "Snapshot as of " + new Date(cutoff).toISOString()
    : observed.length
      ? (cutoff - lastReceived > 30000 ? "Feed stale · " : "") + "Last received " + new Date(lastReceived).toISOString()
      : "No observations yet. Start the collector to populate this view.";
  get("series").textContent = state.symbol + " · " + state.interval + " · " + candles.length + " bars";
  get("price").textContent = fmt(candles.at(-1)?.data.close);
  get("first").textContent = candles.length ? new Date(candles[0].event_ms).toLocaleString() : "";
  get("last").textContent = candles.length ? new Date(candles.at(-1).data.close_ms).toLocaleString() : "";
  chartBars = candles;
  draw();
  get("quote").replaceChildren(metric("Best bid", fmt(bid)), metric("Best ask", fmt(ask)),
    metric("Spread", fmt(bid != null && ask != null ? ask - bid : null)));
  const rows = [];
  if (book) {
    const count = Math.min(5, Math.max(book.data.bids.length, book.data.asks.length));
    for (let i = 0; i < count; i++) {
      const b = book.data.bids[i];
      const a = book.data.asks[i];
      const row = document.createElement("tr");
      for (const value of [b?.price, b?.size, a?.price, a?.size]) {
        row.insertCell().textContent = fmt(value);
      }
      rows.push(row);
    }
  }
  if (!rows.length) {
    const row = document.createElement("tr");
    const cell = row.insertCell();
    cell.colSpan = 4;
    cell.textContent = "No depth observations";
    rows.push(row);
  }
  get("depth").replaceChildren(...rows);
  get("trade").textContent = trade ? "Last trade · " + trade.data.side + " " + fmt(trade.data.size)
    + " at " + fmt(trade.data.price) + " · " + new Date(trade.event_ms).toISOString() : "No trades observed";
  get("features").replaceChildren(...Object.entries(featureNames).map(([key, label]) =>
    metric(label, fmt(features[key], ["momentum_10", "volatility_20"].includes(key) ? percent : number))));
}

async function refresh() {
  const current = ++generation;
  const cutoff = get("cutoff").value;
  const query = new URLSearchParams({ interval: get("interval").value });
  if (cutoff) query.set("as_of_ms", new Date(cutoff).getTime());
  try {
    const response = await fetch("/v1/market/" + get("symbol").value + "/snapshot?" + query,
      { cache: "no-store", signal: AbortSignal.timeout(5000) });
    if (!response.ok) throw Error("Snapshot unavailable");
    const state = await response.json();
    if (current === generation) render(state, Boolean(cutoff));
  } catch {
    if (current === generation) get("status").textContent = "Snapshot unavailable. The view may show earlier data.";
  }
}

for (const id of ["symbol", "interval", "cutoff"]) get(id).addEventListener("change", refresh);
get("latest").addEventListener("click", () => { get("cutoff").value = ""; refresh(); });
new ResizeObserver(draw).observe(get("chart"));
refresh();
setInterval(() => { if (!get("cutoff").value) refresh(); }, 3000);
