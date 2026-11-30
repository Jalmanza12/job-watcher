"""Browse page "US only" check (site/js/metrics.js isUS), run in Node."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node not installed")

# Real location strings from the job boards (2026-11-30) -> expected answer.
CASES = {
    "New York, NY": True, "Remote - USA": True, "Remote US": True, "SEA, NYC": True,
    "UT - Cottonwood Heights": True, "Evansville, IN": True, "DC Office": True,
    "Fort Worth TX": True, "Menlo Park, CA": True, "New York; London": True,
    "US / Canada": True, "CA - San Francisco HQ; CA-Remote": True,
    "Denver, CO; Sandy, UT; Seattle, WA; Hamilton Township, NJ; Toronto, CA": True,
    "London, UK": False, "Toronto, ON": False, "Toronto, CA": False,
    "CA-Toronto; CA-Remote": False, "IN-Bengaluru": False, "Bangalore, India": False,
    "Mexico City, MX": False, "Remote Canada": False, "Remote": False, "": False,
}


def test_is_us():
    js = ("const M=require(process.argv[1]); const c=JSON.parse(process.argv[2]);"
          "console.log(JSON.stringify(Object.fromEntries(Object.keys(c).map(k=>[k,M.isUS(k)]))))")
    out = subprocess.run([NODE, "-e", js, str(ROOT / "site/js/metrics.js"), json.dumps(CASES)],
                         capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == CASES


AREA = {
    "Bentonville, AR": True, "USA-AR-Rogers": True, "(USA) TX DALLAS 11571 HOME OFFICE": True,
    "Irving TX USA - 6555 North State Highway 161": True, "USA KS Overland Park 7285 West 132nd St": True,
    "MO - Kansas City Downtown/Plaza - Kansas City": True, "Corporate - Springdale, Arkansas": True,
    "Lowell, AR - JB Hunt Corporate B & C": True, "Plano, Texas": True, "Kansas City, MO": True,
    "New York, NY": False, "MO - Springfield Area - Springfield": False, "Oklahoma - Tulsa": False,
    "Remote US": False, "2 Locations": False, "Buenos Aires, AR, Argentina": False, "": False,
}


def test_is_my_area():
    js = ("const M=require(process.argv[1]); const c=JSON.parse(process.argv[2]);"
          "console.log(JSON.stringify(Object.fromEntries(Object.keys(c).map(k=>[k,M.isMyArea(k)]))))")
    out = subprocess.run([NODE, "-e", js, str(ROOT / "site/js/metrics.js"), json.dumps(AREA)],
                         capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == AREA
