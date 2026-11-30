"""Workday adapter: conversion to the common columns, posted dates, paging,
retries and failure rules. Uses a trimmed real response (Netsmart, 2026-11-30)
and fake HTTP sessions -- no network."""
import json
from pathlib import Path

import pytest
import requests

from src import adapters
from src.adapters import SourceError, parse_postings
from src.sources import SOURCES, wd

FIX = Path(__file__).parent / "fixtures"
NS = wd("netsmart", "Netsmart", "ntst.wd1.myworkdayjobs.com", "Careers", search="")
COMMON_KEYS = {"source", "source_id", "employer", "title", "location",
               "department", "posted_date", "url"}


def load():
    return json.loads((FIX / "workday_raw.json").read_text())


# ---------------- conversion ----------------
def test_workday_conversion():
    out = parse_postings(NS, load())
    assert len(out) == 6
    assert all(set(p) == COMMON_KEYS for p in out)
    assert out[2] == {
        "source": "netsmart",
        "source_id": "R016073",
        "employer": "Netsmart",
        "title": "Director, Inside Sales & Early Career Development-(Onsite) Overland Park, KS",
        "location": "Overland Park, KS",
        "department": "",                          # Workday's list does not provide it
        "posted_date": "2026-11-26",               # "Posted 4 Days Ago", fetched 2026-11-30
        "url": "https://ntst.wd1.myworkdayjobs.com/Careers/job/Overland-Park-KS/"
               "Director--Inside-Sales---Early-Career-Development--Onsite--Overland-Park--KS_R016073",
    }


def test_multi_location_text_is_kept_as_given():
    assert parse_postings(NS, load())[1]["location"] == "2 Locations"


@pytest.mark.parametrize("text,expected", [
    ("Posted Today", "2026-11-30"), ("Posted Yesterday", "2026-11-29"),
    ("Posted 1 Day Ago", "2026-11-29"), ("Posted 16 Days Ago", "2026-11-14"),
    ("Posted 30+ Days Ago", ""), ("", ""), (None, ""),
])
def test_relative_posted_dates(text, expected):
    assert adapters._workday_posted_date(text, "2026-11-30") == expected


def page(jobs, total):
    return {"total": total, "jobPostings": jobs}


def job(rid, title="Data Analyst", loc="Bentonville, AR", posted="Posted Today"):
    return {"title": title, "externalPath": f"/job/X/{title.replace(' ', '-')}_{rid}",
            "locationsText": loc, "postedOn": posted}


def raw_of(*pages, total=None):
    t = total if total is not None else sum(len(p["jobPostings"]) for p in pages)
    return {"fetched_at": "2026-11-30T06:00:00Z", "total": t, "pages": list(pages)}


def test_duplicate_postings_across_pages_kept_once():
    r = raw_of(page([job("R-1"), job("R-2")], 3), page([job("R-2"), job("R-3")], 3), total=3)
    assert [p["source_id"] for p in parse_postings(NS, r)] == ["R-1", "R-2", "R-3"]


def test_incomplete_read_is_a_failure():
    # Only 10 of 100 postings came back: saving it would make 90 jobs look removed.
    r = raw_of(page([job(f"R-{i}") for i in range(10)], 100), total=100)
    with pytest.raises(SourceError, match="incomplete"):
        parse_postings(NS, r)


def test_small_drift_during_paging_is_tolerated():
    r = raw_of(page([job(f"R-{i}") for i in range(98)], 100), total=100)
    assert len(parse_postings(NS, r)) == 98


@pytest.mark.parametrize("bad", [None, [], {}, {"pages": []}, {"pages": [{"total": 1}]}])
def test_unexpected_shapes_raise(bad):
    with pytest.raises(SourceError):
        parse_postings(NS, bad)


# ---------------- paging and retries (fake HTTP) ----------------
class Resp:
    def __init__(self, status=200, payload=None):
        self.status_code, self._p = status, payload

    def json(self):
        return self._p


