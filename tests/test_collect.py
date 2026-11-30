"""The collector saves raw files for successes only and never stops on a failure."""
import json
from pathlib import Path

from src import collect as C
from src.adapters import SourceError

FIX = Path(__file__).parent / "fixtures"
SRC = [
    {"name": "ramp", "employer": "Ramp", "ats": "ashby", "token": "ramp"},
    {"name": "palantir", "employer": "Palantir", "ats": "lever", "token": "palantir"},
    {"name": "robinhood", "employer": "Robinhood", "ats": "greenhouse", "token": "robinhood"},
]
FIXTURE_FOR = {"ramp": "ashby_jobboard.json", "palantir": "lever_postings.json",
               "robinhood": "greenhouse_raw.json"}


def fake_fetch(fail=(), empty=(), crash=()):
    def fetch(src, session=None):
        n = src["name"]
        if n in fail:
            raise SourceError("HTTP 503")
        if n in crash:
            raise RuntimeError("unexpected bug")
        if n in empty:
            return {"jobs": []}
        return json.loads((FIX / FIXTURE_FOR[n]).read_text())
    return fetch


def test_all_succeed_writes_one_raw_file_each(tmp_path):
    res = C.collect("2026-11-26", tmp_path, SRC, fake_fetch())
    assert [r["ok"] for r in res] == [True, True, True]
    assert sorted(p.name for p in (tmp_path / "2026-11-26").iterdir()) == [
        "palantir.json.gz", "ramp.json.gz", "robinhood.json.gz"]


def test_raw_file_round_trips_to_original_response(tmp_path):
    C.collect("2026-11-26", tmp_path, SRC, fake_fetch())
    saved = C.read_gzip_json(tmp_path / "2026-11-26" / "robinhood.json.gz")
    assert saved == json.loads((FIX / "greenhouse_raw.json").read_text())


def test_failed_source_gets_no_file_and_others_continue(tmp_path):
    res = C.collect("2026-11-26", tmp_path, SRC, fake_fetch(fail={"ramp"}))
    by = {r["name"]: r for r in res}
    assert by["ramp"] == {"name": "ramp", "ok": False, "count": 0, "error": "HTTP 503"}
    assert by["palantir"]["ok"] and by["robinhood"]["ok"]  # sources after the failure still ran
    assert not (tmp_path / "2026-11-26" / "ramp.json.gz").exists()
    assert (tmp_path / "2026-11-26" / "palantir.json.gz").exists()


def test_unexpected_exception_is_contained(tmp_path):
    res = C.collect("2026-11-26", tmp_path, SRC, fake_fetch(crash={"palantir"}))
    assert [r["ok"] for r in res] == [True, False, True]
    assert "RuntimeError" in res[1]["error"]


def test_empty_board_is_treated_as_failure(tmp_path):
    res = C.collect("2026-11-26", tmp_path, SRC, fake_fetch(empty={"ramp"}))
    assert res[0]["ok"] is False and "0 postings" in res[0]["error"]
    assert not (tmp_path / "2026-11-26" / "ramp.json.gz").exists()


def test_same_day_rerun_replaces_successes_and_keeps_earlier_file_on_failure(tmp_path):
    C.collect("2026-11-26", tmp_path, SRC, fake_fetch())
    before = (tmp_path / "2026-11-26" / "ramp.json.gz").read_bytes()
    C.collect("2026-11-26", tmp_path, SRC, fake_fetch(fail={"ramp"}))
    assert (tmp_path / "2026-11-26" / "ramp.json.gz").read_bytes() == before   # kept


def test_same_day_rerun_overwrites_on_success(tmp_path):
    C.collect("2026-11-26", tmp_path, SRC, fake_fetch())
    def changed(src, session=None):
        return [{"id": "new", "text": "Data Analyst"}] if src["name"] == "palantir" else fake_fetch()(src)
    C.collect("2026-11-26", tmp_path, SRC, changed)
    assert C.read_gzip_json(tmp_path / "2026-11-26" / "palantir.json.gz") == [{"id": "new", "text": "Data Analyst"}]


def test_failure_does_not_touch_other_days(tmp_path):
    C.collect("2026-11-25", tmp_path, SRC, fake_fetch())
    C.collect("2026-11-26", tmp_path, SRC, fake_fetch(fail={"ramp"}))
    assert (tmp_path / "2026-11-25" / "ramp.json.gz").exists()


def test_same_day_rerun_is_byte_identical(tmp_path):
    C.collect("2026-11-26", tmp_path, SRC, fake_fetch())
    first = {p.name: p.read_bytes() for p in (tmp_path / "2026-11-26").iterdir()}
    C.collect("2026-11-26", tmp_path, SRC, fake_fetch())
    second = {p.name: p.read_bytes() for p in (tmp_path / "2026-11-26").iterdir()}
    assert first == second  # no spurious git changes on a re-run


def run_main(tmp_path):
    return C.main(["--date", "2026-11-26", "--raw-dir", str(tmp_path / "raw"),
                   "--runs-dir", str(tmp_path / "runs")])


def test_main_records_every_source_result_for_the_day(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "SOURCES", SRC)
    monkeypatch.setattr(C, "fetch_raw", fake_fetch(fail={"ramp"}))
    assert run_main(tmp_path) == 0  # partial failure still a successful run
    data = json.loads((tmp_path / "runs" / "2026-11-26.json").read_text())
    assert data["run_date"] == "2026-11-26" and data["run_time"].endswith("Z")
    assert [(s["name"], s["ok"]) for s in data["sources"]] == [
        ("ramp", False), ("palantir", True), ("robinhood", True)]


def test_main_still_finishes_when_every_source_fails(tmp_path, monkeypatch):
    # A run must finish (and the workflow commit) even if all sources fail.
    monkeypatch.setattr(C, "SOURCES", SRC)
    monkeypatch.setattr(C, "fetch_raw", fake_fetch(fail={"ramp", "palantir", "robinhood"}))
    assert run_main(tmp_path) == 0
    data = json.loads((tmp_path / "runs" / "2026-11-26.json").read_text())
    assert not any(s["ok"] for s in data["sources"])


def test_data_center_grouping():
    assert C.data_center({"name": "mars", "host": "mars.wd3.myworkdayjobs.com"}) == "wd3"
    assert C.data_center({"name": "pwc", "host": "pwc.wd3.myworkdayjobs.com"}) == "wd3"
    assert C.data_center({"name": "ramp", "ats": "ashby"}) == "ramp"


def test_same_day_record_keeps_earlier_success(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "SOURCES", SRC)
    monkeypatch.setattr(C, "fetch_raw", fake_fetch())
    run_main(tmp_path)                                   # morning: all ok
    monkeypatch.setattr(C, "fetch_raw", fake_fetch(fail={"ramp", "palantir"}))
    (tmp_path / "raw" / "2026-11-26" / "palantir.json.gz").unlink()   # no earlier file for palantir
    run_main(tmp_path)                                   # afternoon: ramp + palantir fail
    rec = {s["name"]: s for s in json.loads((tmp_path / "runs" / "2026-11-26.json").read_text())["sources"]}
    assert rec["ramp"]["ok"] is True and rec["ramp"]["kept"] is True      # earlier file + result kept
    assert rec["palantir"]["ok"] is False                                 # nothing to keep
    assert rec["robinhood"]["ok"] is True and "kept" not in rec["robinhood"]
