/* ═══════════════════════════════════════════════════
   ClimateIQ v3 — script.js
   ═══════════════════════════════════════════════════ */

let lastChart = null, isDark = true, mapAnim = null, mapRunning = false;
let cmpSelected = [], mapInited = false, lastMapYear = YN;

document.addEventListener("DOMContentLoaded", () => {
  initSidebar();
  initTabs();
  initChat();
  initNavButtons();
  initModals();
  loadKPIs();
});

/* ── Sidebar ──────────────────────────────────────── */
function initSidebar() {
  const sb = document.getElementById("sidebar");
  const main = document.getElementById("main");

  document.getElementById("sb-logo-btn")?.addEventListener("click", () => {
    sb.classList.toggle("collapsed");
  });

  document.getElementById("sb-search-input")?.addEventListener("input", e => {
    const v = e.target.value.toLowerCase();
    document.querySelectorAll(".sb-country").forEach(el => {
      el.style.display = el.dataset.c.toLowerCase().includes(v) ? "" : "none";
    });
  });

  document.getElementById("sb-country-list")?.addEventListener("click", e => {
    const el = e.target.closest(".sb-country");
    if (el) { goToTab("chat"); doQuery("Show trend for " + el.dataset.c); }
  });

  // Theme toggle
  document.getElementById("theme-btn")?.addEventListener("click", () => {
    isDark = !isDark;
    // Apply theme to entire document
    document.documentElement.setAttribute("data-theme", isDark ? "dark" : "light");
    document.getElementById("theme-ico").textContent = isDark ? "☀️" : "🌙";
    document.getElementById("theme-lbl").textContent = isDark ? "Light Mode" : "Dark Mode";
    if (lastChart) renderChart(lastChart);
    if (mapInited && document.getElementById("tp-map")?.classList.contains("active")) {
      renderMap(lastMapYear);
    }
  });
}

/* ── Tabs ─────────────────────────────────────────── */
function initTabs() {
  document.querySelectorAll(".tab").forEach(t => {
    t.addEventListener("click", () => goToTab(t.dataset.tab));
  });
}

function goToTab(name) {
  document.querySelectorAll(".tab").forEach(t => t.classList.toggle("active", t.dataset.tab === name));
  document.querySelectorAll(".tab-panel").forEach(p => p.classList.toggle("active", p.id === "tp-" + name));
  // Scroll page back to top when switching tabs
  window.scrollTo({ top: 0, behavior: "smooth" });
  if (name === "map")     setTimeout(initMap, 60);
  if (name === "history") loadHistory();
}

/* ── Chat ─────────────────────────────────────────── */
function initChat() {
  const inp  = document.getElementById("chat-input");
  const btn  = document.getElementById("chat-send");
  const clr  = document.getElementById("chat-clear");

  btn?.addEventListener("click", () => doQuery(inp?.value));
  inp?.addEventListener("keydown", e => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); doQuery(inp.value); }
  });

  clr?.addEventListener("click", () => {
    const feed = document.getElementById("chat-feed");
    if (!feed) return;
    const first = feed.firstElementChild;
    feed.innerHTML = "";
    if (first) feed.appendChild(first);
    document.getElementById("chart-empty").style.display = "flex";
    document.getElementById("chart-plot").style.display  = "none";
    document.getElementById("expand-fab").style.display  = "none";
    lastChart = null;
  });

  document.addEventListener("keydown", e => {
    if (e.key === "Escape") document.querySelectorAll(".overlay.open").forEach(o => o.classList.remove("open"));
  });

  document.getElementById("expand-fab")?.addEventListener("click", openExpand);
  document.getElementById("ov-expand")?.addEventListener("click", e => {
    if (e.target.id === "ov-expand") closeOverlay("ov-expand");
  });
}

function doQuery(q) {
  q = (q || "").trim();
  if (!q) return;
  const inp = document.getElementById("chat-input");
  if (inp) inp.value = "";
  goToTab("chat");
  addMsg("user", q);
  setBusy(true);
  const typing = addTyping();

  fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query: q })
  })
  .then(r => r.json())
  .then(d => {
    typing.remove(); setBusy(false);
    addMsg("bot", d.text || "—");
    if (d.chart) { lastChart = d.chart; renderChart(d.chart); }
  })
  .catch(() => {
    typing.remove(); setBusy(false);
    addMsg("bot", "⚠️ Server error. Is Flask running on port 5000?");
  });
}

