"""The watch list: every employer the pipeline collects.

Each entry says which applicant tracking system (ATS) hosts the board and
the board's identifier ("token") on that ATS. The adapter for each ATS
(added in Phase 2) turns the token into a JSON endpoint and parses it.

All 16 boards were checked on 2026-11-26 with unauthenticated requests that
returned HTTP 200 + JSON. See README "Employers" for counts and endpoints.
"""

# name   = short id used in file names (data/raw/<date>/<name>.json.gz)
# ats    = greenhouse | ashby | lever
# token  = board identifier on that ATS
SOURCES = [
    {"name": "robinhood",    "employer": "Robinhood",    "ats": "greenhouse", "token": "robinhood"},
    {"name": "stripe",       "employer": "Stripe",       "ats": "greenhouse", "token": "stripe"},
    {"name": "affirm",       "employer": "Affirm",       "ats": "greenhouse", "token": "affirm"},
    {"name": "sofi",         "employer": "SoFi",         "ats": "greenhouse", "token": "sofi"},
    {"name": "chime",        "employer": "Chime",        "ats": "greenhouse", "token": "chime"},
    {"name": "brex",         "employer": "Brex",         "ats": "greenhouse", "token": "brex"},
    {"name": "coinbase",     "employer": "Coinbase",     "ats": "greenhouse", "token": "coinbase"},
    {"name": "toast",        "employer": "Toast",        "ats": "greenhouse", "token": "toast"},
    {"name": "carta",        "employer": "Carta",        "ats": "greenhouse", "token": "carta"},
    {"name": "block",        "employer": "Block",        "ats": "greenhouse", "token": "block"},
    {"name": "janestreet",   "employer": "Jane Street",  "ats": "greenhouse", "token": "janestreet"},
    {"name": "point72",      "employer": "Point72",      "ats": "greenhouse", "token": "point72"},
    {"name": "ramp",         "employer": "Ramp",         "ats": "ashby",      "token": "ramp"},
    {"name": "plaid",        "employer": "Plaid",        "ats": "ashby",      "token": "plaid"},
    {"name": "wealthsimple", "employer": "Wealthsimple", "ats": "ashby",      "token": "wealthsimple"},
    {"name": "palantir",     "employer": "Palantir",     "ats": "lever",      "token": "palantir"},
]

# Verified backups, in the order we would swap them in if a source breaks.
BACKUP_SOURCES = [
    {"name": "datadog",    "employer": "Datadog",    "ats": "greenhouse", "token": "datadog"},
    {"name": "notion",     "employer": "Notion",     "ats": "ashby",      "token": "notion"},
    {"name": "spotify",    "employer": "Spotify",    "ats": "lever",      "token": "spotify"},
    {"name": "airbnb",     "employer": "Airbnb",     "ats": "greenhouse", "token": "airbnb"},
    {"name": "betterment", "employer": "Betterment", "ats": "greenhouse", "token": "betterment"},
]

# Sources that were watched in the past and then dropped. Their raw files stay
# in data/raw/, so the history builder still needs to know how to parse them.
RETIRED_SOURCES: list[dict] = []


def source_by_name(name: str) -> dict:
    """Look up any source (active, backup or retired) by its short name."""
    for s in SOURCES + BACKUP_SOURCES + RETIRED_SOURCES:
        if s["name"] == name:
            return s
    raise KeyError(f"raw file for unknown source '{name}' -- add it to src/sources.py")
