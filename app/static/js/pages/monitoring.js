(() => {
  const { $, $$, api, icon, esc, md, toast, busy, debounce, riskBadge, riskColor } = HG;
  const V = [
    ["heart_rate", "Heart rate", "bpm", "heart", "tone-rose", 72, 1, "60–100"],
    ["blood_pressure_sys", "Systolic BP", "mmHg", "droplet", "tone-rose", 120, 1, "90–120"],
    ["blood_pressure_dia", "Diastolic BP", "mmHg", "droplet", "tone-indigo", 80, 1, "60–80"],
    ["temperature", "Temperature", "°C", "thermometer", "tone-amber", 36.8, 0.1, "36.1–37.2"],
    ["oxygen_saturation", "SpO₂", "%", "wind", "tone-cyan", 98, 1, "95–100"],
    ["glucose_level", "Glucose", "mg/dL", "gauge", "tone-indigo", 100, 1, "70–140"],
    ["weight", "Weight", "kg", "scale", "tone-green", "", 0.1, "optional"],
  ];
  $("#vitals").innerHTML = V.map(([k, n, u, ic, tone, def, step, range]) => `
    <div class="vital ${tone}" data-v="${k}"><div class="v-head"><span class="v-ic">${icon(ic, 17)}</span><div><div class="v-name">${n}</div><div class="v-range">normal ${range}</div></div><span class="v-status"></span></div>
      <div class="v-input"><input type="number" id="${k}" step="${step}" value="${def}" inputmode="decimal" aria-label="${n}"><span class="u">${u}</span></div><div class="v-bar"><i></i></div></div>`).join("");

  // Patient picker
  const picker = HG.patientPicker($("#picker"), { onChange: (p) => p && history.replaceState(null, "", "?patient=" + encodeURIComponent(p.id)) });
  picker.ready.then((items) => {
    const want = HG.qs("patient");
    if (want) picker.setValue(want, false);
    if (!items.length) $("#picker").insertAdjacentHTML("afterend", `<div class="alert alert-info mt-s">${icon("info", 17)}<div>No patients yet. <a href="/patients?new=1">Add your first patient</a> to start logging vitals.</div></div>`);
  });

  const values = () => {
    const o = {}; V.forEach(([k]) => { const v = $("#" + k).value; o[k] = v === "" ? null : +v; });
    o.pain_level = +$("#pain_level").value; return o;
  };
  let userToggled = false, last = null;

  const preview = debounce(async () => {
    const v = values();
    if (V.slice(0, 6).some(([k]) => v[k] === null || isNaN(v[k]))) return;
    try { last = await api("/api/vitals/preview", { method: "POST", body: v }); render(last); } catch (e) { /* invalid ranges are shown on save */ }
  }, 180);

  function render(r) {
    const s = r.risk_score, col = riskColor(r.risk_label);
    $("#g-val").style.strokeDashoffset = 283 * (1 - s / 100); $("#g-val").style.stroke = col;
    $("#g-needle").style.transform = `rotate(${-90 + 180 * s / 100}deg)`;
    $("#g-num").textContent = s.toFixed(1); $("#g-num").style.color = col;
    $("#g-label").innerHTML = riskBadge(r.risk_label);
    $("#triggers").innerHTML = r.triggers.length ? r.triggers.map((t) => `<div class="alert alert-${t.level === "high" ? "high" : t.level === "moderate" ? "mod" : "info"}" style="margin-bottom:8px;padding:10px 12px">${icon(t.direction === "high" ? "trending-up" : "trending-down", 16)}<div class="small">${esc(t.message)}</div></div>`).join("")
      : `<div class="alert alert-low">${icon("check-circle", 17)}<div class="small">All vitals are within the normal range.</div></div>`;
    $$(".vital").forEach((el) => {
      const sev = r.severities[el.dataset.v]; el.classList.remove("s-mod", "s-high");
      const bar = $(".v-bar i", el), st = $(".v-status", el);
      if (sev === undefined) { bar.style.width = "0"; st.innerHTML = ""; return; }
      el.classList.toggle("s-high", sev >= 0.6); el.classList.toggle("s-mod", sev > 0 && sev < 0.6);
      bar.style.width = Math.max(8, sev * 100) + "%"; bar.style.background = sev >= .6 ? "var(--high)" : sev > 0 ? "var(--mod)" : "var(--low)";
      st.innerHTML = sev === 0 ? `<span class="badge badge-low plain">${icon("check", 12)}</span>` : `<span class="badge badge-${sev >= .6 ? "high" : "mod"} plain">${sev >= .6 ? "critical" : "abnormal"}</span>`;
    });
    if (!userToggled) $("#trigger").checked = r.risk_label !== "Low Risk";
  }

  $$("#vitals input").forEach((i) => i.addEventListener("input", preview));
  $("#pain_level").addEventListener("input", (e) => { $("#pain-val").textContent = e.target.value; preview(); });
  $("#trigger").addEventListener("change", () => (userToggled = true));
  preview();

  // Smart entry
  async function extract(text) {
    if (!text.trim()) { toast("Type or record a note first.", "warn"); return; }
    const r = await api("/api/ai/extract-vitals", { method: "POST", body: { text } });
    let n = 0;
    V.forEach(([k]) => { if (r[k] !== null && r[k] !== undefined) { $("#" + k).value = r[k]; const el = $("#" + k).closest(".vital"); el.classList.remove("flash"); void el.offsetWidth; el.classList.add("flash"); n++; } });
    if (r.pain_level !== null) { $("#pain_level").value = r.pain_level; $("#pain-val").textContent = r.pain_level; HG.sliderFill($("#pain_level")); n++; }
    if (r.notes) $("#notes").value = [$("#notes").value, r.notes].filter(Boolean).join(" ");
    preview();
    toast(n ? `Filled ${n} field${n > 1 ? "s" : ""} — please review before saving.` : "No vital signs were found in that note.", n ? "success" : "warn", "Smart entry");
  }
  $("#extract").addEventListener("click", (e) => busy(e.currentTarget, () => extract($("#note-text").value).catch((err) => toast(err.message, "error"))));
  HG.voiceRecorder($("#mic"), (text) => { $("#note-text").value = text; busy($("#extract"), () => extract(text).catch((err) => toast(err.message, "error"))); });

  // Save
  $("#save").addEventListener("click", (e) => {
    if (!picker.value) { toast("Choose a patient first.", "warn"); $("#picker .combo-btn").click(); return; }
    const body = { ...values(), patient_id: picker.value, notes: $("#notes").value, trigger_intervention: $("#trigger").checked };
    busy(e.currentTarget, async () => {
      try { showResult(await api("/api/vitals", { method: "POST", body })); }
      catch (err) { toast(err.message, "error", "Couldn't save reading"); }
    });
  });

  function showResult(r) {
    const l = r.log, p = picker.patient, pid = encodeURIComponent(l.patient_id), key = HG.riskKey(l.risk_label);
    $("#r-bubble").style.cssText = `background:var(--${key}-soft);color:var(--${key}-ink)`;
    $("#r-bubble").innerHTML = icon(key === "high" ? "siren" : "check-circle", 20);
    $("#r-title").textContent = key === "high" ? "High-risk reading saved" : "Reading saved";
    $("#r-sub").innerHTML = `${esc(p?.name || "")} · score ${l.risk_score}/100 · ${esc(l.risk_label)}`;
    let body = key === "high" ? `<div class="alert alert-high">${icon("alert-triangle", 17)}<div><b>Act now.</b> Review the plan below. If the patient is breathless, confused, has chest pain or is unresponsive, call <b>${esc(document.body.dataset.emg || "112")}</b>.</div></div>` : "";
    if (r.ai_error) body += `<div class="alert alert-mod mt-s">${icon("info", 17)}<div class="small">${esc(r.ai_error)}</div></div>`;
    if (r.intervention) body += `<div class="ai-box mt-s"><span class="ai-label">${icon("zap", 14)} Intervention plan · ${esc(r.intervention.status)}</span><div class="md">${md(r.intervention.recommendation)}</div></div>`;
    else body += `<p class="text-2">The reading was added to ${esc(p?.name || "the patient")}'s record and scores were updated.</p>`;
    $("#r-body").innerHTML = body;
    $("#r-foot").innerHTML = `<a class="btn btn-ghost" href="/patients/${pid}">${icon("user", 16)} View profile</a>
      <a class="btn" href="/care-plans?patient=${pid}">${icon("clipboard", 16)} Update care plan</a>
      <button class="btn btn-primary" data-close>${icon("plus", 16)} Log another</button>`;
    HG.prepButtons($("#result-modal")); HG.openModal("result-modal");
    $("#notes").value = ""; $("#note-text").value = ""; userToggled = false;
  }
})();
