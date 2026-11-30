"""History rules, tested on small hand-made raw files spread over several days.

Uses two real source names so the builder knows how to parse them:
  palantir -> Lever format, ramp -> Ashby format.
"""
import csv
import io

from src.collect import write_gzip_json
from src.config import HISTORY_COLUMNS
from src.history import build_rows, main, to_csv


def lever(*ids, title="Data Analyst"):
    return [{"id": i, "text": f"{title} {i}" if title else "", "hostedUrl": f"https://jobs.lever.co/palantir/{i}",
             "categories": {"location": "NYC", "team": "Finance"}, "createdAt": 1764115200000} for i in ids]


def ashby(*ids):
    return {"jobs": [{"id": i, "title": f"Engineer {i}", "location": "SF", "department": "Eng",
                      "publishedAt": "2026-11-01T00:00:00Z", "jobUrl": f"https://jobs.ashbyhq.com/ramp/{i}"}
                     for i in ids]}


def day(raw, date, palantir=None, ramp=None):
    """Write one day of raw files. None = that source failed (no file)."""
    if palantir is not None:
        write_gzip_json(raw / date / "palantir.json.gz", palantir)
    if ramp is not None:
        write_gzip_json(raw / date / "ramp.json.gz", ramp)


def by_id(raw):
    return {r["posting_id"]: r for r in build_rows(raw)}


# ---------------- first_seen / last_seen / first_run ----------------
def test_first_run_postings_are_flagged(tmp_path):
    day(tmp_path, "2026-11-26", lever("a", "b"))
    h = by_id(tmp_path)
    assert h["palantir:a"]["first_run"] is True and h["palantir:b"]["first_run"] is True
    assert h["palantir:a"]["first_seen"] == h["palantir:a"]["last_seen"] == "2026-11-26"
    assert h["palantir:a"]["status"] == "open" and h["palantir:a"]["removed_date"] == ""


def test_new_posting_later_gets_its_first_seen_and_is_not_first_run(tmp_path):
    day(tmp_path, "2026-11-26", lever("a"))
    day(tmp_path, "2026-11-27", lever("a", "b"))
    h = by_id(tmp_path)
    assert h["palantir:b"]["first_seen"] == "2026-11-27"
    assert h["palantir:b"]["first_run"] is False


def test_last_seen_advances_and_first_seen_stays(tmp_path):
    day(tmp_path, "2026-11-26", lever("a"))
    day(tmp_path, "2026-11-27", lever("a"))
    day(tmp_path, "2026-11-28", lever("a"))
    a = by_id(tmp_path)["palantir:a"]
    assert (a["first_seen"], a["last_seen"], a["status"]) == ("2026-11-26", "2026-11-28", "open")


def test_zero_change_day_changes_only_last_seen(tmp_path):
    day(tmp_path, "2026-11-26", lever("a", "b"))
    before = by_id(tmp_path)
    day(tmp_path, "2026-11-27", lever("a", "b"))
    after = by_id(tmp_path)
    for pid in before:
        changed = {k for k in before[pid] if before[pid][k] != after[pid][k]}
        assert changed == {"last_seen"}


# ---------------- removal ----------------
def test_missing_posting_is_removed_on_that_day(tmp_path):
    day(tmp_path, "2026-11-26", lever("a", "b"))
    day(tmp_path, "2026-11-27", lever("a"))
    b = by_id(tmp_path)["palantir:b"]
    assert (b["status"], b["removed_date"], b["last_seen"]) == ("removed", "2026-11-27", "2026-11-26")


def test_removed_date_is_kept_while_posting_stays_gone(tmp_path):
    day(tmp_path, "2026-11-26", lever("a", "b"))
    day(tmp_path, "2026-11-27", lever("a"))
    day(tmp_path, "2026-11-28", lever("a"))
    assert by_id(tmp_path)["palantir:b"]["removed_date"] == "2026-11-27"


def test_failed_source_day_removes_nothing(tmp_path):
    day(tmp_path, "2026-11-26", lever("a"), ashby("x"))
    day(tmp_path, "2026-11-27", None, ashby("x"))          # palantir failed: no file
    h = by_id(tmp_path)
    a = h["palantir:a"]
    assert (a["status"], a["removed_date"], a["last_seen"]) == ("open", "", "2026-11-26")
    assert h["ramp:x"]["last_seen"] == "2026-11-27"         # other source still processed


def test_removal_after_a_failed_day_uses_the_next_successful_day(tmp_path):
    day(tmp_path, "2026-11-26", lever("a", "b"))
    day(tmp_path, "2026-11-27", None, ashby("x"))           # palantir failed
    day(tmp_path, "2026-11-28", lever("a"))
    assert by_id(tmp_path)["palantir:b"]["removed_date"] == "2026-11-28"


