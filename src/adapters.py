"""Source adapters: one fetch + parse pair per applicant tracking system (ATS).

Why two steps?
  fetch_raw(source)        -> the JSON exactly as the job board returned it.
                              The pipeline saves THIS to data/raw/... so history
                              can always be rebuilt from the original responses.
  parse_postings(src, raw) -> a list of postings in one common shape, so the
                              rest of the project never needs to know which ATS
                              a posting came from.

Common posting shape (one dict per job):
  source, source_id, employer, title, location, department, posted_date, url
posted_date is a UTC date string YYYY-MM-DD, or "" when the board gives none.

Any problem that means "we did not get a trustworthy list of jobs" raises
SourceError. The pipeline catches it per source, so one broken board never
stops the others (and is never mistaken for "all its jobs were removed").
"""
from datetime import datetime, timezone

import requests

from src.config import REQUEST_TIMEOUT_SECONDS, USER_AGENT


class SourceError(Exception):
    """The source could not be fetched or its response was not usable."""


# --------------------------------------------------------------------------
# Endpoints (all unauthenticated GET requests that return JSON)
# --------------------------------------------------------------------------
def endpoint_urls(source: dict) -> dict:
    """Name -> URL of every request needed for one source.

    Greenhouse needs two requests:
      jobs        -- the complete list of open postings (source of truth)
      departments -- used only to look up each job's department name.
    /departments alone is NOT enough: verified 2026-11-26, it silently omits
    jobs that have no department (Point72 job 6732930002).
    """
    token = source["token"]
    ats = source["ats"]
    if ats == "greenhouse":
        base = f"https://boards-api.greenhouse.io/v1/boards/{token}"
        return {"jobs": f"{base}/jobs", "departments": f"{base}/departments"}
    if ats == "ashby":
        return {"jobs": f"https://api.ashbyhq.com/posting-api/job-board/{token}"}
    if ats == "lever":
        return {"jobs": f"https://api.lever.co/v0/postings/{token}?mode=json"}
    raise SourceError(f"unsupported ATS: {ats}")


# --------------------------------------------------------------------------
# Fetch
# --------------------------------------------------------------------------
def _get_json(http, url: str):
    try:
        resp = http.get(
            url,
            timeout=REQUEST_TIMEOUT_SECONDS,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        )
    except requests.Timeout as exc:
        raise SourceError(f"timeout after {REQUEST_TIMEOUT_SECONDS}s") from exc
    except requests.RequestException as exc:
        raise SourceError(f"request failed: {exc.__class__.__name__}: {exc}") from exc

    if resp.status_code != 200:
        raise SourceError(f"HTTP {resp.status_code}")
    try:
        data = resp.json()
    except ValueError as exc:
        raise SourceError("response was not valid JSON") from exc
    return data


def fetch_raw(source: dict, session=None):
    """Download one board's JSON. Raises SourceError on any failure.

    Ashby/Lever: the single response, unchanged.
    Greenhouse:  {"jobs": <jobs response>, "departments": <departments response>}
                 -- both responses unchanged, stored side by side.
    """
    http = session or requests
    urls = endpoint_urls(source)
    if source["ats"] == "greenhouse":
        data = {name: _get_json(http, url) for name, url in urls.items()}
    else:
        data = _get_json(http, urls["jobs"])

    # Parse once here so a response with the wrong shape counts as a failure
    # *before* the pipeline saves it as a successful raw file.
    parse_postings(source, data)
    return data


# --------------------------------------------------------------------------
# Small helpers shared by the parsers
# --------------------------------------------------------------------------
def _text(value) -> str:
    """Clean a field into a plain string ('' if missing)."""
    if value is None:
        return ""
    return " ".join(str(value).split())  # trims and collapses whitespace


def _iso_to_utc_date(value) -> str:
    """'2026-10-16T20:19:52-04:00' -> '2026-10-17' (UTC). '' if unparseable."""
    if not value:
        return ""
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d")


