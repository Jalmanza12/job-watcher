"""Daily collection step: call every source and save the raw responses.

Run:  python -m src.collect            (uses today's UTC date)
      python -m src.collect --date 2026-11-26 --raw-dir /tmp/raw --runs-dir /tmp/runs   (testing)

For each source, independently:
  success -> write data/raw/<UTC_DATE>/<source>.json.gz (the JSON exactly as
             the board returned it, gzip-compressed)
  failure -> write NO raw file, log the error, move on to the next source

"A raw file exists for source S on date D" is the ONLY thing the history
builder uses to decide that S succeeded on D. So a failed source can never
make its jobs look removed.

Same-day re-runs replace that day's raw files with the new responses: a
success overwrites the source's file. A failure writes nothing, so a file that
an earlier run saved successfully the same day is kept: Workday rate-limits
GitHub Actions at random, and deleting a good observation because a later run
was blocked would throw real data away. The day still counts once.

The result of every source, success or failure, is recorded in
data/runs/<UTC_DATE>.json. A same-day re-run updates that record: a source
that fails now but already succeeded earlier today keeps its earlier result
(its earlier raw file is kept too), marked "kept": true, so the record always
describes the raw files the day really has. The status step reads it.
"""
import argparse
import gzip
import threading
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import requests

from src import config
import time

from src import adapters
from src.adapters import SourceError, fetch_raw, parse_postings
from src.log import setup_logging
from src.sources import SOURCES

RUNS_DIR = config.DATA_DIR / "runs"


def utc_today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def write_gzip_json(path: Path, data) -> None:
    """Write JSON compressed with gzip. Writes to a temp file then renames,
    so a crash mid-write never leaves a half-written raw file behind."""
    path.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    tmp = path.with_suffix(path.suffix + ".tmp")
    # mtime=0 -> identical responses produce identical bytes
    tmp.write_bytes(gzip.compress(body, compresslevel=9, mtime=0))
    os.replace(tmp, path)


def read_gzip_json(path: Path):
    return json.loads(gzip.decompress(path.read_bytes()).decode("utf-8"))


PARALLEL = 6   # sources fetched at the same time, but never two on the same Workday
               # data center (wd1, wd3, wd5, ...): Workday rate-limits per data center,
               # so parallel requests to one data center get HTTP 429.
_DC_LOCKS = defaultdict(threading.Lock)
RUN_BUDGET = 20 * 60   # seconds for the whole collection step (the workflow allows 45 min)


def data_center(src: dict) -> str:
    """'mars.wd3.myworkdayjobs.com' -> 'wd3'; non-Workday sources each get their own key."""
    host = src.get("host", "")
    return host.split(".")[1] if host.endswith(".myworkdayjobs.com") else src["name"]


def collect(run_date: str, raw_dir: Path, sources=None, fetch=None, log=None) -> list[dict]:
    """Call every source once (several in parallel). Returns one result per source,
    in watch-list order."""
    sources = SOURCES if sources is None else sources
    fetch = fetch or fetch_raw
    log = log or setup_logging()
    adapters.RUN_DEADLINE = time.monotonic() + RUN_BUDGET
    with ThreadPoolExecutor(max_workers=PARALLEL) as pool:
        return list(pool.map(lambda src: _collect_one(src, run_date, raw_dir, fetch, log), sources))


def _collect_one(src: dict, run_date: str, raw_dir: Path, fetch, log) -> dict:
    name = src["name"]
    path = raw_dir / run_date / f"{name}.json.gz"
    with _DC_LOCKS[data_center(src)], requests.Session() as session:
        try:
            raw = fetch(src, session=session)
            count = len(parse_postings(src, raw))
            if count == 0:
                # These boards always have openings. An empty list is far more
                # likely a broken board than every job closing at once, so we
                # treat it as a failure instead of recording mass removals.
                raise SourceError("response contained 0 postings")
            write_gzip_json(path, raw)
            log.info("%-13s ok   %4d postings", name, count)
            return {"name": name, "ok": True, "count": count, "error": ""}
        except Exception as exc:  # one source failing must never stop the others
            msg = str(exc) if isinstance(exc, SourceError) else f"{exc.__class__.__name__}: {exc}"
            # No new file. An earlier successful file from today (if any) is kept.
            log.error("%-13s FAIL %s", name, msg)
            return {"name": name, "ok": False, "count": 0, "error": msg}


def merge_day_record(previous: list[dict], new: list[dict], raw_day: Path) -> list[dict]:
    """Combine today's earlier record with this run's results (see module docstring)."""
    before = {r["name"]: r for r in previous}
    merged = []
    for r in new:
        old = before.get(r["name"])
        if (not r["ok"] and old and old["ok"]
                and (raw_day / f"{r['name']}.json.gz").exists()):
            merged.append(dict(old, kept=True))
        else:
            merged.append(r)
    return merged


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Collect raw job-board responses.")
    ap.add_argument("--date", default=None, help="UTC date YYYY-MM-DD (default: today)")
    ap.add_argument("--raw-dir", default=str(config.RAW_DIR))
    ap.add_argument("--runs-dir", default=str(RUNS_DIR))
    args = ap.parse_args(argv)

    log = setup_logging()
    run_date = args.date or utc_today()
    run_time = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    log.info("collecting %d sources for %s", len(SOURCES), run_date)

    results = collect(run_date, Path(args.raw_dir), log=log)

    run_file = Path(args.runs_dir) / f"{run_date}.json"
    run_file.parent.mkdir(parents=True, exist_ok=True)
    if run_file.exists():
        previous = json.loads(run_file.read_text()).get("sources", [])
        results = merge_day_record(previous, results, Path(args.raw_dir) / run_date)
    run_file.write_text(json.dumps(
        {"run_date": run_date, "run_time": run_time, "sources": results}, indent=2) + "\n")

    ok = sum(r["ok"] for r in results)
    log.info("%d/%d sources succeeded", ok, len(results))
    if not ok:
        # Still exit 0: the run must finish and commit its record (assignment rule).
        print("::warning::every source failed in this run")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
