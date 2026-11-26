"""Daily Issue text and create/update/close logic (fake GitHub, no network)."""
import logging

from src import issue as I

RUN = {"run_date": "2026-11-27", "run_time": "2026-11-27T06:20:00Z",
       "sources": [{"name": "stripe", "ok": True, "count": 3}, {"name": "ramp", "ok": False, "count": 0}]}


def row(pid, title, first_seen="2026-11-26", first_run="false", status="open", removed="", role="false"):
    return {"posting_id": pid, "employer": "Stripe", "title": title, "location": "NYC",
            "url": f"https://x/{pid}", "first_seen": first_seen, "first_run": first_run,
            "status": status, "removed_date": removed, "in_role": role}


ROWS = [
    row("stripe:1", "Data Analyst", first_seen="2026-11-27", role="true"),
    row("stripe:2", "Engineer", first_seen="2026-11-27"),
    row("stripe:3", "Old Job", first_seen="2026-11-26", first_run="true"),
    row("stripe:4", "Gone Job", status="removed", removed="2026-11-27"),
    row("stripe:5", "First run today", first_seen="2026-11-27", first_run="true"),
]


def test_changes_exclude_first_run_and_put_in_role_first():
    new, removed = I.changes_for(ROWS, "2026-11-27")
    assert [r["posting_id"] for r in new] == ["stripe:1", "stripe:2"]
    assert [r["posting_id"] for r in removed] == ["stripe:4"]


def test_body_lists_links_counts_and_failed_sources():
    body = I.build_body(ROWS, "2026-11-27", RUN)
    assert "[Data Analyst](https://x/stripe:1)" in body and "⭐ in my role" in body
    assert "[Gone Job](https://x/stripe:4)" in body
    assert "New postings: **2** (1 in my role)" in body
    assert "Removed postings: **1**" in body
    assert "Sources OK: **1/2** (failed: ramp" in body
    assert "First run today" not in body


def test_body_on_a_day_with_no_changes():
    body = I.build_body([row("stripe:3", "Old", first_run="true")], "2026-11-27", RUN)
    assert body.count("_None today._") == 2


def test_body_is_truncated_under_github_limit():
    many = [row(f"stripe:{i}", "Data Analyst " + "x" * 200, first_seen="2026-11-27") for i in range(2000)]
    body = I.build_body(many, "2026-11-27", RUN)
    assert len(body) < 65536 and "truncated" in body


class FakeGH:
    def __init__(self, issues):
        self.issues = issues          # list of dicts: number, title, state
        self.calls = []

    def ensure_label(self):
        self.calls.append(("label",))

    def report_issues(self, state):
        return [i for i in self.issues if state == "all" or i["state"] == state]

    def create(self, title, body):
        n = max([i["number"] for i in self.issues] + [0]) + 1
        self.issues.append({"number": n, "title": title, "state": "open"})
        self.calls.append(("create", title))
        return {"number": n}

    def update(self, number, **fields):
        self.calls.append(("update", number, fields.get("state")))
        for i in self.issues:
            if i["number"] == number and "state" in fields:
                i["state"] = fields["state"]


LOG = logging.getLogger("test")


def test_new_day_creates_issue_and_closes_previous():
    gh = FakeGH([{"number": 1, "title": "2026-11-26", "state": "open"}])
    n = I.publish(gh, "2026-11-27", "body", LOG)
    assert n == 2
    assert ("create", "2026-11-27") in gh.calls
    assert {i["number"]: i["state"] for i in gh.issues} == {1: "closed", 2: "open"}


def test_same_day_rerun_updates_existing_issue_instead_of_creating():
    gh = FakeGH([{"number": 1, "title": "2026-11-26", "state": "closed"},
                 {"number": 2, "title": "2026-11-27", "state": "open"}])
    n = I.publish(gh, "2026-11-27", "new body", LOG)
    assert n == 2
    assert not any(c[0] == "create" for c in gh.calls)
    assert ("update", 2, "open") in gh.calls
    assert len(gh.issues) == 2


def test_first_ever_issue():
    gh = FakeGH([])
    assert I.publish(gh, "2026-11-26", "body", LOG) == 1
    assert gh.issues == [{"number": 1, "title": "2026-11-26", "state": "open"}]
