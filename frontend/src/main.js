import {
  getAnomalySummary,
  getFraudResults,
  getUploadStatus,
  runDetection,
  uploadData,
} from "./api.js";

// ── DOM refs ─────────────────────────────────────────────────────────────────
const snavBtns        = document.querySelectorAll(".nav-item");
const tabPanels       = document.querySelectorAll(".tab");
const pgTitle         = document.getElementById("pg-title");
const pgDesc          = document.getElementById("pg-desc");
const clockEl         = document.getElementById("clock-display");
const sysClockEl      = document.getElementById("sys-clock");

const uploadBtn       = document.getElementById("upload-btn");
const uploadStatus    = document.getElementById("upload-status");
const uploadPre       = document.getElementById("upload-pre");
const uploadResp      = document.getElementById("upload-resp");
const runBtn          = document.getElementById("run-btn");
const runStatus       = document.getElementById("run-status");
const uploadStatusPre = document.getElementById("upload-status-pre");

const kpiTotal        = document.getElementById("kpi-total");
const kpiCritical     = document.getElementById("kpi-critical");
const kpiHigh         = document.getElementById("kpi-high");
const kpiAvg          = document.getElementById("kpi-avg");
const anomalyGrid     = document.getElementById("anomaly-grid");
const anomalyEmpty    = document.getElementById("anomaly-empty");
const summaryBox      = document.getElementById("summary-box");
const riskBarsEl      = document.getElementById("risk-bars");
const riskEmpty       = document.getElementById("risk-empty");
const stateChartEl    = document.getElementById("state-chart");

const searchField     = document.getElementById("search-field");
const searchInput     = document.getElementById("search-input");
const recCount        = document.getElementById("rec-count");
const tableBody       = document.querySelector("#results-table tbody");
const tblEmpty        = document.getElementById("tbl-empty");

const btnRefreshSum   = document.getElementById("btn-refresh-summary");
const btnLoadRecs     = document.getElementById("btn-load-records");
const spinner         = document.getElementById("spinner-overlay");
const spinnerMsg      = document.getElementById("spinner-msg");

let allResults = [];

// ── Clock ────────────────────────────────────────────────────────────────────
function tick() {
  const t = new Date().toLocaleTimeString("en-IN", {
    hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false,
  });
  if (clockEl) clockEl.textContent = t;
  if (sysClockEl) sysClockEl.textContent = t;
}
tick();
setInterval(tick, 1000);

