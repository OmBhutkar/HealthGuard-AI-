/* HealthGuard AI — core front-end library (no build step). */
"use strict";

const HG = (() => {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));

  // ── Icons ────────────────────────────────────────────────────────────────
  const icon = (name, size = 18, cls = "") =>
    `<svg class="icon ${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${(window.ICONS || {})[name] || (window.ICONS || {}).info || ""}</svg>`;

  // ── Formatting ───────────────────────────────────────────────────────────
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const num = (v, d = 0) => (v === null || v === undefined || v === "" || isNaN(+v)) ? "—" : (+v).toLocaleString(undefined, { maximumFractionDigits: d, minimumFractionDigits: 0 });
  const parseTs = (ts) => ts ? new Date(String(ts).replace(" ", "T")) : null;
  const date = (ts, opts = { day: "numeric", month: "short", year: "numeric" }) => { const d = parseTs(ts); return d && !isNaN(d) ? d.toLocaleDateString(undefined, opts) : "—"; };
  const dateTime = (ts) => { const d = parseTs(ts); return d && !isNaN(d) ? d.toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "—"; };
  const ago = (ts) => {
    const d = parseTs(ts); if (!d || isNaN(d)) return "—";
    const s = (Date.now() - d.getTime()) / 1000;
    if (s < 60) return "just now";
    const units = [[60, "min"], [3600, "h"], [86400, "d"], [604800, "w"], [2629800, "mo"], [31557600, "y"]];
    let out = "";
    for (let i = units.length - 1; i >= 0; i--) if (s >= units[i][0]) { out = `${Math.floor(s / units[i][0])}${units[i][1] === "min" ? " min" : units[i][1]} ago`; break; }
    return out;
  };
  const initials = (name) => String(name || "?").trim().split(/\s+/).slice(0, 2).map((p) => p[0]).join("").toUpperCase();
  const AV = [["#14b8a6", "#0d9488"], ["#6366f1", "#4f46e5"], ["#06b6d4", "#0284c7"], ["#f59e0b", "#ea580c"], ["#ec4899", "#db2777"], ["#8b5cf6", "#6d28d9"], ["#10b981", "#047857"], ["#f43f5e", "#be123c"]];
  const avatar = (name, cls = "") => {
    let h = 0; for (const c of String(name)) h = (h * 31 + c.charCodeAt(0)) >>> 0;
    const [a, b] = AV[h % AV.length];
    return `<span class="avatar ${cls}" style="--av:linear-gradient(135deg,${a},${b})">${esc(initials(name))}</span>`;
  };
  const riskKey = (label) => label === "High Risk" ? "high" : label === "Moderate Risk" ? "mod" : label === "Low Risk" ? "low" : "";
  const riskBadge = (label) => label ? `<span class="badge badge-${riskKey(label)}">${esc(label.replace(" Risk", ""))}</span>` : `<span class="badge plain">No data</span>`;
  const riskColor = (label) => ({ high: "#ef4444", mod: "#f59e0b", low: "#10b981" }[riskKey(label)] || "#94a3b8");
  const scoreColor = (s) => s === null || s === undefined ? "#94a3b8" : s >= 70 ? "#10b981" : s >= 40 ? "#f59e0b" : "#ef4444";
  const statusBadge = (s) => `<span class="badge ${s === "Resolved" ? "badge-low" : s === "Active" ? "badge-info" : "badge-mod"}">${esc(s)}</span>`;
  const trendIcon = (dir) => dir === "increasing" ? icon("trending-up", 16) : dir === "decreasing" ? icon("trending-down", 16) : icon("minus", 16);

  // ── Markdown (safe subset) ───────────────────────────────────────────────
  function md(src) {
    const lines = esc(src || "").replace(/\r/g, "").split("\n");
    const out = []; let list = null; let para = [];
    const inline = (t) => t
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
      .replace(/(^|[^*])\*([^*\n]+)\*/g, "$1<em>$2</em>")
      .replace(/(^|\s)_([^_\n]+)_(?=\s|$|[.,])/g, "$1<em>$2</em>")
      .replace(/\[(\d{1,2})\]/g, '<span class="cite" data-cite="$1">$1</span>');
    const flushPara = () => { if (para.length) { out.push(`<p>${inline(para.join("<br>"))}</p>`); para = []; } };
    const flushList = () => { if (list) { out.push(`<${list.type}>${list.items.map((i) => `<li>${inline(i)}</li>`).join("")}</${list.type}>`); list = null; } };
    let i = 0;
    while (i < lines.length) {
      const line = lines[i];
      const t = line.trim();
      if (/^\|.*\|$/.test(t) && i + 1 < lines.length && /^\|[\s:|-]+\|$/.test(lines[i + 1].trim())) {
        flushPara(); flushList();
        const row = (r) => r.trim().replace(/^\||\|$/g, "").split("|").map((c) => inline(c.trim()));
        const head = row(t); i += 2; const body = [];
        while (i < lines.length && /^\|.*\|$/.test(lines[i].trim())) { body.push(row(lines[i])); i++; }
        out.push(`<table><thead><tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>${body.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table>`);
        continue;
      }
      let m;
      if (!t) { flushPara(); flushList(); }
      else if ((m = t.match(/^(#{1,4})\s+(.*)$/))) { flushPara(); flushList(); out.push(`<h4>${inline(m[2])}</h4>`); }
      else if (/^(-{3,}|\*{3,}|_{3,})$/.test(t)) { flushPara(); flushList(); out.push("<hr>"); }
      else if ((m = t.match(/^[-*•]\s+(.*)$/))) { flushPara(); if (!list || list.type !== "ul") { flushList(); list = { type: "ul", items: [] }; } list.items.push(m[1]); }
      else if ((m = t.match(/^\d+[.)]\s+(.*)$/))) { flushPara(); if (!list || list.type !== "ol") { flushList(); list = { type: "ol", items: [] }; } list.items.push(m[1]); }
      else if (list && /^\s{2,}/.test(line)) { list.items[list.items.length - 1] += " " + t; }
      else { flushList(); para.push(t); }
      i++;
    }
    flushPara(); flushList();
    return out.join("");
  }

  // ── API ──────────────────────────────────────────────────────────────────
  async function api(path, { method = "GET", body, form, raw = false, signal } = {}) {
    const opts = { method, headers: {}, credentials: "same-origin", signal };
    if (form) opts.body = form;
    else if (body !== undefined) { opts.body = JSON.stringify(body); opts.headers["Content-Type"] = "application/json"; }
    let res;
    try { res = await fetch(path, opts); }
    catch (e) { if (e.name === "AbortError") throw e; throw new Error("Network error — check your connection."); }
    if (res.status === 401 && !path.startsWith("/api/auth/login")) {
      location.href = "/login?next=" + encodeURIComponent(location.pathname + location.search);
      throw new Error("Session expired");
    }
    if (raw) { if (!res.ok) throw new Error(await errText(res)); return res; }
    if (!res.ok) { const err = new Error(await errText(res)); err.status = res.status; throw err; }
    const ct = res.headers.get("content-type") || "";
    return ct.includes("json") ? res.json() : res.text();
  }
  async function errText(res) {
    try { const j = await res.json(); return j.detail || `Request failed (${res.status})`; }
    catch { return `Request failed (${res.status})`; }
  }

  // ── Toasts ───────────────────────────────────────────────────────────────
  function toast(message, type = "success", title) {
    let box = $(".toasts"); if (!box) { box = document.createElement("div"); box.className = "toasts"; document.body.appendChild(box); }
    const ic = { success: "check-circle", error: "alert-triangle", info: "info", warn: "bell" }[type] || "info";
    const t = document.createElement("div"); t.className = `toast ${type}`; t.setAttribute("role", "status");
    t.innerHTML = `<div class="ti">${icon(ic, 17)}</div><div><div class="tt">${esc(title || { success: "Done", error: "Something went wrong", info: "Heads up", warn: "Attention" }[type])}</div><div class="tm">${esc(message)}</div></div>`;
    box.appendChild(t);
    const kill = () => { t.classList.add("out"); setTimeout(() => t.remove(), 300); };
    t.addEventListener("click", kill);
    setTimeout(kill, type === "error" ? 6500 : 4200);
  }

  // ── Buttons / busy state ─────────────────────────────────────────────────
  async function busy(btn, fn) {
    if (!btn) return fn();
    if (btn.classList.contains("loading")) return;
    btn.classList.add("loading"); btn.disabled = true;
    try { return await fn(); } finally { btn.classList.remove("loading"); btn.disabled = false; }
  }
  // Wrap button text nodes in spans so the loading spinner can hide them
  function prepButtons(root = document) {
    $$(".btn", root).forEach((b) => b.childNodes.forEach((n) => {
      if (n.nodeType === 3 && n.textContent.trim()) { const s = document.createElement("span"); s.textContent = n.textContent; n.replaceWith(s); }
    }));
  }

  // ── Dialogs ──────────────────────────────────────────────────────────────
  function openModal(id) { const d = typeof id === "string" ? document.getElementById(id) : id; if (d && !d.open) d.showModal(); return d; }
  function closeModal(id) { const d = typeof id === "string" ? document.getElementById(id) : id; if (d && d.open) d.close(); }
  document.addEventListener("click", (e) => {
    const c = e.target.closest("[data-close]"); if (c) { c.closest("dialog")?.close(); return; }
    const o = e.target.closest("[data-open]"); if (o) { openModal(o.dataset.open); return; }
    if (e.target.tagName === "DIALOG" && e.target.classList.contains("modal")) {   // backdrop click
      const r = e.target.getBoundingClientRect();
      if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) e.target.close();
    }
  });

  function confirmDialog({ title = "Are you sure?", message = "", confirm = "Confirm", danger = false, iconName = "alert-triangle" } = {}) {
    return new Promise((resolve) => {
      const d = document.createElement("dialog"); d.className = "modal narrow";
      d.innerHTML = `<div class="modal-head"><div class="bubble" style="${danger ? "background:var(--high-soft);color:var(--high-ink)" : ""}">${icon(iconName, 20)}</div><div><h3>${esc(title)}</h3><p>${esc(message)}</p></div></div>
        <div class="modal-foot"><button class="btn btn-ghost" value="no">Cancel</button><button class="btn ${danger ? "btn-danger" : "btn-primary"}" value="yes">${esc(confirm)}</button></div>`;
      document.body.appendChild(d);
      d.addEventListener("click", (e) => { const b = e.target.closest("button[value]"); if (b) { d.close(b.value); } });
      d.addEventListener("close", () => { resolve(d.returnValue === "yes"); setTimeout(() => d.remove(), 300); });
      d.showModal();
    });
  }

  // ── Tabs ─────────────────────────────────────────────────────────────────
  function tabs(root, onChange) {
    const btns = $$("[data-tab]", root);
    const activate = (name, silent) => {
      btns.forEach((b) => b.classList.toggle("active", b.dataset.tab === name));
      $$(`[data-panel]`, document).filter((p) => btns.some((b) => b.dataset.tab === p.dataset.panel))
        .forEach((p) => p.classList.toggle("active", p.dataset.panel === name));
      if (!silent && onChange) onChange(name);
    };
    btns.forEach((b) => b.addEventListener("click", () => activate(b.dataset.tab)));
    return { activate };
  }

  // ── Theme ────────────────────────────────────────────────────────────────
  const chartRegistry = new Set();
  function setTheme(t) {
    document.documentElement.dataset.theme = t; localStorage.setItem("hg-theme", t);
    $$("[data-theme-icon]").forEach((el) => (el.innerHTML = icon(t === "dark" ? "sun" : "moon", 18)));
    applyChartTheme();
    chartRegistry.forEach((c) => { try { c.update("none"); } catch { chartRegistry.delete(c); } });
  }
  const toggleTheme = () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");

  // ── Charts ───────────────────────────────────────────────────────────────
  const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  function applyChartTheme() {
    if (!window.Chart) return;
    Chart.defaults.font.family = "Inter, system-ui, sans-serif";
    Chart.defaults.font.size = 12;
    Chart.defaults.color = css("--muted");
    Chart.defaults.borderColor = css("--border");
    Chart.defaults.plugins.legend.labels.usePointStyle = true;
    Chart.defaults.plugins.legend.labels.boxWidth = 8;
    Chart.defaults.plugins.tooltip.backgroundColor = "#0f172a";
    Chart.defaults.plugins.tooltip.padding = 10;
    Chart.defaults.plugins.tooltip.cornerRadius = 10;
    Chart.defaults.plugins.tooltip.titleFont = { weight: "600" };
    Chart.defaults.animation.duration = 700;
    chartRegistry.forEach((c) => {
      Object.values(c.options.scales || {}).forEach((s) => { if (s.grid) s.grid.color = css("--border"); if (s.ticks) s.ticks.color = css("--muted"); });
    });
  }
  function chart(canvas, config) {
    if (!window.Chart || !canvas) return null;
    const existing = Chart.getChart(canvas); if (existing) { chartRegistry.delete(existing); existing.destroy(); }
    const c = new Chart(canvas, config); chartRegistry.add(c); return c;
  }
  function gradient(ctx, color, h = 280) {
    const g = ctx.createLinearGradient(0, 0, 0, h);
    g.addColorStop(0, color + "55"); g.addColorStop(1, color + "00"); return g;
  }
  const axes = (yOpts = {}) => ({
    x: { grid: { display: false }, ticks: { maxRotation: 0, autoSkipPadding: 18 } },
    y: { grid: { color: css("--border"), drawTicks: false }, border: { display: false }, ticks: { padding: 8 }, ...yOpts },
  });

  // ── Count-up ─────────────────────────────────────────────────────────────
  function countUp(el, to, { decimals = 0, duration = 900 } = {}) {
    if (to === null || to === undefined || isNaN(+to)) { el.textContent = "—"; return; }
    const start = performance.now(); const target = +to;
    const step = (now) => {
      const p = Math.min(1, (now - start) / duration); const e = 1 - Math.pow(1 - p, 3);
      el.textContent = (target * e).toLocaleString(undefined, { maximumFractionDigits: decimals, minimumFractionDigits: decimals });
      if (p < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  // ── Rings / gauges ───────────────────────────────────────────────────────
  function ring(value, { size = 120, color, label = "" } = {}) {
    const r = 52, c = 2 * Math.PI * r, v = value === null || value === undefined ? 0 : Math.max(0, Math.min(100, value));
    const col = color || scoreColor(value);
    return `<div class="ring" style="--s:${size}px"><svg viewBox="0 0 120 120"><circle class="r-track" cx="60" cy="60" r="${r}"/><circle class="r-val" cx="60" cy="60" r="${r}" stroke="${col}" stroke-dasharray="${c}" stroke-dashoffset="${c}" data-target="${c * (1 - v / 100)}"/></svg>
      <div class="r-center"><div><div class="r-num" style="color:${col}">${value === null || value === undefined ? "—" : num(value, 0)}</div><div class="tiny muted">${esc(label)}</div></div></div></div>`;
  }
  function animateRings(root = document) {
    requestAnimationFrame(() => requestAnimationFrame(() => $$(".r-val[data-target]", root).forEach((c) => (c.style.strokeDashoffset = c.dataset.target))));
  }

  // ── Patient options cache ────────────────────────────────────────────────
  let _optsPromise = null;
  const patientOptions = (refresh) => { if (!_optsPromise || refresh) _optsPromise = api("/api/patients/options"); return _optsPromise; };

  // ── Patient picker (searchable combobox) ─────────────────────────────────
  function patientPicker(el, { onChange, placeholder = "Select a patient", allowNone = false, noneLabel = "No patient (general)" } = {}) {
    el.classList.add("combo");
    el.innerHTML = `<button type="button" class="combo-btn"><span class="avatar" style="--av:var(--surface-3);color:var(--muted)">${icon("user", 18)}</span><span class="grow"><div class="t">${esc(placeholder)}</div><div class="s">Search by name, ID, phone or condition</div></span>${icon("chevron-down", 18, "muted")}</button>
      <div class="combo-pop"><div class="p-search"><div class="input-group">${icon("search", 16)}<input class="input" placeholder="Type to search…" autocomplete="off"></div></div><div class="p-list"></div></div>`;
    const btn = $(".combo-btn", el), input = $("input", el), list = $(".p-list", el);
    let items = [], value = null, sel = 0, shown = [];
    const render = () => {
      const q = input.value.trim().toLowerCase();
      shown = items.filter((p) => !q || `${p.name} ${p.id} ${p.contact} ${p.conditions}`.toLowerCase().includes(q)).slice(0, 80);
      const none = allowNone ? `<div class="p-item ${value === null ? "sel" : ""}" data-id=""><span class="p-ic">${icon("message", 16)}</span><div class="grow"><div class="bold">${esc(noneLabel)}</div></div></div>` : "";
      list.innerHTML = none + (shown.length ? shown.map((p, i) => `<div class="p-item ${i === sel ? "sel" : ""}" data-id="${esc(p.id)}">${avatar(p.name)}<div class="grow"><div class="bold">${esc(p.name)}</div><div class="s">${esc([p.age ? p.age + "y" : "", p.gender, p.conditions].filter(Boolean).join(" · ") || p.id)}</div></div><span class="tiny muted mono">${esc(p.id)}</span></div>`).join("")
        : `<div class="empty" style="padding:24px"><p>No patients match “${esc(input.value)}”.</p></div>`);
    };
    const setValue = (id, fire = true) => {
      const p = items.find((x) => x.id === id) || null; value = p ? p.id : null;
      $(".avatar", btn).outerHTML = p ? avatar(p.name) : `<span class="avatar" style="--av:var(--surface-3);color:var(--muted)">${icon(allowNone ? "message" : "user", 18)}</span>`;
      $(".t", btn).textContent = p ? p.name : (allowNone ? noneLabel : placeholder);
      $(".s", btn).textContent = p ? [p.age ? `${p.age} years` : "", p.gender, p.conditions || "No conditions listed"].filter(Boolean).join(" · ") : (allowNone ? "Ask general home-care questions" : "Search by name, ID, phone or condition");
      el.classList.remove("open");
      if (fire && onChange) onChange(p);
    };
    btn.addEventListener("click", () => { el.classList.toggle("open"); if (el.classList.contains("open")) { input.value = ""; sel = 0; render(); setTimeout(() => input.focus(), 30); } });
    input.addEventListener("input", () => { sel = 0; render(); });
    input.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown") { sel = Math.min(sel + 1, shown.length - 1); render(); e.preventDefault(); }
      else if (e.key === "ArrowUp") { sel = Math.max(sel - 1, 0); render(); e.preventDefault(); }
      else if (e.key === "Enter" && shown[sel]) { setValue(shown[sel].id); e.preventDefault(); }
      else if (e.key === "Escape") el.classList.remove("open");
    });
    list.addEventListener("click", (e) => { const it = e.target.closest(".p-item"); if (it) setValue(it.dataset.id || null); });
    document.addEventListener("click", (e) => { if (!el.contains(e.target)) el.classList.remove("open"); });
    const ready = patientOptions().then((o) => { items = o; return o; });
    return { ready, setValue, get value() { return value; }, get patient() { return items.find((x) => x.id === value) || null; }, get items() { return items; } };
  }

  // ── Command palette ──────────────────────────────────────────────────────
  const NAV = [
    ["Dashboard", "/", "layout-dashboard"], ["Patients", "/patients", "users"], ["Log vitals", "/monitoring", "activity"],
    ["Care plans", "/care-plans", "clipboard"], ["Analytics", "/analytics", "bar-chart"], ["AI Assistant", "/assistant", "sparkles"],
    ["AI Tools: symptom triage", "/assistant?tool=triage", "siren"], ["Knowledge base", "/assistant?tool=kb", "book"], ["Settings", "/settings", "settings"],
  ];
  function palette() {
    let d = $("#palette");
    if (!d) {
      d = document.createElement("dialog"); d.id = "palette"; d.className = "modal palette";
      d.innerHTML = `<div class="p-search">${icon("search", 20, "muted")}<input placeholder="Search patients or jump to a page…" autocomplete="off"><span class="kbd">Esc</span></div><div class="p-list"></div>`;
      document.body.appendChild(d);
      const input = $("input", d), list = $(".p-list", d); let sel = 0, flat = [];
      const draw = async () => {
        const q = input.value.trim().toLowerCase(); const pts = await patientOptions();
        const navs = NAV.filter(([t]) => !q || t.toLowerCase().includes(q)).map(([t, h, ic]) => ({ t, h, ic, s: "Go to page" }));
        const ps = pts.filter((p) => q && `${p.name} ${p.id} ${p.contact} ${p.conditions}`.toLowerCase().includes(q)).slice(0, 8)
          .map((p) => ({ t: p.name, h: `/patients/${encodeURIComponent(p.id)}`, av: p.name, s: [p.age ? p.age + "y" : "", p.conditions].filter(Boolean).join(" · ") }));
        const acts = q ? [] : [{ t: "Add a new patient", h: "/patients?new=1", ic: "user-plus", s: "Quick action" }, { t: "Ask HealthBot", h: "/assistant", ic: "sparkles", s: "Quick action" }];
        flat = [...ps, ...acts, ...navs]; sel = Math.min(sel, Math.max(flat.length - 1, 0));
        const row = (x, i) => `<a class="p-item ${i === sel ? "sel" : ""}" href="${x.h}" data-i="${i}">${x.av ? avatar(x.av) : `<span class="p-ic">${icon(x.ic, 17)}</span>`}<div class="grow"><div class="bold">${esc(x.t)}</div><div class="s">${esc(x.s)}</div></div>${icon("arrow-right", 16, "muted")}</a>`;
        let html = "", i = 0;
        if (ps.length) html += `<div class="p-group">Patients</div>` + ps.map((x) => row(x, i++)).join("");
        if (acts.length) html += `<div class="p-group">Quick actions</div>` + acts.map((x) => row(x, i++)).join("");
        if (navs.length) html += `<div class="p-group">Pages</div>` + navs.map((x) => row(x, i++)).join("");
        list.innerHTML = html || `<div class="empty" style="padding:28px"><p>No results for “${esc(input.value)}”.</p></div>`;
      };
      input.addEventListener("input", () => { sel = 0; draw(); });
      input.addEventListener("keydown", (e) => {
        if (e.key === "ArrowDown") { sel = Math.min(sel + 1, flat.length - 1); draw(); e.preventDefault(); }
        if (e.key === "ArrowUp") { sel = Math.max(sel - 1, 0); draw(); e.preventDefault(); }
        if (e.key === "Enter" && flat[sel]) location.href = flat[sel].h;
      });
      d._draw = draw;
    }
    $("input", d).value = ""; d._draw(); d.showModal(); setTimeout(() => $("input", d).focus(), 30);
  }

  // ── Misc helpers ─────────────────────────────────────────────────────────
  const qs = (k) => new URLSearchParams(location.search).get(k);
  const debounce = (fn, ms = 250) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };
  const download = (url) => { const a = document.createElement("a"); a.href = url; a.rel = "noopener"; document.body.appendChild(a); a.click(); a.remove(); };
  const copy = async (text) => { try { await navigator.clipboard.writeText(text); toast("Copied to clipboard"); } catch { toast("Could not copy", "error"); } };
  const skeletonRows = (n = 5, h = 44) => Array.from({ length: n }, () => `<div class="skeleton" style="height:${h}px;margin-bottom:10px"></div>`).join("");
  const emptyState = (ic, title, text, action = "") => `<div class="empty"><div class="art">${icon(ic, 30)}</div><h4>${esc(title)}</h4><p>${esc(text)}</p>${action}</div>`;
  const formData = (el) => {
    if (el instanceof HTMLFormElement) return Object.fromEntries(new FormData(el).entries());
    const out = {};   // any container: collect named fields
    el.querySelectorAll("input[name], select[name], textarea[name]").forEach((f) => {
      if ((f.type === "checkbox" || f.type === "radio") && !f.checked) return;
      out[f.name] = f.value;
    });
    return out;
  };
  function sliderFill(r) { const p = ((r.value - r.min) / (r.max - r.min)) * 100; r.style.setProperty("--fill", p + "%"); }

  // ── Voice recorder (MediaRecorder → Whisper) ─────────────────────────────
  function voiceRecorder(btn, onText) {
    let rec = null, chunks = [];
    btn.addEventListener("click", async () => {
      if (rec && rec.state === "recording") { rec.stop(); return; }
      if (!navigator.mediaDevices?.getUserMedia) { toast("Voice input isn't supported in this browser.", "warn"); return; }
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        chunks = []; rec = new MediaRecorder(stream);
        rec.ondataavailable = (e) => e.data.size && chunks.push(e.data);
        rec.onstop = async () => {
          stream.getTracks().forEach((t) => t.stop()); btn.classList.remove("rec"); btn.innerHTML = icon("mic", 18);
          const blob = new Blob(chunks, { type: rec.mimeType || "audio/webm" });
          if (blob.size < 2000) { toast("Recording was too short.", "warn"); return; }
          const fd = new FormData(); fd.append("file", blob, "voice." + ((rec.mimeType || "").includes("ogg") ? "ogg" : "webm"));
          btn.classList.add("loading");
          try { const r = await api("/api/ai/transcribe", { method: "POST", form: fd }); if (r.text) onText(r.text); else toast("No speech detected.", "warn"); }
          catch (e) { toast(e.message, "error"); } finally { btn.classList.remove("loading"); }
        };
        rec.start(); btn.classList.add("rec"); btn.innerHTML = icon("square", 16); toast("Listening… click again to stop.", "info", "Recording");
      } catch { toast("Microphone permission was denied.", "error"); }
    });
  }

  // ── Shell init ───────────────────────────────────────────────────────────
  function init() {
    prepButtons();
    applyChartTheme();
    $$("[data-theme-icon]").forEach((el) => (el.innerHTML = icon(document.documentElement.dataset.theme === "dark" ? "sun" : "moon", 18)));
    $$("[data-action=theme]").forEach((b) => b.addEventListener("click", toggleTheme));
    $$("[data-action=palette]").forEach((b) => b.addEventListener("click", palette));
    $$("[data-action=menu]").forEach((b) => b.addEventListener("click", () => document.body.classList.toggle("nav-open")));
    $(".overlay")?.addEventListener("click", () => document.body.classList.remove("nav-open"));
    $$("[data-action=logout]").forEach((b) => b.addEventListener("click", async () => {
      await api("/api/auth/logout", { method: "POST" }).catch(() => {}); location.href = "/login";
    }));
    document.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); palette(); }
      if (e.key === "/" && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName) && !document.querySelector("dialog[open]")) { e.preventDefault(); palette(); }
    });
    const tb = $(".topbar"); if (tb) { const f = () => tb.classList.toggle("scrolled", scrollY > 4); addEventListener("scroll", f, { passive: true }); f(); }
    $$("input[type=range]").forEach((r) => { sliderFill(r); r.addEventListener("input", () => sliderFill(r)); });
    const flash = sessionStorage.getItem("hg-flash"); if (flash) { sessionStorage.removeItem("hg-flash"); const f = JSON.parse(flash); toast(f.m, f.t || "success", f.title); }
  }
  const flashNext = (m, t = "success", title) => sessionStorage.setItem("hg-flash", JSON.stringify({ m, t, title }));
  document.addEventListener("DOMContentLoaded", init);

  return { $, $$, icon, esc, num, date, dateTime, ago, avatar, initials, riskBadge, riskKey, riskColor, scoreColor, statusBadge, trendIcon, md,
    api, toast, busy, prepButtons, openModal, closeModal, confirmDialog, tabs, setTheme, toggleTheme, chart, gradient, axes, css, countUp, ring, animateRings,
    patientOptions, patientPicker, palette, qs, debounce, download, copy, skeletonRows, emptyState, formData, sliderFill, voiceRecorder, flashNext };
})();
