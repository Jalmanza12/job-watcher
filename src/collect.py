"""Daily collection step: call every source and save the raw responses.

Run:  python -m src.collect            (uses today's UTC date)
      python -m src.collect --date 2026-11-26 --raw-dir /tmp/test-raw   (testing)

For each source, independently:
  success -> write data/raw/<UTC_DATE>/<source>.json.gz (the JSON exactly as
             the board returned it, gzip-compressed)
  failure -> write NO raw file, log the error, move on to the next source

"A raw file exists for source S on date D" is the ONLY thing the history
builder uses to decide that S succeeded on D. So a failed source can never
make its jobs look removed.

Same-day re-runs: a new success replaces that day's file (newest data wins).
A failure never deletes a file saved by an earlier successful run that day,
because that earlier response is still a valid observation for the date.

The result of the latest run (ok/count per source) is written to
data/last_run.json, which the status step reads.
"""
import argparse
import gzip
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import requests

from src import config
from src.adapters import SourceError, fetch_raw, parse_postings
from src.log import setup_logging
from src.sources import SOURCES

LAST_RUN_PATH = config.DATA_DIR / "last_run.json"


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


def collect(run_date: str, raw_dir: Path, sources=None, fetch=None, log=None) -> list[dict]:
    """Call every source once. Returns one result dict per source."""
    sources = SOURCES if sources is None else sources
    fetch = fetch or fetch_raw
    log = log or setup_logging()
    session = requests.Session()
    results = []
    for src in sources:
        name = src["name"]
        try:
            raw = fetch(src, session=session)
            count = len(parse_postings(src, raw))
            if count == 0:
                # These boards always have openings. An empty list is far more
                # likely a broken board than every job closing at once, so we
                # treat it as a failure instead of recording mass removals.
                raise SourceError("response contained 0 postings")
            write_gzip_json(raw_dir / run_date / f"{name}.json.gz", raw)
            results.append({"name": name, "ok": True, "count": count, "error": ""})
            log.info("%-13s ok   %4d postings", name, count)
        except Exception as exc:  # one source failing must never stop the others
            msg = str(exc) if isinstance(exc, SourceError) else f"{exc.__class__.__name__}: {exc}"
            results.append({"name": name, "ok": False, "count": 0, "error": msg})
            log.error("%-13s FAIL %s", name, msg)
    return results


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Collect raw job-board responses.")
    ap.add_argument("--date", default=None, help="UTC date YYYY-MM-DD (default: today)")
    ap.add_argument("--raw-dir", default=str(config.RAW_DIR))
    ap.add_argument("--last-run", default=str(LAST_RUN_PATH))
    args = ap.parse_args(argv)

    log = setup_logging()
    run_date = args.date or utc_today()
    run_time = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    log.info("collecting %d sources for %s", len(SOURCES), run_date)

    results = collect(run_date, Path(args.raw_dir), log=log)

    last_run = Path(args.last_run)
    last_run.parent.mkdir(parents=True, exist_ok=True)
    last_run.write_text(json.dumps(
        {"run_date": run_date, "run_time": run_time, "sources": results}, indent=2) + "\n")

    ok = sum(r["ok"] for r in results)
    log.info("%d/%d sources succeeded", ok, len(results))
    return 0 if ok else 1  # only a total failure fails the workflow


if __name__ == "__main__":
    raise SystemExit(main())
