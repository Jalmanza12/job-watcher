"""Each ATS response converts to the common posting schema.

Uses saved fixtures (trimmed real responses from 2026-11-26) and fake HTTP
responses -- no live network calls, so results are always the same.
"""
import json
from pathlib import Path

import pytest
import requests

from src import adapters
from src.adapters import SourceError, fetch_raw, parse_postings

FIX = Path(__file__).parent / "fixtures"
COMMON_KEYS = {"source", "source_id", "employer", "title", "location",
               "department", "posted_date", "url"}

GH = {"name": "robinhood", "employer": "Robinhood", "ats": "greenhouse", "token": "robinhood"}
AB = {"name": "ramp", "employer": "Ramp", "ats": "ashby", "token": "ramp"}
LV = {"name": "palantir", "employer": "Palantir", "ats": "lever", "token": "palantir"}


def load(name):
    return json.loads((FIX / name).read_text())


# ---------------- Greenhouse ----------------
def test_greenhouse_conversion():
    out = parse_postings(GH, load("greenhouse_raw.json"))
    assert len(out) == 7  # every job in the /jobs response
    assert all(set(p) == COMMON_KEYS for p in out)
    assert all(set(p) == COMMON_KEYS for p in out)
    first = out[0]
    assert first == {
        "source": "robinhood",
        "source_id": "8250300",
        "employer": "Robinhood",
        "title": "Senior Manager, Valuation",
        "location": "Chicago, IL; Menlo Park, CA; New York, NY",
        "department": "Accounting",
        # 2026-10-16T20:19:52-04:00 is 2026-10-17 00:19 in UTC
        "posted_date": "2026-10-17",
        "url": "https://boards.greenhouse.io/robinhood/jobs/8250300?t=gh_src=&gh_jid=8250300",
    }


def test_greenhouse_job_missing_from_departments_is_still_kept():
    # /departments omits jobs with no department; /jobs must still count them.
    out = parse_postings(GH, load("greenhouse_raw.json"))
    extra = [p for p in out if p["source_id"] == "6732930002"]
    assert len(extra) == 1 and extra[0]["department"] == ""


def gh_raw(jobs, departments):
    return {"jobs": {"jobs": jobs}, "departments": {"departments": departments}}


def test_greenhouse_job_in_two_departments_uses_first():
    job = {"id": 1, "title": "Analyst"}
    raw = gh_raw([job], [{"name": "Finance", "jobs": [job]}, {"name": "Risk", "jobs": [job]}])
    out = parse_postings(GH, raw)
    assert len(out) == 1 and out[0]["department"] == "Finance"


def test_greenhouse_no_department_and_missing_fields_become_blank():
    job = {"id": 9, "title": "Analyst"}
    out = parse_postings(GH, gh_raw([job], [{"name": "No Department", "jobs": [job]}]))
    assert out[0]["department"] == "" and out[0]["location"] == "" and out[0]["posted_date"] == ""


def test_greenhouse_duplicate_ids_in_jobs_kept_once():
    job = {"id": 1, "title": "Analyst"}
    assert len(parse_postings(GH, gh_raw([job, job], []))) == 1


# ---------------- Ashby ----------------
def test_ashby_conversion():
    out = parse_postings(AB, load("ashby_jobboard.json"))
    assert len(out) == 3
    assert all(set(p) == COMMON_KEYS for p in out)
    assert out[2] == {
        "source": "ramp",
        "source_id": "707d5f91-bcf7-42b2-a0e6-8130bf13e56b",
        "employer": "Ramp",
        "title": "Account Executive | Strategic",
        "location": "San Francisco, CA",
        "department": "Sales",
        "posted_date": "2026-08-11",
        "url": "https://jobs.ashbyhq.com/ramp/707d5f91-bcf7-42b2-a0e6-8130bf13e56b",
    }


def test_ashby_title_whitespace_is_trimmed():
    # The real Ramp fixture has a leading space in this title.
    out = parse_postings(AB, load("ashby_jobboard.json"))
    assert out[0]["title"] == "Software Engineer, Security, Cloud"


def test_ashby_unlisted_jobs_skipped():
    raw = {"jobs": [{"id": "a", "title": "Analyst", "isListed": False},
                    {"id": "b", "title": "Analyst", "isListed": True}]}
    assert [p["source_id"] for p in parse_postings(AB, raw)] == ["b"]


# ---------------- Lever ----------------
def test_lever_conversion():
    out = parse_postings(LV, load("lever_postings.json"))
    assert len(out) == 3
    assert all(set(p) == COMMON_KEYS for p in out)
    assert out[0] == {
        "source": "palantir",
        "source_id": "6ed76ce8-4156-4b60-b120-403538bd66cd",
        "employer": "Palantir",
        "title": "Administrative Business Partner",
        "location": "Singapore, Singapore",
        "department": "Administrative",  # no 'department' -> falls back to 'team'
        "posted_date": "2026-08-11",     # createdAt 1786469891368 ms
        "url": "https://jobs.lever.co/palantir/6ed76ce8-4156-4b60-b120-403538bd66cd",
    }


