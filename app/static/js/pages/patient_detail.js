(() => {
  const { $, api, icon, esc, avatar, riskBadge, statusBadge, ago, num, dateTime, md, chart, gradient, axes, emptyState, toast, busy } = HG;
  let data = null;
  const enc = encodeURIComponent(PID);

  const METRICS = {
    heart_rate: { label: "Heart rate", unit: "bpm", color: "#ef4444", key: "heart_rate" },
    oxygen_saturation: { label: "SpO₂", unit: "%", color: "#06b6d4", key: "oxygen_saturation" },
    temperature: { label: "Temperature", unit: "°C", color: "#f59e0b", key: "temperature", d: 1 },
    glucose_level: { label: "Glucose", unit: "mg/dL", color: "#8b5cf6", key: "glucose_level" },
    weight: { label: "Weight", unit: "kg", color: "#10b981", key: "weight", d: 1 },
    risk_score: { label: "Risk score", unit: "/100", color: "#14b8a6", key: "risk_score", d: 1 },
  };
  const TILE = [["heart_rate", "Heart rate", "bpm", "heart"], ["bp", "Blood pressure", "mmHg", "droplet"], ["oxygen_saturation", "SpO₂", "%", "wind"],
    ["temperature", "Temperature", "°C", "thermometer"], ["glucose_level", "Glucose", "mg/dL", "gauge"], ["pain_level", "Pain", "/10", "zap"]];

  HG.tabs($("#ptabs"));

  async function load() {
    data = await api(`/api/patients/${enc}/overview`);
    const p = data.patient;
    $("#pav").outerHTML = avatar(p.full_name, "xl");
    $("#risk-badge").innerHTML = riskBadge(p.last_risk_label);
    $("#ring").innerHTML = HG.ring(p.health_score, { label: "health score", size: 112 }); HG.animateRings();
    $("#n-logs").textContent = data.logs.length; $("#n-iv").textContent = data.interventions.length;
    renderLatest(); renderTrends(); renderChart(); renderLogs(); renderPlan(); renderInterventions();
  }

  function renderLatest() {
    const l = data.logs[0];
    if (!l) { $("#latest").outerHTML = `<div id="latest">${emptyState("activity", "No readings yet", "Log vitals to see the latest values here.", `<a class="btn btn-primary btn-sm" href="/monitoring?patient=${enc}">${icon("plus", 15)} Log vitals</a>`)}</div>`; return; }
    $("#latest-ts").textContent = ago(l.timestamp);
    const r = data.normal_ranges;
    $("#latest").innerHTML = TILE.map(([k, label, unit, ic]) => {
      const v = k === "bp" ? `${num(l.blood_pressure_sys)}/${num(l.blood_pressure_dia)}` : num(l[k], k === "temperature" ? 1 : 0);
      const out = k === "bp" ? (l.blood_pressure_sys > r.blood_pressure_sys.high || l.blood_pressure_sys < r.blood_pressure_sys.low || l.blood_pressure_dia > r.blood_pressure_dia.high)
        : r[k] && l[k] !== null && (l[k] < r[k].low || l[k] > r[k].high);
      return `<div class="mini-vital" style="${out ? "border-color:color-mix(in srgb,var(--high) 45%,var(--border));background:var(--high-soft)" : ""}"><div class="k">${icon(ic, 14)} ${label}</div><div class="v" style="${out ? "color:var(--high-ink)" : ""}">${v} <small>${unit}</small></div></div>`;
    }).join("");
  }

  function renderTrends() {
    const rows = Object.entries(data.trends).filter(([, t]) => t.n >= 3);
    const names = { heart_rate: "Heart rate", blood_pressure_sys: "Systolic BP", blood_pressure_dia: "Diastolic BP", temperature: "Temperature", oxygen_saturation: "SpO₂", glucose_level: "Glucose", weight: "Weight", risk_score: "Risk score" };
    $("#trends").innerHTML = rows.length ? rows.map(([m, t]) => {
      const bad = (m === "oxygen_saturation" ? t.direction === "decreasing" : t.direction === "increasing") && m !== "weight";
      const cls = t.direction === "stable" ? "trend-flat" : bad ? "trend-up" : "trend-down";
      return `<div class="list-item"><span class="${cls}">${HG.trendIcon(t.direction)}</span><div class="grow"><div class="t">${names[m]}</div><div class="s">${t.direction} · slope ${t.slope}</div></div><b class="${cls}">${t.pct_change > 0 ? "+" : ""}${t.pct_change}%</b></div>`;
    }).join("") : `<p class="muted small">At least 3 readings are needed for trend analysis.</p>`;
  }

  function renderChart() {
    const box = $("#vchart-box");
    const logs = [...data.logs].reverse();
    if (logs.length < 2) { box.innerHTML = emptyState("activity", "Not enough data", "Charts appear after two or more readings."); return; }
    if (!$("#vchart")) box.innerHTML = `<canvas id="vchart"></canvas>`;
    const m = $("#metric").value, labels = logs.map((l) => HG.date(l.timestamp, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }));
    const ctx = $("#vchart").getContext("2d"), r = data.normal_ranges;
    const anomalyPts = (key) => logs.map((l) => l.anomaly ? l[key] : null);
    let datasets, range = null;
    if (m === "blood_pressure") {
      datasets = [
        { label: "Systolic", data: logs.map((l) => l.blood_pressure_sys), borderColor: "#ef4444", backgroundColor: gradient(ctx, "#ef4444"), fill: true, tension: .35, pointRadius: 3, borderWidth: 2.5 },
        { label: "Diastolic", data: logs.map((l) => l.blood_pressure_dia), borderColor: "#6366f1", tension: .35, pointRadius: 3, borderWidth: 2.5 }];
      range = [r.blood_pressure_dia.low, r.blood_pressure_sys.high];
    } else {
      const c = METRICS[m];
      datasets = [{ label: `${c.label} (${c.unit})`, data: logs.map((l) => l[m]), borderColor: c.color, backgroundColor: gradient(ctx, c.color), fill: true, tension: .35, pointRadius: 3, pointBackgroundColor: c.color, borderWidth: 2.5 },
        { label: "Anomaly", data: anomalyPts(m), showLine: false, pointRadius: 7, pointBackgroundColor: "#ef4444", pointBorderColor: "#fff", pointBorderWidth: 2 }];
      if (r[m]) range = [r[m].low, r[m].high];
      if (m === "risk_score") range = [0, 30];
    }
    chart($("#vchart"), { type: "line", data: { labels, datasets },
      options: { maintainAspectRatio: false, interaction: { mode: "index", intersect: false }, scales: axes(), plugins: { legend: { position: "top", align: "end", labels: { filter: (i) => i.text !== "Anomaly" || logs.some((l) => l.anomaly) } } } },
      plugins: [{ id: "band", beforeDatasetsDraw(c) {
        if (!range) return; const { ctx: x, chartArea: a, scales: { y } } = c;
        x.save(); x.fillStyle = "rgba(16,185,129,.09)"; const top = y.getPixelForValue(range[1]), bot = y.getPixelForValue(range[0]);
        x.fillRect(a.left, Math.max(top, a.top), a.right - a.left, Math.min(bot, a.bottom) - Math.max(top, a.top)); x.restore();
      } }] });
  }
  $("#metric").addEventListener("change", renderChart);

  function renderLogs() {
    $("#log-rows").innerHTML = data.logs.length ? data.logs.map((l) => `<tr>
      <td class="nowrap">${dateTime(l.timestamp)} ${l.anomaly ? `<span class="badge badge-high plain" title="ML anomaly">${icon("brain", 12)} anomaly</span>` : ""}</td>
      <td>${num(l.heart_rate)}</td><td class="nowrap">${num(l.blood_pressure_sys)}/${num(l.blood_pressure_dia)}</td><td>${num(l.temperature, 1)}</td><td>${num(l.oxygen_saturation)}%</td>
      <td>${num(l.glucose_level)}</td><td>${num(l.pain_level)}</td><td class="nowrap">${riskBadge(l.risk_label)} <span class="tiny muted">${num(l.risk_score, 1)}</span></td>
      <td class="small muted" style="max-width:220px">${esc(l.notes || "")}</td>
      <td><button class="btn btn-ghost btn-sm btn-icon" data-del-log="${esc(l.log_id)}" title="Delete reading">${icon("trash", 15)}</button></td></tr>`).join("")
      : `<tr><td colspan="10">${emptyState("list", "No readings", "Vital-sign readings will be listed here.")}</td></tr>`;
  }
  $("#log-rows").addEventListener("click", async (e) => {
    const b = e.target.closest("[data-del-log]"); if (!b) return;
    if (!(await HG.confirmDialog({ title: "Delete this reading?", message: "It will be removed from charts, trends and scores.", confirm: "Delete", danger: true, iconName: "trash" }))) return;
    try { await api("/api/vitals/" + encodeURIComponent(b.dataset.delLog), { method: "DELETE" }); toast("Reading deleted."); load(); } catch (err) { toast(err.message, "error"); }
  });

  const PLAN = [["diagnosis", "Clinical assessment", "stethoscope", "tone-indigo"], ["goals", "Care goals", "target", "tone-teal"], ["medications", "Medications", "pill", "tone-rose"],
    ["diet", "Diet & nutrition", "droplet", "tone-green"], ["exercise", "Activity", "activity", "tone-cyan"], ["monitoring", "Monitoring", "heart-pulse", "tone-amber"],
    ["follow_up", "Follow-up", "calendar", "tone-indigo"], ["ai_notes", "Additional notes", "sparkles", "tone-teal"]];
  function renderPlan() {
    const p = data.care_plan;
    $("#plan").innerHTML = p ? `<div class="card card-pad"><div class="row between wrap mb"><div><h3>Current care plan</h3><div class="small muted">Created ${dateTime(p.created_at)} · at ${esc(p.risk_label || "unknown")} · ${data.care_plan_count} version(s)</div></div>
        <a class="btn btn-soft btn-sm" href="/care-plans?patient=${enc}">${icon("refresh", 15)} Regenerate</a></div>
        <div class="plan-grid">${PLAN.map(([k, t, ic, tone]) => `<div class="plan-tile ${tone}"><div class="ph"><span class="pi">${icon(ic, 15)}</span>${t}</div><div class="md">${HG.md(p[k] || "—")}</div></div>`).join("")}</div></div>`
      : `<div class="card">${emptyState("clipboard", "No care plan yet", "Generate a personalised, AI-written plan grounded in clinical guidance.", `<a class="btn btn-primary btn-sm" href="/care-plans?patient=${enc}">${icon("sparkles", 15)} Generate care plan</a>`)}</div>`;
  }

  function renderInterventions() {
    $("#ivs").innerHTML = data.interventions.length ? data.interventions.map((i) => `
      <div class="tl-item" style="--dot:${i.status === "Resolved" ? "var(--low)" : i.status === "Active" ? "var(--info)" : "var(--mod)"}">
        <div class="row between wrap"><div class="row">${statusBadge(i.status)}<span class="small muted">${dateTime(i.timestamp)}</span></div>
          <select class="select" data-iv="${esc(i.intervention_id)}" style="width:auto;height:32px;font-size:13px">${["Pending", "Active", "Resolved"].map((s) => `<option ${s === i.status ? "selected" : ""}>${s}</option>`).join("")}</select></div>
        <div class="small mt-s" style="color:var(--mod-ink)">${esc(i.trigger)}</div>
        <div class="md mt-s">${md(i.recommendation)}</div></div>`).join("")
      : emptyState("zap", "No interventions", "Interventions are created from Monitoring when a reading needs action.");
  }
  $("#ivs").addEventListener("change", async (e) => {
    const s = e.target.closest("[data-iv]"); if (!s) return;
    try { await api("/api/interventions/" + encodeURIComponent(s.dataset.iv), { method: "PATCH", body: { status: s.value } }); toast(`Intervention marked ${s.value}.`); load(); } catch (err) { toast(err.message, "error"); }
  });

  // AI insights
  const typing = `<div class="row muted small"><span class="typing"><i></i><i></i><i></i></span> Thinking…</div>`;
  document.querySelectorAll("[data-ai]").forEach((b) => b.addEventListener("click", () => busy(b, async () => {
    const kind = b.dataset.ai;
    const target = { summary: "#ai-summary", schedule: "#ai-schedule", review: "#ai-review" }[kind];
    $(target).innerHTML = typing;
    try {
      if (kind === "summary") $(target).innerHTML = md((await api(`/api/ai/summary/${enc}`, { method: "POST" })).text);
      else if (kind === "schedule") $(target).innerHTML = md((await api(`/api/ai/medication-schedule/${enc}`, { method: "POST" })).text);
      else $(target).innerHTML = reviewHtml(await api("/api/ai/medication-review", { method: "POST", body: { patient_id: PID, extra_medications: $("#extra-meds").value } }));
    } catch (e) { $(target).innerHTML = `<div class="alert alert-mod">${icon("alert-triangle", 17)}<div>${esc(e.message)}</div></div>`; }
  })));
  function reviewHtml(r) {
    const tone = { safe: "low", caution: "mod", review_needed: "high" }[r.overall];
    const sev = (s) => `<span class="badge badge-${s === "major" ? "high" : s === "moderate" ? "mod" : "low"}">${esc(s)}</span>`;
    const list = (arr) => arr.length ? `<ul>${arr.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : `<p class="muted small">None noted.</p>`;
    return `<div class="alert alert-${tone} mt-s">${icon(r.overall === "safe" ? "check-circle" : "alert-triangle", 17)}<div><b>${esc(r.overall.replace("_", " ").toUpperCase())}</b> — ${esc(r.summary || "")}</div></div>
      <div class="grid g-2 mt">
        <div><h4 class="small bold mb" style="margin-bottom:8px">Interactions</h4>${r.interactions.length ? r.interactions.map((i) => `<div class="source mb" style="margin-bottom:8px;display:block"><div class="row between"><b>${esc(i.drugs)}</b>${sev(i.severity)}</div><div class="small mt-s">${esc(i.detail)}</div><div class="small muted mt-s">${icon("info", 13)} ${esc(i.advice || "")}</div></div>`).join("") : `<p class="muted small">No significant interactions found.</p>`}
          ${r.condition_cautions.length ? `<h4 class="small bold" style="margin:12px 0 8px">Condition cautions</h4>` + r.condition_cautions.map((c) => `<div class="source" style="display:block;margin-bottom:8px"><b>${esc(c.medication)}</b> · ${esc(c.condition)}<div class="small mt-s">${esc(c.detail)}</div></div>`).join("") : ""}</div>
        <div class="md"><h4>What to monitor</h4>${list(r.monitoring)}<h4>Questions for the doctor</h4>${list(r.questions_for_doctor)}</div>
      </div><p class="tiny muted mt">AI-generated — confirm with a pharmacist or physician.</p>`;
  }

  load().catch((e) => toast(e.message, "error"));
})();
