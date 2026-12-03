"""Builders of test data: recorded cinematicket.org responses and small synthetic changes to them."""

import copy
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

FIXTURES_DIRECTORY = Path(__file__).parent.parent / "fixtures"

# The fixtures were recorded on 2026-12-03 around 18:30 Tehran time (UTC+3:30); tests run at 18:00 that day.
FROZEN_NOW = datetime(2026, 12, 3, 18, 0, 0, tzinfo=timezone(timedelta(hours=3, minutes=30)))


def read_fixture(name: str) -> Any:
    """Return a recorded response (parsed JSON), as a fresh copy."""
    return copy.deepcopy(json.loads((FIXTURES_DIRECTORY / name).read_text(encoding="utf-8")))


def sessions_of(movie_detail: dict[str, Any]) -> list[dict[str, Any]]:
    """Every raw session dict of a movie detail fixture, to tweak in place."""
    return [
        session
        for day in movie_detail["cinemas"]
        for entry in day["cinemas"]
        for hall in entry["halls"].values()
        for session in hall["sessions"]
    ]
