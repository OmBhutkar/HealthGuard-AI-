(() => {
  const { $, $$, api, icon, esc, avatar, riskBadge, ago, num, emptyState, toast, busy, debounce } = HG;
  const state = { q: "", risk: "", sort: HG.qs("sort") || "name", page: 1, size: 15 };
  $("#sort").value = state.sort;
  let ctrl = null;

  async function load() {
    $("#rows").innerHTML = Array.from({ length: 6 }, () => `<tr><td colspan="7"><div class="skeleton" style="height:34px"></div></td></tr>`).join("");
    ctrl?.abort(); ctrl = new AbortController();
    const p = new URLSearchParams({ q: state.q, risk: state.risk, sort: state.sort, page: state.page, size: state.size });
    let r;
    try { r = await api("/api/patients?" + p, { signal: ctrl.signal }); } catch (e) { if (e.name !== "AbortError") toast(e.message, "error"); return; }
    $("#mode").innerHTML = state.q ? (r.search_mode === "keyword" ? "" : `<span class="badge badge-accent plain">${icon("sparkles", 12)} AI ${r.search_mode}</span>`) : "";
    $("#count").textContent = r.total ? `Showing ${(r.page - 1) * r.size + 1}–${Math.min(r.page * r.size, r.total)} of ${r.total.toLocaleString()} patients` : "";
    if (!r.items.length) {
      const cols = IS_ADMIN ? 7 : 6;
      $("#rows").innerHTML = `<tr><td colspan="${cols}">${state.q || state.risk
        ? emptyState("search", "No matching patients", "Try a different search or clear the filters.")
        : emptyState("users", "No patients yet", "Add your first patient or import a spreadsheet to get started.", `<button class="btn btn-primary btn-sm" onclick="document.getElementById('add-btn').click()">${icon("user-plus", 15)} Add patient</button>`)}</td></tr>`;
      $("#pages").innerHTML = ""; return;
    }
    $("#rows").innerHTML = r.items.map((p) => `
      <tr class="clickable" data-id="${esc(p.patient_id)}">
        <td><div class="person">${avatar(p.full_name)}<div><div class="nm">${esc(p.full_name)}</div><div class="sb">${esc([p.age ? p.age + " yrs" : "", p.gender, p.patient_id].filter(Boolean).join(" · "))}</div></div></div></td>
        <td style="max-width:260px">${(p.conditions || "").split(",").filter((c) => c.trim()).slice(0, 3).map((c) => `<span class="tag">${esc(c.trim())}</span>`).join("") || '<span class="muted">—</span>'}</td>
        <td>${p.health_score === null ? '<span class="muted">—</span>' : `<div class="row" style="gap:10px"><div class="progress" style="width:70px"><i style="width:${p.health_score}%;background:${HG.scoreColor(p.health_score)}"></i></div><b>${num(p.health_score)}</b></div>`}</td>
        <td>${riskBadge(p.last_risk_label)}</td>
        <td class="nowrap muted">${p.last_log_at ? ago(p.last_log_at) : "Never"}</td>
        ${IS_ADMIN ? `<td class="small">${esc(p.caregiver_name || p.caregiver_id)}</td>` : ""}
        <td class="right nowrap">
          <a class="btn btn-ghost btn-sm btn-icon" title="Log vitals" href="/monitoring?patient=${encodeURIComponent(p.patient_id)}" onclick="event.stopPropagation()">${icon("activity", 16)}</a>
          <button class="btn btn-ghost btn-sm btn-icon" title="Edit" data-edit="${esc(p.patient_id)}">${icon("edit", 16)}</button>
          <button class="btn btn-ghost btn-sm btn-icon" title="Delete" data-del="${esc(p.patient_id)}" data-name="${esc(p.full_name)}">${icon("trash", 16)}</button>
        </td>
      </tr>`).join("");
    const pages = Math.ceil(r.total / r.size), cur = r.page;
    const nums = [...new Set([1, cur - 1, cur, cur + 1, pages])].filter((n) => n >= 1 && n <= pages).sort((a, b) => a - b);
    let html = `<button class="btn btn-sm btn-icon" ${cur === 1 ? "disabled" : ""} data-page="${cur - 1}">${icon("chevron-left", 16)}</button>`, last = 0;
    nums.forEach((n) => { if (n - last > 1) html += `<span class="muted" style="padding:6px">…</span>`; html += `<button class="btn btn-sm ${n === cur ? "btn-primary" : ""}" data-page="${n}">${n}</button>`; last = n; });
    html += `<button class="btn btn-sm btn-icon" ${cur === pages ? "disabled" : ""} data-page="${cur + 1}">${icon("chevron-right", 16)}</button>`;
    $("#pages").innerHTML = pages > 1 ? html : "";
  }

  $("#q").addEventListener("input", debounce((e) => { state.q = e.target.value; state.page = 1; load(); }, 300));
  $$("#risk-filter [data-risk]").forEach((b) => b.addEventListener("click", () => {
    $$("#risk-filter .tab").forEach((x) => x.classList.toggle("active", x === b)); state.risk = b.dataset.risk; state.page = 1; load();
  }));
  $("#sort").addEventListener("change", (e) => { state.sort = e.target.value; state.page = 1; load(); });
  $("#pages").addEventListener("click", (e) => { const b = e.target.closest("[data-page]"); if (b && !b.disabled) { state.page = +b.dataset.page; load(); scrollTo({ top: 0, behavior: "smooth" }); } });

  $("#rows").addEventListener("click", async (e) => {
    const edit = e.target.closest("[data-edit]"), del = e.target.closest("[data-del]");
    if (edit) { e.stopPropagation(); openForm(await api("/api/patients/" + encodeURIComponent(edit.dataset.edit))); return; }
    if (del) {
      e.stopPropagation();
      const ok = await HG.confirmDialog({ title: `Delete ${del.dataset.name}?`, message: "This permanently removes the patient and all their readings, care plans and interventions.", confirm: "Delete patient", danger: true, iconName: "trash" });
      if (!ok) return;
      try { await api("/api/patients/" + encodeURIComponent(del.dataset.del), { method: "DELETE" }); toast(`${del.dataset.name} was removed.`); HG.patientOptions(true); load(); } catch (err) { toast(err.message, "error"); }
      return;
    }
    const row = e.target.closest("tr[data-id]"); if (row) location.href = "/patients/" + encodeURIComponent(row.dataset.id);
  });

  // ── Add / edit form ──────────────────────────────────────────────────────
  let editing = null;
  const form = $("#patient-form");
  async function caregiverOptions(sel, selected) {
    if (!sel) return;
    const cgs = await api("/api/patients/caregivers");
    sel.innerHTML = `<option value="ADMIN">Administrator (unassigned)</option>` + cgs.map((c) => `<option value="${esc(c.id)}">${esc(c.name)}</option>`).join("");
    if (selected) sel.value = selected;
  }
  function openForm(p = null) {
    editing = p; form.reset(); $$(".invalid", form).forEach((x) => x.classList.remove("invalid"));
    $("#pm-title").textContent = p ? `Edit ${p.full_name}` : "Add patient";
    if (p) Object.entries(p).forEach(([k, v]) => { if (form.elements[k] && v !== null) form.elements[k].value = v; });
    caregiverOptions($("#cg-select"), p?.caregiver_id);
    HG.openModal("patient-modal"); setTimeout(() => form.elements.full_name.focus(), 50);
  }
  $("#add-btn").addEventListener("click", () => openForm());
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const data = HG.formData(form);
    const bad = ["full_name", "age"].filter((k) => !String(data[k] || "").trim());
    $$(".invalid", form).forEach((x) => x.classList.remove("invalid"));
    if (bad.length) { bad.forEach((k) => form.elements[k].classList.add("invalid")); toast("Name and age are required.", "warn"); return; }
    data.age = +data.age;
    busy(form.querySelector("[type=submit]"), async () => {
      try {
        const saved = await api(editing ? "/api/patients/" + encodeURIComponent(editing.patient_id) : "/api/patients", { method: editing ? "PUT" : "POST", body: data });
        HG.closeModal("patient-modal"); HG.patientOptions(true);
        if (editing) { toast(`${saved.full_name}'s details were updated.`); load(); }
        else { HG.flashNext(`${saved.full_name} was added. Log their first vitals below.`, "success", "Patient added"); location.href = "/monitoring?patient=" + encodeURIComponent(saved.patient_id); }
      } catch (err) { toast(err.message, "error"); }
    });
  });
  if (HG.qs("new")) openForm();

  // ── Import ───────────────────────────────────────────────────────────────
  let file = null, prev = null;
  const drop = $("#drop"), input = $("#file");
  const step = (n) => {
    $$("#import-modal .step").forEach((el) => { const k = +el.dataset.step; el.classList.toggle("on", k === n); el.classList.toggle("done", k < n); });
    ["#imp-s1", "#imp-s2", "#imp-s3"].forEach((sel, i) => $(sel).classList.toggle("hidden", i + 1 !== n));
    $("#do-import").classList.toggle("hidden", n !== 2);
    $("#imp-cancel").textContent = n === 3 ? "Close" : "Cancel";
  };
  const resetImport = () => { file = null; prev = null; input.value = ""; step(1); };
  $("#import-modal").addEventListener("close", resetImport);
  ["dragover", "dragenter"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("over"); }));
  ["dragleave", "drop"].forEach((ev) => drop.addEventListener(ev, () => drop.classList.remove("over")));
  drop.addEventListener("drop", (e) => { e.preventDefault(); if (e.dataTransfer.files[0]) pick(e.dataTransfer.files[0]); });
  input.addEventListener("change", () => input.files[0] && pick(input.files[0]));
  $("#imp-change").addEventListener("click", resetImport);
  $("#imp-sheet").addEventListener("change", (e) => pick(file, e.target.value));

  async function pick(f, sheet = "") {
    file = f;
    drop.innerHTML = `<span class="art">${icon("refresh", 24, "spin")}</span><span class="bold">Reading ${esc(f.name)}…</span><span class="small muted">Detecting header row and columns${$("#use-ai").checked ? " · asking AI about unusual headers" : ""}</span>`;
    const fd = new FormData(); fd.append("file", f); fd.append("sheet", sheet); fd.append("use_ai", $("#use-ai").checked);
    try { prev = await api("/api/patients/import/preview", { method: "POST", form: fd }); renderMapping(); step(2); if (IS_ADMIN) caregiverOptions($("#imp-cg")); }
    catch (e) { toast(e.message, "error", "Couldn't read file"); }
    finally { drop.innerHTML = `<input type="file" id="file" accept=".xlsx,.xls,.xlsm,.csv,.tsv,.txt" hidden><span class="art">${icon("file-text", 26)}</span><span class="bold">Drop a spreadsheet here or click to browse</span><span class="small muted">Excel (.xlsx, .xls) or CSV/TSV · up to 15 MB · any column names</span>`;
      const ni = $("#file"); ni.addEventListener("change", () => ni.files[0] && pick(ni.files[0])); }
  }

  function currentMapping() {
    const m = {}; $$("#import-modal [data-field]").forEach((s) => { if (s.value) m[s.dataset.field] = s.value; }); return m;
  }
  function renderMapping() {
    const p = prev;
    $("#imp-name").textContent = file.name;
    $("#imp-meta").textContent = `${p.rows.toLocaleString()} rows · sheet “${p.sheet}” · header found on row ${p.header_row} · ${p.columns.length} columns`;
    $("#imp-sheet").classList.toggle("hidden", p.sheets.length < 2);
    $("#imp-sheet").innerHTML = p.sheets.map((s) => `<option ${s === p.sheet ? "selected" : ""}>${esc(s)}</option>`).join("");
    const opts = (sel) => `<option value="">— not in file —</option>` + p.columns.map((c) => `<option ${c === sel ? "selected" : ""}>${esc(c)}</option>`).join("");
    const row = (f) => `<div class="map-row ${p.mapping[f] ? "set" : ""}"><label>${esc(p.fields[f].label)} ${p.ai_fields.includes(f) ? '<span class="ai-dot">AI</span>' : ""}</label><select class="select" data-field="${f}">${opts(p.mapping[f])}</select></div>`;
    const fields = Object.keys(p.fields);
    $("#map-patient").innerHTML = fields.filter((f) => p.fields[f].group === "patient").map(row).join("");
    $("#map-vitals").innerHTML = fields.filter((f) => p.fields[f].group === "vitals").map(row).join("");
    $$("#import-modal [data-field]").forEach((s) => s.addEventListener("change", () => { s.closest(".map-row").classList.toggle("set", !!s.value); validate(); localPreview(); }));
    validate(); localPreview();
  }
  function validate() {
    const m = currentMapping(), ok = m.full_name || m.first_name || m.last_name;
    const n = Object.keys(m).length, unmapped = prev.columns.filter((c) => !Object.values(m).includes(c));
    $("#imp-unmapped").textContent = unmapped.length ? `Ignored columns: ${unmapped.slice(0, 6).join(", ")}${unmapped.length > 6 ? "…" : ""}` : "All columns are used";
    $("#imp-alert").innerHTML = ok
      ? `<div class="alert alert-low">${icon("check-circle", 17)}<div><b>${n} columns matched.</b> ${prev.ai_fields.length ? `AI mapped ${prev.ai_fields.length} of them (marked AI). ` : ""}Check the matches below, then import.</div></div>`
      : `<div class="alert alert-high">${icon("alert-triangle", 17)}<div><b>No name column found.</b> Choose which column holds the patient name (or first/last name).</div></div>`;
    $("#do-import").disabled = !ok;
    $("#do-import span").textContent = `Import ${prev.rows.toLocaleString()} rows`;
  }
  function localPreview() {
    const m = currentMapping(), g = (r, f) => (m[f] ? (r[m[f]] || "") : "");
    $("#imp-preview").innerHTML = prev.sample.map((r) => {
      const name = g(r, "full_name") || [g(r, "first_name"), g(r, "last_name")].filter(Boolean).join(" ");
      const vit = ["heart_rate", "blood_pressure", "blood_pressure_sys", "temperature", "oxygen_saturation", "glucose_level", "weight"].filter((f) => g(r, f)).map((f) => `${prev.fields[f].label.split(" (")[0]} ${g(r, f)}`);
      return `<tr><td class="bold">${esc(name) || '<span class="badge badge-high plain">no name</span>'}</td><td>${esc(g(r, "age") || (g(r, "dob") ? "from DOB" : ""))}</td><td>${esc(g(r, "gender"))}</td><td class="nowrap">${esc(g(r, "contact"))}</td>
        <td class="small">${esc([g(r, "address"), g(r, "city"), g(r, "state")].filter(Boolean).join(", "))}</td><td class="small">${esc(g(r, "conditions"))}</td><td class="tiny muted">${esc(vit.join(" · ")) || "—"}</td></tr>`;
    }).join("");
  }
  $("#do-import").addEventListener("click", (e) => busy(e.currentTarget, async () => {
    const fd = new FormData(); fd.append("file", file); fd.append("sheet", prev.sheet); fd.append("mapping", JSON.stringify(currentMapping()));
    if (IS_ADMIN) fd.append("caregiver_id", $("#imp-cg").value);
    try {
      const r = await api("/api/patients/import", { method: "POST", form: fd });
      HG.patientOptions(true); load();
      $("#imp-s3").innerHTML = `<div class="empty" style="padding:10px 0 20px"><div class="art">${icon(r.imported || r.readings ? "check-circle" : "info", 30)}</div><h4>${r.imported || r.readings || r.updated ? "Import complete" : "Nothing new to import"}</h4><p>${esc(file.name)} · sheet “${esc(r.sheet)}”</p></div>
        <div class="result-grid"><div><strong style="color:var(--low)">${r.imported}</strong><span class="small muted">new patients</span></div><div><strong style="color:var(--info)">${r.updated}</strong><span class="small muted">patients updated</span></div>
        <div><strong style="color:var(--accent)">${r.readings}</strong><span class="small muted">readings added</span></div><div><strong style="color:var(--mod)">${r.skipped}</strong><span class="small muted">duplicates skipped</span></div></div>
        ${r.error_count ? `<div class="alert alert-mod mt">${icon("alert-triangle", 17)}<div><b>${r.error_count} row(s) skipped:</b><br>${r.errors.slice(0, 8).map(esc).join("<br>")}</div></div>` : ""}`;
      step(3);
      toast(`${r.imported} new · ${r.updated} updated · ${r.readings} readings`, "success", "Import finished");
    } catch (err) { toast(err.message, "error", "Import failed"); }
  }));

  load();
})();