// ── Toast ────────────────────────────────────────────────────────────────────
function toast(msg, type = "info") {
  const zone = document.getElementById("toast-zone");
  const el = document.createElement("div");
  const cls = { ok: "t-ok", err: "t-err", info: "t-info" }[type] ?? "t-info";
  const icons = {
    ok:   `<svg width="14" height="14" viewBox="0 0 20 20" fill="none"><path d="M4 10l4 4 8-8" stroke="#00D084" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
    err:  `<svg width="14" height="14" viewBox="0 0 20 20" fill="none"><path d="M10 3L2 17h16L10 3z" stroke="#FF3B3B" stroke-width="1.8" stroke-linejoin="round"/><path d="M10 8v4M10 14v1" stroke="#FF3B3B" stroke-width="2" stroke-linecap="round"/></svg>`,
    info: `<svg width="14" height="14" viewBox="0 0 20 20" fill="none"><circle cx="10" cy="10" r="8" stroke="#00E5FF" stroke-width="1.8"/><path d="M10 9v5M10 6v1" stroke="#00E5FF" stroke-width="2" stroke-linecap="round"/></svg>`,
  };
  el.className = `toast ${cls}`;
  el.innerHTML = `${icons[type] ?? ""}‌<span>${msg}</span>`;
  zone.appendChild(el);
  setTimeout(() => {
    el.style.transition = "opacity 0.25s, transform 0.25s";
    el.style.opacity = "0";
    el.style.transform = "translateX(8px)";
    setTimeout(() => el.remove(), 280);
  }, 3800);
}

// ── Spinner ──────────────────────────────────────────────────────────────────
function showSpinner(msg = "Processing…") {
  spinnerMsg.textContent = msg;
  spinner.style.display = "flex";
}
function hideSpinner() { spinner.style.display = "none"; }

// ── Status helper ─────────────────────────────────────────────────────────────
function setStatus(el, msg, cls = "") {
  el.textContent = msg;
  el.className = `status-text ${cls} ${el.classList.contains("block-stat") ? "block-stat" : ""}`.trim();
}

// ── Tab navigation ────────────────────────────────────────────────────────────
function selectTab(tabId) {
  snavBtns.forEach(btn => {
    const active = btn.dataset.tab === tabId;
    btn.classList.toggle("active", active);
    if (active) {
      pgTitle.textContent = btn.dataset.title || "";
      pgDesc.textContent  = btn.dataset.desc  || "";
    }
  });
  tabPanels.forEach(p => p.classList.toggle("active", p.id === tabId));
}
snavBtns.forEach(btn =>
  btn.addEventListener("click", () => selectTab(btn.dataset.tab))
);

// ── File input hooks ──────────────────────────────────────────────────────────
function hookFile(inputId, hintId, rowId) {
  const input = document.getElementById(inputId);
  const hint  = document.getElementById(hintId);
  const row   = document.getElementById(rowId);
  if (!input) return;
  input.addEventListener("change", () => {
    if (input.files.length) {
      hint.textContent = input.files[0].name;
      hint.className   = "slot-hint ok";
      row.classList.add("has-file");
    } else {
      hint.textContent = inputId === "fi-config" ? "Uses default thresholds" : "No file selected";
      hint.className   = "slot-hint";
      row.classList.remove("has-file");
    }
  });
}
hookFile("fi-mnrega",  "fhint-mnrega",  "frow-mnrega");
hookFile("fi-pmkisan", "fhint-pmkisan", "frow-pmkisan");
hookFile("fi-pds",     "fhint-pds",     "frow-pds");
hookFile("fi-death",   "fhint-death",   "frow-death");
hookFile("fi-config",  "fhint-config",  "frow-config");

// ── Helpers ───────────────────────────────────────────────────────────────────
function toText(v) {
  if (Array.isArray(v)) return v.join(" ").toLowerCase();
  if (v == null) return "";
  return String(v).toLowerCase();
}
function riskCls(level) {
  return { Critical: "critical", High: "high", Medium: "medium", Low: "low" }[level] ?? "low";
}
function scoreCls(s) {
  const n = Number(s);
  if (n >= 80) return "s-critical";
  if (n >= 60) return "s-high";
  if (n >= 35) return "s-medium";
  return "s-low";
}
function stateBarCls(avg) {
  if (avg >= 80) return "c-critical";
  if (avg >= 60) return "c-elevated";
  if (avg >= 35) return "c-moderate";
  return "c-safe";
}
function fmtNum(n) { return Number(n).toLocaleString("en-IN"); }

// ── Render KPIs ───────────────────────────────────────────────────────────────
function renderKPIs(rows) {
  const total    = rows.length;
  const critical = rows.filter(r => r.risk_level === "Critical").length;
  const high     = rows.filter(r => r.risk_level === "High").length;
  const avg      = total
    ? rows.reduce((s, r) => s + Number(r.final_fraud_score_out_of_100 || 0), 0) / total : 0;
  kpiTotal.textContent    = fmtNum(total);
  kpiCritical.textContent = fmtNum(critical);
  kpiHigh.textContent     = fmtNum(high);
  kpiAvg.textContent      = avg.toFixed(1);

  // Update threat meter
  const pct = total ? (critical + high) / total : 0;
  const bars = document.querySelectorAll(".tb");
  const active = Math.round(pct * 5);
  bars.forEach((b, i) => {
    b.style.background = i < active
      ? (i >= 3 ? "#FF3B3B" : i >= 2 ? "#FF7A2F" : "#F5C518")
      : "rgba(255,255,255,0.08)";
  });
}

// ── Anomaly breakdown ──────────────────────────────────────────────────────────
function renderAnomalyBreakdown(rows) {
  const counts = {};
  rows.forEach(r => {
    if (Array.isArray(r.triggered_anomalies)) {
      r.triggered_anomalies.forEach(a => { counts[a] = (counts[a] || 0) + 1; });
    }
  });
  anomalyGrid.innerHTML = "";
  const entries = Object.entries(counts).sort((a, b) => b[1] - a[1]);
  if (!entries.length) {
    const em = document.createElement("div");
    em.className = "empty-msg";
    em.innerHTML = `<svg width="30" height="30" viewBox="0 0 30 30" fill="none"><circle cx="15" cy="15" r="12" stroke="var(--c-border)" stroke-width="1.5"/><path d="M15 9v8M15 20v1.5" stroke="var(--c-border)" stroke-width="2" stroke-linecap="round"/></svg><p>No anomaly data yet</p>`;
    anomalyGrid.appendChild(em);
    return;
  }
  const nameMap = {
    payment_after_death: "Payment After Death",
    age_impossibility: "Age Impossibility",
    bank_mobile_cluster: "Bank+Mobile Cluster",
    possible_identity_variation: "Identity Variation",
    same_bank_account_multiple_beneficiaries: "Shared Bank Account",
    same_mobile_multiple_beneficiaries: "Shared Mobile",
    repeated_address: "Repeated Address",
    high_land_pds_risk_flag: "High land + PDS (strong)",
    high_consumption_pds_risk_flag: "High electricity + PDS (weak)",
  };
  entries.forEach(([key, count]) => {
    const item = document.createElement("div");
    item.className = "anom-item";
    item.innerHTML = `<span class="anom-name">${nameMap[key] || key}</span><span class="anom-count">${fmtNum(count)}</span>`;
    anomalyGrid.appendChild(item);
  });
}

// ── Risk bars ─────────────────────────────────────────────────────────────────
function renderRiskBars(rows) {
  if (!rows.length) {
    riskBarsEl.style.display = "none";
    riskEmpty.style.display = "flex";
    return;
  }
  const bins = { Low: 0, Medium: 0, High: 0, Critical: 0 };
  rows.forEach(r => { if (bins[r.risk_level] !== undefined) bins[r.risk_level]++; });
  const max = Math.max(...Object.values(bins), 1);
  riskBarsEl.innerHTML = "";
  [
    { key: "Critical", cls: "c-critical" },
    { key: "High",     cls: "c-elevated" },
    { key: "Medium",   cls: "c-moderate" },
    { key: "Low",      cls: "c-safe"     },
  ].forEach(({ key, cls }) => {
    const pct = Math.max(3, (bins[key] / max) * 100);
    const row = document.createElement("div");
    row.className = "rbar-row";
    row.innerHTML = `
      <span><span class="risk-badge ${riskCls(key)}">${key.toUpperCase()}</span></span>
      <div class="rbar-track"><div class="rbar-fill ${cls}" style="width:0%"></div></div>
      <span class="rbar-count">${fmtNum(bins[key])}</span>
    `;
    riskBarsEl.appendChild(row);
    requestAnimationFrame(() =>
      requestAnimationFrame(() => {
        row.querySelector(".rbar-fill").style.width = pct + "%";
      })
    );
  });
  riskBarsEl.style.display = "block";
  riskEmpty.style.display = "none";
}

// ── State chart ───────────────────────────────────────────────────────────────
function renderStateChart(rows) {
  stateChartEl.innerHTML = "";
  if (!rows.length) {
    stateChartEl.innerHTML = `<div class="empty-msg"><p>No data loaded yet</p></div>`;
    return;
  }
  const byState = new Map();
  rows.forEach(r => {
    const s = r.state || "Unknown";
    if (!byState.has(s)) byState.set(s, { count: 0, total: 0, hc: 0 });
    const e = byState.get(s);
    e.count++;
    e.total += Number(r.final_fraud_score_out_of_100 || 0);
    if (r.risk_level === "High" || r.risk_level === "Critical") e.hc++;
  });
  [...byState.entries()]
    .map(([state, d]) => ({ state, avg: d.total / d.count, count: d.count, hc: d.hc }))
    .sort((a, b) => b.avg - a.avg)
    .forEach(item => {
      const w   = Math.max(4, Math.min(100, item.avg));
      const cls = stateBarCls(item.avg);
      const row = document.createElement("div");
      row.className = "srow";
      row.innerHTML = `
        <span class="srow-name" title="${item.state}">${item.state}</span>
        <div class="srow-track"><div class="srow-fill ${cls}" style="width:0%"></div></div>
        <span class="srow-meta">Avg ${item.avg.toFixed(1)} · ${fmtNum(item.count)} cases · ${fmtNum(item.hc)} H/C</span>
      `;
      stateChartEl.appendChild(row);
      requestAnimationFrame(() =>
        requestAnimationFrame(() => {
          row.querySelector(".srow-fill").style.width = w + "%";
        })
      );
    });
}

// ── Table ─────────────────────────────────────────────────────────────────────
function renderTable(rows) {
  tableBody.innerHTML = "";
  recCount.textContent = `${fmtNum(rows.length)} record${rows.length !== 1 ? "s" : ""}`;
  tblEmpty.style.display = rows.length ? "none" : "flex";
  rows.forEach(row => {
    const anomalies = Array.isArray(row.triggered_anomalies)
      ? row.triggered_anomalies.join(", ") : "";
    const rl    = row.risk_level || "Low";
    const score = row.final_fraud_score_out_of_100 ?? "";
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td class="mono" style="font-size:10.5px;color:var(--c-text-sec)">${row.beneficiary_id ?? "—"}</td>
      <td style="font-weight:600">${row.full_name ?? "—"}</td>
      <td>${row.state ?? "—"}</td>
      <td>${row.district ?? "—"}</td>
      <td><span class="risk-badge ${riskCls(rl)}">${rl.toUpperCase()}</span></td>
      <td><span class="score-cell ${scoreCls(score)}">${typeof score === "number" ? score.toFixed(1) : score}</span></td>
      <td style="font-size:11px;color:var(--c-text-sec);max-width:200px;word-break:break-word">${anomalies}</td>
    `;
    tableBody.appendChild(tr);
  });
}

