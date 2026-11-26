"""Live smoke test: fetch every source once and print what we got.

Run:  python -m src.check_sources
This calls the real job boards (unlike pytest). It saves nothing.
"""
import requests

from src.adapters import SourceError, fetch_raw, parse_postings
from src.log import setup_logging
from src.sources import SOURCES


def main() -> int:
    log = setup_logging()
    session = requests.Session()
    failures = 0
    print(f"{'source':<13}{'ats':<11}{'jobs':>5}{'no loc':>8}{'no dept':>8}{'no date':>8}{'dup ids':>8}")
    for src in SOURCES:
        try:
            postings = parse_postings(src, fetch_raw(src, session=session))
        except SourceError as exc:
            failures += 1
            log.error("%s FAILED: %s", src["name"], exc)
            continue
        ids = [p["source_id"] for p in postings]
        print(f"{src['name']:<13}{src['ats']:<11}{len(postings):>5}"
              f"{sum(not p['location'] for p in postings):>8}"
              f"{sum(not p['department'] for p in postings):>8}"
              f"{sum(not p['posted_date'] for p in postings):>8}"
              f"{len(ids) - len(set(ids)):>8}")
    print(f"\n{len(SOURCES) - failures}/{len(SOURCES)} sources OK")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
