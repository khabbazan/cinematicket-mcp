"""Movie list fetching: paged `movie/movies/` merged client side, with the filters the API lacks (genre, minimum rate)."""

from typing import Any

from . import core
from .http import api, next_page
from .result import Err, Ok, Result

MAX_PAGES = 4
PAGE_SIZE = 100


async def list_movies(
    search: str | None = None, category: int | None = None, kind: str | None = None
) -> Result[list[dict[str, Any]]]:
    """Movie cards for a search text, category id and type, up to MAX_PAGES x 100 films; cached for five minutes."""
    params = [("page_size", str(PAGE_SIZE))]
    params += [("search", search)] if search else []
    params += [("categories", str(category))] if category else []
    params += [("type", kind)] if kind else []

    async def load() -> Result[list[dict[str, Any]]]:
        rows: list[dict[str, Any]] = []
        match await api("movie/movies/", params):
            case Err() as error:
                return error
            case Ok(page):
                pass
        for _ in range(MAX_PAGES):
            rows += page.get("results", [])
            if not page.get("next"):
                break
            match await next_page(page["next"]):
                case Err():
                    break
                case Ok(page):
                    pass
        return Ok([core.movie_card(row) for row in rows])

    return await core.cached(f"movies:{params}", 300, load)


def filter_cards(
    cards: list[dict[str, Any]], *, genre: str | None = None, min_rate: float | None = None, min_votes: int = 0
) -> list[dict[str, Any]]:
    """Keep cards matching a genre word (folded, so ي == ی) and a minimum rate / vote count."""
    wanted = core.fold(genre) if genre else None
    kept = []
    for card in cards:
        if wanted and not any(wanted in core.fold(name) for name in card["genres"]):
            continue
        if min_rate and (card["rate"] or 0) < min_rate:
            continue
        if card["rates_count"] < min_votes:
            continue
        kept.append(card)
    return kept
