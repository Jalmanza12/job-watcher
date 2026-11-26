/* Market page: six findings, each = heading stating the finding + paragraph + chart.
 * All numbers come from js/metrics.js applied to history.csv in the browser. */
(async function () {
  "use strict";
  const { $, el, fmt, pct } = App;
  let data;
  try { data = await App.loadData(); } catch (e) { App.showError(e); return; }
  const { status, rows, fromCache } = data;
  App.showBanner(fromCache);

  const lastRun = Metrics.runDate(status);
  $("#row-count").textContent = fmt(rows.length);
  $("#as-of").textContent = lastRun;

  // ---------- chart styling (colors from CSS variables: light & dark mode) ----------
  const C = { s1: App.cssVar("--series-1"), s2: App.cssVar("--series-2"),
              text: App.cssVar("--text-2"), grid: App.cssVar("--grid") };
  Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
  Chart.defaults.color = C.text;
  Chart.defaults.maintainAspectRatio = false;
  Chart.defaults.animation = false;
  const bar = (label, values, color) => ({ label, data: values, backgroundColor: color,
    borderRadius: 4, borderSkipped: "start", maxBarThickness: 36, categoryPercentage: 0.8, barPercentage: 0.9 });
  const axes = (horizontal, title) => {
    const value = { beginAtZero: true, ticks: { precision: 0 }, grid: { color: C.grid },
                    title: { display: !!title, text: title } };
    const cat = { grid: { display: false }, ticks: { autoSkip: !horizontal } };
    return horizontal ? { x: value, y: cat } : { x: cat, y: value };
  };
  function chart(id, labels, datasets, opts = {}) {
    return new Chart($(id), {
      type: "bar",
      data: { labels, datasets },
      options: {
        indexAxis: opts.horizontal ? "y" : "x",
        scales: axes(opts.horizontal, opts.valueTitle),
        plugins: { legend: { display: datasets.length > 1, position: "top", align: "start" },
                   tooltip: { mode: "index", intersect: false } },
        interaction: { mode: "index", intersect: false },
      },
    });
  }
  function table(id, head, body) {
    $(id).replaceChildren(el("table", {},
      el("thead", {}, el("tr", {}, ...head.map(h => el("th", {}, h)))),
      el("tbody", {}, ...body.map(r => el("tr", {}, ...r.map(c => el("td", {}, c)))))));
  }
  const say = (n, word) => `${fmt(n)} ${word}${n === 1 ? "" : "s"}`;
  const shortDate = d => new Date(d + "T00:00:00Z").toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });

  // ---------- 1. New postings per day ----------
  {
    const s = Metrics.newPerDay(rows);
    const totAll = s.all.reduce((a, b) => a + b, 0), totRole = s.role.reduce((a, b) => a + b, 0);
    const peak = s.all.reduce((best, v, i) => (v > s.all[best] ? i : best), 0);
    $("#s1-h").textContent = totAll
      ? `${say(totAll, "new posting")} since watching began; busiest day ${shortDate(s.dates[peak])} with ${fmt(s.all[peak])}`
      : "No new postings yet beyond what was already open on day one";
    $("#s1-p").textContent =
      `Postings first seen on each day, leaving out first-run postings (those were already open when watching started). ` +
      `${fmt(totRole)} of the ${fmt(totAll)} new postings (${totAll ? pct(totRole / totAll) : "0%"}) are in my role ` +
      `(financial and data analyst titles).`;
    chart("#c1", s.dates.map(shortDate),
      [bar("All postings", s.all, C.s1), bar("In my role", s.role, C.s2)], { valueTitle: "New postings" });
    table("#t1", ["Date", "All postings", "In my role"], s.dates.map((d, i) => [d, fmt(s.all[i]), fmt(s.role[i])]));
  }

  // ---------- 2. Removed postings per day ----------
  {
    const s = Metrics.removedPerDay(rows);
    const tot = s.removed.reduce((a, b) => a + b, 0);
    const peak = s.removed.reduce((best, v, i) => (v > s.removed[best] ? i : best), 0);
    $("#s2-h").textContent = tot
      ? `${say(tot, "posting")} removed so far; most on ${shortDate(s.dates[peak])} (${fmt(s.removed[peak])})`
      : "No postings have been removed yet";
    $("#s2-p").textContent =
      `Postings whose removed date falls on each day: the employer's board stopped listing them on a day the board ` +
      `was read successfully. A board that fails to load never counts as removals. A posting that comes back is ` +
      `reopened and its removed date is cleared, so it no longer counts here.`;
    chart("#c2", s.dates.map(shortDate), [bar("Removed postings", s.removed, C.s1)], { valueTitle: "Removed postings" });
    table("#t2", ["Date", "Removed postings"], s.dates.map((d, i) => [d, fmt(s.removed[i])]));
  }

  // ---------- 3. Open postings per employer ----------
  {
    const s = Metrics.openByEmployer(rows);
    const tot = s.reduce((a, [, n]) => a + n, 0);
    const [topName, topN] = s[0] || ["–", 0];
    $("#s3-h").textContent = s.length
      ? `${topName} has the most open postings: ${fmt(topN)} of ${fmt(tot)} (${pct(topN / tot)})`
      : "No open postings";
    const bottom = s[s.length - 1];
    $("#s3-p").textContent =
      `Open postings at each employer as of the last run (${lastRun}). ` +
      (s.length > 1 ? `The smallest board is ${bottom[0]} with ${fmt(bottom[1])}. ` : "") +
      `Large boards dominate the totals, so the other sections mix many employers of very different size.`;
    chart("#c3", s.map(x => x[0]), [bar("Open postings", s.map(x => x[1]), C.s1)], { horizontal: true, valueTitle: "Open postings" });
    table("#t3", ["Employer", "Open postings"], s.map(([e, n]) => [e, fmt(n)]));
  }

  // ---------- 4. Days open (median) ----------
  {
    const s = Metrics.daysOpen(rows);
    $("#s4-h").textContent = s.values.length
      ? `Removed postings stayed open a median of ${s.median} day${s.median === 1 ? "" : "s"}`
      : "No days-open figure yet: no posting first seen after day one has been removed";
    $("#s4-p").textContent =
      `For postings that were removed and are not first-run postings, days open = removed date − first-seen date. ` +
      `Based on ${say(s.values.length, "posting")}. First-run postings are left out because their true start date is unknown. ` +
      `This figure is short while the history is young: a posting can only show as many days open as the tool has been watching.`;
    const max = s.values.length ? Math.max(...s.values) : 0;
    const bins = Array.from({ length: max + 1 }, (_, d) => d);
    const counts = bins.map(d => s.values.filter(v => v === d).length);
    chart("#c4", bins.map(String), [bar("Removed postings", counts, C.s1)], { valueTitle: "Postings" });
    $("#c4").closest(".chart-box").insertAdjacentElement("afterend",
      el("p", { class: "meta", style: "margin:4px 0 0" }, "x-axis: days open"));
    table("#t4", ["Days open", "Postings"], bins.map((d, i) => [d, fmt(counts[i])]));
  }

  // ---------- 5. Share removed within 7 days ----------
  {
    const s = Metrics.removedWithin7(rows, lastRun);
    $("#s5-h").textContent = s.eligible
      ? `${pct(s.share)} of tracked postings were removed within seven days`
      : `No share yet: no post-day-one posting is at least seven days old`;
    $("#s5-p").textContent =
      `Among postings that are not first-run postings and were first seen on or before ${s.cutoff} ` +
      `(at least seven days before the last run, ${lastRun}), the share whose removed date − first-seen date is ` +
      `seven days or less. ${say(s.eligible, "posting")} qualify; ${fmt(s.quick)} of them were removed within seven days.` +
      (s.eligible ? "" : " The first postings to qualify will be those first seen on the second day of watching, seven days after it.");
    chart("#c5", ["Removed within 7 days", "Still open or removed later"],
      [bar("Postings", [s.quick, s.eligible - s.quick], C.s1)], { valueTitle: "Postings" });
    table("#t5", ["Group", "Postings"], [["Removed within 7 days", fmt(s.quick)],
      ["Still open or removed later", fmt(s.eligible - s.quick)], ["Eligible total", fmt(s.eligible)],
      ["Share", s.share === null ? "–" : pct(s.share)]]);
  }

  // ---------- 6. Top locations ----------
  {
    const s = Metrics.topLocations(rows, 10);
    const open = rows.filter(r => r.status === "open").length;
    $("#s6-h").textContent = s.length
      ? `${s[0][0]} is the most common location, with ${fmt(s[0][1])} open postings (${pct(s[0][1] / open)})`
      : "No open postings";
    $("#s6-p").textContent =
      `The ten most common location values among the ${fmt(open)} open postings. Locations are counted exactly as each ` +
      `employer writes them, so a posting listing several cities ("Chicago, IL; New York, NY") counts as its own location.`;
    chart("#c6", s.map(x => x[0]), [bar("Open postings", s.map(x => x[1]), C.s1)], { horizontal: true, valueTitle: "Open postings" });
    table("#t6", ["Location", "Open postings"], s.map(([l, n]) => [l, fmt(n)]));
  }
})();