class Board:
    """Fake Workday board with `n` postings; can fail the first k calls with `status`."""
    def __init__(self, n, fail_status=None, fail_times=0):
        self.n, self.fail_status, self.fail_times, self.calls = n, fail_status, fail_times, []

    def post(self, url, json=None, **kw):
        self.calls.append(json)
        if self.fail_times:
            self.fail_times -= 1
            return Resp(self.fail_status)
        off, lim = json["offset"], json["limit"]
        return Resp(payload=page([job(f"R-{i}") for i in range(off, min(off + lim, self.n))], self.n))


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(adapters.time, "sleep", lambda s: None)


def test_fetch_pages_through_whole_board():
    b = Board(45)
    raw = adapters.fetch_raw(NS, session=b)
    assert [c["offset"] for c in b.calls] == [0, 20, 40]
    assert raw["total"] == 45 and len(raw["pages"]) == 3
    assert raw["request"]["url"] == "https://ntst.wd1.myworkdayjobs.com/wday/cxs/ntst/Careers/jobs"
    assert len(parse_postings(NS, raw)) == 45


def test_search_term_is_sent():
    src = wd("walmart", "Walmart", "walmart.wd504.myworkdayjobs.com", "WalmartExternal", search="analyst")
    b = Board(5)
    adapters.fetch_raw(src, session=b)
    assert b.calls[0]["searchText"] == "analyst"


def test_rate_limit_is_retried():
    b = Board(5, fail_status=429, fail_times=2)
    assert len(parse_postings(NS, adapters.fetch_raw(NS, session=b))) == 5


def test_gives_up_after_retries():
    b = Board(5, fail_status=503, fail_times=10)
    with pytest.raises(SourceError, match="HTTP 503"):
        adapters.fetch_raw(NS, session=b)


def test_client_error_fails_immediately():
    b = Board(5, fail_status=422, fail_times=1)
    with pytest.raises(SourceError, match="HTTP 422"):
        adapters.fetch_raw(NS, session=b)
    assert len(b.calls) == 1


def test_timeout_is_retried_then_fails():
    class Down:
        def post(self, *a, **k):
            raise requests.Timeout()
    with pytest.raises(SourceError, match="request failed"):
        adapters.fetch_raw(NS, session=Down())


def test_every_workday_source_has_a_valid_endpoint():
    for s in [x for x in SOURCES if x["ats"] == "workday"]:
        assert adapters.endpoint_urls(s)["jobs"] == f"https://{s['host']}/wday/cxs/{s['tenant']}/{s['site']}/jobs"


def test_slows_down_after_rate_limit(monkeypatch):
    waits = []
    monkeypatch.setattr(adapters.time, "sleep", waits.append)
    b = Board(45, fail_status=429, fail_times=1)
    adapters.fetch_raw(NS, session=b)
    # first wait is the retry back-off, then the page pauses are doubled
    assert waits[0] == 10 and waits[1:] == [adapters.WORKDAY_PAUSE * 2] * 2


def test_source_time_budget(monkeypatch):
    clock = iter(range(0, 10_000, 100))                  # each call: 100 s later
    monkeypatch.setattr(adapters.time, "monotonic", lambda: next(clock))
    with pytest.raises(SourceError, match="longer than"):
        adapters.fetch_raw(NS, session=Board(200))


def test_run_deadline(monkeypatch):
    monkeypatch.setattr(adapters, "RUN_DEADLINE", adapters.time.monotonic() - 1)
    with pytest.raises(SourceError, match="budget used up"):
        adapters.fetch_raw(NS, session=Board(5))


def test_workday_sources_use_the_search_term_except_jbhunt():
    terms = {s["name"]: s["search"] for s in SOURCES if s["ats"] == "workday"}
    assert terms.pop("jbhunt") == ""
    assert set(terms.values()) == {"analyst"}
