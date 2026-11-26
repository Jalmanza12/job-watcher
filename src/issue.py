"""Open (or update) the daily GitHub Issue and close the previous day's.

Run (in GitHub Actions):  python -m src.issue
Needs two environment variables, both provided by GitHub Actions:
  GITHUB_TOKEN       the workflow's built-in token (no stored credentials)
  GITHUB_REPOSITORY  "owner/repo"

Rules (assignment):
  * one Issue per day, titled with the date (YYYY-MM-DD of the latest run)
  * lists new and removed postings, each with a link
  * opened every day, even with no changes
  * a second run on the same day UPDATES that day's Issue instead of opening another
  * the previous day's Issue is closed
Only Issues carrying the "daily-report" label are touched, so hand-made Issues are safe.

Preview the text locally without GitHub:  python -m src.issue --dry-run
"""
import argparse
import csv
import os

import requests

from src import config
from src.collect import RUNS_DIR
from src.log import setup_logging
from src.status import latest_run

LABEL = "daily-report"
API = "https://api.github.com"
MAX_BODY = 60000          # GitHub's limit is 65,536 characters


# --------------------------------------------------------------------------
# Issue text
# --------------------------------------------------------------------------
def changes_for(rows: list[dict], day: str):
    new = [r for r in rows if r["first_seen"] == day and r["first_run"] == "false"]
    removed = [r for r in rows if r["removed_date"] == day]
    key = lambda r: (r["in_role"] != "true", r["employer"], r["title"], r["posting_id"])
    return sorted(new, key=key), sorted(removed, key=key)


def _line(r: dict) -> str:
    star = " ⭐ in my role" if r["in_role"] == "true" else ""
    title = r["title"].replace("[", "(").replace("]", ")")
    where = f" — {r['location']}" if r["location"] else ""
    return f"- [{title}]({r['url']}) · **{r['employer']}**{where}{star}"


def build_body(rows: list[dict], day: str, run: dict) -> str:
    new, removed = changes_for(rows, day)
    failed = [s["name"] for s in run["sources"] if not s["ok"]]
    parts = [
        f"Daily job-watcher report for **{day}** (run at {run['run_time']}).",
        "",
        f"- New postings: **{len(new)}** ({sum(r['in_role'] == 'true' for r in new)} in my role)",
        f"- Removed postings: **{len(removed)}** ({sum(r['in_role'] == 'true' for r in removed)} in my role)",
        f"- Open postings: **{sum(r['status'] == 'open' for r in rows)}**",
        f"- Sources OK: **{len(run['sources']) - len(failed)}/{len(run['sources'])}**"
        + (f" (failed: {', '.join(failed)} — no removals recorded for them today)" if failed else ""),
    ]
    sections = [("New postings", new), ("Removed postings", removed)]
    body = "\n".join(parts) + "\n"
    for heading, items in sections:
        block = [f"\n## {heading} ({len(items)})", ""]
        block += [_line(r) for r in items] or ["_None today._"]
        body += "\n".join(block) + "\n"
    if len(body) > MAX_BODY:                      # keep under GitHub's size limit
        cut = body[:MAX_BODY].rsplit("\n", 1)[0]
        body = cut + "\n\n_List truncated: too many changes for one Issue. See data/history.csv for all rows._\n"
    return body


# --------------------------------------------------------------------------
# GitHub API
# --------------------------------------------------------------------------
class GitHub:
    def __init__(self, repo: str, token: str, session=None):
        self.repo = repo
        self.s = session or requests.Session()
        self.s.headers.update({"Authorization": f"Bearer {token}",
                               "Accept": "application/vnd.github+json",
                               "X-GitHub-Api-Version": "2022-11-28"})

    def _req(self, method, path, **kw):
        r = self.s.request(method, f"{API}/repos/{self.repo}{path}", timeout=30, **kw)
        if r.status_code >= 400:
            raise RuntimeError(f"GitHub {method} {path} -> HTTP {r.status_code}: {r.text[:200]}")
        return r.json() if r.content else None

    def ensure_label(self):
        try:
            self._req("POST", "/labels", json={"name": LABEL, "color": "0e8a16",
                                               "description": "Daily job-watcher report"})
        except RuntimeError as exc:
            if "HTTP 422" not in str(exc):        # 422 = label already exists
                raise

    def report_issues(self, state: str) -> list[dict]:
        items = self._req("GET", "/issues", params={"labels": LABEL, "state": state,
                                                    "per_page": 100, "sort": "created",
                                                    "direction": "desc"})
        return [i for i in items if "pull_request" not in i]

    def create(self, title, body):
        return self._req("POST", "/issues", json={"title": title, "body": body, "labels": [LABEL]})

    def update(self, number, **fields):
        return self._req("PATCH", f"/issues/{number}", json=fields)


def publish(gh, day: str, body: str, log) -> int:
    """Create or update today's Issue, close older open reports. Returns issue number."""
    gh.ensure_label()
    today = next((i for i in gh.report_issues("all") if i["title"] == day), None)
    if today:
        gh.update(today["number"], body=body, state="open")
        log.info("updated issue #%s (%s)", today["number"], day)
        number = today["number"]
    else:
        number = gh.create(day, body)["number"]
        log.info("created issue #%s (%s)", number, day)
    for issue in gh.report_issues("open"):
        if issue["number"] != number:
            gh.update(issue["number"], state="closed", state_reason="completed")
            log.info("closed previous issue #%s (%s)", issue["number"], issue["title"])
    return number


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Open/update the daily GitHub Issue.")
    ap.add_argument("--dry-run", action="store_true", help="print the Issue instead of posting it")
    args = ap.parse_args(argv)
    log = setup_logging()

    run = latest_run(RUNS_DIR)
    day = run["run_date"]
    with open(config.HISTORY_PATH, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    body = build_body(rows, day, run)

    if args.dry_run:
        print(f"TITLE: {day}\n\n{body}")
        return 0
    token, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not token or not repo:
        raise SystemExit("GITHUB_TOKEN and GITHUB_REPOSITORY must be set (they are in GitHub Actions)")
    publish(GitHub(repo, token), day, body, log)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
