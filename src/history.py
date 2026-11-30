"""Build data/history.csv from the raw files ALONE.

Run:  python -m src.history
      python -m src.history --raw-dir some/raw --out some/history.csv   (testing)

The builder never reads the existing history.csv. It replays every raw file,
oldest date first, so deleting history.csv and running this again gives the
exact same file, and any rule change (e.g. the title rule) applies to every day.

For each date D (oldest first), for each source S that has a raw file on D:
  * every posting S lists on D:
      - seen for the first time   -> first_seen = D, status = open
                                     first_run = true if D is S's first raw date
      - seen before               -> status = open, removed_date cleared
                                     (first_seen never changes)
      - always                    -> last_seen = D; descriptive columns updated
                                     to the latest version of the posting
  * every OPEN posting of S that S no longer lists on D
                                  -> status = removed, removed_date = D
A source with NO raw file on D (it failed) is skipped for D: no removals.

Only raw files of sources on the CURRENT watch list (src/sources.py SOURCES)
are used. Raw files of retired sources stay in data/raw/ but are skipped, so a
dropped employer's postings do not stay "open" forever.
"""
import argparse
import csv
import io
from pathlib import Path

from src import config
from src.adapters import parse_postings
from src.collect import read_gzip_json
from src.log import setup_logging
from src.roles import in_role
from src.sources import ACTIVE_NAMES, source_by_name


def raw_files_by_date(raw_dir: Path) -> dict[str, dict[str, Path]]:
    """{date: {source_name: path}} for every data/raw/<date>/<source>.json.gz."""
    out: dict[str, dict[str, Path]] = {}
    if not raw_dir.exists():
        return out
    for day in sorted(p for p in raw_dir.iterdir() if p.is_dir()):
        files = {f.name[: -len(".json.gz")]: f for f in sorted(day.glob("*.json.gz"))}
        if files:
            out[day.name] = files
    return out


def build_rows(raw_dir: Path, active=None) -> list[dict]:
    """Replay all raw files of the active sources; return rows sorted by posting_id."""
    active = ACTIVE_NAMES if active is None else active
    by_date = raw_files_by_date(raw_dir)
    rows: dict[str, dict] = {}             # posting_id -> row
    first_date: dict[str, str] = {}       # source -> date of its first raw file

    for date in sorted(by_date):
        for name, path in sorted(by_date[date].items()):
            if name not in active:
                continue                       # retired source: not part of the history
            source = source_by_name(name)
            first_date.setdefault(name, date)
            listed = set()
            for p in parse_postings(source, read_gzip_json(path)):
                pid = f"{p['source']}:{p['source_id']}"
                if pid in listed:
                    continue
                listed.add(pid)
                row = rows.get(pid)
                if row is None:
                    row = rows[pid] = {
                        "posting_id": pid,
                        "first_run": date == first_date[name],
                        "first_seen": date,
                    }
                row.update(p)                       # latest title/location/url/...
                row["in_role"] = in_role(p["title"])
                row["last_seen"] = date
                row["status"] = "open"
                row["removed_date"] = ""
            # Postings this source used to list but no longer does.
            for row in rows.values():
                if (row["source"] == name and row["status"] == "open"
                        and row["posting_id"] not in listed):
                    row["status"] = "removed"
                    row["removed_date"] = date

    return [rows[k] for k in sorted(rows)]


def to_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=config.HISTORY_COLUMNS, lineterminator="\n")
    w.writeheader()
    for r in rows:
        out = {k: r.get(k, "") for k in config.HISTORY_COLUMNS}
        out["in_role"] = "true" if r["in_role"] else "false"
        out["first_run"] = "true" if r["first_run"] else "false"
        w.writerow(out)
    return buf.getvalue()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Rebuild history.csv from raw files.")
    ap.add_argument("--raw-dir", default=str(config.RAW_DIR))
    ap.add_argument("--out", default=str(config.HISTORY_PATH))
    args = ap.parse_args(argv)
    log = setup_logging()
    rows = build_rows(Path(args.raw_dir))
    Path(args.out).write_text(to_csv(rows), encoding="utf-8")
    log.info("wrote %s: %d postings (%d open)", args.out, len(rows),
             sum(r["status"] == "open" for r in rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
