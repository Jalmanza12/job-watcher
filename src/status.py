"""Write data/status.json, which describes the latest run.

Run:  python -m src.status      (after python -m src.history)

Keys (assignment-specified):
  run_time           UTC time of the latest run            <- data/runs/<latest>.json
  first_run_date     date of the earliest raw file          <- data/raw/
  days_with_success  number of different dates with a raw file
  open               postings with status open              <- data/history.csv
  new_today          first_seen == latest run date, first_run == false
  removed_today      removed_date == latest run date
  sources            [{name, ok, count}] for every source in the latest run
                     (plus "employer", the display name, for the website)
"""
import argparse
import csv
import json
from pathlib import Path

from src import config
from src.collect import RUNS_DIR
from src.history import raw_files_by_date
from src.log import setup_logging
from src.sources import source_by_name


def latest_run(runs_dir: Path) -> dict:
    files = sorted(runs_dir.glob("*.json"))
    if not files:
        raise SystemExit(f"no run records in {runs_dir}; run python -m src.collect first")
    return json.loads(files[-1].read_text())


def _employer(name: str) -> str:
    try:
        return source_by_name(name)["employer"]
    except KeyError:
        return name


def build_status(raw_dir: Path, history_path: Path, runs_dir: Path) -> dict:
    run = latest_run(runs_dir)
    day = run["run_date"]
    dates = sorted(raw_files_by_date(raw_dir))
    with open(history_path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return {
        "run_time": run["run_time"],
        "first_run_date": dates[0] if dates else None,
        "days_with_success": len(dates),
        "open": sum(r["status"] == "open" for r in rows),
        "new_today": sum(r["first_seen"] == day and r["first_run"] == "false" for r in rows),
        "removed_today": sum(r["removed_date"] == day for r in rows),
        "sources": [{"name": s["name"], "ok": s["ok"], "count": s["count"],
                     "employer": _employer(s["name"])} for s in run["sources"]],
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Write status.json for the latest run.")
    ap.add_argument("--raw-dir", default=str(config.RAW_DIR))
    ap.add_argument("--history", default=str(config.HISTORY_PATH))
    ap.add_argument("--runs-dir", default=str(RUNS_DIR))
    ap.add_argument("--out", default=str(config.STATUS_PATH))
    args = ap.parse_args(argv)
    log = setup_logging()
    status = build_status(Path(args.raw_dir), Path(args.history), Path(args.runs_dir))
    Path(args.out).write_text(json.dumps(status, indent=2) + "\n")
    log.info("wrote %s: open=%d new_today=%d removed_today=%d", args.out,
             status["open"], status["new_today"], status["removed_today"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
