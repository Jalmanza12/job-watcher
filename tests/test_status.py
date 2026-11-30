"""status.json counts for the latest run."""
import json

from src.collect import write_gzip_json
from src.history import main as build_history
from src.status import build_status


def lever(*ids):
    return [{"id": i, "text": f"Data Analyst {i}", "categories": {}} for i in ids]


def setup(tmp_path, days, run_date, sources):
    raw, runs = tmp_path / "raw", tmp_path / "runs"
    for date, ids in days.items():
        if ids is not None:
            write_gzip_json(raw / date / "palantir.json.gz", lever(*ids))
    runs.mkdir()
    (runs / f"{run_date}.json").write_text(json.dumps(
        {"run_date": run_date, "run_time": f"{run_date}T06:20:00Z", "sources": sources}))
    hist = tmp_path / "history.csv"
    build_history(["--raw-dir", str(raw), "--out", str(hist)])
    return build_status(raw, hist, runs)


OK = [{"name": "palantir", "ok": True, "count": 2, "error": ""}]


def test_status_counts(tmp_path):
    s = setup(tmp_path, {"2026-11-26": ["a", "b", "c"], "2026-11-27": ["a", "b", "d", "e"]},
              "2026-11-27", OK)
    assert s == {
        "run_time": "2026-11-27T06:20:00Z",
        "first_run_date": "2026-11-26",
        "days_with_success": 2,
        "open": 4,               # a b d e
        "new_today": 2,          # d e
        "removed_today": 1,      # c
        "sources": [{"name": "palantir", "ok": True, "count": 2, "employer": "Palantir"}],
    }


def test_first_day_new_today_excludes_first_run(tmp_path):
    s = setup(tmp_path, {"2026-11-26": ["a", "b"]}, "2026-11-26", OK)
    assert (s["new_today"], s["open"], s["days_with_success"]) == (0, 2, 1)


def test_failed_latest_run_reports_not_ok_and_no_changes(tmp_path):
    failed = [{"name": "palantir", "ok": False, "count": 0, "error": "HTTP 503"}]
    s = setup(tmp_path, {"2026-11-26": ["a", "b"], "2026-11-27": None}, "2026-11-27", failed)
    assert s["sources"] == [{"name": "palantir", "ok": False, "count": 0, "employer": "Palantir"}]
    assert (s["open"], s["new_today"], s["removed_today"]) == (2, 0, 0)
    assert s["days_with_success"] == 1   # 11-27 has no raw file
