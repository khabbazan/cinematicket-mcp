"""One movie in full."""

from typing import Annotated, Any

from pydantic import Field

from ..registry import tool
from ..services import core
from ..services.args import City
from ..services.core import movie_sessions, poster, strip_html
from ..services.table import MOVIE_FOLLOW_UP


@tool("Movie details")
async def ct_movie(
    movie_id: Annotated[
        int, Field(description="The movie id from ct_search_movies (the number in /movie/detail/<id>).")
    ],
    city: City = None,
    with_poster: Annotated[bool, Field(description="Attach the poster as an image.")] = True,
) -> dict[str, Any]:
    """A movie in full: story, genres, cast, duration, site rate out of 5, trailer, poster and where it plays.

    With `city` it also summarises that city's showtimes: days, cinemas, cheapest price and how many sessions are
    still bookable. Next: ct_sessions (the showtimes with booking links), ct_reviews (what the audience says).
    """
    place = (await core.resolve_city(city)).unwrap()
    detail = (await core.movie_detail(movie_id)).unwrap()
    movie = detail["movie"]
    rows = movie_sessions(detail)
    scope = "همه شهرها"
    if place:
        cinema_ids = {c["id"] for c in (await core.city_cinemas(place["id"])).unwrap()}
        rows, scope = [row for row in rows if row["cinema_id"] in cinema_ids], place["name_fa"]
    live = [row for row in rows if row["status"] != "past"]
    prices = [row["price_min"] for row in live if row.get("price_min")]
    rate = movie.get("movie_rate")
    card = core.movie_card(movie)
    return {
        **card,
        "description": strip_html(movie.get("description"))[:1500],
        "duration_min": movie.get("duration") or None,
        "year_jalali": movie.get("year"),
        "age_rating": movie.get("appropriate_age"),
        "cast": [actor["full_name"] for actor in movie.get("actors") or []][:10],
        "writers": [writer["full_name"] for writer in movie.get("writers") or []],
        "rate_out_of_5": round(rate, 2) if rate else None,
        "trailer": f"https://www.aparat.com/v/{movie['aparat_hash']}" if movie.get("aparat_hash") else None,
        "has_critic_review": movie.get("has_criticism"),
        "comment_thread": next((t["id"] for t in movie.get("threads") or [] if t.get("type") == "comment"), None),
        "showtimes": {
            "scope": scope,
            "days": sorted({row["date"] for row in live}),
            "cinemas": len({row["cinema_id"] for row in live}),
            "sessions": len(live),
            "bookable": sum(1 for row in live if row["status"] == "bookable"),
            "sold_out": sum(1 for row in live if row["status"] == "sold_out"),
            "cheapest_toman": min(prices) if prices else None,
        },
        "ask_user": list(MOVIE_FOLLOW_UP),
        "posters": [poster(movie)] if with_poster and poster(movie) else None,
    }
