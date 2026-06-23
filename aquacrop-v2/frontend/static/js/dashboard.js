"use strict";

const JUG_MAX = 20;

const CROP_EMOJI = {
  Wheat: "🌾",
  Rice: "🍚",
  Maize: "🌽",
  Barley: "🌾",
  Sorghum: "🌾",
  Millet: "🌾",
  Oats: "🌾",
  Rye: "🌾",
  Quinoa: "🌿",
  Tomato: "🍅",
  Potato: "🥔",
  Onion: "🧅",
  Carrot: "🥕",
  Cabbage: "🥬",
  Spinach: "🥬",
  Brinjal: "🍆",
  Okra: "🌿",
  Peas: "🫛",
  Beans: "🫘",
  Cucumber: "🥒",
  Pumpkin: "🎃",
  Cauliflower: "🥦",
  "Bitter Gourd": "🌿",
  Drumstick: "🌿",
  Mango: "🥭",
  Banana: "🍌",
  Papaya: "🍈",
  Guava: "🍐",
  Pomegranate: "🍎",
  Lemon: "🍋",
  Orange: "🍊",
  Watermelon: "🍉",
  Grapes: "🍇",
  Pineapple: "🍍",
  Coconut: "🥥",
  Sapota: "🍑",
  Jackfruit: "🍈",
  Rose: "🌹",
  Jasmine: "🌸",
  Marigold: "🌼",
  Sunflower: "🌻",
  Chrysanthemum: "🌸",
  Tuberose: "🌷",
  Crossandra: "🌸",
  Gerbera: "🌺",
  Lotus: "🪷",
  Hibiscus: "🌺",
  Sugarcane: "🎋",
  Cotton: "🌿",
  Groundnut: "🥜",
  Turmeric: "🌿",
  Ginger: "🌿",
  Chilli: "🌶️",
  Sesame: "🌿",
  Castor: "🌿",
  Chickpea: "🫘",
  Lentil: "🫘",
  "Moong Dal": "🫘",
  "Toor Dal": "🫘",
  "Urad Dal": "🫘",
  Rajma: "🫘",
  Soybean: "🫘",
  Cowpea: "🫘",
};

const IRR_TEXT = {
  ok: "💧 Not Required",
  warning: "⚠ Irrigate Soon",
  critical: "🔥 Irrigate Now!",
};
const STATUS_ICO = { ok: "✅", warning: "⚠️", critical: "🚨" };

// ── State ──────────────────────────────────────────────────────────────────
let currentFilter = "All";
let lastCriticalCrops = [];
let allCropsData = {};

// ── Poll every 5 seconds ────────────────────────────────────────────────────
async function fetchDashboard() {
  try {
    const res = await fetch("/api/dashboard");
    if (res.status === 401) {
      location.href = "/login";
      return;
    }
    const data = await res.json();
    allCropsData = data.crops || {};
    render(data);
  } catch (e) {
    console.warn("Fetch error:", e);
  }
}

// ── Render all ──────────────────────────────────────────────────────────────
function render(data) {
  const {
    summary,
    crops,
    water_quality,
    farm_info,
    esp32_connected,
    last_update,
    farmer_name,
    farmer_location,
    alert_log,
  } = data;

  // Farmer chip
  setText("topFarmerName", farmer_name || "—");
  setText("topFarmerLoc", farmer_location || "—");

  // Connection badge
  const badge = document.getElementById("connBadge");
  if (badge) {
    badge.classList.toggle("offline", !esp32_connected);
    setText("connLabel", esp32_connected ? "ESP32 Connected" : "Demo Mode");
  }

  if (last_update)
    setText("lastUpdate", new Date(last_update * 1000).toLocaleTimeString());

  // KPIs
  const totalCrops = Object.keys(crops).length;
  const needIrr = Object.values(crops).filter((c) => c.needs_irrigation).length;
  setText("kpiWater", (summary.water_level_cm || 0).toFixed(1) + " cm");
  setText("kpiRain", summary.is_raining ? "🌧 Raining" : "☀ None");
  setText("kpiCrops", totalCrops);
  setText(
    "kpiFarm",
    (farm_info && farm_info.land_m2
      ? Number(farm_info.land_m2).toLocaleString()
      : "—") + " m²",
  );

  const needEl = document.getElementById("kpiNeedIrr");
  if (needEl) {
    needEl.textContent = needIrr;
    needEl.className = "kpi-val " + (needIrr > 0 ? "orange" : "green");
  }

  // Water gauge
  const pct = Math.min(100, ((summary.water_level_cm || 0) / JUG_MAX) * 100);
  const offset = 314 - (pct / 100) * 314;
  const fill = document.getElementById("gaugeFill");
  if (fill) fill.style.strokeDashoffset = offset;
  setText("gaugePct", pct.toFixed(0) + "%");
  setText("gaugeCm", (summary.water_level_cm || 0).toFixed(1) + " cm");
  const bar = document.getElementById("waterBarFill");
  if (bar) bar.style.width = pct + "%";

  const wb = document.getElementById("waterBadge");
  if (wb) {
    if (pct < 20) {
      wb.textContent = "Critical";
      wb.className = "panel-badge red";
    } else if (pct < 40) {
      wb.textContent = "Low";
      wb.className = "panel-badge";
    } else {
      wb.textContent = "OK";
      wb.className = "panel-badge green";
    }
  }

  // Rain
  const isRaining = summary.is_raining;
  setText("rainIcon", isRaining ? "🌧️" : "☀️");
  const rl = document.getElementById("rainLabel");
  if (rl) {
    rl.textContent = isRaining ? "Raining" : "No Rain";
    rl.style.color = isRaining ? "#3b82f6" : "#16a34a";
  }
  setText(
    "rainSub",
    isRaining ? "Rain detected — survival extended" : "Sensors monitoring…",
  );

  // Water quality
  if (water_quality) renderWQ(water_quality);

  // Crops (sorted by backend: critical → warning → ok)
  renderCrops(crops);

  // Alert banner + SOUND for critical
  checkCriticalAlerts(crops);

  // Alert log
  renderAlertLog(alert_log || []);
}

