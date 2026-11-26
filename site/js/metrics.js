/* Pure calculations on history rows -- no DOM, no fetch.
 * Every number on the Today, Browse and Market pages comes from these functions,
 * computed in the browser from data/history.csv and data/status.json.
 * The same file also runs in Node (module.exports) so the numbers can be checked
 * against an independent Python calculation (tests/test_market_numbers.py).
 *
 * Rows are objects keyed by the history.csv column names, with string values,
 * exactly as they appear in the file ("true"/"false", "YYYY-MM-DD", "").
 */
(function (root) {
  "use strict";

  // ---------- CSV ----------
  // RFC 4180 parser: handles quoted fields with commas, quotes ("") and newlines.
  function parseCSV(text) {
    const rows = [];
    let field = "", row = [], i = 0, inQuotes = false;
    while (i < text.length) {
      const c = text[i];
      if (inQuotes) {
        if (c === '"') {
          if (text[i + 1] === '"') { field += '"'; i += 2; continue; }
          inQuotes = false; i++; continue;
        }
        field += c; i++; continue;
      }
      if (c === '"') { inQuotes = true; i++; continue; }
      if (c === ",") { row.push(field); field = ""; i++; continue; }
      if (c === "\r") { i++; continue; }
      if (c === "\n") { row.push(field); rows.push(row); row = []; field = ""; i++; continue; }
      field += c; i++;
    }
    if (field !== "" || row.length) { row.push(field); rows.push(row); }
    if (!rows.length) return [];
    const header = rows[0];
    return rows.slice(1).filter(r => r.length === header.length).map(r => {
      const o = {};
      header.forEach((h, j) => { o[h] = r[j]; });
      return o;
    });
  }

  // ---------- dates ----------
  const DAY_MS = 86400000;
  function toDay(s) { return Date.UTC(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8, 10)); }
  function daysBetween(a, b) { return Math.round((toDay(b) - toDay(a)) / DAY_MS); }   // b - a
  function addDays(s, n) { return new Date(toDay(s) + n * DAY_MS).toISOString().slice(0, 10); }
  function runDate(status) { return status.run_time.slice(0, 10); }

  const isTrue = v => v === "true";
  const isOpen = r => r.status === "open";

  /** Every date the history knows about (each successful day appears as some last_seen,
   *  first_seen or removed_date), filled so days with zero changes still show. */
  function allDates(rows) {
    let min = null, max = null;
    for (const r of rows) for (const d of [r.first_seen, r.last_seen, r.removed_date]) {
      if (!d) continue;
      if (min === null || d < min) min = d;
      if (max === null || d > max) max = d;
    }
    const out = [];
    if (min === null) return out;
    for (let d = min; d <= max; d = addDays(d, 1)) out.push(d);
    return out;
  }

  function countBy(rows, keyFn) {
    const m = new Map();
    for (const r of rows) { const k = keyFn(r); m.set(k, (m.get(k) || 0) + 1); }
    return m;
  }

  function median(nums) {
    if (!nums.length) return null;
    const s = [...nums].sort((a, b) => a - b), mid = Math.floor(s.length / 2);
    return s.length % 2 ? s[mid] : (s[mid - 1] + s[mid]) / 2;
  }

  // ---------- Today ----------
  function newOn(rows, day) { return rows.filter(r => r.first_seen === day && !isTrue(r.first_run)); }
  function removedOn(rows, day) { return rows.filter(r => r.removed_date === day); }

  // ---------- Market sections ----------
  // 1. New postings per day (first_run excluded), all and in my role.
  function newPerDay(rows) {
    const dates = allDates(rows);
    const fresh = rows.filter(r => !isTrue(r.first_run));
    const all = countBy(fresh, r => r.first_seen);
    const role = countBy(fresh.filter(r => isTrue(r.in_role)), r => r.first_seen);
    return { dates, all: dates.map(d => all.get(d) || 0), role: dates.map(d => role.get(d) || 0) };
  }

  // 2. Removed postings per day.
  function removedPerDay(rows) {
    const dates = allDates(rows);
    const m = countBy(rows.filter(r => r.removed_date), r => r.removed_date);
    return { dates, removed: dates.map(d => m.get(d) || 0) };
  }

  // 3. Open postings per employer as of the last run (largest first, ties by name).
  function openByEmployer(rows) {
    const m = countBy(rows.filter(isOpen), r => r.employer);
    return [...m.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  }

  // 4. Days open = removed_date - first_seen, for removed, non-first-run postings.
  function daysOpen(rows) {
    const values = rows
      .filter(r => r.status === "removed" && r.removed_date && !isTrue(r.first_run))
      .map(r => daysBetween(r.first_seen, r.removed_date));
    return { values, median: median(values) };
  }

  // 5. Share removed within 7 days, among non-first-run postings first seen
  //    at least 7 days before the last run.
  function removedWithin7(rows, lastRun) {
    const cutoff = addDays(lastRun, -7);
    const eligible = rows.filter(r => !isTrue(r.first_run) && r.first_seen <= cutoff);
    const quick = eligible.filter(r => r.removed_date && daysBetween(r.first_seen, r.removed_date) <= 7);
    return { cutoff, eligible: eligible.length, quick: quick.length,
             share: eligible.length ? quick.length / eligible.length : null };
  }

  // 6. Top locations among open postings (blank location shown as "Not listed").
  function topLocations(rows, n) {
    const m = countBy(rows.filter(isOpen), r => r.location || "Not listed");
    return [...m.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).slice(0, n || 10);
  }

  const api = { parseCSV, daysBetween, addDays, runDate, allDates, median, newOn, removedOn,
                newPerDay, removedPerDay, openByEmployer, daysOpen, removedWithin7, topLocations };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Metrics = api;
})(this);