function addMsg(role, text) {
  const feed = document.getElementById("chat-feed");
  if (!feed) return;
  const d = document.createElement("div");
  d.className = "msg " + role;
  d.innerHTML = `<div class="msg-av">${role === "bot" ? "🤖" : "👤"}</div>
    <div class="msg-bbl">${fmt(text)}</div>`;
  feed.appendChild(d);
  feed.scrollTop = feed.scrollHeight;
}

function addTyping() {
  const feed = document.getElementById("chat-feed");
  const d = document.createElement("div");
  d.className = "msg bot";
  d.innerHTML = `<div class="msg-av">🤖</div>
    <div class="msg-bbl"><div class="typing-dots"><div class="td"></div><div class="td"></div><div class="td"></div></div></div>`;
  feed?.appendChild(d);
  if (feed) feed.scrollTop = feed.scrollHeight;
  return d;
}

function fmt(t) {
  return (t || "").replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>").replace(/\n/g, "<br>");
}

function setBusy(on) {
  const b = document.getElementById("chat-send");
  if (b) b.disabled = on;
  document.getElementById("send-icon")?.classList.toggle("hidden", on);
  document.getElementById("spin-icon")?.classList.toggle("hidden", !on);
}

/* ── Chart ────────────────────────────────────────── */
function renderChart(cd) {
  if (!cd?.data) return;
  const plotEl = document.getElementById("chart-plot");
  document.getElementById("chart-empty").style.display = "none";
  plotEl.style.display = "block";
  document.getElementById("expand-fab").style.display  = "flex";

  // Resize plot container to match chart data height
  const h = cd.layout?.height || 420;
  plotEl.style.height = h + "px";

  // Update chart header title
  const titleEl = document.getElementById("chart-header-title");
  if (titleEl) {
    const raw = cd.layout?.title?.text || "";
    titleEl.textContent = raw.replace(/^[\s\S]{0,4}\s+/, '').trim() || raw;
  }
  try {
    Plotly.react("chart-plot", cd.data, cd.layout || {}, {
      responsive: true, displayModeBar: false
    });
  } catch(e) { console.error(e); }
}

function openExpand() {
  if (!lastChart) return;
  openOverlay("ov-expand");
  try { Plotly.react("chart-expand", lastChart.data, lastChart.layout || {}, { responsive: true }); }
  catch(e) { console.error(e); }
}

/* ── Nav buttons ──────────────────────────────────── */
function initNavButtons() {
  const m = {
    "qbtn-global":   () => doQuery("Show global temperature trend"),
    "qbtn-biggest":  () => doQuery("biggest warming change"),
    "qbtn-stats":    () => doQuery("Show statistics"),
    "qbtn-heatmap":  () => doQuery("Show heatmap"),
    "qbtn-scatter":  () => doQuery("Show scatter correlation"),
  };
  Object.entries(m).forEach(([id, fn]) => document.getElementById(id)?.addEventListener("click", fn));
  document.querySelectorAll(".sb-btn-modal").forEach(b => {
    b.addEventListener("click", () => openOverlay(b.dataset.ov));
  });
}

/* ── Modals ───────────────────────────────────────── */
function openOverlay(id) {
  document.getElementById(id)?.classList.add("open");
  setTimeout(() => document.querySelector(`#${id} input`)?.focus(), 80);
}
function closeOverlay(id) {
  document.getElementById(id)?.classList.remove("open");
}

function initModals() {
  document.querySelectorAll(".overlay").forEach(ov => {
    ov.addEventListener("click", e => { if (e.target === ov) ov.classList.remove("open"); });
  });

  // Country trend
  const ctI = document.getElementById("ct-input"), ctS = document.getElementById("ct-sugs");
  ctI?.addEventListener("input", () => renderSugs(ctI.value, ctS, v => { ctI.value = v; ctS.innerHTML = ""; }));
  ctI?.addEventListener("keydown", e => { if (e.key === "Enter") submitCT(); });
  document.getElementById("ct-go")?.addEventListener("click", submitCT);
  function submitCT() {
    const v = ctI?.value.trim(); if (!v) return;
    closeOverlay("ov-country"); ctI.value = ""; ctS.innerHTML = "";
    doQuery("Show trend for " + v);
  }

  // Compare
  const cI = document.getElementById("cmp-input"), cS = document.getElementById("cmp-sugs");
  cI?.addEventListener("input", () => renderSugs(cI.value, cS, v => { addCmpTag(v); cI.value = ""; cS.innerHTML = ""; }));
  cI?.addEventListener("keydown", e => {
    if (e.key === "Enter") { addCmpTag(cI.value.trim()); cI.value = ""; cS.innerHTML = ""; }
  });
  document.getElementById("cmp-go")?.addEventListener("click", () => {
    if (cmpSelected.length < 2) { alert("Select at least 2 countries."); return; }
    const q = "Compare " + cmpSelected.join(" vs ");
    cmpSelected = []; renderCmpTags(); closeOverlay("ov-compare"); doQuery(q);
  });

  // Top N
  document.getElementById("topn-go")?.addEventListener("click", () => {
    const n = document.getElementById("topn-n")?.value || 10;
    const yr = document.getElementById("topn-yr")?.value || YN;
    closeOverlay("ov-topn"); doQuery(`Top ${n} hottest countries in ${yr}`);
  });
}