// ── Water quality ────────────────────────────────────────────────────────────
function renderWQ(wq) {
  setText("wqPh", Number(wq.ph).toFixed(2));
  setText("wqTds", Number(wq.tds).toFixed(0));
  setText("wqTurb", Number(wq.turbidity).toFixed(2));
  setBar("wqPhBar", wq.ph_status, (Number(wq.ph) / 14) * 100);
  setBar("wqTdsBar", wq.tds_status, (Number(wq.tds) / 500) * 100);
  setBar("wqTurbBar", wq.turbidity_status, (Number(wq.turbidity) / 4) * 100);
  setStat(
    "wqPhStatus",
    wq.ph_status,
    wq.ph_status === "ok" ? "✓ Safe (6.5–8.5)" : "⚠ Out of range",
  );
  setStat(
    "wqTdsStatus",
    wq.tds_status,
    wq.tds_status === "ok" ? "✓ Safe (<500 ppm)" : "⚠ High",
  );
  setStat(
    "wqTurbStatus",
    wq.turbidity_status,
    wq.turbidity_status === "ok" ? "✓ Clear (<4 NTU)" : "⚠ Cloudy",
  );
  const b = document.getElementById("wqBadge");
  if (b) {
    b.textContent = wq.overall === "good" ? "✓ Good" : "⚠ Check";
    b.className = "panel-badge " + (wq.overall === "good" ? "green" : "");
  }
}
function setBar(id, status, pct) {
  const el = document.getElementById(id);
  if (!el) return;
  el.style.width = Math.min(100, Number(pct) || 0).toFixed(0) + "%";
  el.className = "wq-bar-fill " + (status || "");
}
function setStat(id, status, text) {
  const el = document.getElementById(id);
  if (!el) return;
  el.textContent = text || "";
  el.className = "wq-status " + (status || "");
}

// ── Category filter tabs ─────────────────────────────────────────────────────
function setFilter(category) {
  currentFilter = category;
  document.querySelectorAll(".filter-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.cat === category);
  });
  renderCrops(allCropsData);
}

