# Job Watcher

[![Daily pipeline](https://github.com/Jalmanza12/job-watcher/actions/workflows/daily.yml/badge.svg)](https://github.com/Jalmanza12/job-watcher/actions/workflows/daily.yml)
[![Tests](https://github.com/Jalmanza12/job-watcher/actions/workflows/tests.yml/badge.svg)](https://github.com/Jalmanza12/job-watcher/actions/workflows/tests.yml)

> Status: **pipeline, Issues and website are live.**

A daily pipeline that watches the public job boards of 30 employers in Northwest Arkansas,
Dallas / Texas and Kansas / Kansas City,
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

The watch list targets the job market for a **Walton College (University of Arkansas) business
analytics graduate**: employers in **Northwest Arkansas, Dallas / Texas and Kansas / Kansas City**,
across retail & consumer goods, logistics & food, banking & finance, and consulting & accounting.
Every board was checked on 2026-11-30 with an unauthenticated request that returned JSON.

| Region | Employer | ATS | Board (host / site) | Search term | Whole board (2026-11-30) |
|---|---|---|---|---|---|
| NW Arkansas | Walmart (incl. Sam's Club) | Workday | walmart.wd504 / WalmartExternal | `analyst` | 621 |
| NW Arkansas | Tyson Foods | Workday | tysonfoods.wd5 / TSN | `analyst` | 694 |
| NW Arkansas | J.B. Hunt | Workday | jbhunt.wd501 / Careers | — (search broken; whole board) | 405 |
| Arkansas | Simmons Bank | Workday | simmonsbank.wd5 / SimmonsCareers | `analyst` | 145 |
| NWA supplier | P&G | Workday | pg.wd5 / 1000 | `analyst` | 869 |
| NWA supplier | Kraft Heinz | Workday | heinz.wd1 / KraftHeinz_Careers | `analyst` | 949 |
| NWA supplier | Mars | Workday | mars.wd3 / External | `analyst` | 994 |
| NWA supplier | J.M. Smucker | Workday | smucker.wd5 / US_External_Careers | `analyst` | 121 |
| Dallas | AT&T | Workday | att.wd1 / ATTGeneral | `analyst` | 1,027 |
| Dallas | Toyota (North America HQ, Plano) | Workday | toyota.wd503 / TMNA | `analyst` | 125 |
| Dallas | McKesson | Workday | mckesson.wd3 / External_Careers | `analyst` | 690 |
| Dallas | Kimberly-Clark | Workday | kimberlyclark.wd1 / GLOBAL | `analyst` | 135 |
| Dallas | Capital One | Workday | capitalone.wd12 / Capital_One | `analyst` | 2,052 |
| Dallas | Fidelity | Workday | fmr.wd1 / FidelityCareers | `analyst` | 846 |
| Kansas | T-Mobile | Workday | tmobile.wd1 / External | `analyst` | 84 |
| Kansas City | Commerce Bank | Workday | commercebank.wd1 / CommerceJobs | `analyst` | 154 |
| Kansas | Netsmart | Workday | ntst.wd1 / Careers | `analyst` | 64 |
| Consulting | PwC (US experienced hires) | Workday | pwc.wd3 / US_Experienced_Careers | `analyst` | 616 |
| Consulting | Baker Tilly | Workday | bakertilly.wd5 / BTCareers | `analyst` | 588 |
| Consulting | RSM | Workday | rsm.wd1 / RSMCareers | `analyst` | 639 |
| Consulting | Protiviti | Workday | roberthalf.wd1 / ProtivitiNA | `analyst` | 152 |
| Consulting | Crowe | Workday | crowe.wd12 / External_Careers | `analyst` | 152 |
| Dallas | Pariveda (consulting) | Ashby | api.ashbyhq.com … /pariveda | — | 24 |
| Dallas | Match Group | Lever | api.lever.co … /matchgroup | — | 73 |
| Texas | Tecovas (Austin) | Greenhouse | boards-api.greenhouse.io … /tecovas | — | 60 |
| Texas | HighRadius (Houston) | Greenhouse | boards-api.greenhouse.io … /highradius | — | 61 |
| Kansas City | PayIt | Greenhouse | boards-api.greenhouse.io … /payit | — | 7 |
| Retail / CPG data | Crisp | Ashby | api.ashbyhq.com … /crisp | — | 27 |
| Retail / CPG data | SPINS | Greenhouse | boards-api.greenhouse.io … /spins | — | 10 |
| E-commerce for brands | Pattern | Lever | api.lever.co … /pattern | — | 87 |

Workday hosts end in `.myworkdayjobs.com`. The Greenhouse, Lever and Ashby boards use the
endpoints described under *Retired sources* below and are read in full (no search term).

**Reliability.** Workday rate-limits requests from GitHub Actions (HTTP 429) as a policy: on
2026-11-30 only 6 of 22 Workday employers got through from GitHub, while 19 of 22 did from a home
connection. The pipeline does not try to get around that. Each day, every Workday employer that
answers is collected, and the others are recorded as failed (`ok: false`, no raw file, no
removals). The 8 Greenhouse / Lever / Ashby employers have succeeded on every GitHub run. Backups (verified, not collected): Target
(target.wd5 / targetcareers, search `analyst`) and Cboe (cboe.wd1 / External_Career_CBOE).

**Search term: `analyst` (every board).** Two reasons:

1. Workday never reports or pages through more than 2,000 results, and the Walmart and T-Mobile
   boards are far larger (each reports exactly 2,000; their store and retail jobs alone exceed
   5,000). The complete board cannot be read, so, as the assignment requires for boards over
   5,000 postings, they are requested with the search term `analyst` (621 and 84 postings).
2. Workday rate-limits requests from GitHub Actions heavily: on 2026-11-30 a run that read every
   board in full got HTTP 429 from 8 of 22 employers and ran out of time. Requesting `analyst`
   cuts the number of requests by about 85% and still returns every posting that can be in my
   role (the title rule only accepts analyst-type titles). So "all postings" on the site means
   all postings each employer's board returns for `analyst`.

**Endpoint method (Workday).** Each board is read with unauthenticated
`POST https://<host>/wday/cxs/<tenant>/<site>/jobs` requests with the JSON body
`{"limit": 20, "offset": N, "searchText": "<term or empty>", "appliedFacets": {}}`, page by page
until every posting reported in `total` has been read. Requests pause 1.5 seconds between pages
(longer after a rate-limit answer), employers on the same Workday data center (`wd1`, `wd3`, …) are
read one at a time, and HTTP 429 / 5xx / timeouts are retried up to three times with back-off.
Each employer may take at most 4 minutes and the whole collection step at most 20 minutes; an
employer still unfinished then fails for that run (no raw file, no removals), so a slow,
rate-limited day can never stop the run from finishing and committing. If any page still fails, or
fewer postings come back than `total` (allowing 1% drift while paging), the whole source fails for
that run: a partial list would wrongly mark real jobs as removed. The raw file stores every page
response unchanged plus the request settings and the UTC fetch time:
`{"fetched_at", "request", "total", "pages": [...]}`.

| Common column | Workday field |
|---|---|
| `source_id` | requisition id at the end of `externalPath` (e.g. `R-2445668`) |
| `title` | `title` |
| `location` | `locationsText` (multi-location postings read e.g. "2 Locations") |
| `department` | not provided by the list → empty |
| `posted_date` | from `postedOn`: "Posted Today / Yesterday / N Days Ago" counted back from the fetch date; "30+ Days Ago" is not exact → empty |
| `url` | `https://<host>/<site>` + `externalPath` |

Not usable (checked 2026-11-30): Harvest Group (Workable board with 0 open jobs), Accenture
(Workday caps at 2,000 even with search terms), Charles Schwab (HTTP 401), Garmin, Evergy, Koch,
Spirit AeroSystems, Black & Veatch, Arvest, ArcBest, Southwest, KPMG (no public JSON job board found).

**Retired sources.** From 2026-11-26 to 2026-11-29 the tool watched 16 fintech employers on
Greenhouse (Robinhood, Stripe, Affirm, SoFi, Chime, Brex, Coinbase, Toast, Carta, Block, Jane Street,
Point72), Ashby (Ramp, Plaid, Wealthsimple) and Lever (Palantir). They were replaced on 2026-11-30 to
focus on my target region. Their raw files remain in `data/raw/` (they record that the pipeline
ran on those dates and count toward `days_with_success`), and the Greenhouse/Ashby/Lever adapters
remain so they can still be read, but the history builder only uses raw files of the **current**
watch list. Otherwise their postings could never be marked removed and would stay "open" forever.

Live check of every source (calls the real APIs, saves nothing): `python -m src.check_sources`

## Title rule (`in_role`)

My role is **financial and data analyst work at internship, entry and mid level**: corporate
finance / FP&A, data / BI analytics, investing / markets, accounting / tax / risk, and the retail &
supply-chain analytics jobs at the heart of the Northwest Arkansas market (category, CPFR, supply
chain, sales, merchandising). Engineers, data scientists, IT systems analysts and
manager-and-above jobs are not in my role.

The rule lives in `src/roles.py` and reads **only the job title**, lower-cased, matching whole
words, in this order:

1. **Senior-level word → out.** `manager`, `mgr`, `lead`, `director`, `head`, `vp`,
   `vice president`, `president`, `chief`, `principal`, `staff`, `executive director`.
   ("Senior Analyst" and "Senior Associate" stay in: that is mid level.)
2. **Strong phrase → in.** `fp&a`, `fp & a`, `financial planning`, `financial analyst`,
   `finance analyst`, `financial data analyst`, `data analyst`, `business intelligence`,
   `strategic finance`, `quantitative analyst`, `quant analyst`, `investment analyst`,
   `credit analyst`, `supply chain analyst`, `category analyst`, `pricing analyst`.
3. **Exclude word → out.** `engineer`, `engineering`, `developer`, `scientist`, `security`,
   `cyber`, `threat`, `systems analyst`, `it`, `network`, `site reliability`, `compliance`, `kyc`,
   `kyb`, `aml`, `edd`, `financial crimes`, `fraud`, `scam`, `complaints`, `privacy`,
   `account executive`, `sales development`, `recruiter`, `talent`, `compensation`, `hris`,
   `product manager`.
4. **`analytics` → in** (e.g. "Marketing Analytics Intern").
5. **`analyst` plus a finance/data word → in.** Words: finance, financial, financing, data,
   business, investment, credit, risk, quantitative, quant, treasury, pricing, revenue,
   monetization, accounting, valuation, tax, cost, accounts payable, accounts receivable, ar,
   reporting, insights, portfolio, fund, equity, capital, macro, sector, research, fundamental,
   trading, banking, deal, economic, strategy, forecasting, budget, payments, audit, supply chain,
   category, cpfr, sales, merchandising, ecommerce, e-commerce, procurement, sourcing, inventory,
   demand, planning, replenishment, marketing, logistics, transportation, retail, customer.
6. **Anything else → out.**

Examples: "Senior Financial Analyst, FP&A" → in; "Senior Analyst - Walmart CPFR" → in;
"Sr Analyst Finance - Corporate" (Tyson) → in; "Senior Data Analyst" (Walmart) → in;
"Senior Manager, Advanced Analytics" → out (manager); "Systems Analyst" → out (IT);
"Analytics Engineer" → out; "Senior Analyst" (no domain word) → out.
Because history is rebuilt from raw files, changing the rule re-classifies every day of history.

**Location** is deliberately *not* part of `in_role` (the assignment asks for a title rule).
Instead the site has a **Where** filter (`isMyArea` / `isUS` in `site/js/metrics.js`). Its default,
**My area**, keeps postings in Arkansas, Texas, Kansas or the Kansas City area (state names, the
codes AR/TX/KS, and city names such as Bentonville, Dallas, Plano, Overland Park, Wichita);
**Anywhere in the US** and **Anywhere** widen it. Postings listed only as "N Locations" name no
place, so they appear only under *Anywhere*.

## Raw data (`data/raw/<date>/<source>.json.gz`)

`python -m src.collect` runs at the start of every pipeline run. It:

1. takes the current **UTC** date,
2. calls every source independently (several at once, but never two on the same Workday data
   center),
3. on success saves the response, unchanged and gzip-compressed, to
   `data/raw/<UTC_DATE>/<source>.json.gz`:
   - Workday: `{"fetched_at", "request", "total", "pages": [<every page response>]}`
   - Greenhouse: `{"jobs": <jobs response>, "departments": <departments response>}`
   - Ashby / Lever: the single response,
4. on failure (HTTP error, rate limit, timeout, time budget, invalid JSON, unexpected shape, an
   incomplete Workday read, or 0 postings) writes **no new file** for that source, logs the error
   and continues with the next source,
5. records the result of every source, success or failure (`ok`, `count`, `error`), in
   `data/runs/<UTC_DATE>.json`.

**A raw file existing is the definition of a successful source-day.** The history builder only
makes removal decisions for a source on dates where its raw file exists, so a failed source is
never mistaken for all of its jobs being removed.

Same-day re-runs **replace** that day's raw files with their new responses: a success overwrites
the file. A failure writes no file, so an earlier successful file from the same day is kept.
Workday blocks GitHub Actions at random (one run gets Capital One, the next does not), and
deleting a good observation because a later run was blocked would throw real data away. Each day
still counts once and its Issue is updated, not duplicated. Files are written atomically (temp
file + rename) and gzip timestamps are zeroed, so identical responses give identical bytes.

The collector always exits normally (even if every source fails), so the run still finishes and
commits its record.

Testing options: `python -m src.collect --date 2026-11-26 --raw-dir /some/tmp/raw --runs-dir /some/tmp/runs`

## History (`data/history.csv`)

**Command that builds the history file from the raw files:**

```bash
python -m src.history
```

`src/history.py` never reads the existing `history.csv`. It replays every raw file of the
current watch list (see *Retired sources*), oldest date first, so deleting `history.csv` and running the command again produces the identical file.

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
| `sources` | `name`, `ok`, `count` for every source in the latest run (plus `employer`, the display name the website shows) | latest run record |
## GitHub Actions

| Workflow | Trigger | What it does |
|---|---|---|
| `.github/workflows/daily.yml` | four times a day (00:17, 06:17, 12:17, 18:17 UTC) + manual "Run workflow" | checkout → Python 3.12 → install → collect → build history → write status → open/update Issue → commit & push `data/` |
| `.github/workflows/mac.yml` | started by my Mac (see below) + manual | the same pipeline on a self-hosted runner on my Mac, which Workday does not block |
| `.github/workflows/tests.yml` | every push and pull request | runs `pytest -v` |

The daily workflow uses the built-in `GITHUB_TOKEN` (no stored credentials) with
`contents: write` and `issues: write` permissions. A `concurrency` group stops two runs from
writing data at once. GitHub frequently starts scheduled runs hours late (6–10 hours were observed in the first
week), so the workflow is scheduled four times a day to make sure every UTC date gets a run.
Because a same-day run replaces that day's raw files and updates that day's Issue, a date with
several runs still counts once.

GitHub may start scheduled runs late, and it pauses scheduled workflows in a repository with no
activity for 60 days; re-enable it from the Actions tab if that ever happens.

### Mac runner (self-hosted) for the Workday employers

Workday blocks GitHub-hosted runners: on 2026-11-30 a diagnostic sent single requests 5 seconds
apart from GitHub Actions and 18–20 of the 22 Workday boards answered HTTP 429, while the same
boards answered from a home connection. So the pipeline also runs as a GitHub Actions workflow on a
**self-hosted runner on my Mac** (`.github/workflows/mac.yml`, runner label `mac-workday`):

- The runner (`~/actions-runner`, outside the repo) runs as a login service and only takes jobs
  labelled `mac-workday`.
- `scripts/mac_trigger.sh`, scheduled by the launchd job `scripts/com.jobwatcher.trigger.plist`
  at 8:30, 12:30 and 17:30 local time (and after the Mac wakes), starts `mac.yml` with
  `gh workflow run`, so a job is only queued while the Mac is awake. It skips if a Mac run
  started in the last 3 hours.
- `mac.yml` and `daily.yml` share one concurrency group, so they never write data at the same time.
- `daily.yml` keeps running on GitHub's own runners as the backup that guarantees a run every day
  even if the Mac is off. Results are merged per day: a source that fails in a later run keeps the
  day's earlier successful raw file and record (`"kept": true` in `data/runs/<date>.json`).
- Security: a public repository with a self-hosted runner could let someone's pull request run code
  on the Mac, so the repository requires approval before workflows from any outside contributor run
  (never approve one), and no workflow runs on `pull_request` on the self-hosted runner.

First Mac run (2026-11-30): 27 of 30 sources succeeded, versus 13 of 30 on GitHub's runners.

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
| **Today** (`index.html`) | "Jobs for you": the newest open in-role postings in my area with a link to Browse; time of the last run; the status (✓ count / ✗ failed) of every source; days with a successful run, open, new today and removed today (from `status.json`); the lists of new and removed postings in the latest run, with links, and an All postings / My jobs (my area) switch |
| **Browse** (`browse.html`) | Open postings with: In my role (default) / All postings switch; Where filter (My area by default, US, Anywhere); employer, location and days-open filters; title search; sort by first-seen date (newest/oldest); an Apply link on every posting; a ☆/★ star that saves the posting to a shortlist in `localStorage` (survives reloads) and a "Shortlist only" view |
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
| `tests/test_workday.py` | Workday conversion, relative posted dates, paging, retries, incomplete reads |
| `tests/conftest.py` | Test setup: lets the history tests use two retired sources' formats |
| `tests/test_workday.py` | conversion of the Workday source format (used by every current source) to the common columns; relative posted dates; paging, retries, rate limits and incomplete reads |
| `tests/test_adapters.py` | conversion of each Greenhouse, Ashby and Lever source to the common columns; HTTP errors, timeouts, bad JSON, unexpected shapes, missing fields |
| `tests/test_collect.py` | raw files for successes only, failures don't stop the run, empty boards, same-day re-runs |
| `tests/test_roles.py` | the title rule, with real titles in and out of role |
| `tests/test_history.py` | first_seen, last_seen, first_run, removal, reopening, failed-source days, late-starting sources, CSV format, reproducibility |
| `tests/test_status.py` | status.json counts |
| `tests/test_issue.py` | Issue text, create / update same day / close previous |
| `tests/test_site_filters.py` | the Browse "My area" and "US" location checks on real location strings |
| `tests/test_market_numbers.py` | runs `site/js/metrics.js` in Node and checks every Market number against an independent Python calculation (synthetic multi-week history and the real `history.csv`) |

## Repository structure

| Path | Purpose |
|---|---|
| `README.md` | This file: how the project works and what every file does |
| `.gitignore` | Keeps the virtual environment, caches and the built `_site/` out of git |
| `src/__init__.py` | Marks `src/` as a Python package so modules run as `python -m src.<name>` |
| `src/config.py` | Fixed file paths, HTTP settings, history column order |
| `src/sources.py` | The 30 watched employers, verified backups, and the retired sources |
| `src/log.py` | Shared UTC console logging |
| `src/adapters.py` | Fetches each board's JSON (Workday paging; Greenhouse/Ashby/Lever for retired sources) and converts it to the common columns |
| `src/collect.py` | Daily collection: saves raw files for successful sources, records failures |
| `src/roles.py` | The title rule that sets `in_role` |
| `src/history.py` | Rebuilds `data/history.csv` from the raw files only |
| `src/status.py` | Writes `data/status.json` for the latest run |
| `src/issue.py` | Opens/updates the daily Issue and closes the previous one |
| `src/check_sources.py` | Live smoke test: prints job counts and missing-field counts per source |
| `tests/test_workday.py` | Workday conversion, relative posted dates, paging, retries, incomplete reads |
| `tests/conftest.py` | Test setup: lets the history tests use two retired sources' formats |
| `tests/test_adapters.py` | Conversion and error-handling tests for every ATS (no network) |
| `tests/test_collect.py` | Collector tests: failures, empty boards, same-day re-runs |
| `tests/test_roles.py` | Title rule examples (in and out of role) |
| `tests/test_history.py` | first_seen, last_seen, removal, reopening, failed sources, reproducibility |
| `tests/test_status.py` | status.json counts |
| `tests/test_issue.py` | Issue text and create/update/close logic (fake GitHub) |
| `tests/fixtures/*.json` | Trimmed real responses used by the tests (Workday 2026-11-30; Greenhouse/Ashby/Lever 2026-11-26) |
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
| `.github/workflows/mac.yml` | The pipeline on the self-hosted runner on my Mac (reaches Workday) |
| `scripts/mac_trigger.sh` | Starts the Mac pipeline via `gh workflow run` (skips if one ran in the last 3 h) |
| `scripts/com.jobwatcher.trigger.plist` | launchd job that runs the trigger at 8:30, 12:30, 17:30 and after wake |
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
| `tests/test_site_filters.py` | Browse "My area" / "US" location checks |
| `.gitattributes` | Marks raw `.json.gz` files as binary for git |
