# Job Watcher

> Status: **Phase 1 – project setup.** Sections marked _(coming)_ are filled in as each phase is built.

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

## Title rule _(coming)_
## Raw data, history logic, status file _(coming)_
## GitHub Actions, Issues, Pages _(coming)_
## Website and PWA _(coming)_
## Testing _(coming)_

## Repository structure (so far)

| Path | Purpose |
|---|---|
| `src/config.py` | Fixed file paths, HTTP settings, history column order |
| `src/sources.py` | The 16 watched employers plus verified backups |
| `src/log.py` | Shared UTC console logging |
| `src/adapters.py` | Fetches each board's JSON and converts it to the common posting columns |
| `src/check_sources.py` | Live smoke test: prints job counts and missing-field counts per source |
| `tests/test_adapters.py` | Conversion and error-handling tests for every ATS (no network) |
| `tests/fixtures/*.json` | Trimmed real responses from 2026-11-26 used by the tests |
| `tests/test_config.py` | Checks the watch list and fixed paths |
| `pytest.ini` | pytest settings (test folder, import path) |
| `requirements.txt` | Pinned Python dependencies |
| `data/raw/` | Daily compressed raw responses (filled by the pipeline) |
