(() => {
  const { $, api, icon, esc, dateTime, riskBadge, emptyState, toast, busy } = HG;
  const PLAN = [["diagnosis", "Clinical assessment", "stethoscope", "tone-indigo"], ["goals", "Care goals", "target", "tone-teal"], ["medications", "Medications", "pill", "tone-rose"],
    ["diet", "Diet & nutrition", "droplet", "tone-green"], ["exercise", "Activity", "activity", "tone-cyan"], ["monitoring", "Monitoring", "heart-pulse", "tone-amber"],
    ["follow_up", "Follow-up", "calendar", "tone-indigo"], ["ai_notes", "Additional notes", "sparkles", "tone-teal"]];
  const form = $("#vform");
  let plans = [];

  const planHtml = (p, sources = []) => `<div class="card card-pad" style="animation:fadeUp .4s var(--ease)">
    <div class="row between wrap mb"><div><h3>${esc(p.patient_name || "Care plan")}</h3><div class="small muted">Created ${dateTime(p.created_at)} · ${riskBadge(p.risk_label)} <span class="tiny">score ${p.risk_score ?? "—"}</span></div></div>
      <button class="btn btn-ghost btn-sm" onclick="HG.copy(${esc(JSON.stringify(PLAN.map(([k, t]) => `${t}: ${p[k] || ""}`).join("\n\n")))})">${icon("copy", 15)} Copy</button></div>
    <div class="plan-grid">${PLAN.map(([k, t, ic, tone]) => `<div class="plan-tile ${tone}"><div class="ph"><span class="pi">${icon(ic, 15)}</span>${t}</div><div class="md">${HG.md(p[k] || "—")}</div></div>`).join("")}</div>
    ${sources.length ? `<div class="mt"><div class="label" style="margin-bottom:8px">${icon("book", 15)} Grounded in</div><div class="row wrap" style="gap:6px">${[...new Set(sources.map((s) => s.title))].map((t) => `<span class="badge badge-accent plain">${esc(t)}</span>`).join("")}</div></div>` : ""}
    <p class="tiny muted mt">AI-generated guidance — review with the treating clinician.</p></div>`;

  const picker = HG.patientPicker($("#picker"), { onChange: (p) => p && select(p) });
  picker.ready.then(() => { const w = HG.qs("patient"); if (w) picker.setValue(w); else $("#plan-area").innerHTML = `<div class="card">${emptyState("clipboard", "Choose a patient", "Select a patient to view their current plan or generate a new one.")}</div>`; });

  async function select(p) {
    history.replaceState(null, "", "?patient=" + encodeURIComponent(p.id));
    $("#pdf").href = `/api/reports/patient/${encodeURIComponent(p.id)}.pdf`; $("#pdf").classList.remove("hidden");
    $("#plan-area").innerHTML = `<div class="card card-pad">${HG.skeletonRows(4, 70)}</div>`;
    const [hist, logs] = await Promise.all([api(`/api/care-plans/${encodeURIComponent(p.id)}`), api(`/api/vitals?patient_id=${encodeURIComponent(p.id)}&limit=1`)]);
    plans = hist;
    const l = logs[0];
    if (l) {
      ["heart_rate", "blood_pressure_sys", "blood_pressure_dia", "temperature", "oxygen_saturation", "glucose_level", "weight", "pain_level"].forEach((k) => { if (l[k] !== null) form.querySelector(`[name=${k}]`).value = l[k]; });
      $("#prefill").innerHTML = `${icon("check", 13)} Pre-filled from reading on ${dateTime(l.timestamp)}.`;
    } else $("#prefill").textContent = "No readings yet — enter current vitals below.";
    $("#plan-area").innerHTML = hist[0] ? planHtml({ ...hist[0], patient_name: p.name })
      : `<div class="card">${emptyState("sparkles", "No plan yet", `Generate ${p.name}'s first personalised care plan using the form on the right.`)}</div>`;
    renderHistory(p);
  }
  function renderHistory(p) {
    $("#history").innerHTML = plans.length ? plans.map((x, i) => `<div class="list-item"><span class="p-ic" style="width:34px;height:34px;border-radius:10px;display:grid;place-items:center;background:var(--brand-soft);color:var(--brand-ink)">${icon("clipboard", 15)}</span>
      <div class="grow"><div class="t">${i === 0 ? "Current plan" : "Version " + (plans.length - i)}</div><div class="s">${dateTime(x.created_at)} · ${esc(x.risk_label || "")}</div></div>
      <button class="btn btn-ghost btn-sm" data-view="${i}">View</button><button class="btn btn-ghost btn-sm btn-icon" data-del="${esc(x.plan_id)}">${icon("trash", 14)}</button></div>`).join("")
      : `<p class="muted small">No previous plans.</p>`;
    $("#history").onclick = async (e) => {
      const v = e.target.closest("[data-view]"), d = e.target.closest("[data-del]");
      if (v) { $("#plan-area").innerHTML = planHtml({ ...plans[+v.dataset.view], patient_name: p.name }); scrollTo({ top: 0, behavior: "smooth" }); }
      if (d && await HG.confirmDialog({ title: "Delete this plan version?", confirm: "Delete", danger: true, iconName: "trash" })) {
        try { await api(`/api/care-plans/item/${encodeURIComponent(d.dataset.del)}`, { method: "DELETE" }); toast("Plan deleted."); select(p); } catch (err) { toast(err.message, "error"); }
      }
    };
  }

  $("#gen").addEventListener("click", (e) => {
    if (!picker.value) { toast("Choose a patient first.", "warn"); return; }
    const d = HG.formData(form), body = { patient_id: picker.value, focus: d.focus || "", use_knowledge: $("#use-kb").checked };
    ["heart_rate", "blood_pressure_sys", "blood_pressure_dia", "temperature", "oxygen_saturation", "glucose_level", "pain_level"].forEach((k) => (body[k] = +d[k]));
    if (d.weight) body.weight = +d.weight;
    $("#plan-area").innerHTML = `<div class="ai-box"><span class="ai-label">${icon("sparkles", 14)} Writing care plan</span><div class="row muted small"><span class="typing"><i></i><i></i><i></i></span> Retrieving clinical guidance and personalising the plan…</div>${HG.skeletonRows(3, 60)}</div>`;
    busy(e.currentTarget, async () => {
      try {
        const r = await api("/api/care-plans/generate", { method: "POST", body });
        $("#plan-area").innerHTML = planHtml({ ...r.plan, patient_name: picker.patient.name }, r.sources);
        plans = [r.plan, ...plans]; renderHistory(picker.patient); toast("Care plan generated and saved.");
      } catch (err) { toast(err.message, "error"); select(picker.patient); }
    });
  });
})();
