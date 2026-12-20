(() => {
  const { $, $$, api, toast, busy, formData } = HG;
  $("#s-av").outerHTML = HG.avatar(HG_USER.full_name, "xl");

  const markTheme = () => $$("[data-theme-active]").forEach((b) => b.classList.toggle("hidden", b.dataset.themeActive !== document.documentElement.dataset.theme));
  $$("[data-set-theme]").forEach((b) => b.addEventListener("click", () => { HG.setTheme(b.dataset.setTheme); markTheme(); }));
  $$("[data-action=theme]").forEach((b) => b.addEventListener("click", () => setTimeout(markTheme, 0)));
  markTheme();

  const pf = $("#profile-form");
  pf.addEventListener("submit", (e) => {
    e.preventDefault();
    const d = formData(pf);
    if (!d.full_name?.trim() || !d.email?.trim()) { toast("Name and email are required.", "warn"); return; }
    busy(pf.querySelector("[type=submit]"), async () => {
      try { await api("/api/auth/profile", { method: "PUT", body: d }); HG.flashNext("Your profile was updated."); location.reload(); }
      catch (err) { toast(err.message, "error"); }
    });
  });

  const pw = $("#pw-form");
  pw.addEventListener("submit", (e) => {
    e.preventDefault();
    const d = formData(pw);
    $$(".invalid", pw).forEach((x) => x.classList.remove("invalid"));
    if (!d.current_password) { pw.elements.current_password.classList.add("invalid"); toast("Enter your current password.", "warn"); return; }
    if ((d.new_password || "").length < 8) { pw.elements.new_password.classList.add("invalid"); toast("New password must be at least 8 characters.", "warn"); return; }
    if (d.new_password !== d.confirm) { pw.elements.confirm.classList.add("invalid"); toast("Passwords don't match.", "warn"); return; }
    busy(pw.querySelector("[type=submit]"), async () => {
      try { await api("/api/auth/password", { method: "POST", body: { current_password: d.current_password, new_password: d.new_password } }); pw.reset(); toast("Password updated."); }
      catch (err) { toast(err.message, "error"); }
    });
  });

  const badge = (ok, on, off) => `<span class="badge ${ok ? "badge-low" : "badge-mod"}">${ok ? on : off}</span>`;
  api("/api/health").then((h) => {
    $("#sys-semantic").innerHTML = badge(h.semantic_search, "Ready", "Loading / unavailable");
    $("#sys-kb").innerHTML = badge(h.knowledge_base, "Ready", "Loading / unavailable");
  }).catch(() => { $("#sys-semantic").textContent = "—"; $("#sys-kb").textContent = "—"; });
})();
