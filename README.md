# Job Watcher

[![Daily pipeline](https://github.com/Jalmanza12/job-watcher/actions/workflows/daily.yml/badge.svg)](https://github.com/Jalmanza12/job-watcher/actions/workflows/daily.yml)
[![Tests](https://github.com/Jalmanza12/job-watcher/actions/workflows/tests.yml/badge.svg)](https://github.com/Jalmanza12/job-watcher/actions/workflows/tests.yml)

> Status: **pipeline, Issues and website are live.**

A daily pipeline that watches the public job boards of 16 finance/fintech employers,
saves the raw JSON each day, rebuilds a reproducible posting history, opens a GitHub
Issue listing new and removed postings, and publishes a dashboard on GitHub Pages.

## Setup

```bash
git clone https://github.com/Jalmanza12/job-watcher.git
cd job-watcher
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest
```

## Employers

All boards were checked on 2026-11-26 with an unauthenticated request that returned
HTTP 200 and JSON. None returns more than 5,000 postings, so no search term is used.

| Employer | ATS | Board token | Postings (2026-11-26) |
|---|---|---|---|
| Robinhood | Greenhouse | robinhood | 162 |
| Stripe | Greenhouse | stripe | 768 |
| Affirm | Greenhouse | affirm | 216 |
| SoFi | Greenhouse | sofi | 58 |
| Chime | Greenhouse | chime | 77 |
| Brex | Greenhouse | brex | 270 |
| Coinbase | Greenhouse | coinbase | 256 |
| Toast | Greenhouse | toast | 300 |
| Carta | Greenhouse | carta | 81 |
| Block | Greenhouse | block | 183 |
| Jane Street | Greenhouse | janestreet | 219 |
| Point72 | Greenhouse | point72 | 200 |
| Ramp | Ashby | ramp | 183 |
| Plaid | Ashby | plaid | 144 |
| Wealthsimple | Ashby | wealthsimple | 37 |
| Palantir | Lever | palantir | 305 |

Endpoints:
- Greenhouse: two requests, both saved in the raw file as `{"jobs": ..., "departments": ...}`
  - `GET https://boards-api.greenhouse.io/v1/boards/<token>/jobs` — the complete list of open postings
  - `GET https://boards-api.greenhouse.io/v1/boards/<token>/departments` — only used to look up department names.
    It cannot be used alone: it silently omits jobs with no department (found for Point72 on 2026-11-26).
- Ashby: `GET https://api.ashbyhq.com/posting-api/job-board/<token>`
- Lever: `GET https://api.lever.co/v0/postings/<token>?mode=json`

### How each ATS maps to the common columns

| Common column | Greenhouse | Ashby | Lever |
|---|---|---|---|
| `source_id` | `id` | `id` | `id` |
| `title` | `title` | `title` | `text` |
| `location` | `location.name` | `location` | `categories.location` |
| `department` | name of the department listing the job (blank if none) | `department` | `categories.department`, else `categories.team` |
| `posted_date` | `first_published` → UTC date | `publishedAt` → UTC date | `createdAt` (milliseconds) → UTC date |
| `url` | `absolute_url` | `jobUrl` | `hostedUrl` |

Parsing rules: whitespace in text is trimmed and collapsed; missing fields become blank;
postings with no id or no title are skipped; Ashby jobs with `isListed: false` are skipped;
duplicate ids within one response are kept once. Any HTTP error, timeout, invalid JSON or
unexpected response shape makes the whole source fail for that run (it never counts as
"all jobs removed").

Live check of every source (calls the real APIs, saves nothing): `python -m src.check_sources`

## Title rule (`in_role`)

My role is **financial and data analyst work at internship, entry and mid level**, across four
areas: corporate finance / FP&A, data / BI analytics, investing / markets, and accounting /
tax / risk. Engineers, data scientists and manager-and-above jobs are not in my role.

The rule lives in `src/roles.py` and reads **only the job title**, lower-cased, matching whole
words, in this order:

1. **Senior-level word → out.** `manager`, `mgr`, `lead`, `director`, `head`, `vp`,
   `vice president`, `president`, `chief`, `principal`, `staff`, `executive director`.
   ("Senior Analyst" and "Senior Associate" stay in: that is mid level.)
2. **Strong phrase → in.** `fp&a`, `fp & a`, `financial planning`, `financial analyst`,
   `finance analyst`, `financial data analyst`, `data analyst`, `business intelligence`,
   `strategic finance`, `quantitative analyst`, `quant analyst`, `investment analyst`,
   `credit analyst`.
3. **Exclude word → out.** `engineer`, `engineering`, `developer`, `scientist`, `security`,
   `cyber`, `threat`, `systems analyst`, `it`, `network`, `site reliability`, `compliance`, `kyc`,
   `kyb`, `aml`, `edd`, `financial crimes`, `fraud`, `scam`, `complaints`, `privacy`,
   `account executive`, `sales development`, `recruiter`, `talent`, `compensation`, `hris`,
   `procurement`, `sourcing`, `product manager`.
4. **`analytics` → in** (e.g. "Marketing Analytics Intern").
5. **`analyst` plus a finance/data word → in.** Words: finance, financial, financing, data,
   business, investment, credit, risk, quantitative, quant, treasury, pricing, revenue,
   monetization, accounting, valuation, tax, cost, accounts payable, accounts receivable, ar,
   reporting, insights, portfolio, fund, equity, capital, macro, sector, research, fundamental,
   trading, banking, deal, economic, strategy, forecasting, budget, payments, audit.
6. **Anything else → out.**

Examples: "Senior Financial Analyst, FP&A" → in; "Fund Reporting Analyst" → in; "Investment
Analyst MBA Intern" → in; "Strategic Finance Manager" → out (manager); "Security Analyst" →
out; "Analytics Engineer" → out; "Senior Analyst" (no domain word) → out.
On the 2026-11-30 data the rule marks 103 of 3,448 open postings as in my role.
Because history is rebuilt from raw files, changing the rule re-classifies every day of history.

**Location** is deliberately *not* part of `in_role` (the assignment asks for a title rule).
I am looking for US jobs, so the Browse page has a **US only** filter, on by default, that keeps
postings whose location names the US, a US state (name or code) or a major US city; a posting
listing several places counts if any of them is in the US (`isUS` in `site/js/metrics.js`).

## History (`data/history.csv`)

**Command that builds the history file from the raw files:**

```bash
python -m src.history
```

`src/history.py` never reads the existing `history.csv`. It replays every raw file, oldest date
first, so deleting `history.csv` and running the command again produces the identical file.

For each date, for each source **that has a raw file on that date**:

| Situation | Result |
|---|---|
| Posting listed for the first time | `first_seen` = that date, `status` = open; `first_run` = true if this is the source's first raw file |
| Posting listed again | `last_seen` = that date, `status` = open, `removed_date` cleared, `first_seen` unchanged |
| Previously open posting no longer listed | `status` = removed, `removed_date` = that date |
| Source has **no** raw file that day (it failed) | nothing changes for its postings |

One row per posting, sorted by `posting_id` (`<source>:<source_id>`). Descriptive columns
(title, location, …) and `in_role` reflect the latest version of the posting. `in_role` and
`first_run` are written as `true`/`false`; dates are UTC `YYYY-MM-DD`; columns a source does not
provide are left empty.

Columns: `posting_id, source, source_id, employer, title, location, department, posted_date, url,
in_role, first_run, first_seen, last_seen, status, removed_date`.

## Status file (`data/status.json`)

`python -m src.status` (run after the history build) writes:

| Key | Meaning | Computed from |
|---|---|---|
| `run_time` | UTC time of the latest run | latest `data/runs/<date>.json` |
| `first_run_date` | date of the earliest raw file | `data/raw/` |
| `days_with_success` | number of different dates with a raw file | `data/raw/` |
| `open` | postings with status open | `history.csv` |
| `new_today` | first seen on the latest run date, excluding first-run postings | `history.csv` |
| `removed_today` | removed on the latest run date | `history.csv` |
| `sources` | `name`, `ok`, `count` for every source in the latest run | latest run record |
## GitHub Actions

| Workflow | Trigger | What it does |
|---|---|---|
| `.github/workflows/daily.yml` | four times a day (00:17, 06:17, 12:17, 18:17 UTC) + manual "Run workflow" | checkout → Python 3.12 → install → collect → build history → write status → open/update Issue → commit & push `data/` |
| `.github/workflows/tests.yml` | every push and pull request | runs `pytest -v` |

The daily workflow uses the built-in `GITHUB_TOKEN` (no stored credentials) with
`contents: write` and `issues: write` permissions. A `concurrency` group stops two runs from
writing data at once. GitHub frequently starts scheduled runs hours late (6–10 hours were observed in the first
week), so the workflow is scheduled four times a day to make sure every UTC date gets a run.
Because a same-day run replaces that day's raw files and updates that day's Issue, a date with
several runs still counts once.

GitHub may start scheduled runs late, and it pauses scheduled workflows in a repository with no
activity for 60 days; re-enable it from the Actions tab if that ever happens.

## GitHub Issues

`python -m src.issue` (run by the daily workflow) opens one Issue per day, **titled with the run's
UTC date** (e.g. `2026-11-27`) and labelled `daily-report`. The Issue lists every new posting
(first seen that day, excluding first-run postings) and every removed posting, each as a link
with its employer and location; in-role postings are listed first and marked ⭐. It also shows
the counts and any failed sources.

- It is opened every day, even when nothing changed ("_None today._").
- A second run on the same day **updates** that day's Issue instead of opening another.
- Every other open `daily-report` Issue (the previous day's) is closed.
- Authentication uses the workflow's built-in `GITHUB_TOKEN` (`issues: write` permission); no
  credentials are stored in the repository.
- Very large days are truncated below GitHub's 65,536-character limit with a note.
- Preview locally without posting: `python -m src.issue --dry-run`

## Website (GitHub Pages)

Live site: **https://jalmanza12.github.io/job-watcher/**

The site is plain HTML, CSS and JavaScript (no build framework). Every page fetches
`data/status.json` and `data/history.csv` in the browser and does all calculations there
(`site/js/metrics.js`), so nothing on the site is hard-coded. All three pages share one
navigation bar, one stylesheet and one set of fonts (Inter) and colors, with a dark mode that
follows the device setting. Postings show a company initial badge, location and date tags, and an Apply button.

| Page | What it shows |
|---|---|
| **Today** (`index.html`) | "Jobs for you": the newest open in-role US postings with a link to Browse; time of the last run; the status (✓ count / ✗ failed) of every source; days with a successful run, open, new today and removed today (from `status.json`); the lists of new and removed postings in the latest run, with links, and an All postings / My jobs (US) switch |
| **Browse** (`browse.html`) | Open postings with: In my role (default) / All postings switch; US only filter (on by default); employer, location and days-open filters; title search; sort by first-seen date (newest/oldest); an Apply link on every posting; a ☆/★ star that saves the posting to a shortlist in `localStorage` (survives reloads) and a "Shortlist only" view |
| **Market** (`market.html`) | Six findings, each with a heading that states the finding (computed live), an explanatory paragraph, a chart (Chart.js) and a data table |

Market definitions (implemented in `site/js/metrics.js`):

1. **New postings per day** – rows with `first_run = false`, counted by `first_seen`; all postings and in-role postings.
2. **Removed postings per day** – rows counted by `removed_date`.
3. **Open postings per employer** – rows with `status = open`, counted by employer.
4. **Days open** – for rows with `status = removed` and `first_run = false`: `removed_date − first_seen` in days; the median is reported.
5. **Share removed within seven days** – among rows with `first_run = false` and `first_seen ≤ last run − 7 days`, the share with a removed date and `removed_date − first_seen ≤ 7`.
6. **Top locations** – the ten most common `location` values among open rows (blank shown as "Not listed").

The "last run" is the date of `run_time` in `status.json`. Early in the project some sections
show "not enough history yet": e.g. section 5 needs postings first seen at least seven days
after watching started.

**Deployment.** `.github/workflows/pages.yml` runs `python -m src.build_site`, which copies
`site/` plus `data/history.csv` and `data/status.json` into `_site/`, and publishes it with
GitHub Pages (source: GitHub Actions). It runs on every push to `main`, and the daily pipeline
calls it after committing new data.

Run the site locally:

```bash
python -m src.build_site
python -m http.server -d _site 8000     # open http://localhost:8000
```

## PWA and offline use

- `site/manifest.webmanifest` – name, colors, start page and icons (192 px, 512 px and a
  maskable 512 px icon), so browsers offer **Install app**.
- `site/service-worker.js` – pre-caches the pages, CSS, JavaScript, Chart.js and icons when it
  installs, then answers every request **network first**: online, pages and data files come
  from the network and a copy is saved; offline, the saved copy is served, so the site opens
  and shows the last data it loaded, with an "Offline" banner.

To install: open the live site in Chrome or Edge → install icon in the address bar (or menu →
*Install Job Watcher*). To test offline: open the site once online, then DevTools → Network →
*Offline* and reload.
## Testing

```bash
pytest -v
```

All tests use local fixture data or temporary folders, never the live job boards, so they are
deterministic. GitHub Actions runs them on every push (`.github/workflows/tests.yml`, badge at
the top).

| Test file | Covers |
|---|---|
| `tests/test_config.py` | watch list (≥ 15 sources, unique names) and the fixed file paths |
| `tests/test_adapters.py` | conversion of each ATS (Greenhouse, Ashby, Lever) to the common columns; HTTP errors, timeouts, bad JSON, unexpected shapes, missing fields |
| `tests/test_collect.py` | raw files for successes only, failures don't stop the run, empty boards, same-day re-runs |
| `tests/test_roles.py` | the title rule, with real titles in and out of role |
| `tests/test_history.py` | first_seen, last_seen, first_run, removal, reopening, failed-source days, late-starting sources, CSV format, reproducibility |
| `tests/test_status.py` | status.json counts |
| `tests/test_issue.py` | Issue text, create / update same day / close previous |
| `tests/test_site_filters.py` | the Browse "US only" location check on real location strings |
| `tests/test_market_numbers.py` | runs `site/js/metrics.js` in Node and checks every Market number against an independent Python calculation (synthetic multi-week history and the real `history.csv`) |

## Repository structure (so far)

| Path | Purpose |
|---|---|
| `README.md` | This file: how the project works and what every file does |
| `.gitignore` | Keeps the virtual environment, caches and the built `_site/` out of git |
| `src/__init__.py` | Marks `src/` as a Python package so modules run as `python -m src.<name>` |
| `src/config.py` | Fixed file paths, HTTP settings, history column order |
| `src/sources.py` | The 16 watched employers plus verified backups |
| `src/log.py` | Shared UTC console logging |
| `src/adapters.py` | Fetches each board's JSON and converts it to the common posting columns |
| `src/collect.py` | Daily collection: saves raw files for successful sources, records failures |
| `src/roles.py` | The title rule that sets `in_role` |
| `src/history.py` | Rebuilds `data/history.csv` from the raw files only |
| `src/status.py` | Writes `data/status.json` for the latest run |
| `src/issue.py` | Opens/updates the daily Issue and closes the previous one |
| `src/check_sources.py` | Live smoke test: prints job counts and missing-field counts per source |
| `tests/test_adapters.py` | Conversion and error-handling tests for every ATS (no network) |
| `tests/test_collect.py` | Collector tests: failures, empty boards, same-day re-runs |
| `tests/test_roles.py` | Title rule examples (in and out of role) |
| `tests/test_history.py` | first_seen, last_seen, removal, reopening, failed sources, reproducibility |
| `tests/test_status.py` | status.json counts |
| `tests/test_issue.py` | Issue text and create/update/close logic (fake GitHub) |
| `tests/fixtures/*.json` | Trimmed real responses from 2026-11-26 used by the tests |
| `tests/test_config.py` | Checks the watch list and fixed paths |
| `pytest.ini` | pytest settings (test folder, import path) |
| `requirements.txt` | Pinned Python dependencies |
| `data/raw/<date>/<source>.json.gz` | Daily compressed raw responses (filled by the pipeline) |
| `data/history.csv` | One row per posting ever seen (built from raw files) |
| `data/status.json` | Summary of the latest run |
| `data/runs/<date>.json` | Result (ok/count/error) of every source for that day's latest run |
| `.github/workflows/daily.yml` | Daily pipeline workflow |
| `.github/workflows/tests.yml` | Runs the tests on every push |
| `.github/workflows/pages.yml` | Builds and deploys the site to GitHub Pages |
| `src/build_site.py` | Assembles `_site/` (site files + data files) for GitHub Pages |
| `site/index.html` | Today page |
| `site/browse.html` | Browse page |
| `site/market.html` | Market page |
| `site/css/style.css` | Shared fonts, colors, navigation and layout for all pages |
| `site/js/metrics.js` | All calculations (CSV parsing, Today lists, Market sections); also runs in Node for tests |
| `site/js/common.js` | Loads the data files, offline banner, shared helpers, service-worker registration |
| `site/js/today.js` | Fills the Today page |
| `site/js/browse.js` | Browse filters, search, sort and the localStorage shortlist |
| `site/js/market.js` | Builds the six Market sections and charts |
| `site/vendor/chart.umd.min.js` | Chart.js 4.4.1 (MIT), kept in the repo so charts also work offline |
| `site/manifest.webmanifest` | Web app manifest (installable PWA) |
| `site/service-worker.js` | Offline support: network-first with a cached fallback |
| `site/icons/*.png` | App icons |
| `site/fonts/inter-latin-wght-normal.woff2` | Inter font (variable weight), kept in the repo so the site looks the same offline |
| `site/fonts/LICENSE-OFL.txt` | Inter's SIL Open Font License |
| `tests/test_market_numbers.py` | Market numbers (JavaScript) vs an independent Python calculation |
| `tests/test_site_filters.py` | Browse "US only" location check |
| `.gitattributes` | Marks raw `.json.gz` files as binary for git |