function renderSugs(val, container, onPick) {
  if (!container) return;
  if (!val.trim()) { container.innerHTML = ""; return; }
  const hits = ALL_COUNTRIES.filter(c => c.toLowerCase().includes(val.toLowerCase())).slice(0, 8);
  container.innerHTML = hits.map(c =>
    `<div class="m-sug" data-v="${c}">${hilite(c, val)}</div>`).join("");
  container.querySelectorAll(".m-sug").forEach(el => el.addEventListener("click", () => onPick(el.dataset.v)));
}

function hilite(str, q) {
  const i = str.toLowerCase().indexOf(q.toLowerCase());
  if (i < 0) return str;
  return str.slice(0,i) + `<mark>${str.slice(i,i+q.length)}</mark>` + str.slice(i+q.length);
}

function addCmpTag(name) {
  const m = ALL_COUNTRIES.find(c => c.toLowerCase() === name.toLowerCase())
         || ALL_COUNTRIES.find(c => c.toLowerCase().includes(name.toLowerCase()));
  if (!m || cmpSelected.includes(m) || cmpSelected.length >= 6) return;
  cmpSelected.push(m); renderCmpTags();
}

function renderCmpTags() {
  const wrap = document.getElementById("cmp-tags");
  const cnt  = document.getElementById("cmp-count");
  if (!wrap) return;
  wrap.innerHTML = cmpSelected.map(c =>
    `<span class="cmp-tag">${c}<button class="cmp-tag-del" data-c="${c}">✕</button></span>`
  ).join("");
  wrap.querySelectorAll(".cmp-tag-del").forEach(b => {
    b.addEventListener("click", () => { cmpSelected = cmpSelected.filter(x => x !== b.dataset.c); renderCmpTags(); });
  });
  if (cnt) cnt.textContent = cmpSelected.length + " selected";
}

/* ── KPIs ─────────────────────────────────────────── */
function loadKPIs() {
  fetch("/api/stats").then(r => r.json()).then(d => {
    const set = (id, val, color) => {
      const el = document.getElementById(id);
      if (!el) return;
      el.textContent = val; if (color) el.style.color = color;
      el.classList.add("loaded");
    };
    set("kpi-avg",     (d.avg > 0 ? "+" : "") + d.avg + "°C", "#f87171");
    set("kpi-hottest", (d.hottest || "—").split(",")[0].split("(")[0].trim().slice(0,14));
    set("kpi-rate",    "+" + d.rate + "°C", "#fbbf24");
    set("kpi-above",   d.above15 + " / " + d.total, "#f87171");
  }).catch(() => {});
}

/* ── World Map ────────────────────────────────────── */
function initMap() {
  renderMap(lastMapYear);
  if (mapInited) return;
  mapInited = true;

  const slider = document.getElementById("map-slider");
  const yrVal  = document.getElementById("map-yr-val");

  slider?.addEventListener("input", () => {
    const yr = +slider.value;
    lastMapYear = yr;
    if (yrVal) yrVal.textContent = yr;
    updateSliderTrack(yr);
    renderMap(yr);
  });

  document.getElementById("map-play")?.addEventListener("click", () => {
    const btn = document.getElementById("map-play");
    if (mapRunning) {
      clearInterval(mapAnim); mapRunning = false;
      btn.innerHTML = "▶ Animate";
    } else {
      mapRunning = true; btn.innerHTML = "⏹ Stop";
      let yr = Y0;
      if (slider) slider.value = yr;
      renderMap(yr);
      mapAnim = setInterval(() => {
        yr = yr >= YN ? Y0 : yr + 1;
        lastMapYear = yr;
        if (slider) slider.value = yr;
        if (yrVal) yrVal.textContent = yr;
        updateSliderTrack(yr);
        renderMap(yr);
      }, 350);
    }
  });
}

