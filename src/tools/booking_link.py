"""The link that starts a booking."""

from typing import Annotated, Any

from pydantic import Field

from ..registry import tool
from ..services import core
from ..services.http import api
from ..services.result import Err, Ok
from .sessions import BASIS


@tool("Booking link")
async def ct_booking_link(
    session_id: Annotated[int, Field(description="A session id from ct_sessions / ct_cinema.")],
) -> dict[str, Any]:
    """The link that opens the seat selection for one session on cinematicket.org, with its status.

    This server only reads: the user opens the link, picks seats and pays on the site (a login is needed there).
    """
    match await api(f"movie/sessions/{session_id}/"):
        case Err() as error:
            error.unwrap()
        case Ok(info):
            movie_id = info["movie"]["id"]
    detail = (await core.movie_detail(movie_id)).unwrap()
    for row in core.movie_sessions(detail):
        if row["id"] == session_id:
            return {**row, "link": row["book_url"], "note": BASIS}
    return {
        "id": session_id,
        "status": "unknown",
        "note": "این سانس دیگر در فهرست نیست (ممکن است برگزار شده یا لغو شده باشد).",
    }
