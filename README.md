# Job Watcher

[![Daily pipeline](https://github.com/Jalmanza12/job-watcher/actions/workflows/daily.yml/badge.svg)](https://github.com/Jalmanza12/job-watcher/actions/workflows/daily.yml)
[![Tests](https://github.com/Jalmanza12/job-watcher/actions/workflows/tests.yml/badge.svg)](https://github.com/Jalmanza12/job-watcher/actions/workflows/tests.yml)

> Status: **Phase 4 – daily collection, history and status are live.** Sections marked _(coming)_ are filled in as each phase is built.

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

My role is **financial and data analyst work**: financial analyst, FP&A, strategic finance,
data analyst, business intelligence, and investment / credit / quant / risk / accounting
analysts. The rule lives in `src/roles.py` and reads only the job title, lower-cased, matching
whole words, in this order:

1. **Strong phrase → in.** `fp&a`, `fp & a`, `financial planning`, `financial analyst`,
   `finance analyst`, `financial data analyst`, `data analyst`, `business intelligence`,
   `strategic finance`, `quantitative analyst`, `quant analyst`, `investment analyst`,
   `credit analyst`.
2. **Exclude word → out.** `engineer`, `engineering`, `developer`, `scientist`, `security`,
   `cyber`, `threat`, `systems analyst`, `it`, `network`, `site reliability`, `compliance`, `kyc`,
   `kyb`, `aml`, `edd`, `financial crimes`, `fraud`, `scam`, `complaints`, `privacy`,
   `account executive`, `sales development`, `recruiter`, `talent`, `compensation`, `hris`,
   `procurement`, `sourcing`, `product manager`.
3. **`analytics` → in** (e.g. "Manager, Marketing Analytics").
4. **`analyst` plus a finance/data word → in.** Words: finance, financial, financing, data,
   business, investment, credit, risk, quantitative, quant, treasury, pricing, revenue,
   monetization, accounting, valuation, tax, cost, accounts payable, accounts receivable, ar,
   reporting, insights, portfolio, fund, equity, capital, macro, sector, research, fundamental,
   trading, banking, deal, economic, strategy, forecasting, budget, payments.
5. **Anything else → out.**

Examples: "Senior Financial Analyst, FP&A" → in; "Fund Reporting Analyst" → in;
"Security Analyst" → out; "Analytics Engineer" → out; "Senior Analyst" (no domain word) → out.
On 2026-11-26 the rule marked about 110 of 3,459 postings as in my role.
Because history is rebuilt from raw files, changing the rule re-classifies every day of history.
## Raw data

`python -m src.collect` runs once per day (GitHub Actions). It:

1. takes the current **UTC** date,
2. calls every source independently,
3. on success saves the response, unchanged and gzip-compressed, to
   `data/raw/<UTC_DATE>/<source>.json.gz` (Greenhouse files hold both of its responses as
   `{"jobs": ..., "departments": ...}`),
4. on failure (HTTP error, timeout, invalid JSON, unexpected shape, or 0 postings) saves
   **no file** for that source, logs the error and continues with the next source,
5. records the result of every source, success or failure (`ok`, `count`, `error`), in
   `data/runs/<UTC_DATE>.json`.

**A raw file existing is the definition of a successful source-day.** The history builder only
makes removal decisions for a source on dates where its raw file exists, so a failed source is
never mistaken for all of its jobs being removed.

Same-day re-runs **replace** that day's raw files: a success overwrites the file, and a failure
deletes any file an earlier run saved that day, so the day's folder always matches the latest
run and each day counts once. Files are written atomically (temp file + rename)
and gzip timestamps are zeroed, so identical responses give identical bytes.

Testing options: `python -m src.collect --date 2026-11-26 --raw-dir /some/tmp/raw --runs-dir /some/tmp/runs`

The collector always exits normally (even if every source fails) so the run still finishes and
commits its record; a run where everything failed adds no raw files and so no successful date.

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
| `.github/workflows/daily.yml` | every day 06:17 UTC, backup run 18:17 UTC, + manual "Run workflow" | checkout → Python 3.12 → install → collect → build history → write status → open/update Issue → commit & push `data/` |
| `.github/workflows/tests.yml` | every push and pull request | runs `pytest -v` |

The daily workflow uses the built-in `GITHUB_TOKEN` (no stored credentials) with
`contents: write` and `issues: write` permissions. A `concurrency` group stops two runs from
writing data at once. The backup run guards against a delayed or skipped schedule; because a
same-day run replaces that day's files, a day with two runs still counts once.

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

## GitHub Pages _(coming)_
## Website and PWA _(coming)_
## Testing _(coming)_

## Repository structure (so far)

| Path | Purpose |
|---|---|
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
| `.gitattributes` | Marks raw `.json.gz` files as binary for git |