// ── Search ────────────────────────────────────────────────────────────────────
function applySearch() {
  const field = searchField.value;
  const q     = searchInput.value.toLowerCase().trim();
  const filtered = q
    ? allResults.filter(row =>
        field === "all"
          ? Object.values(row).some(v => toText(v).includes(q))
          : toText(row[field]).includes(q)
      )
    : allResults;
  renderTable(filtered);
}
searchInput.addEventListener("input", applySearch);
searchField.addEventListener("change", applySearch);

// ── Refresh all ────────────────────────────────────────────────────────────────
async function refreshAll() {
  try {
    const rows = await getFraudResults();
    allResults = rows;
    applySearch();
    renderKPIs(rows);
    renderStateChart(rows);
    renderRiskBars(rows);
    renderAnomalyBreakdown(rows);
  } catch (err) {
    toast(`Failed to load results: ${err.message}`, "err");
  }
}

// ── Upload ────────────────────────────────────────────────────────────────────
uploadBtn.addEventListener("click", async () => {
  const mnrega  = document.getElementById("fi-mnrega").files[0];
  const pmkisan = document.getElementById("fi-pmkisan").files[0];
  const pds     = document.getElementById("fi-pds").files[0];
  const death   = document.getElementById("fi-death").files[0];
  const config  = document.getElementById("fi-config").files[0] ?? null;

  if (!mnrega || !pmkisan || !pds || !death) {
    toast("Please select all required files before uploading.", "err");
    return;
  }

  uploadBtn.disabled = true;
  setStatus(uploadStatus, "Uploading files…");
  try {
    const res = await uploadData(mnrega, pmkisan, pds, death, config);
    setStatus(
      uploadStatus,
      `✓ Upload success — ${fmtNum(res.beneficiary_rows)} beneficiaries, ${fmtNum(res.death_rows)} death records`,
      "ok"
    );
    uploadPre.textContent = JSON.stringify(res, null, 2);
    uploadResp.style.display = "block";
    toast("Files uploaded successfully", "ok");
    await pollUploadStatus();
  } catch (err) {
    setStatus(uploadStatus, err.message, "err");
    toast(err.message, "err");
  } finally {
    uploadBtn.disabled = false;
  }
});