function updateSliderTrack(yr) {
  const s = document.getElementById("map-slider");
  if (!s) return;
  const pct = ((yr - Y0) / (YN - Y0)) * 100;
  s.style.background = `linear-gradient(90deg,#a78bfa ${pct}%,#312554 ${pct}%)`;
}

function renderMap(year) {
  fetch("/api/map_data?year=" + year)
    .then(r => r.json())
    .then(records => {
      if (!records?.length) return;
      const trace = {
        type: "choropleth", locationmode: "ISO-3",
        locations: records.map(d => d.iso3),
        z: records.map(d => d.temp),
        zmin: -1.5, zmax: 4,
        colorscale: [
          [0,"#1e3a5f"],[0.2,"#2563eb"],[0.38,"#7dd3fc"],
          [0.5,"#d9f99d"],[0.62,"#fde68a"],[0.75,"#f97316"],
          [0.88,"#dc2626"],[1,"#7f1d1d"]
        ],
        hovertemplate: "<b>%{location}</b><br>Δ <b>%{z:.2f}°C</b><extra></extra>",
        colorbar: {
          title: { text: "Δ°C", font: { color: "#f0ebff", size: 12, family: "'Outfit',sans-serif" } },
          tickfont: { color: "#a594cc", size: 10 },
          bgcolor: "rgba(15,10,30,0.9)",
          bordercolor: "rgba(167,139,250,0.15)",
          borderwidth: 1, thickness: 14, len: 0.7, x: 1.01
        },
        marker: { line: { color: "rgba(167,139,250,0.2)", width: 0.5 } }
      };

      Plotly.react("world-map", [trace], {
        paper_bgcolor: "rgba(0,0,0,0)",
        geo: {
          showframe: false,
          showcoastlines: true, coastlinecolor: "rgba(167,139,250,0.3)",
          showland: true, landcolor: "#1a1030",
          showocean: true, oceancolor: "#0a0618",
          showcountries: true, countrycolor: "rgba(167,139,250,0.2)",
          showlakes: true, lakecolor: "#0a0618",
          bgcolor: "rgba(0,0,0,0)",
          projection: { type: "natural earth" },
          lataxis: { range: [-58, 85] }
        },
        margin: { l: 0, r: 0, t: 0, b: 0 },
        font: { family: "'Outfit',sans-serif", color: "#f0ebff" }
      }, { responsive: true, displayModeBar: false, scrollZoom: true });

      const mapDiv = document.getElementById("world-map");
      mapDiv.removeAllListeners && mapDiv.removeAllListeners("plotly_click");
      mapDiv.on("plotly_click", evt => {
        const pt = evt?.points?.[0];
        if (!pt) return;
        fetch("/api/country_by_iso3?iso3=" + encodeURIComponent(pt.location))
          .then(r => r.json())
          .then(d => { if (d.country) showCountryCard(d.country, year, pt.z); });
      });
    })
    .catch(e => console.error("Map error:", e));
}

