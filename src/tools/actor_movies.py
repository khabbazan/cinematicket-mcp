"""Films of an actor (or director, writer): the site's search finds candidates, each film's cast confirms them."""

import asyncio
from typing import Annotated, Any, Literal

from pydantic import Field

from ..registry import tool
from ..services import core
from ..services.args import City, Limit, Page
from ..services.core import fold, movie_sessions, page_of, strip_html
from ..services.format import persian_digits
from ..services.http import api
from ..services.movies import list_movies
from ..services.result import Ok

CHECK = 16  # candidate films whose cast is read
ROLES = (("actors", "بازیگر"), ("directors", "کارگردان"), ("writers", "نویسنده"))


def _find_person(detail: dict[str, Any], tokens: list[str]) -> tuple[str, dict[str, Any]] | None:
    """The (role, person) whose folded full name contains every token of the query, or None."""
    for key, label in ROLES:
        for person in detail["movie"].get(key) or []:
            name = fold(person.get("full_name"))
            if all(token in name for token in tokens):
                return label, person
    return None


async def _check(card: dict[str, Any], tokens: list[str], cinema_ids: set[int] | None, only_available: bool):
    """The card with the person's role (and showtimes in the city), or None when the person is not in this film."""
    match await core.movie_detail(card["id"]):
        case Ok(detail):
            found = _find_person(detail, tokens)
            if not found:
                return None
            role, person = found
            extra: dict[str, Any] = {}
            if cinema_ids is not None:
                rows = [
                    row
                    for row in movie_sessions(detail)
                    if row["cinema_id"] in cinema_ids
                    and row["status"] in (("bookable",) if only_available else ("bookable", "sold_out", "not_on_sale"))
                ]
                extra["sessions_in_city"] = len(rows)
            return {**card, "role": role, "person": person, **extra}
        case _:
            return "failed"


@tool("Films of an actor")
async def ct_actor_movies(
    name: Annotated[
        str,
        Field(description="The person's name in Persian, e.g. 'هادی کاظمی' (first and last name give the best match)."),
    ],
    city: City = None,
    only_available: Annotated[
        bool, Field(description="With `city`: only films that still have a bookable showtime there.")
    ] = False,
    role: Annotated[
        Literal["any", "actor", "director"], Field(description="Keep only films where the person acts or directs.")
    ] = "any",
    with_images: Annotated[
        bool, Field(description="Attach the person's photo and film images when they exist.")
    ] = True,
    page: Page = 1,
    limit: Limit = 10,
) -> dict[str, Any]:
    """Films, plays and concerts of an actor (or director / writer) on Cinematicket, with the film's rate and, for a city, its showtime count.

    Candidates come from the site's search and each one's cast list is checked, so a first-name-only query may miss films
    (a note says how many candidates were read). With `city` only films that have showtimes there are kept. The person's
    short biography is in `note`. Next: ct_sessions for a film, ct_reviews for the audience's view.
    """
    tokens = fold(name).split()
    place = (await core.resolve_city(city)).unwrap()
    cinema_ids = {c["id"] for c in (await core.city_cinemas(place["id"])).unwrap()} if place else None
    candidates = (await list_movies(name)).unwrap()
    candidates.sort(key=lambda c: (c["rates_count"], c["rate"] or 0), reverse=True)
    checked = await asyncio.gather(*(_check(card, tokens, cinema_ids, only_available) for card in candidates[:CHECK]))
    failed = sum(1 for item in checked if item == "failed")
    films = [item for item in checked if isinstance(item, dict)]
    if role != "any":
        wanted = "بازیگر" if role == "actor" else "کارگردان"
        films = [film for film in films if film["role"] == wanted]
    if place:
        films = [film for film in films if film["sessions_in_city"]]
    person = films[0]["person"] if films else None
    profile: dict[str, Any] = {}
    if person:
        match await api(f"artist/profile/{person['id']}/"):
            case Ok(data) if isinstance(data, dict):
                profile = data
    notes = []
    if len(candidates) > CHECK:
        notes.append(
            f"{persian_digits(CHECK)} فیلم از {persian_digits(len(candidates))} نتیجه‌ی جست‌وجو بررسی شد؛ نام کامل را بده یا نتایج را محدود کن."
        )
    if failed:
        notes.append(f"{persian_digits(failed)} فیلم به‌خاطر محدودیت یا خطای سایت بررسی نشد؛ کمی بعد دوباره تلاش کن.")
    if profile.get("biography") or profile.get("description"):
        notes.append("درباره: " + strip_html(profile.get("biography") or profile["description"])[:400])
    cards = [{key: value for key, value in film.items() if key != "person"} for film in films]
    chosen, next_page = page_of(cards, page, limit)
    photo = ((profile.get("person") or {}).get("profile_photo") or {}).get("desktop_url")
    images = ([photo] if photo else []) + [card["poster"] for card in chosen if card.get("poster")]
    return {
        "title": f"فیلم‌های {person['full_name']}" + (f" در {place['name_fa']}" if place else "")
        if person
        else f"«{name}»",
        "total": len(cards),
        "movies": chosen,
        "next_page": next_page,
        "note": " ".join(notes) or None,
        "posters": images if with_images and chosen else None,
    }
