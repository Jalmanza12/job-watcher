"""Shared test setup.

The history tests use small hand-made raw files for 'palantir' (Lever format)
and 'ramp' (Ashby format). Those sources are retired from the live watch list,
so for tests they are treated as active. tests/test_history.py also checks
that retired sources are skipped when they are not active.
"""
import pytest

import src.history


@pytest.fixture(autouse=True)
def test_sources_active(monkeypatch):
    monkeypatch.setattr(src.history, "ACTIVE_NAMES", src.history.ACTIVE_NAMES | {"palantir", "ramp"})
