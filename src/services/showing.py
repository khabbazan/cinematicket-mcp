"""Is a film (or a cinema) showing now? Read from the showtimes of its detail answer, never guessed.

A film is «showing» when it has a session that has not started yet (in a city when `cinema_ids` is given);
with `only_available` only a session that can still be booked counts.
"""

import asyncio
from typing import Any

from . import core
from .format import persian_digits
from .result import Ok

FAILED = "failed"  # the site could not be asked (rate limit, network): must not look like «not showing»


def _live(rows: list[dict[str, Any]], only_available: bool) -> list[dict[str, Any]]:
    keep = ("bookable",) if only_available else ("bookable", "sold_out", "not_on_sale")
    return [row for row in rows if row["status"] in keep]


async def movie_card_with_showing(
    card: dict[str, Any], cinema_ids: set[int] | None = None, only_available: bool = False
) -> dict[str, Any] | str:
    """The card plus `showing`, `sessions` and `bookable` counts; FAILED when the site could not be asked."""
    match await core.movie_detail(card["id"]):
        case Ok(detail):
            rows = [row for row in core.movie_sessions(detail) if cinema_ids is None or row["cinema_id"] in cinema_ids]
            live = _live(rows, only_available)
            return {
                **card,
                "showing": bool(live),
                "sessions": len(live),
                "bookable": sum(1 for row in live if row["status"] == "bookable"),
            }
        case _:
            return FAILED


async def annotate_movies(
    cards: list[dict[str, Any]], cinema_ids: set[int] | None = None, only_available: bool = False
) -> tuple[list[dict[str, Any]], int]:
    """Every card with its showing counts (`showing` None when the site could not be asked) and the failure count."""
    results = await asyncio.gather(*(movie_card_with_showing(card, cinema_ids, only_available) for card in cards))
    out, failed = [], 0
    for card, result in zip(cards, results, strict=True):
        if result == FAILED:
            failed += 1
            out.append({**card, "showing": None})
        else:
            out.append(result)  # type: ignore[arg-type]
    return out, failed


async def annotate_cinemas(cards: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Every cinema card with `films_showing` and `sessions` counts (None when the site could not be asked)."""

    async def one(card: dict[str, Any]) -> dict[str, Any] | str:
        match await core.cinema_detail(card["id"]):
            case Ok(detail):
                rows = [row for row in core.cinema_sessions(detail) if row["status"] != "past"]
                return {**card, "films_showing": len({row["movie_id"] for row in rows}), "sessions": len(rows)}
            case _:
                return FAILED

    results = await asyncio.gather(*(one(card) for card in cards))
    out, failed = [], 0
    for card, result in zip(cards, results, strict=True):
        if result == FAILED:
            failed += 1
            out.append({**card, "films_showing": None})
        else:
            out.append(result)  # type: ignore[arg-type]
    return out, failed


def failed_note(failed: int, noun: str = "فیلم") -> str | None:
    if not failed:
        return None
    return f"{persian_digits(failed)} {noun} به‌خاطر محدودیت یا خطای سایت بررسی نشد؛ کمی بعد دوباره تلاش کن."
