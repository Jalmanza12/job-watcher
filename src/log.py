"""One shared logging setup so every step prints the same readable format.

GitHub Actions shows stdout in the run log, so plain console logging is all
we need -- no log files.
"""
import logging


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%SZ",
    )
    logging.Formatter.converter = __import__("time").gmtime  # timestamps in UTC
    return logging.getLogger("job_watcher")