def _millis_to_utc_date(value) -> str:
    """Lever's createdAt is milliseconds since 1970 -> 'YYYY-MM-DD' (UTC)."""
    try:
        return datetime.fromtimestamp(int(value) / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
    except (TypeError, ValueError, OverflowError, OSError):
        return ""


def _posting(source, source_id, title, location, department, posted_date, url) -> dict:
    return {
        "source": source["name"],
        "source_id": _text(source_id),
        "employer": source["employer"],
        "title": _text(title),
        "location": _text(location),
        "department": _text(department),
        "posted_date": posted_date,
        "url": _text(url),
    }


def _keep(p: dict) -> bool:
    """A posting we cannot identify or name is useless for tracking -- skip it."""
    return bool(p["source_id"] and p["title"])


# --------------------------------------------------------------------------
# Parsers: raw JSON -> list of common postings
# --------------------------------------------------------------------------
def parse_greenhouse(source: dict, raw) -> list[dict]:
    if (not isinstance(raw, dict)
            or not isinstance(raw.get("jobs"), dict) or not isinstance(raw["jobs"].get("jobs"), list)
            or not isinstance(raw.get("departments"), dict)
            or not isinstance(raw["departments"].get("departments"), list)):
        raise SourceError("Greenhouse raw data needs a 'jobs' and a 'departments' response")

    # Department lookup: job id -> first department that lists it.
    dept_of = {}
    for dept in raw["departments"]["departments"]:
        if not isinstance(dept, dict):
            continue
        name = _text(dept.get("name"))
        if name == "No Department":
            name = ""
        for job in dept.get("jobs") or []:
            if isinstance(job, dict) and job.get("id") is not None:
                dept_of.setdefault(_text(job["id"]), name)

    postings, seen = [], set()
    for job in raw["jobs"]["jobs"]:  # the complete list decides which jobs exist
        if not isinstance(job, dict):
            continue
        sid = _text(job.get("id"))
        p = _posting(
            source,
            sid,
            job.get("title"),
            (job.get("location") or {}).get("name"),
            dept_of.get(sid, ""),
            _iso_to_utc_date(job.get("first_published")),
            job.get("absolute_url"),
        )
        if _keep(p) and sid not in seen:
            seen.add(sid)
            postings.append(p)
    return postings


def parse_ashby(source: dict, raw) -> list[dict]:
    if not isinstance(raw, dict) or not isinstance(raw.get("jobs"), list):
        raise SourceError("Ashby response has no 'jobs' list")
    postings = []
    for job in raw["jobs"]:
        if not isinstance(job, dict) or job.get("isListed") is False:
            continue  # unlisted jobs are not on the public board
        p = _posting(
            source,
            job.get("id"),
            job.get("title"),
            job.get("location"),
            job.get("department"),
            _iso_to_utc_date(job.get("publishedAt")),
            job.get("jobUrl"),
        )
        if _keep(p):
            postings.append(p)
    return postings


def parse_lever(source: dict, raw) -> list[dict]:
    if not isinstance(raw, list):
        raise SourceError("Lever response is not a list of postings")
    postings = []
    for job in raw:
        if not isinstance(job, dict):
            continue
        cats = job.get("categories") or {}
        p = _posting(
            source,
            job.get("id"),
            job.get("text"),
            cats.get("location"),
            cats.get("department") or cats.get("team"),
            _millis_to_utc_date(job.get("createdAt")),
            job.get("hostedUrl"),
        )
        if _keep(p):
            postings.append(p)
    return postings


PARSERS = {"greenhouse": parse_greenhouse, "ashby": parse_ashby, "lever": parse_lever}


def parse_postings(source: dict, raw) -> list[dict]:
    """Dispatch to the right parser for this source's ATS."""
    parser = PARSERS.get(source["ats"])
    if parser is None:
        raise SourceError(f"unsupported ATS: {source['ats']}")
    return parser(source, raw)
