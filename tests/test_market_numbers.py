"""The Market page numbers (site/js/metrics.js, run in Node) must agree with an
independent Python calculation from history.csv, for every section's definition.
Skipped if Node is not installed (GitHub's ubuntu runner has it)."""
import csv
import io
import json
import shutil
import subprocess
from datetime import date, timedelta
from pathlib import Path
from statistics import median

import pytest

from src.collect import write_gzip_json
from src.history import build_rows, to_csv

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node not installed")

JS = """
const M = require(process.argv[1]);
const fs = require('fs');
const rows = M.parseCSV(fs.readFileSync(0, 'utf8'));
const last = process.argv[2];
const d = M.daysOpen(rows);
console.log(JSON.stringify({
  n: rows.length,
  newPerDay: M.newPerDay(rows), removedPerDay: M.removedPerDay(rows),
  openByEmployer: M.openByEmployer(rows), daysOpenMedian: d.median, daysOpenCount: d.values.length,
  within7: M.removedWithin7(rows, last), topLocations: M.topLocations(rows, 10),
  newOn: M.newOn(rows, last).length, removedOn: M.removedOn(rows, last).length,
  tracked: M.trackedByFirstSeen(rows),
}));
"""


def run_js(csv_text, last):
    out = subprocess.run([NODE, "-e", JS, str(ROOT / "site/js/metrics.js"), last],
                         input=csv_text, capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def d(s):
    return date.fromisoformat(s)


def python_metrics(rows, last):
    """Independent implementation of the assignment's definitions."""
    dates_used = sorted({x for r in rows for x in (r["first_seen"], r["last_seen"], r["removed_date"]) if x})
    span = [(d(dates_used[0]) + timedelta(n)).isoformat()
            for n in range((d(dates_used[-1]) - d(dates_used[0])).days + 1)]
    fresh = [r for r in rows if r["first_run"] == "false"]
    days_open = [(d(r["removed_date"]) - d(r["first_seen"])).days
                 for r in rows if r["status"] == "removed" and r["first_run"] == "false"]
    cutoff = (d(last) - timedelta(7)).isoformat()
    elig = [r for r in fresh if r["first_seen"] <= cutoff]
    quick = [r for r in elig if r["removed_date"] and (d(r["removed_date"]) - d(r["first_seen"])).days <= 7]
    open_rows = [r for r in rows if r["status"] == "open"]
    by_emp, by_loc = {}, {}
    for r in open_rows:
        by_emp[r["employer"]] = by_emp.get(r["employer"], 0) + 1
        loc = r["location"] or "Not listed"
        by_loc[loc] = by_loc.get(loc, 0) + 1
    rank = lambda m: [[k, v] for k, v in sorted(m.items(), key=lambda kv: (-kv[1], kv[0]))]
    return {
        "n": len(rows),
        "newPerDay": {"dates": span,
                      "all": [sum(r["first_seen"] == x for r in fresh) for x in span],
                      "role": [sum(r["first_seen"] == x and r["in_role"] == "true" for r in fresh) for x in span]},
        "removedPerDay": {"dates": span, "removed": [sum(r["removed_date"] == x for r in rows) for x in span]},
        "openByEmployer": rank(by_emp),
        "daysOpenMedian": median(days_open) if days_open else None,
        "daysOpenCount": len(days_open),
        "within7": {"cutoff": cutoff, "eligible": len(elig), "quick": len(quick),
                    "share": len(quick) / len(elig) if elig else None},
        "topLocations": rank(by_loc)[:10],
        "newOn": sum(r["first_seen"] == last and r["first_run"] == "false" for r in rows),
        "removedOn": sum(r["removed_date"] == last for r in rows),
        "tracked": [{"first_seen": x,
                     "open": sum(r["first_seen"] == x and r["status"] == "open" for r in fresh),
                     "removed": sum(r["first_seen"] == x and r["status"] == "removed" for r in fresh),
                     "eligibleFrom": (d(x) + timedelta(7)).isoformat()}
                    for x in sorted({r["first_seen"] for r in fresh})],
    }


def lever(ids, loc="NYC"):
    return [{"id": i, "text": ("Data Analyst " if i.startswith("r") else "Engineer ") + i,
             "categories": {"location": loc, "team": "X"}} for i in ids]


def ashby(ids):
    return {"jobs": [{"id": i, "title": f'Analyst, "Quoted", {i}', "location": "San Francisco, CA",
                      "department": "Finance"} for i in ids]}


def test_metrics_agree_on_synthetic_multi_week_history(tmp_path):
    raw = tmp_path
    # 12 days with arrivals, removals, a reopening, a failed day and a late-starting source.
    plan = {
        "2026-11-20": (["a", "b", "r1", "c"], None),
        "2026-11-21": (["a", "b", "r1", "c", "r2", "d"], ["x", "y"]),
        "2026-11-22": (["a", "r1", "c", "r2", "d", "e"], ["x", "y", "z"]),
        "2026-11-23": (None, ["x", "z"]),                       # palantir failed
        "2026-11-24": (["a", "r1", "r2", "e", "f"], ["x", "z", "w"]),
        "2026-11-25": (["a", "r1", "r2", "e", "f", "b"], ["x", "w"]),   # b reopens
        "2026-11-27": (["a", "r2", "f", "b", "g"], ["x", "w", "v"]),    # 11-26 nobody ran
        "2026-11-29": (["a", "r2", "b", "g", "r3"], ["x", "v"]),
        "2026-12-01": (["a", "b", "g", "r3"], ["x", "v", "u"]),
    }
    for day, (pal, ram) in plan.items():
        if pal is not None:
            write_gzip_json(raw / day / "palantir.json.gz", lever(pal, loc="New York, NY" if day > "2026-11-24" else "NYC"))
        if ram is not None:
            write_gzip_json(raw / day / "ramp.json.gz", ashby(ram))
    text = to_csv(build_rows(raw))
    rows = list(csv.DictReader(io.StringIO(text)))
    expected = python_metrics(rows, "2026-12-01")
    assert expected["within7"]["eligible"] > 0 and expected["daysOpenCount"] > 0  # the test exercises every section
    assert run_js(text, "2026-12-01") == expected


def test_metrics_agree_on_real_history():
    path = ROOT / "data" / "history.csv"
    status = json.loads((ROOT / "data" / "status.json").read_text())
    last = status["run_time"][:10]
    text = path.read_text(encoding="utf-8")
    rows = list(csv.DictReader(io.StringIO(text)))
    if not rows:
        pytest.skip("history.csv has no rows yet")
    js = run_js(text, last)
    assert js == python_metrics(rows, last)
    assert js["newOn"] == status["new_today"] and js["removedOn"] == status["removed_today"]
    assert sum(n for _, n in js["openByEmployer"]) == status["open"]
