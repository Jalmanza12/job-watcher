/* Shared by all three pages: load the data files, small DOM helpers,
 * offline banner, and service-worker registration (PWA). */
(function () {
  "use strict";

  // Data files live next to the pages on GitHub Pages: <site>/data/...
  const STATUS_URL = "data/status.json";
  const HISTORY_URL = "data/history.csv";

  /** Fetch both data files. Online: from the network (the service worker keeps a
   *  copy). Offline: the service worker answers with the last copy it saved. */
  async function loadData() {
    const [sRes, hRes] = await Promise.all([
      fetch(STATUS_URL, { cache: "no-cache" }),
      fetch(HISTORY_URL, { cache: "no-cache" }),
    ]);
    if (!sRes.ok || !hRes.ok) throw new Error("Could not load the data files.");
    const fromCache = sRes.headers.get("X-From-SW-Cache") === "1" || hRes.headers.get("X-From-SW-Cache") === "1";
    const status = await sRes.json();
    const rows = Metrics.parseCSV(await hRes.text());
    return { status, rows, fromCache };
  }

  // ---------- DOM helpers ----------
  const $ = (sel, el) => (el || document).querySelector(sel);
  function el(tag, attrs, ...kids) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (k === "class") n.className = v;
      else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
      else if (v !== null && v !== undefined && v !== false) n.setAttribute(k, v === true ? "" : v);
    }
    for (const k of kids.flat()) if (k !== null && k !== undefined) n.append(k.nodeType ? k : String(k));
    return n;
  }
  const fmt = n => Number(n).toLocaleString("en-US");
  const pct = x => (x * 100).toFixed(1) + "%";

  function formatRunTime(iso) {
    const d = new Date(iso);
    return d.toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" }) + " UTC";
  }

  // Company "logo": initials on a soft color, the same color for an employer everywhere.
  const AVATAR_HUES = [212, 24, 165, 40, 330, 130, 255, 0];
  function avatar(employer) {
    const words = employer.split(/\s+/).filter(Boolean);
    const initials = words.length > 1 ? words[0][0] + words[1][0] : employer.slice(0, 2);
    let h = 0; for (const c of employer) h = (h * 31 + c.charCodeAt(0)) >>> 0;
    const hue = AVATAR_HUES[h % AVATAR_HUES.length];
    return el("span", { class: "avatar", "aria-hidden": "true",
      style: `--h: ${hue}` }, initials.toUpperCase());
  }

  /** A posting as a list item: avatar, title link, employer, location, in-role badge, apply button. */
  function postingItem(r, opts) {
    return el("li", { class: "posting" },
      avatar(r.employer),
      el("div", { class: "body" },
        el("a", { class: "title", href: r.url, target: "_blank", rel: "noopener" }, r.title),
        el("div", { class: "tags" },
          el("span", { class: "meta" }, r.employer),
          r.location ? el("span", { class: "tag" }, r.location) : null,
          opts && opts.firstSeen ? el("span", { class: "tag" }, "first seen " + r.first_seen) : null,
          r.in_role === "true" ? el("span", { class: "badge" }, "In my role") : null)),
      el("a", { class: "btn-apply", href: r.url, target: "_blank", rel: "noopener",
                "aria-label": "Apply: " + r.title }, "Apply"));
  }

  function showBanner(fromCache) {
    const offline = !navigator.onLine || fromCache;
    const b = $("#offline-banner");
    if (b) b.hidden = !offline;
  }

  function showError(err) {
    const main = $("main");
    main.prepend(el("div", { class: "error" },
      "Could not load the job data. If you are offline and have never opened this site online, " +
      "open it once while online. (" + err.message + ")"));
  }

  // Mark the current page in the shared nav bar.
  document.addEventListener("DOMContentLoaded", () => {
    const page = location.pathname.split("/").pop() || "index.html";
    document.querySelectorAll("nav a").forEach(a => {
      if (a.getAttribute("href") === page) a.setAttribute("aria-current", "page");
    });
  });
  window.addEventListener("online", () => showBanner(false));
  window.addEventListener("offline", () => showBanner(true));

  // PWA: register the service worker (needs https or localhost).
  if ("serviceWorker" in navigator) {
    window.addEventListener("load", () => navigator.serviceWorker.register("service-worker.js").catch(() => {}));
  }

  // Chart colors come from CSS variables so light/dark mode stay in sync.
  function cssVar(name) { return getComputedStyle(document.documentElement).getPropertyValue(name).trim(); }

  window.App = { loadData, $, el, fmt, pct, formatRunTime, avatar, postingItem, showBanner, showError, cssVar };
})();
