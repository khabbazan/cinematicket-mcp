"""Movie categories (the site's home shelves) and the types / genres that filter a search."""

from typing import Any

from ..registry import tool
from ..services import core
from ..services.http import api
from ..services.movies import list_movies
from ..services.result import Err, Ok, Result
from ..services.table import TYPE_LABELS


async def category_list() -> Result[list[dict[str, Any]]]:
    """The home shelves: [{id, name, movies: [card...]}]; cached for an hour."""

    async def load() -> Result[list[dict[str, Any]]]:
        match await api("cinematicket/home/movies/"):
            case Err() as error:
                return error
            case Ok(data):
                return Ok(data if isinstance(data, list) else [])

    return await core.cached("categories", core.HOUR, load)


async def resolve_category(text: str | int | None) -> Result[int | None]:
    """A category id or (part of) its name to the id; None for no category."""
    if text in (None, ""):
        return Ok(None)
    match await category_list():
        case Err() as error:
            return error
        case Ok(shelves):
            wanted = core.fold(text)
            for shelf in shelves:
                if wanted == str(shelf["id"]) or wanted == core.fold(shelf["name"]):
                    return Ok(shelf["id"])
            for shelf in shelves:
                if wanted and wanted in core.fold(shelf["name"]):
                    return Ok(shelf["id"])
            names = "، ".join(shelf["name"] for shelf in shelves)
            return Err(f"No category called '{text}'. Categories: {names}.")


@tool("Categories and types")
async def ct_categories() -> dict[str, Any]:
    """The movie categories (e.g. فیلم ایرانی, تئاتر, کنسرت, کودک و نوجوان), the `type` values and the genres seen on the site.

    Use a category name or id as `category` in ct_search_movies; `type` is cinema / theater / concert; `genre` is a
    genre name such as کمدی or اجتماعی. Next: ct_search_movies.
    """
    shelves = (await category_list()).unwrap()
    genres: set[str] = set()
    for card in (await list_movies()).unwrap():
        genres.update(card["genres"])
    return {
        "categories": [
            {"id": shelf["id"], "name": shelf["name"], "movies_on_shelf": len(shelf.get("movies", []))}
            for shelf in shelves
        ],
        "types": TYPE_LABELS,
        "genres_seen": sorted(genres),
    }