// ── Render crop cards ─────────────────────────────────────────────────────────
function renderCrops(crops) {
  const grid = document.getElementById("cropsGrid");
  if (!grid) return;

  let list = Object.values(crops);

  // Apply category filter
  if (currentFilter !== "All") {
    list = list.filter((c) => getCropCategory(c.crop) === currentFilter);
  }

  if (!list.length) {
    grid.innerHTML =
      currentFilter !== "All"
        ? `<div class="loading-state">No ${currentFilter} crops in your selection. <a href="/profile" style="color:#16a34a;font-weight:600">Add crops →</a></div>`
        : `<div class="loading-state">No crops selected. <a href="/profile" style="color:#16a34a;font-weight:600">Add crops →</a></div>`;
    return;
  }

  grid.innerHTML = list
    .map((c) => {
      const emoji = CROP_EMOJI[c.crop] || "🌿";
      const health = Number(c.health_score) || 0;
      const healthColor =
        health > 60 ? "#16a34a" : health > 30 ? "#f97316" : "#ef4444";
      return `
    <div class="crop-card ${c.urgency}" onclick="showDetail('${c.crop}')">
      <div class="crop-header">
        <span class="crop-emoji">${emoji}</span>
        <span>${STATUS_ICO[c.urgency] || ""}</span>
      </div>
      <div class="crop-name">${c.crop}</div>
      <div class="crop-et">ET: ${c.et_rate_mm} mm/day · ${Number(c.daily_need_L).toFixed(0)} L/day</div>

      <!-- Survival days -->
      <div class="survival-block">
        <div class="survival-label">Estimated Survival</div>
        <div class="survival-days ${c.urgency}">${c.survival_days}
          <span class="survival-unit">days</span>
        </div>
      </div>

      <!-- Health score bar (improvement idea) -->
      <div class="health-bar-wrap">
        <div class="health-bar-label">Health Score</div>
        <div class="health-bar-bg">
          <div class="health-bar-fill" style="width:${health}%;background:${healthColor}"></div>
        </div>
        <div class="health-bar-val" style="color:${healthColor}">${health}/100</div>
      </div>

      <div class="irr-badge ${c.urgency}">${IRR_TEXT[c.urgency] || ""}</div>
      <span class="crop-detail-link">Click for details</span>
    </div>`;
    })
    .join("");
}

// ── Get crop category ─────────────────────────────────────────────────────────
const CROP_CATS = {
  Wheat: "Grains",
  Rice: "Grains",
  Maize: "Grains",
  Barley: "Grains",
  Sorghum: "Grains",
  Millet: "Grains",
  Oats: "Grains",
  Rye: "Grains",
  Quinoa: "Grains",
  Tomato: "Vegetables",
  Potato: "Vegetables",
  Onion: "Vegetables",
  Carrot: "Vegetables",
  Cabbage: "Vegetables",
  Spinach: "Vegetables",
  Brinjal: "Vegetables",
  Okra: "Vegetables",
  Peas: "Vegetables",
  Beans: "Vegetables",
  Cucumber: "Vegetables",
  Pumpkin: "Vegetables",
  Cauliflower: "Vegetables",
  "Bitter Gourd": "Vegetables",
  Drumstick: "Vegetables",
  Mango: "Fruits",
  Banana: "Fruits",
  Papaya: "Fruits",
  Guava: "Fruits",
  Pomegranate: "Fruits",
  Lemon: "Fruits",
  Orange: "Fruits",
  Watermelon: "Fruits",
  Grapes: "Fruits",
  Pineapple: "Fruits",
  Coconut: "Fruits",
  Sapota: "Fruits",
  Jackfruit: "Fruits",
  Rose: "Flowers",
  Jasmine: "Flowers",
  Marigold: "Flowers",
  Sunflower: "Flowers",
  Chrysanthemum: "Flowers",
  Tuberose: "Flowers",
  Crossandra: "Flowers",
  Gerbera: "Flowers",
  Lotus: "Flowers",
  Hibiscus: "Flowers",
  Sugarcane: "Cash",
  Cotton: "Cash",
  Groundnut: "Cash",
  Turmeric: "Cash",
  Ginger: "Cash",
  Chilli: "Cash",
  Sesame: "Cash",
  Castor: "Cash",
  Chickpea: "Pulses",
  Lentil: "Pulses",
  "Moong Dal": "Pulses",
  "Toor Dal": "Pulses",
  "Urad Dal": "Pulses",
  Rajma: "Pulses",
  Soybean: "Pulses",
  Cowpea: "Pulses",
};
function getCropCategory(crop) {
  return CROP_CATS[crop] || "Other";
}

// ── Sound alert for critical crops ────────────────────────────────────────────
function checkCriticalAlerts(crops) {
  const criticals = Object.values(crops).filter(
    (c) => c.urgency === "critical",
  );
  const banner = document.getElementById("alertBanner");

  if (criticals.length > 0) {
    if (banner) {
      banner.style.display = "block";
      setText(
        "alertText",
        "🚨 " +
          criticals.map((c) => c.crop).join(", ") +
          " need immediate irrigation!",
      );
    }
    // Play sound only for NEW critical crops
    const newCritical = criticals.filter(
      (c) => !lastCriticalCrops.includes(c.crop),
    );
    if (newCritical.length > 0) playAlertSound();
  } else {
    if (banner) banner.style.display = "none";
  }
  lastCriticalCrops = criticals.map((c) => c.crop);
}

