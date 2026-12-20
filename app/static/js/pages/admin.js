(() => {
  const { $, $$, api, icon, esc, avatar, ago, date, num, countUp, emptyState, toast } = HG;

  async function load() {
    $("#u-rows").innerHTML = `<tr><td colspan="7">${HG.skeletonRows(4, 34)}</td></tr>`;
    let d;
    try { d = await api("/api/admin/overview"); } catch (e) { toast(e.message, "error"); return; }
    $$("[data-count]").forEach((el) => countUp(el, d.counts[el.dataset.count]));
    $("#unassigned").innerHTML = d.unassigned_patients
      ? `<div class="alert alert-info">${icon("info", 17)}<div><b>${num(d.unassigned_patients)}</b> patients belong to caregiver IDs with no registered account (e.g. imported data). They're visible to you here and can be reassigned from the Patients page.</div></div>` : "";
    $("#u-count").textContent = `${d.users.length} account(s)`;
    $("#u-rows").innerHTML = d.users.length ? d.users.map((u) => `<tr>
      <td><div class="person">${avatar(u.full_name)}<div><div class="nm">${esc(u.full_name)}</div><div class="sb">@${esc(u.username)} · ${esc(u.user_id)}</div></div></div></td>
      <td class="small">${esc(u.email || "—")}</td>
      <td><span class="badge badge-brand plain">${esc(u.role || "—")}</span></td>
      <td><b>${num(u.patients)}</b></td>
      <td class="nowrap small">${date(u.created_at)}</td>
      <td class="nowrap small muted">${u.last_login ? ago(u.last_login) : "Never"}</td>
      <td class="right"><button class="btn btn-ghost btn-sm btn-icon" data-del="${esc(u.user_id)}" data-name="${esc(u.full_name)}" title="Delete user">${icon("trash", 15)}</button></td></tr>`).join("")
      : `<tr><td colspan="7">${emptyState("users", "No users yet", "Caregivers who sign up will appear here.")}</td></tr>`;
  }

  $("#u-rows").addEventListener("click", async (e) => {
    const b = e.target.closest("[data-del]"); if (!b) return;
    const ok = await HG.confirmDialog({ title: `Delete ${b.dataset.name}?`, message: "Their account is removed. Their patients and records are kept and remain visible to administrators.", confirm: "Delete user", danger: true, iconName: "trash" });
    if (!ok) return;
    try { await api("/api/admin/users/" + encodeURIComponent(b.dataset.del), { method: "DELETE" }); toast(`${b.dataset.name} was deleted.`); load(); }
    catch (err) { toast(err.message, "error"); }
  });

  load();
})();
