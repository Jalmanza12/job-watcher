/* Browse page: open postings with role switch, filters, search, sort,
 * apply links and a starred shortlist saved in localStorage. */
(async function () {
  "use strict";
  const { $, el, fmt } = App;
  const STAR_KEY = "jobwatcher.shortlist";
  const PAGE = 100;

  // ----- shortlist (localStorage survives reloads; guarded in case storage is blocked) -----
  function loadStars() {
    try { return new Set(JSON.parse(localStorage.getItem(STAR_KEY) || "[]")); } catch { return new Set(); }
  }
  function saveStars() {
    try { localStorage.setItem(STAR_KEY, JSON.stringify([...stars])); } catch { /* storage blocked */ }
  }
  const stars = loadStars();

  let data;
  try { data = await App.loadData(); } catch (e) { App.showError(e); return; }
  const { status, rows, fromCache } = data;
  App.showBanner(fromCache);

  const day = Metrics.runDate(status);
  $("#as-of").textContent = App.formatRunTime(status.run_time);

  const open = rows.filter(r => r.status === "open")
    .map(r => Object.assign({}, r, { daysOpen: Metrics.daysBetween(r.first_seen, day) }));

  // ----- fill the employer / location dropdowns from the data -----
  const uniq = key => [...new Set(open.map(r => r[key] || "Not listed"))].sort((a, b) => a.localeCompare(b));
  $("#employer").append(...uniq("employer").map(v => el("option", { value: v }, v)));
  $("#location").append(...uniq("location").map(v => el("option", { value: v }, v)));

  const state = { mine: true, shown: PAGE };

  function filtered() {
    const q = $("#search").value.trim().toLowerCase();
    const emp = $("#employer").value, loc = $("#location").value, days = $("#days").value;
    const [lo, hi] = days ? days.split("-").map(x => (x === "" ? Infinity : +x)) : [0, Infinity];
    const starredOnly = $("#starred-only").checked;
    const internsOnly = $("#interns-only").checked;
    const where = $("#where").value;
    const placeOk = r => where === "all" || (where === "us" ? Metrics.isUS(r.location) : Metrics.isMyArea(r.location));
    const list = open.filter(r =>
      (!state.mine || r.in_role === "true") &&
      (!q || r.title.toLowerCase().includes(q)) &&
      (!emp || r.employer === emp) &&
      (!loc || (r.location || "Not listed") === loc) &&
      placeOk(r) &&
      (!days || (r.daysOpen >= lo && r.daysOpen <= hi)) &&
      (!internsOnly || Metrics.isInternship(r.title)) &&
      (!starredOnly || stars.has(r.posting_id)));
    const dir = $("#sort").value === "old" ? 1 : -1;
    return list.sort((a, b) => dir * a.first_seen.localeCompare(b.first_seen) ||
      a.employer.localeCompare(b.employer) || a.title.localeCompare(b.title));
  }

  function starButton(r) {
    const on = stars.has(r.posting_id);
    return el("button", {
      type: "button", class: "star", "aria-pressed": on ? "true" : "false",
      "aria-label": (on ? "Remove from" : "Add to") + " shortlist: " + r.title,
      title: on ? "Remove from shortlist" : "Add to shortlist",
      onclick: e => {
        stars.has(r.posting_id) ? stars.delete(r.posting_id) : stars.add(r.posting_id);
        saveStars();
        const now = stars.has(r.posting_id);
        e.currentTarget.setAttribute("aria-pressed", now ? "true" : "false");
        e.currentTarget.textContent = now ? "★" : "☆";
        $("#star-count").textContent = stars.size;
        if ($("#starred-only").checked) render();
      },
    }, on ? "★" : "☆");
  }

  function render() {
    const list = filtered();
    $("#result-count").textContent =
      `${fmt(list.length)} open posting${list.length === 1 ? "" : "s"}` +
      (state.mine ? " in my role" : "") + ({ area: " in my area", us: " in the US", all: "" })[$("#where").value] +
      ` (of ${fmt(open.length)} open in total)`;
    $("#star-count").textContent = stars.size;
    const slice = list.slice(0, state.shown);
    $("#rows").replaceChildren(...(slice.length ? slice.map(r => el("tr", {},
      el("td", { class: "star-cell" }, starButton(r)),
      el("td", {}, el("div", { class: "job-cell" }, App.avatar(r.employer),
        el("div", {}, el("div", { class: "t" }, r.title,
            r.in_role === "true" && !state.mine ? el("span", { class: "badge", style: "margin-left:8px" }, "In my role") : null),
          el("div", { class: "e" }, r.employer)))),
      el("td", { class: "meta" }, r.location || "Not listed"),
      el("td", { class: "num" }, r.first_seen + (r.first_run === "true" ? " *" : "")),
      el("td", { class: "num" }, r.daysOpen + (r.daysOpen === 1 ? " day" : " days")),
      el("td", {}, el("a", { class: "btn-apply apply", href: r.url, target: "_blank", rel: "noopener",
                            "aria-label": "Apply: " + r.title }, "Apply"))))
      : [el("tr", {}, el("td", { colspan: "6", class: "empty" }, "No postings match these filters."))]));
    $("#more").hidden = list.length <= state.shown;
    $("#more").textContent = `Show more (${fmt(list.length - state.shown)} more)`;
  }

  // ----- events -----
  function setRole(mine) {
    state.mine = mine;
    $("#role-mine").setAttribute("aria-pressed", mine);
    $("#role-all").setAttribute("aria-pressed", !mine);
    rerender();
  }
  function rerender() { state.shown = PAGE; render(); }
  $("#role-mine").addEventListener("click", () => setRole(true));
  $("#role-all").addEventListener("click", () => setRole(false));
  for (const id of ["#search", "#employer", "#location", "#days", "#sort", "#where", "#interns-only", "#starred-only"]) {
    $(id).addEventListener(id === "#search" ? "input" : "change", rerender);
  }
  $("#more").addEventListener("click", () => { state.shown += PAGE; render(); });

  render();
})();
