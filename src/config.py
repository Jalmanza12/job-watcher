"""Central settings: file paths and HTTP behaviour.

Every other module imports paths from here so the fixed locations required
by the assignment (data/raw/<date>/<source>.json.gz, data/history.csv,
data/status.json) are defined in exactly one place.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
HISTORY_PATH = DATA_DIR / "history.csv"
STATUS_PATH = DATA_DIR / "status.json"
SITE_DIR = ROOT / "site"

# HTTP settings used by every source request.
REQUEST_TIMEOUT_SECONDS = 30
USER_AGENT = "job-watcher/0.1 (student course project; +https://github.com/Jalmanza12/job-watcher)"

# Column order of history.csv (assignment-specified).
HISTORY_COLUMNS = [
    "posting_id", "source", "source_id", "employer", "title", "location",
    "department", "posted_date", "url", "in_role", "first_run",
    "first_seen", "last_seen", "status", "removed_date",
]


def raw_path(run_date: str, source: str) -> Path:
    """Path of one raw response file, e.g. data/raw/2026-11-26/stripe.json.gz."""
    return RAW_DIR / run_date / f"{source}.json.gz"
