"""What the audience says: a digest of comments and ratings for a movie or a cinema."""

from typing import Annotated, Any, Literal

from pydantic import Field

from ..registry import tool
from ..services import core
from ..services.reviews import digest, fetch_comments


@tool("Audience reviews")
async def ct_reviews(
    id: Annotated[int, Field(description="Movie id (from ct_search_movies) or cinema id (from ct_cinemas).")],
    kind: Annotated[Literal["movie", "cinema"], Field(description="What `id` is.")] = "movie",
    pages: Annotated[int, Field(ge=1, le=6, description="Comment pages to read (20 comments each, newest first).")] = 3,
) -> dict[str, Any]:
    """Audience comments of a movie or cinema as an evidence pack: site rate out of 5, how many comments came from real
    audience (people who bought a ticket, «مخاطب») and what share that is, likes and dislikes, and the most informative comments.

    The answer ends with an `instruction`: use it to write the strengths (نقاط قوت) and weaknesses (نقاط ضعف) for the
    user in Persian from `audience_samples`, citing `audience_share_pct`. No sentiment is guessed by this server.
    """
    if kind == "movie":
        detail = (await core.movie_detail(id)).unwrap()
        subject = detail["movie"]
        rate, votes = subject.get("movie_rate"), subject.get("rates_count")
    else:
        subject = (await core.cinema_detail(id)).unwrap()["cinema"]
        rate, votes = subject.get("rate"), subject.get("rate_count")
    thread = next((t["id"] for t in subject.get("threads") or [] if t.get("type") == "comment"), None)
    if thread is None:
        return {
            "id": id,
            "kind": kind,
            "title": subject.get("name") or subject.get("name_fa"),
            "total_comments": 0,
            "note": "این مورد هنوز نظری ندارد.",
        }
    fetched = (await fetch_comments(thread, pages)).unwrap()
    return {
        "id": id,
        "kind": kind,
        "title": subject.get("name") or subject.get("name_fa"),
        **digest(fetched, rate=rate, rates_count=votes),
        "url": f"{core.SITE}/{'movie' if kind == 'movie' else 'cinema'}/detail/{id}",
    }