function playAlertSound() {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.frequency.setValueAtTime(880, ctx.currentTime);
    osc.frequency.setValueAtTime(660, ctx.currentTime + 0.2);
    osc.frequency.setValueAtTime(880, ctx.currentTime + 0.4);
    gain.gain.setValueAtTime(0.3, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.6);
    osc.start(ctx.currentTime);
    osc.stop(ctx.currentTime + 0.6);
  } catch (e) {
    /* audio not available */
  }
}

// ── Alert log ─────────────────────────────────────────────────────────────────
function renderAlertLog(alerts) {
  const container = document.getElementById("alertLog");
  if (!container) return;
  if (!alerts.length) {
    container.innerHTML =
      '<div style="font-size:0.75rem;color:#6b7280;text-align:center;padding:1rem">No alerts yet</div>';
    return;
  }
  container.innerHTML = alerts
    .slice(0, 5)
    .map((a) => {
      const timeStr = a.time
        ? new Date(a.time * 1000).toLocaleTimeString()
        : "—";
      return `<div class="alert-log-item ${a.urgency || ""}">
      <span class="alert-log-icon">${a.urgency === "critical" ? "🚨" : "⚠️"}</span>
      <div class="alert-log-body">
        <div class="alert-log-msg">${a.crop || ""}</div>
        <div class="alert-log-time">${timeStr}</div>
      </div>
    </div>`;
    })
    .join("");
}

// ── Modal ─────────────────────────────────────────────────────────────────────
function showDetail(cropName) {
  fetch("/api/dashboard")
    .then((r) => r.json())
    .then((data) => {
      const c = (data.crops || {})[cropName];
      const wl = (data.summary || {}).water_level_cm || 0;
      if (!c) return;
      const emoji = CROP_EMOJI[cropName] || "🌿";
      const health = Number(c.health_score) || 0;
      const hColor =
        health > 60 ? "#16a34a" : health > 30 ? "#f97316" : "#ef4444";
      setText("modalTitle", emoji + " " + cropName);
      document.getElementById("modalBody").innerHTML = `
      <div class="modal-formula">
        <div style="font-size:0.68rem;color:#6b7280;margin-bottom:4px">FAO FORMULA</div>
        <div style="font-size:0.85rem;font-weight:700;color:#14532d">
          Daily Need = ${c.et_rate_mm} mm/day × ${Number(c.land_m2).toLocaleString()} m² = ${Number(c.daily_need_L).toFixed(1)} L/day<br>
          Survival = ${c.available_water_L} L ÷ ${c.effective_need_L} L/day
        </div>
        <div style="font-size:1rem;font-weight:800;color:#16a34a;margin-top:6px">
          = ${c.survival_days} days
        </div>
      </div>
      <div class="modal-row"><span class="modal-key">Water Level</span><span class="modal-val">${Number(wl).toFixed(1)} cm</span></div>
      <div class="modal-row"><span class="modal-key">Available Water</span><span class="modal-val">${c.available_water_L} L</span></div>
      <div class="modal-row"><span class="modal-key">FAO ET Rate</span><span class="modal-val">${c.et_rate_mm} mm/day</span></div>
      <div class="modal-row"><span class="modal-key">Your Land Area</span><span class="modal-val">${Number(c.land_m2).toLocaleString()} m²</span></div>
      <div class="modal-row"><span class="modal-key">Daily Water Need</span><span class="modal-val">${Number(c.daily_need_L).toFixed(1)} L/day</span></div>
      <div class="modal-row"><span class="modal-key">Rain Bonus</span><span class="modal-val">${Number(c.rain_bonus_L) > 0 ? "−" + Number(c.rain_bonus_L).toFixed(1) + " L/day" : "— No rain"}</span></div>
      <div class="modal-row"><span class="modal-key">Survival Days</span>
        <span class="modal-val" style="color:${urgencyColor(c.urgency)};font-size:1.1rem">${c.survival_days} days</span></div>
      <div class="modal-row"><span class="modal-key">Health Score</span>
        <span class="modal-val" style="color:${hColor}">${health}/100</span></div>
      <div class="modal-row"><span class="modal-key">Needs Irrigation</span>
        <span class="modal-val">${c.needs_irrigation ? "⚠ Yes" : "✓ No"}</span></div>
      <div class="modal-rec">${c.recommendation}</div>
    `;
      document.getElementById("modalOverlay").classList.add("open");
    });
}

function closeModal() {
  document.getElementById("modalOverlay").classList.remove("open");
}
function urgencyColor(u) {
  return (
    { ok: "#16a34a", warning: "#f97316", critical: "#ef4444" }[u] || "#111"
  );
}
function setText(id, val) {
  const el = document.getElementById(id);
  if (el) el.textContent = String(val);
}

fetchDashboard();
setInterval(fetchDashboard, 5000);
