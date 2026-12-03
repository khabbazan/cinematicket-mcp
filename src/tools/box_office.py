"""Box office: the best-selling titles."""

from typing import Any

from ..registry import tool
from ..services import offers
from ..services.args import Limit, Page
from ..services.core import SITE
from ..services.http import api
from ..services.result import Ok


@tool("Box office")
async def ct_box_office(page: Page = 1, limit: Limit = 10) -> dict[str, Any]:
    """The best-selling films of all time on Cinematicket: total sales in Toman (the site shows this figure as is), cinemas and weeks shown.

    Next: ct_movie, ct_reviews.
    """
    match await api("movie/new-boxoffice/", [("page", str(page)), ("page_size", str(limit))]):
        case Ok(data):
            rows = data.get("results", [])
            return {
                "title": "پرفروش‌ترین‌ها",
                "total": data.get("count"),
                "box_office": [
                    {
                        "id": row["id"],
                        "title": row.get("name"),
                        "total_sale": row.get("total_sale"),
                        "cinemas_count": row.get("cinemas_count"),
                        "show_weeks": row.get("number_of_show_weeks"),
                        "release_year": row.get("release_year"),
                        "url": f"{SITE}/movie/detail/{row['id']}",
                    }
                    for row in rows
                ],
                "note": "فقط پرفروش‌ترین‌ها نشان داده شد؛ برای رتبه‌های بعدی `page` را بده.",
                "follow_up": offers.box_office(rows),
            }
        case error:
            return error.unwrap()
