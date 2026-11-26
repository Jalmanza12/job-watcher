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
  $("#sources").replaceChildren(...status.sources.map(s =>
    el("li", {}, el("span", {}, s.name),
      s.ok ? el("span", { class: "ok" }, "✓ " + fmt(s.count)) : el("span", { class: "fail" }, "✗ failed"))));

  // New / removed lists, computed from history.csv (in-role first).
  const order = (a, b) => (b.in_role === "true") - (a.in_role === "true") ||
    a.employer.localeCompare(b.employer) || a.title.localeCompare(b.title);
  const lists = [
    ["#new-list", "#new-count", Metrics.newOn(rows, day).sort(order), "No new postings in the latest run."],
    ["#removed-list", "#removed-count", Metrics.removedOn(rows, day).sort(order), "No postings were removed in the latest run."],
  ];
  for (const [listSel, countSel, items, emptyText] of lists) {
    $(countSel).textContent = `(${fmt(items.length)})`;
    $(listSel).replaceChildren(...(items.length ? items.map(App.postingItem)
      : [el("li", { class: "empty" }, emptyText)]));
  }
})();