def test_one_source_does_not_remove_another_sources_postings(tmp_path):
    day(tmp_path, "2026-11-26", lever("a"), ashby("x"))
    day(tmp_path, "2026-11-27", lever("a"), ashby("y"))
    h = by_id(tmp_path)
    assert h["palantir:a"]["status"] == "open"
    assert h["ramp:x"]["status"] == "removed"


# ---------------- reopening ----------------
def test_removed_posting_that_returns_reopens_with_first_seen_unchanged(tmp_path):
    day(tmp_path, "2026-11-26", lever("a", "b"))
    day(tmp_path, "2026-11-27", lever("a"))
    day(tmp_path, "2026-11-28", lever("a", "b"))
    b = by_id(tmp_path)["palantir:b"]
    assert b["status"] == "open"
    assert b["removed_date"] == ""
    assert b["first_seen"] == "2026-11-26"
    assert b["last_seen"] == "2026-11-28"
    assert b["first_run"] is True     # it was in palantir's first file


# ---------------- sources starting at different dates ----------------
def test_source_added_later_has_its_own_first_run(tmp_path):
    day(tmp_path, "2026-11-26", lever("a"))
    day(tmp_path, "2026-11-28", lever("a"), ashby("x"))     # ramp's first file
    day(tmp_path, "2026-11-29", lever("a"), ashby("x", "y"))
    h = by_id(tmp_path)
    assert h["ramp:x"]["first_run"] is True and h["ramp:x"]["first_seen"] == "2026-11-28"
    assert h["ramp:y"]["first_run"] is False


def test_source_whose_first_day_failed_gets_first_run_on_its_first_file(tmp_path):
    day(tmp_path, "2026-11-26", None, ashby("x"))           # palantir failed day 1
    day(tmp_path, "2026-11-27", lever("a"), ashby("x"))
    assert by_id(tmp_path)["palantir:a"]["first_run"] is True


# ---------------- columns, title rule, latest version ----------------
def test_in_role_comes_from_title_rule(tmp_path):
    day(tmp_path, "2026-11-26", lever("a"), ashby("x"))
    h = by_id(tmp_path)
    assert h["palantir:a"]["in_role"] is True      # "Data Analyst a"
    assert h["ramp:x"]["in_role"] is False         # "Engineer x"


def test_changed_title_updates_row_and_in_role(tmp_path):
    day(tmp_path, "2026-11-26", lever("a", title="Engineer"))
    day(tmp_path, "2026-11-27", lever("a", title="Financial Analyst"))
    a = by_id(tmp_path)["palantir:a"]
    assert a["title"] == "Financial Analyst a" and a["in_role"] is True
    assert a["first_seen"] == "2026-11-26"


def test_csv_columns_order_booleans_and_dates(tmp_path):
    day(tmp_path, "2026-11-26", lever("b", "a"), ashby("x"))
    text = to_csv(build_rows(tmp_path))
    rows = list(csv.DictReader(io.StringIO(text)))
    assert list(rows[0]) == HISTORY_COLUMNS
    assert [r["posting_id"] for r in rows] == ["palantir:a", "palantir:b", "ramp:x"]
    assert {r["in_role"] for r in rows} <= {"true", "false"}
    assert {r["first_run"] for r in rows} == {"true"}
    assert rows[0]["posted_date"] == "2025-11-26"   # createdAt 1764115200000 ms
    assert rows[0]["source_id"] == "a" and rows[0]["employer"] == "Palantir"


# ---------------- reproducibility ----------------
def test_rebuild_is_identical_and_ignores_existing_history(tmp_path):
    raw = tmp_path / "raw"
    day(raw, "2026-11-26", lever("a", "b"), ashby("x"))
    day(raw, "2026-11-27", lever("a"), None)
    day(raw, "2026-11-28", lever("a", "b", "c"), ashby("x", "y"))
    out = tmp_path / "history.csv"
    main(["--raw-dir", str(raw), "--out", str(out)])
    first = out.read_bytes()
    out.write_text("garbage that must not influence the rebuild\n")
    main(["--raw-dir", str(raw), "--out", str(out)])
    assert out.read_bytes() == first
    out.unlink()
    main(["--raw-dir", str(raw), "--out", str(out)])
    assert out.read_bytes() == first


def test_empty_raw_dir_gives_header_only(tmp_path):
    assert to_csv(build_rows(tmp_path / "nothing")).strip() == ",".join(HISTORY_COLUMNS)


# ---------------- retired sources ----------------
def test_retired_source_raw_files_are_ignored(tmp_path):
    day(tmp_path, "2026-11-26", lever("a"), ashby("x"))
    day(tmp_path, "2026-11-27", None, ashby("x"))      # palantir no longer collected
    h = {r["posting_id"]: r for r in build_rows(tmp_path, active={"ramp"})}
    assert set(h) == {"ramp:x"}                         # palantir:a is not frozen as open