/* ── Country Card ─────────────────────────────────── */
function showCountryCard(country, year, rawTemp) {
  fetch(`/api/country_detail?country=${encodeURIComponent(country)}&year=${year}`)
    .then(r => r.json())
    .then(d => {
      if (d.error) return;
      const card = document.getElementById("country-card");
      document.getElementById("cc-flag").textContent = getFlag(country);
      document.getElementById("cc-name").textContent = country;
      document.getElementById("cc-yr").textContent   = `Surface Temperature Change — ${year}`;

      // Rank badge
      const rb = document.getElementById("cc-rank-badge");
      if (d.rank) {
        const cls = d.rank <= 10 ? "badge-red" : d.rank <= 50 ? "badge-amber" : "badge-ok";
        rb.innerHTML = `<div class="rank-badge ${cls}">#${d.rank} of ${d.total_countries}</div>`;
      } else rb.innerHTML = "";

      // Hero
      const t = d.temp;
      const col = t > 3 ? "#f87171" : t > 2 ? "#fb923c" : t > 1.5 ? "#fbbf24" : t > 0.5 ? "#a3e635" : "#2dd4bf";
      const lbl = t > 3 ? "🔥 Critical Warming" : t > 2 ? "⚠️ Very Warm" : t > 1.5 ? "🌡️ Above Paris Target" : t > 0.5 ? "🌿 Mild Warming" : "❄️ Near/Below Baseline";
      document.getElementById("cc-hero").innerHTML = `
        <div class="cc-hero-temp" style="color:${col}">${t != null ? (t>0?"+":"") + t.toFixed(2) + "°C" : "N/A"}</div>
        <div class="cc-hero-label">${lbl}</div>
        <div class="cc-hero-bar"><div class="cc-hero-fill" style="width:${Math.min(100,Math.max(2,(t+1.5)/5.5*100))}%;background:${col}"></div></div>`;

      // Stats
      const tc = v => v > 2.5 ? "v-hot" : v > 1.2 ? "v-warm" : "v-ok";
      document.getElementById("cc-grid").innerHTML = `
        <div class="cc-stat"><div class="cc-stat-lbl">Change Since 1961</div>
          <div class="cc-stat-val ${tc(d.change||0)}">${d.change!=null?(d.change>0?"+":"")+d.change+"°C":"N/A"}</div></div>
        <div class="cc-stat"><div class="cc-stat-lbl">Peak Warming</div>
          <div class="cc-stat-val v-hot">${d.peak_temp!=null?"+"+d.peak_temp+"°C":"—"}</div>
          <div class="cc-stat-sub">in ${d.peak_year||"—"}</div></div>
        <div class="cc-stat"><div class="cc-stat-lbl">Coolest Year</div>
          <div class="cc-stat-val v-ok">${d.coldest_temp!=null?d.coldest_temp+"°C":"—"}</div>
          <div class="cc-stat-sub">in ${d.coldest_year||"—"}</div></div>
        <div class="cc-stat"><div class="cc-stat-lbl">Warming Rate</div>
          <div class="cc-stat-val v-warm">${d.trend_rate!=null?(d.trend_rate>0?"+":"")+d.trend_rate+"°C/yr":"—"}</div></div>
        <div class="cc-stat"><div class="cc-stat-lbl">Yrs Above 1.5°C</div>
          <div class="cc-stat-val ${(d.years_above_15||0)>10?"v-hot":(d.years_above_15||0)>0?"v-warm":"v-ok"}">${d.years_above_15??0} yrs</div></div>
        <div class="cc-stat"><div class="cc-stat-lbl">Acceleration</div>
          <div class="cc-stat-val ${(d.acceleration||0)>1?"v-hot":"v-warm"}">${d.acceleration!=null?(d.acceleration>0?"+":"")+d.acceleration+"°C":"—"}</div>
          <div class="cc-stat-sub">last vs first 10yr</div></div>`;

      // Warning
      const w = document.getElementById("cc-warning");
      if ((d.years_above_15||0) > 15) {
        w.style.display = "flex";
        w.innerHTML = `<span>⚠️</span><span><strong>${country}</strong> has exceeded the 1.5°C Paris target for <strong>${d.years_above_15} years</strong>.</span>`;
      } else w.style.display = "none";

      // Decade bars
      const dec = d.decade_avgs || {};
      const maxV = Math.max(...Object.values(dec).map(Math.abs), 0.1);
      document.getElementById("cc-decades").innerHTML = Object.keys(dec).map(k => {
        const v = dec[k], pct = Math.min(100,(v/(maxV*1.1))*100);
        const c2 = v > 2.5?"#f87171":v>1.5?"#fb923c":v>0.8?"#fbbf24":v>0?"#a3e635":"#2dd4bf";
        return `<div class="dec-bar-wrap">
          <div class="dec-label">${k}</div>
          <div class="dec-bar-track"><div class="dec-bar-fill" style="width:${Math.max(3,pct)}%;background:${c2}"></div></div>
          <div class="dec-val" style="color:${c2}">${v>0?"+":""}${v.toFixed(2)}</div>
        </div>`;
      }).join("");

      // Trend row
      const tr = document.getElementById("cc-trend-row");
      if (d.trend_rate != null) {
        const up = d.trend_rate > 0, strong = Math.abs(d.trend_rate) > 0.04;
        const arrowCol = up ? "#f87171" : "#2dd4bf";
        const arrow = up ? (strong ? "↑↑" : "↑") : (strong ? "↓↓" : "↓");
        const lbl2 = up ? (strong ? "Rapid warming" : "Slow warming") : "Cooling trend";
        const proj = d.temp != null ? (+(d.temp + d.trend_rate * 26)).toFixed(2) : "—";
        tr.innerHTML = `
          <span class="trend-arrow" style="color:${arrowCol}">${arrow}</span>
          <span class="trend-label">${lbl2} — <strong style="color:${arrowCol}">${d.trend_rate>0?"+":""}${d.trend_rate}°C/yr</strong></span>
          <span class="trend-proj">2050 projection: <strong style="color:${arrowCol}">${proj}°C</strong></span>`;
      } else tr.innerHTML = "";

      document.getElementById("cc-trend-btn").onclick = () => { goToTab("chat"); doQuery("Show trend for " + country); };
      document.getElementById("cc-cmp-btn").onclick = () => { cmpSelected = [country]; renderCmpTags(); openOverlay("ov-compare"); };

      // Show card and SCROLL to it so user sees it
      card.style.display = "block";
      setTimeout(() => {
        card.scrollIntoView({ behavior: "smooth", block: "start" });
      }, 100);
    })
    .catch(e => console.error(e));
}

