(() => {
  const { $, api, icon, esc, avatar, riskBadge, statusBadge, ago, md, chart, gradient, axes, countUp, num, emptyState, skeletonRows } = HG;

  const h = new Date().getHours();
  $("#greet").textContent = `${h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening"}, ${HG_USER.full_name.split(" ")[0]}`;
  $("#today").textContent = new Date().toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });

  ["#attention", "#recent", "#interventions"].forEach((s) => ($(s).innerHTML = skeletonRows(4, 46)));
  $("#briefing").innerHTML = skeletonRows(3, 16);

  async function load() {
    let d;
    try { d = await api("/api/dashboard"); } catch (e) { HG.toast(e.message, "error"); return; }
    const s = d.stats;
    document.querySelectorAll("[data-stat]").forEach((el) => countUp(el, s[el.dataset.stat]));
    const hint = (k, html) => { const el = document.querySelector(`[data-hint="${k}"]`); if (el) el.innerHTML = html; };
    hint("patients", `${num(s.monitored)} monitored`);
    hint("high_risk_patients", s.high_risk_patients ? `<span class="badge badge-high">Review now</span>` : `<span class="badge badge-low">All clear</span>`);
    hint("open_interventions", `${num(s.interventions)} total`);
    hint("anomalies", "Isolation Forest");
    countUp($("#h-monitored"), s.monitored); countUp($("#h-week"), s.logs_week);
    $("#h-score").textContent = s.avg_health_score === null ? "—" : num(s.avg_health_score, 0);

    // Attention list
    $("#attention").innerHTML = d.attention.length ? d.attention.map((p) => `
      <a class="list-item" href="/patients/${encodeURIComponent(p.patient_id)}">${avatar(p.full_name)}
        <div class="grow"><div class="t">${esc(p.full_name)}</div><div class="s">${esc(p.conditions || "No conditions listed")} · ${ago(p.last_log_at)}</div></div>
        <div class="right">${riskBadge(p.last_risk_label)}<div class="tiny muted mt-s">${num(p.last_risk_score, 1)}/100</div></div></a>`).join("")
      : emptyState("check-circle", "Everyone looks stable", "No patients currently have moderate or high-risk readings.");

    // Recent readings
    $("#recent").innerHTML = d.recent_logs.length ? d.recent_logs.map((l) => `
      <a class="list-item" href="/patients/${encodeURIComponent(l.patient_id)}">${avatar(l.patient_name)}
        <div class="grow"><div class="t">${esc(l.patient_name)}</div>
        <div class="s">HR ${num(l.heart_rate)} · BP ${num(l.blood_pressure_sys)}/${num(l.blood_pressure_dia)} · SpO₂ ${num(l.oxygen_saturation)}% · ${num(l.temperature, 1)}°C</div></div>
        <div class="right">${riskBadge(l.risk_label)}<div class="tiny muted mt-s">${ago(l.timestamp)}</div></div></a>`).join("")
      : emptyState("activity", "No readings yet", "Log the first set of vitals to start risk monitoring.", `<a class="btn btn-primary btn-sm" href="/monitoring">${icon("plus", 15)} Log vitals</a>`);

    // Interventions
    $("#interventions").innerHTML = d.recent_interventions.length ? d.recent_interventions.map((i) => `
      <a class="list-item" href="/patients/${encodeURIComponent(i.patient_id)}"><span class="p-ic" style="width:38px;height:38px;border-radius:12px;display:grid;place-items:center;background:var(--mod-soft);color:var(--mod-ink)">${icon("zap", 17)}</span>
        <div class="grow"><div class="t">${esc(i.patient_name)}</div><div class="s">${esc(i.trigger)}</div></div>
        <div class="right">${statusBadge(i.status)}<div class="tiny muted mt-s">${ago(i.timestamp)}</div></div></a>`).join("")
      : emptyState("zap", "No interventions", "When a reading is high-risk, trigger an AI intervention from Monitoring.");

    // Risk distribution doughnut
    const dist = d.risk_distribution, total = Object.values(dist).reduce((a, b) => a + b, 0);
    const cols = ["#10b981", "#f59e0b", "#ef4444"];
    if (total) {
      chart($("#c-dist"), { type: "doughnut", data: { labels: Object.keys(dist), datasets: [{ data: Object.values(dist), backgroundColor: cols, borderWidth: 0, hoverOffset: 8, borderRadius: 6, spacing: 3 }] },
        options: { maintainAspectRatio: false, cutout: "72%", plugins: { legend: { display: false } } },
        plugins: [{ id: "center", afterDraw(c) { const { ctx, chartArea: a } = c; ctx.save(); ctx.textAlign = "center"; ctx.fillStyle = HG.css("--text"); ctx.font = "800 26px 'Plus Jakarta Sans'"; ctx.fillText(total, (a.left + a.right) / 2, (a.top + a.bottom) / 2 + 4); ctx.font = "500 12px Inter"; ctx.fillStyle = HG.css("--muted"); ctx.fillText("readings", (a.left + a.right) / 2, (a.top + a.bottom) / 2 + 22); ctx.restore(); } }] });
      $("#dist-legend").innerHTML = Object.entries(dist).map(([k, v], i) => `<span><i style="background:${cols[i]}"></i>${k.replace(" Risk", "")} · ${v}</span>`).join("");
    } else $("#c-dist").parentElement.innerHTML = emptyState("target", "No data yet", "Risk levels appear once readings are logged.");

    // Trend
    if (d.risk_trend.length) {
      const ctx = $("#c-trend").getContext("2d");
      chart($("#c-trend"), { type: "line", data: { labels: d.risk_trend.map((r) => HG.date(r.date, { day: "numeric", month: "short" })), datasets: [
        { label: "Average risk", data: d.risk_trend.map((r) => r.avg), borderColor: "#14b8a6", backgroundColor: gradient(ctx, "#14b8a6"), fill: true, tension: .4, spanGaps: true, pointRadius: 3, pointBackgroundColor: "#14b8a6", borderWidth: 2.5 },
        { label: "Peak risk", data: d.risk_trend.map((r) => r.max), borderColor: "#6366f1", borderDash: [5, 5], tension: .4, spanGaps: true, pointRadius: 0, borderWidth: 2 }] },
        options: { maintainAspectRatio: false, interaction: { mode: "index", intersect: false }, scales: axes({ min: 0, max: 100 }), plugins: { legend: { position: "top", align: "end" } } } });
    } else $("#trend-box").innerHTML = emptyState("activity", "No trend yet", "Trends build up as you log readings over several days.");

    // Comparison
    if (d.comparison.length) {
      $("#cmp-box").style.height = Math.max(160, d.comparison.length * 34 + 40) + "px";
      chart($("#c-cmp"), { type: "bar", data: { labels: d.comparison.map((c) => c.name), datasets: [{ data: d.comparison.map((c) => c.health_score), backgroundColor: d.comparison.map((c) => HG.scoreColor(c.health_score) + "cc"), borderRadius: 8, barThickness: 18 }] },
        options: { indexAxis: "y", maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { x: { min: 0, max: 100, grid: { color: HG.css("--border") } }, y: { grid: { display: false } } },
          onClick: (_, el) => { if (el[0]) location.href = "/patients/" + encodeURIComponent(d.comparison[el[0].index].patient_id); } } });
    } else $("#cmp-box").innerHTML = emptyState("bar-chart", "No scores yet", "Health scores are computed from logged readings.");
  }

  async function briefing(refresh = false) {
    if (!HG_AI) { $("#briefing").innerHTML = `<div class="alert alert-info">${icon("info", 17)}<div>Add <b>GROQ_API_KEY</b> to your .env file to enable the AI briefing.</div></div>`; return; }
    $("#briefing").innerHTML = `<div class="row muted small"><span class="typing"><i></i><i></i><i></i></span> Preparing your briefing…</div>`;
    try { const r = await api("/api/ai/briefing" + (refresh ? "?refresh=1" : "")); $("#briefing").innerHTML = md(r.text); }
    catch (e) { $("#briefing").innerHTML = `<div class="alert alert-mod">${icon("alert-triangle", 17)}<div>${esc(e.message)}</div></div>`; }
  }
  $("#brief-refresh").addEventListener("click", (e) => HG.busy(e.currentTarget, () => briefing(true)));

  load().then(() => briefing());
})();
