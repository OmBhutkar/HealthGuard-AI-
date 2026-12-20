(() => {
  const { $, $$, api, icon, esc, avatar, riskBadge, statusBadge, ago, num, dateTime, md, chart, gradient, axes, countUp, emptyState, toast, skeletonRows } = HG;
  const loaded = {};

  const t = HG.tabs($("#atabs"), (name) => { history.replaceState(null, "", "#" + name); open(name); });
  function open(name) { if (loaded[name]) return; loaded[name] = true; ({ population, anomalies, interventions, exports: () => {} })[name]?.(); }

  const none = (box, ic, title, text) => { $(box).innerHTML = emptyState(ic, title, text); };

  async function population() {
    let d;
    try { d = await api("/api/analytics/population"); } catch (e) { toast(e.message, "error"); return; }
    const dist = d.risk_distribution, totalLogs = Object.values(dist).reduce((a, b) => a + b, 0);
    countUp($('[data-pop="patients"]'), d.patients);
    countUp($('[data-pop="logs"]'), d.logs);
    $('[data-pop="high_share"]').textContent = totalLogs ? num((dist["High Risk"] || 0) / totalLogs * 100, 1) + "%" : "—";
    const top = $('[data-pop="top_condition"]'); top.textContent = d.conditions[0]?.name || "—"; top.style.fontSize = "20px";

    if (d.risk_trend.length) {
      const ctx = $("#c-trend").getContext("2d");
      chart($("#c-trend"), { type: "line", data: { labels: d.risk_trend.map((r) => HG.date(r.date, { day: "numeric", month: "short" })),
        datasets: [{ label: "Average risk", data: d.risk_trend.map((r) => r.avg), borderColor: "#14b8a6", backgroundColor: gradient(ctx, "#14b8a6"), fill: true, tension: .4, spanGaps: true, pointRadius: 3, borderWidth: 2.5 },
          { label: "Readings", data: d.risk_trend.map((r) => r.count), type: "bar", yAxisID: "y1", backgroundColor: "rgba(99,102,241,.18)", borderRadius: 6 }] },
        options: { maintainAspectRatio: false, interaction: { mode: "index", intersect: false },
          scales: { ...axes({ min: 0, max: 100 }), y1: { position: "right", grid: { display: false }, border: { display: false }, ticks: { precision: 0 } } },
          plugins: { legend: { position: "top", align: "end" } } } });
    } else none("#b-trend", "activity", "No readings yet", "Trends appear once vitals are logged.");

    if (d.patients) {
      chart($("#c-age"), { type: "bar", data: { labels: Object.keys(d.age_bands), datasets: [{ data: Object.values(d.age_bands), backgroundColor: ["#22d3ee", "#14b8a6", "#6366f1", "#f59e0b", "#ef4444"], borderRadius: 8 }] },
        options: { maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: axes({ ticks: { precision: 0 } }) } });
      const g = Object.entries(d.genders);
      chart($("#c-gender"), { type: "doughnut", data: { labels: g.map((x) => x[0]), datasets: [{ data: g.map((x) => x[1]), backgroundColor: ["#ec4899", "#6366f1", "#14b8a6", "#94a3b8"], borderWidth: 0, spacing: 3, borderRadius: 6 }] },
        options: { maintainAspectRatio: false, cutout: "68%", plugins: { legend: { position: "bottom" } } } });
    } else { none("#b-age", "users", "No patients", "Add patients to see demographics."); none("#b-gender", "users", "No patients", ""); }

    if (totalLogs) chart($("#c-risk"), { type: "doughnut", data: { labels: Object.keys(dist), datasets: [{ data: Object.values(dist), backgroundColor: ["#10b981", "#f59e0b", "#ef4444"], borderWidth: 0, spacing: 3, borderRadius: 6 }] },
      options: { maintainAspectRatio: false, cutout: "68%", plugins: { legend: { position: "bottom" } } } });
    else none("#b-risk", "target", "No data", "Log readings to see risk levels.");

    if (d.conditions.length) {
      $("#b-cond").style.height = Math.max(180, d.conditions.length * 34 + 40) + "px";
      chart($("#c-cond"), { type: "bar", data: { labels: d.conditions.map((c) => c.name), datasets: [{ data: d.conditions.map((c) => c.count), backgroundColor: "rgba(20,184,166,.75)", borderRadius: 8, barThickness: 18 }] },
        options: { indexAxis: "y", maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { x: { grid: { color: HG.css("--border") }, ticks: { precision: 0 } }, y: { grid: { display: false } } } } });
    } else none("#b-cond", "stethoscope", "No conditions recorded", "Conditions listed on patient profiles appear here.");
  }

  async function anomalies() {
    $("#anom-rows").innerHTML = `<tr><td colspan="9">${skeletonRows(4, 34)}</td></tr>`;
    let d;
    try { d = await api("/api/analytics/anomalies"); } catch (e) { toast(e.message, "error"); return; }
    countUp($("#a-analyzed"), d.analyzed); countUp($("#a-count"), d.anomalies.length); $("#a-rate").textContent = num(d.rate, 1) + "%";
    $("#anom-alert").innerHTML = d.enough_data ? "" : `<div class="alert alert-info">${icon("info", 17)}<div>Anomaly detection needs <b>≥ 8 readings</b>. Keep logging vitals and the model will start flagging unusual patterns.</div></div>`;
    $("#anom-rows").innerHTML = d.anomalies.length ? d.anomalies.map((l) => `<tr>
      <td><a class="person" href="/patients/${encodeURIComponent(l.patient_id)}" style="color:inherit">${avatar(l.patient_name)}<div><div class="nm">${esc(l.patient_name)}</div><div class="sb">${esc(l.patient_id)}</div></div></a></td>
      <td class="nowrap">${dateTime(l.timestamp)}</td><td>${num(l.heart_rate)}</td><td class="nowrap">${num(l.blood_pressure_sys)}/${num(l.blood_pressure_dia)}</td>
      <td>${num(l.oxygen_saturation)}%</td><td>${num(l.temperature, 1)}</td><td>${num(l.glucose_level)}</td><td>${riskBadge(l.risk_label)}</td>
      <td style="max-width:280px">${l.triggers.length ? l.triggers.map((t) => `<span class="tag">${esc(t.label)} ${t.direction}</span>`).join("") : '<span class="muted small">Unusual combination</span>'}</td></tr>`).join("")
      : `<tr><td colspan="9">${emptyState("check-circle", "No anomalies detected", "All readings fall within expected patterns.")}</td></tr>`;
  }

  let ivStatus = "";
  async function interventions() {
    $("#iv-list").innerHTML = skeletonRows(3, 120);
    let items;
    try { items = await api("/api/interventions" + (ivStatus ? "?status=" + ivStatus : "")); } catch (e) { toast(e.message, "error"); return; }
    $("#iv-list").innerHTML = items.length ? items.map((i) => `
      <div class="card card-pad hover">
        <div class="row between wrap">
          <a class="row" href="/patients/${encodeURIComponent(i.patient_id)}" style="color:inherit">${avatar(i.patient_name)}<div><div class="bold">${esc(i.patient_name)}</div><div class="tiny muted">${dateTime(i.timestamp)} · ${ago(i.timestamp)}</div></div></a>
          <div class="row">${statusBadge(i.status)}<select class="select" data-iv="${esc(i.intervention_id)}" style="width:auto;height:32px;font-size:13px">${["Pending", "Active", "Resolved"].map((s) => `<option ${s === i.status ? "selected" : ""}>${s}</option>`).join("")}</select></div>
        </div>
        <div class="alert alert-mod mt-s small">${icon("alert-triangle", 15)}<div>${esc(i.trigger)}</div></div>
        <div class="md mt-s">${md(i.recommendation)}</div>
      </div>`).join("")
      : `<div class="card" style="grid-column:1/-1">${emptyState("zap", "No interventions", ivStatus ? `No ${ivStatus.toLowerCase()} interventions.` : "Trigger an AI intervention from Monitoring when a reading needs action.")}</div>`;
  }
  $$("#iv-filter [data-status]").forEach((b) => b.addEventListener("click", () => {
    $$("#iv-filter .tab").forEach((x) => x.classList.toggle("active", x === b)); ivStatus = b.dataset.status; interventions();
  }));
  $("#iv-list").addEventListener("change", async (e) => {
    const s = e.target.closest("[data-iv]"); if (!s) return;
    try { await api("/api/interventions/" + encodeURIComponent(s.dataset.iv), { method: "PATCH", body: { status: s.value } }); toast(`Intervention marked ${s.value}.`); interventions(); }
    catch (err) { toast(err.message, "error"); }
  });

  const start = (location.hash || "").slice(1);
  if (["anomalies", "interventions", "exports"].includes(start)) { t.activate(start, true); open(start); } else open("population");
})();
