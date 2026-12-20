(() => {
  const { $, api, icon, esc, md, toast, busy, emptyState, debounce, ago } = HG;
  const KEY = "hg-chat-" + HG_USER.user_id;
  let history = JSON.parse(sessionStorage.getItem(KEY) || "[]"), sending = false, lastSources = [];
  const tabs = HG.tabs($("#side-tabs"), (t) => t === "kb" && loadKb());
  const tool = HG.qs("tool"); if (tool === "triage" || tool === "kb") tabs.activate(tool);

  const PROMPTS = [
    ["heart-pulse", "How is my patient doing? Summarise their latest vitals and trends."],
    ["droplet", "What should I do if blood sugar drops below 70 mg/dL?"],
    ["siren", "Which warning signs mean I should call emergency services?"],
    ["pill", "Explain the side effects to watch for with their medications."],
    ["activity", "How do I take an accurate blood pressure reading at home?"],
    ["shield-check", "Give me a fall-prevention checklist for an elderly patient."],
  ];

  const picker = HG.patientPicker($("#picker"), { allowNone: true, onChange: (p) => {
    $("#ctx-label").textContent = p ? `Context: ${p.name}` : "General home-care assistant";
    history.length && toast(p ? `HealthBot now has ${p.name}'s record.` : "Patient context cleared.", "info", "Context updated");
    history.length || renderWelcome();
  } });
  picker.ready.then(() => { const w = HG.qs("patient"); if (w) picker.setValue(w); });
  $("#use-kb").addEventListener("change", (e) => { $("#kb-badge").innerHTML = `${icon("book", 12)} RAG ${e.target.checked ? "on" : "off"}`; $("#kb-badge").className = `badge plain ${e.target.checked ? "badge-accent" : ""}`; });

  function renderWelcome() {
    const name = picker.patient?.name;
    $("#log").innerHTML = `<div class="welcome"><div class="orb">${icon("sparkles", 36)}</div><h2>How can I help${name ? ` with ${esc(name.split(" ")[0])}` : ""} today?</h2>
      <p class="muted">I can read your patients' records, explain readings and draft next steps — grounded in clinical home-care guides.</p>
      <div class="prompt-grid">${PROMPTS.map(([ic, p]) => `<div class="prompt-card" data-prompt="${esc(p)}">${icon(ic, 16)}<span>${esc(p)}</span></div>`).join("")}</div></div>`;
  }
  const bubble = (role, html, extra = "") => `<div class="msg ${role}"><div class="who">${role === "user" ? HG.esc(HG.initials(HG_USER.full_name)) : icon("sparkles", 16)}</div><div style="min-width:0"><div class="bubble"><div class="md">${html}</div>${extra}</div></div></div>`;
  function renderHistory() {
    if (!history.length) return renderWelcome();
    $("#log").innerHTML = history.map((m) => m.role === "user" ? bubble("user", esc(m.content).replace(/\n/g, "<br>")) : bubble("bot", md(m.content), srcTags(m.sources))).join("");
    scrollDown();
  }
  const srcTags = (s) => s && s.length ? `<div class="srcs">${s.map((x) => `<span class="tag" title="${esc(x.excerpt || "")}">[${x.n}] ${esc(x.title)}</span>`).join("")}</div>` : "";
  const scrollDown = () => { const l = $("#log"); l.scrollTop = l.scrollHeight; };
  const save = () => sessionStorage.setItem(KEY, JSON.stringify(history.slice(-30)));

  async function send(text) {
    text = (text ?? $("#input").value).trim();
    if (!text || sending) return;
    if (!HG_AI) { toast("Set GROQ_API_KEY in .env to enable the assistant.", "warn"); return; }
    sending = true; $("#send").classList.add("loading"); $("#input").value = ""; autosize();
    if (!history.length) $("#log").innerHTML = "";
    $("#log").insertAdjacentHTML("beforeend", bubble("user", esc(text).replace(/\n/g, "<br>")));
    $("#log").insertAdjacentHTML("beforeend", bubble("bot", `<span class="typing"><i></i><i></i><i></i></span>`));
    const out = $("#log .msg:last-child .md"), wrap = $("#log .msg:last-child .bubble"); scrollDown();
    let answer = "", sources = [];
    // Smooth typewriter. Groq delivers the whole answer in ~1s, so pace the reveal by wall-clock
    // time at a constant speed (never slowing down): ~70 chars/s, faster for long answers so
    // nothing takes more than ~6s to type out.
    let shown = 0, raf = 0, streamDone = false, drained = null, last = 0, rate = 70;
    const drainP = new Promise((r) => (drained = r));
    const nearBottom = () => { const l = $("#log"); return l.scrollHeight - l.scrollTop - l.clientHeight < 140; };
    const partial = (t) => {
      const lines = t.split("\n");
      const isRow = (x) => (x || "").trimStart().startsWith("|");
      if (isRow(lines[lines.length - 1])) lines.pop();                    // row still being typed
      let k = lines.length;                                                  // trailing table block
      while (k > 0 && isRow(lines[k - 1])) k--;
      if (k < lines.length && lines.length - k < 3) lines.length = k;        // hide until header+sep+1 row
      t = lines.join("\n").replace(/(^|\n)#{1,6}\s*$/, "$1");               // lone "#" of an unfinished heading
      if ((t.match(/\*\*/g) || []).length % 2) t += "**";                  // bold still being typed
      return t;
    };
    let lastHtml = "";
    const tick = (now) => {
      const dt = last ? Math.min(64, now - last) : 16; last = now;
      rate = Math.max(rate, answer.length / 6);                            // only ever speeds up
      if (shown < answer.length) {
        shown = Math.min(answer.length, shown + (rate * dt) / 1000);
        const html = md(partial(answer.slice(0, Math.floor(shown))));
        if (html !== lastHtml) {
          const stick = nearBottom();
          out.innerHTML = html; lastHtml = html; out.classList.add("caret");
          if (stick) scrollDown();
        }
      }
      if (streamDone && shown >= answer.length) { raf = 0; drained(); return; }
      raf = requestAnimationFrame(tick);
    };
    try {
      const res = await api("/api/assistant/chat", { method: "POST", raw: true, body: { message: text, history: history.map(({ role, content }) => ({ role, content })), patient_id: picker.value, use_knowledge: $("#use-kb").checked } });
      const reader = res.body.getReader(), dec = new TextDecoder(); let buf = "";
      for (;;) {
        const { value, done } = await reader.read(); if (done) break;
        buf += dec.decode(value, { stream: true });
        let i; while ((i = buf.indexOf("\n")) >= 0) {
          const line = buf.slice(0, i); buf = buf.slice(i + 1); if (!line.trim()) continue;
          const ev = JSON.parse(line);
          if (ev.type === "meta") { sources = ev.sources || []; }
          else if (ev.type === "delta") { answer += ev.text; if (!raf) raf = requestAnimationFrame(tick); }
        }
      }
      streamDone = true;
      if (raf) await drainP;
      out.innerHTML = md(answer); out.classList.remove("caret");
      wrap.insertAdjacentHTML("beforeend", srcTags(sources) + `<div class="tools"><button class="btn btn-ghost btn-sm" data-copy>${icon("copy", 14)} Copy</button><button class="btn btn-ghost btn-sm" data-speak>${icon("volume", 14)} Read aloud</button></div>`);
      history.push({ role: "user", content: text }, { role: "assistant", content: answer, sources }); save();
      showSources(sources); followups(text, answer, wrap);
    } catch (e) {
      if (raf) cancelAnimationFrame(raf); raf = 0; out.classList.remove("caret");
      out.innerHTML = `<div class="alert alert-mod">${icon("alert-triangle", 16)}<div>${esc(e.message)}</div></div>`;
    } finally { sending = false; $("#send").classList.remove("loading"); $("#input").focus(); }
  }
  async function followups(q, a, wrap) {
    try {
      const r = await api("/api/assistant/followups", { method: "POST", body: { question: q, answer: a } });
      if (r.questions.length) { wrap.insertAdjacentHTML("beforeend", `<div class="followups">${r.questions.map((x) => `<span class="chip" data-prompt="${esc(x)}">${icon("arrow-right", 13)} ${esc(x)}</span>`).join("")}</div>`); scrollDown(); }
    } catch { /* optional */ }
  }
  function showSources(s) {
    lastSources = s;
    $("#sources").innerHTML = s.length ? s.map((x) => `<div class="source" style="margin-bottom:8px"><span class="n">${x.n}</span><div><div class="bold">${esc(x.title)}</div><div class="tiny muted">${esc(x.excerpt)}…</div><div class="tiny" style="color:var(--accent)">relevance ${(x.score * 100).toFixed(0)}%</div></div></div>`).join("")
      : `<p class="tiny muted">No knowledge-base passages were relevant to the last question.</p>`;
  }

  $("#log").addEventListener("click", (e) => {
    const p = e.target.closest("[data-prompt]"); if (p) { send(p.dataset.prompt); return; }
    const c = e.target.closest("[data-copy]"); if (c) HG.copy(c.closest(".bubble").querySelector(".md").innerText);
    const s = e.target.closest("[data-speak]");
    if (s) { speechSynthesis.cancel(); const u = new SpeechSynthesisUtterance(s.closest(".bubble").querySelector(".md").innerText.replace(/\[\d+\]/g, "")); speechSynthesis.speak(u); }
    const cite = e.target.closest(".cite"); if (cite) { tabs.activate("ctx"); }
  });
  const input = $("#input");
  const autosize = () => { input.style.height = "auto"; input.style.height = Math.min(input.scrollHeight, 160) + "px"; };
  input.addEventListener("input", autosize);
  input.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } });
  $("#send").addEventListener("click", () => send());
  $("#clear").addEventListener("click", () => { history = []; save(); renderWelcome(); showSources([]); });
  HG.voiceRecorder($("#mic"), (t) => { input.value = t; autosize(); input.focus(); });

  // ── Triage ───────────────────────────────────────────────────────────────
  const U = { emergency: ["siren", "Emergency — call " + (document.body.dataset.emg || "112") + " now"], urgent: ["alert-triangle", "Urgent — see a doctor within hours"], routine: ["calendar", "Routine — book an appointment"], self_care: ["home", "Self-care — manage at home"] };
  $("#triage-btn").addEventListener("click", (e) => {
    const s = $("#symptoms").value.trim(); if (s.length < 3) { toast("Describe the symptoms first.", "warn"); return; }
    $("#triage-out").innerHTML = HG.skeletonRows(3, 40);
    busy(e.currentTarget, async () => {
      try {
        const r = await api("/api/ai/triage", { method: "POST", body: { symptoms: s, patient_id: picker.value } });
        const [ic, t] = U[r.urgency]; const list = (h, a) => a.length ? `<h4>${h}</h4><ul>${a.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : "";
        $("#triage-out").innerHTML = `<div class="urgency ${r.urgency}"><span class="u-ic">${icon(ic, 22)}</span><div><div class="bold">${t}</div><div class="small" style="opacity:.92">${esc(r.headline || "")}</div></div></div>
          <div class="md mt">${r.reasoning ? `<p>${esc(r.reasoning)}</p>` : ""}${list("Do now", r.immediate_actions)}${list("Red flags", r.red_flags)}${list("Possible causes", r.possible_causes)}${list("Keep monitoring", r.monitor)}</div>
          ${r.sources?.length ? `<div class="row wrap" style="gap:6px">${r.sources.map((x) => `<span class="badge badge-accent plain">${esc(x.title)}</span>`).join("")}</div>` : ""}
          <button class="btn btn-soft btn-sm mt w-full" id="triage-chat">${icon("message", 14)} Discuss in chat</button>`;
        $("#triage-chat").onclick = () => send(`Triage result was "${r.urgency}" for: ${s}. What should I do next?`);
      } catch (err) { $("#triage-out").innerHTML = `<div class="alert alert-mod">${icon("alert-triangle", 16)}<div>${esc(err.message)}</div></div>`; }
    });
  });

  // ── Knowledge base ───────────────────────────────────────────────────────
  async function loadKb() {
    const r = await api("/api/knowledge");
    $("#kb-status").textContent = r.available ? `${r.documents.length} documents` : r.loading ? "loading model…" : "unavailable";
    $("#kb-status").className = `badge plain ${r.available ? "badge-low" : "badge-mod"}`;
    if (r.loading) setTimeout(loadKb, 4000);
    $("#kb-docs").innerHTML = r.documents.map((d) => `<div class="list-item"><span class="p-ic" style="width:32px;height:32px;border-radius:10px;display:grid;place-items:center;background:${d.owner_id === "system" ? "var(--accent-soft);color:var(--accent)" : "var(--brand-soft);color:var(--brand-ink)"}">${icon(d.owner_id === "system" ? "book" : "file-text", 15)}</span>
      <div class="grow"><div class="t small">${esc(d.title)}</div><div class="s">${d.owner_id === "system" ? "Built-in guide" : "Uploaded " + ago(d.added_at)} · ${d.chunks} chunks</div></div>
      ${d.owner_id === "system" ? "" : `<button class="btn btn-ghost btn-sm btn-icon" data-kb-del="${esc(d.doc_id)}">${icon("trash", 14)}</button>`}</div>`).join("") || `<p class="tiny muted">No documents.</p>`;
  }
  $("#kb-docs").addEventListener("click", async (e) => {
    const b = e.target.closest("[data-kb-del]"); if (!b) return;
    if (!(await HG.confirmDialog({ title: "Remove this document?", message: "HealthBot will stop using it.", confirm: "Remove", danger: true, iconName: "trash" }))) return;
    try { await api("/api/knowledge/" + encodeURIComponent(b.dataset.kbDel), { method: "DELETE" }); toast("Document removed."); loadKb(); } catch (err) { toast(err.message, "error"); }
  });
  const kbDrop = $("#kb-drop");
  ["dragover", "dragenter"].forEach((ev) => kbDrop.addEventListener(ev, (e) => { e.preventDefault(); kbDrop.classList.add("over"); }));
  ["dragleave", "drop"].forEach((ev) => kbDrop.addEventListener(ev, () => kbDrop.classList.remove("over")));
  kbDrop.addEventListener("drop", (e) => { e.preventDefault(); if (e.dataTransfer.files[0]) uploadKb(e.dataTransfer.files[0]); });
  $("#kb-file").addEventListener("change", (e) => { if (e.target.files[0]) uploadKb(e.target.files[0]).finally(() => (e.target.value = "")); });
  async function uploadKb(f) {
    const fd = new FormData(); fd.append("file", f); $("#kb-status").textContent = "indexing…";
    try { const r = await api("/api/knowledge", { method: "POST", form: fd }); toast(`“${r.title}” indexed into ${r.chunks} chunks.`, "success", "Added to knowledge base"); loadKb(); }
    catch (err) { toast(err.message, "error"); loadKb(); }
  }
  $("#kb-q").addEventListener("input", debounce(async (e) => {
    const q = e.target.value.trim(); if (q.length < 3) { $("#kb-results").innerHTML = ""; return; }
    const r = await api("/api/knowledge/search", { method: "POST", body: { query: q } });
    $("#kb-results").innerHTML = r.length ? `<div class="mt-s">${r.slice(0, 3).map((x, i) => `<div class="source" style="margin-bottom:6px"><span class="n">${i + 1}</span><div><div class="bold">${esc(x.title)} <span class="tiny" style="color:var(--accent)">${(x.score * 100).toFixed(0)}%</span></div><div class="tiny muted">${esc(x.text.slice(0, 200))}…</div></div></div>`).join("")}</div>` : `<p class="tiny muted mt-s">No relevant passages.</p>`;
  }, 400));

  renderHistory(); if (history.length) showSources(history[history.length - 1].sources || []);
  if (tool === "kb") loadKb();
})();