def test_lever_prefers_department_over_team():
    raw = [{"id": "x", "text": "Analyst",
            "categories": {"department": "Finance", "team": "FP&A"}}]
    assert parse_postings(LV, raw)[0]["department"] == "Finance"


# ---------------- Missing / malformed data ----------------
@pytest.mark.parametrize("src,raw", [
    (GH, {"jobs": []}), (GH, []), (GH, None),
    (GH, {"departments": {"departments": []}}),            # jobs response missing
    (GH, {"jobs": {"jobs": []}}),                          # departments response missing
    (AB, {"departments": []}), (AB, []),
    (LV, {"ok": False, "error": "Document not found"}), (LV, None),
])
def test_unexpected_shape_raises(src, raw):
    with pytest.raises(SourceError):
        parse_postings(src, raw)


def test_postings_without_id_or_title_are_skipped():
    raw = [{"id": "", "text": "Analyst"}, {"id": "k", "text": ""}, {"id": "ok", "text": "Analyst"}, "junk"]
    assert [p["source_id"] for p in parse_postings(LV, raw)] == ["ok"]


def test_empty_board_parses_to_empty_list():
    assert parse_postings(AB, {"jobs": []}) == []


def test_bad_dates_become_blank():
    assert adapters._iso_to_utc_date("not a date") == ""
    assert adapters._millis_to_utc_date("abc") == ""
    assert adapters._iso_to_utc_date("2026-01-01T23:30:00-05:00") == "2026-01-02"


# ---------------- fetch_raw error handling (fake HTTP) ----------------
class FakeResp:
    def __init__(self, status=200, payload=None, bad_json=False):
        self.status_code, self._payload, self._bad = status, payload, bad_json

    def json(self):
        if self._bad:
            raise ValueError("bad json")
        return self._payload


class FakeSession:
    def __init__(self, resp=None, exc=None):
        self.resp, self.exc, self.calls = resp, exc, []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if self.exc:
            raise self.exc
        return self.resp


def test_fetch_success_returns_raw_json_unchanged():
    payload = load("lever_postings.json")
    s = FakeSession(FakeResp(payload=payload))
    assert fetch_raw(LV, session=s) == payload
    url, kwargs = s.calls[0]
    assert url == "https://api.lever.co/v0/postings/palantir?mode=json"
    assert kwargs["timeout"] > 0


@pytest.mark.parametrize("session,msg", [
    (FakeSession(FakeResp(status=500)), "HTTP 500"),
    (FakeSession(FakeResp(status=429)), "HTTP 429"),
    (FakeSession(FakeResp(bad_json=True)), "not valid JSON"),
    (FakeSession(exc=requests.Timeout()), "timeout"),
    (FakeSession(exc=requests.ConnectionError("down")), "request failed"),
    (FakeSession(FakeResp(payload={"error": "x"})), "not a list"),
])
def test_fetch_failures_raise_source_error(session, msg):
    with pytest.raises(SourceError, match=msg):
        fetch_raw(LV, session=session)


def test_endpoints():
    assert adapters.endpoint_urls(GH) == {
        "jobs": "https://boards-api.greenhouse.io/v1/boards/robinhood/jobs",
        "departments": "https://boards-api.greenhouse.io/v1/boards/robinhood/departments",
    }
    assert adapters.endpoint_urls(AB) == {"jobs": "https://api.ashbyhq.com/posting-api/job-board/ramp"}


class UrlSession:
    """Fake session that returns a different payload per URL."""
    def __init__(self, by_url):
        self.by_url = by_url

    def get(self, url, **kwargs):
        return self.by_url[url]


def test_greenhouse_fetch_combines_both_responses():
    raw = load("greenhouse_raw.json")
    urls = adapters.endpoint_urls(GH)
    s = UrlSession({urls["jobs"]: FakeResp(payload=raw["jobs"]),
                    urls["departments"]: FakeResp(payload=raw["departments"])})
    assert fetch_raw(GH, session=s) == raw


def test_greenhouse_fetch_fails_if_departments_request_fails():
    raw = load("greenhouse_raw.json")
    urls = adapters.endpoint_urls(GH)
    s = UrlSession({urls["jobs"]: FakeResp(payload=raw["jobs"]),
                    urls["departments"]: FakeResp(status=503)})
    with pytest.raises(SourceError, match="HTTP 503"):
        fetch_raw(GH, session=s)