// ── Run detection ──────────────────────────────────────────────────────────────
runBtn.addEventListener("click", async () => {
  runBtn.disabled = true;
  showSpinner("Running Satya Netra detection pipeline…");
  setStatus(runStatus, "Processing beneficiary records…");
  try {
    const res = await runDetection();
    const count = fmtNum(res.beneficiary_count ?? 0);
    setStatus(runStatus, `✓ ${res.message} — ${count} records scored`, "ok");
    toast(`Detection complete — ${count} records processed`, "ok");
    await refreshAll();
    selectTab("tab-dashboard");
  } catch (err) {
    setStatus(runStatus, err.message, "err");
    toast(err.message, "err");
  } finally {
    runBtn.disabled = false;
    hideSpinner();
  }
});

// ── Load records button ────────────────────────────────────────────────────────
btnLoadRecs.addEventListener("click", async () => {
  btnLoadRecs.disabled = true;
  try {
    await refreshAll();
    toast("Records refreshed", "ok");
  } catch (err) {
    toast(err.message, "err");
  } finally {
    btnLoadRecs.disabled = false;
  }
});

// ── Anomaly summary button ─────────────────────────────────────────────────────
btnRefreshSum.addEventListener("click", async () => {
  btnRefreshSum.disabled = true;
  try {
    const data = await getAnomalySummary();
    renderAnomalyBreakdown(allResults);
    const rawSummary = {
      identity_variation_pairs: data.identity_variation_pairs,
      payment_after_death_cases: data.payment_after_death_cases,
      age_impossibility_cases: data.age_impossibility_cases,
      bank_mobile_clusters: data.bank_mobile_clusters,
    };
    summaryBox.textContent = JSON.stringify(rawSummary, null, 2);
    summaryBox.style.display = "block";
    toast("Anomaly summary refreshed", "info");
  } catch (err) {
    toast(err.message, "err");
  } finally {
    btnRefreshSum.disabled = false;
  }
});

// ── Poll upload status ─────────────────────────────────────────────────────────
async function pollUploadStatus() {
  try {
    const data = await getUploadStatus();
    uploadStatusPre.textContent = JSON.stringify(data, null, 2);
  } catch {
    uploadStatusPre.textContent = "Backend not reachable. Start with:\nuvicorn app.api:app --reload --port 8001";
  }
}

// ── Init ───────────────────────────────────────────────────────────────────────
pollUploadStatus();
