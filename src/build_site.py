"""Assemble the website that GitHub Pages publishes.

Run:  python -m src.build_site          -> creates _site/
      python -m http.server -d _site 8000   then open http://localhost:8000

_site/ = everything in site/  +  data/history.csv and data/status.json copied to
_site/data/, so the pages can fetch "data/history.csv" and "data/status.json".
_site/ is a build output (ignored by git); the source files stay at their fixed paths.
"""
import shutil

from src import config

OUT = config.ROOT / "_site"


def build() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(config.SITE_DIR, OUT)
    (OUT / "data").mkdir()
    shutil.copy2(config.HISTORY_PATH, OUT / "data" / "history.csv")
    shutil.copy2(config.STATUS_PATH, OUT / "data" / "status.json")
    (OUT / ".nojekyll").write_text("")   # serve files as-is


if __name__ == "__main__":
    build()
    print(f"built {OUT}")
