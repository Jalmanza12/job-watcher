"""Sanity checks on the watch list and fixed paths."""
from src import config
from src.sources import SOURCES, BACKUP_SOURCES

SUPPORTED_ATS = {"greenhouse", "ashby", "lever"}


def test_at_least_15_sources():
    assert len(SOURCES) >= 15


def test_source_names_are_unique():
    names = [s["name"] for s in SOURCES + BACKUP_SOURCES]
    assert len(names) == len(set(names))


def test_every_source_has_required_keys_and_known_ats():
    for s in SOURCES + BACKUP_SOURCES:
        assert set(s) == {"name", "employer", "ats", "token"}
        assert s["ats"] in SUPPORTED_ATS
        assert s["name"].isalnum() and s["name"].islower()  # safe file names


def test_fixed_paths():
    assert config.HISTORY_PATH.relative_to(config.ROOT).as_posix() == "data/history.csv"
    assert config.STATUS_PATH.relative_to(config.ROOT).as_posix() == "data/status.json"
    p = config.raw_path("2026-11-26", "stripe").relative_to(config.ROOT).as_posix()
    assert p == "data/raw/2026-11-26/stripe.json.gz"


def test_history_columns_match_assignment():
    assert config.HISTORY_COLUMNS == [
        "posting_id", "source", "source_id", "employer", "title", "location",
        "department", "posted_date", "url", "in_role", "first_run",
        "first_seen", "last_seen", "status", "removed_date",
    ]