function getFlag(c) {
  const m = {
    "India":"🇮🇳","United States":"🇺🇸","China, P.R.: Mainland":"🇨🇳","Russian Federation":"🇷🇺",
    "Brazil":"🇧🇷","Australia":"🇦🇺","Canada":"🇨🇦","Germany":"🇩🇪","France":"🇫🇷","Japan":"🇯🇵",
    "United Kingdom":"🇬🇧","Italy":"🇮🇹","South Africa":"🇿🇦","Nigeria":"🇳🇬","Pakistan":"🇵🇰",
    "Bangladesh":"🇧🇩","Mexico":"🇲🇽","Indonesia":"🇮🇩","Saudi Arabia":"🇸🇦","Turkey":"🇹🇷",
    "Ukraine":"🇺🇦","Spain":"🇪🇸","Kazakhstan":"🇰🇿","Argentina":"🇦🇷","Algeria":"🇩🇿",
    "Iran, Islamic Rep.":"🇮🇷","Sweden":"🇸🇪","Norway":"🇳🇴","Finland":"🇫🇮","Poland":"🇵🇱",
    "Netherlands":"🇳🇱","Belgium":"🇧🇪","Switzerland":"🇨🇭","Austria":"🇦🇹","Denmark":"🇩🇰",
    "Greece":"🇬🇷","Portugal":"🇵🇹","Romania":"🇷🇴","Hungary":"🇭🇺","Czech Republic":"🇨🇿",
    "Bulgaria":"🇧🇬","New Zealand":"🇳🇿","Chile":"🇨🇱","Colombia":"🇨🇴","Morocco":"🇲🇦",
    "Ethiopia":"🇪🇹","Kenya":"🇰🇪","Egypt":"🇪🇬","Belarus, Rep. of":"🇧🇾","Svalbard Jan Mayen Islands":"🇸🇯"
  };
  return m[c] || "🌍";
}

/* ── History ──────────────────────────────────────── */
function loadHistory() {
  const feed = document.getElementById("hist-feed");
  if (!feed) return;
  feed.innerHTML = '<div class="hist-empty">Loading…</div>';
  fetch("/api/history")
    .then(r => r.json())
    .then(data => {
      feed.innerHTML = "";
      if (!data?.length) {
        feed.innerHTML = '<div class="hist-empty">No history yet — start chatting!</div>';
        return;
      }
      [...data].reverse().forEach(item => {
        const d = document.createElement("div");
        d.className = "hist-item" + (item.role === "user" ? " hi-user" : "");
        const ts = new Date(item.ts).toLocaleString();
        d.innerHTML = `<div class="hist-role">${item.role === "user" ? "👤 You" : "🤖 ClimateIQ"}</div>
          <div class="hist-text">${(item.text||"").slice(0,160)}${item.text?.length>160?"…":""}</div>
          <div class="hist-ts">${ts}</div>`;
        if (item.role === "user") {
          d.title = "Click to run again";
          d.addEventListener("click", () => doQuery(item.text));
        }
        feed.appendChild(d);
      });
    })
    .catch(() => { if (feed) feed.innerHTML = '<div class="hist-empty">Could not load history.</div>'; });
}

document.getElementById("hist-clear")?.addEventListener("click", () => {
  fetch("/api/clear_history", { method: "POST" })
    .then(r => r.json())
    .then(d => {
      if (d.ok) document.getElementById("hist-feed").innerHTML = '<div class="hist-empty">History cleared.</div>';
    });
});