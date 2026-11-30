/* Today page: latest run, source status, the four status counts,
 * and the postings that were new / removed in the latest run. */
(async function () {
  "use strict";
  const { $, el, fmt } = App;
  let data;
  try { data = await App.loadData(); } catch (e) { App.showError(e); return; }
  const { status, rows, fromCache } = data;
  App.showBanner(fromCache);

  const day = Metrics.runDate(status);
  $("#run-time").textContent = App.formatRunTime(status.run_time);

  // The four counts come straight from status.json.
  $("#days").textContent = fmt(status.days_with_success);
  $("#open").textContent = fmt(status.open);
  $("#new").textContent = fmt(status.new_today);
  $("#removed").textContent = fmt(status.removed_today);

  // Source status
  const ok = status.sources.filter(s => s.ok).length;
  $("#source-summary").textContent = `${ok} of ${status.sources.length} OK`;
  $("#emp-count").textContent = status.sources.length;
  $("#health-text").textContent = ok === status.sources.length
    ? `All ${ok} sources healthy` : `${status.sources.length - ok} source${status.sources.length - ok === 1 ? "" : "s"} failed`;
  if (ok !== status.sources.length) $("#health").classList.add("warn");
  $("#sources").replaceChildren(...status.sources.map(s =>
    el("li", { class: s.ok ? "" : "down", title: s.name }, el("span", { class: "name" }, s.employer || s.name),
      s.ok ? el("span", { class: "ok" }, fmt(s.count)) : el("span", { class: "fail" }, "failed"))));

  // "Jobs for you": open, in my role, in my area (AR, TX, KS/KC) -- newest first.
  const mineFilter = r => r.in_role === "true" && Metrics.isMyArea(r.location);
  const mine = rows.filter(r => r.status === "open" && mineFilter(r)).sort((a, b) =>
    b.first_seen.localeCompare(a.first_seen) || a.employer.localeCompare(b.employer) || a.title.localeCompare(b.title));
  const SHOW = 10;
  $("#mine-summary").textContent = `(${fmt(mine.length)} open)`;
  $("#mine-list").replaceChildren(...(mine.length
    ? mine.slice(0, SHOW).map(r => {
        const li = App.postingItem(r, { firstSeen: true });
        li.querySelector(".badge")?.remove();   // every job here is in my role
        return li;
      })
    : [el("li", { class: "empty" }, "No open postings match right now.")]));
  $("#mine-more").textContent = mine.length > SHOW ? `See all ${fmt(mine.length)} on Browse →` : "Open Browse →";

  // New / removed lists, computed from history.csv (in-role first).
  const order = (a, b) => (b.in_role === "true") - (a.in_role === "true") ||
    a.employer.localeCompare(b.employer) || a.title.localeCompare(b.title);
  const newAll = Metrics.newOn(rows, day).sort(order);
  const removedAll = Metrics.removedOn(rows, day).sort(order);
  function renderChanges(onlyMine) {
    const lists = [
      ["#new-list", "#new-count", newAll, "No new postings in the latest run."],
      ["#removed-list", "#removed-count", removedAll, "No postings were removed in the latest run."],
    ];
    for (const [listSel, countSel, all, emptyText] of lists) {
      const items = onlyMine ? all.filter(mineFilter) : all;
      $(countSel).textContent = onlyMine ? `(${fmt(items.length)} of ${fmt(all.length)})` : `(${fmt(items.length)})`;
      $(listSel).replaceChildren(...(items.length ? items.map(App.postingItem)
        : [el("li", { class: "empty" }, onlyMine ? emptyText.replace(".", " in my role in my area.") : emptyText)]));
    }
    $("#chg-all").setAttribute("aria-pressed", !onlyMine);
    $("#chg-mine").setAttribute("aria-pressed", onlyMine);
  }
  $("#chg-all").addEventListener("click", () => renderChanges(false));
  $("#chg-mine").addEventListener("click", () => renderChanges(true));
  renderChanges(false);
})();
