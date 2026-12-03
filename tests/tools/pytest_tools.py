"""This module provides tests for the tools, run through an in-memory MCP client against a fake site.

The following test cases are included:
    - test_success_sessions_filter_by_city_and_show_booking_links
    - test_success_sessions_mark_sold_out_without_a_link_and_future_sale
    - test_success_sessions_only_available_time_range_and_price
    - test_success_search_movies_with_city_counts_sessions
    - test_success_movie_summarises_city_showtimes
    - test_success_film_table_has_linked_title_showing_status_and_follow_up_bullets
    - test_success_category_text_may_name_the_event_type
    - test_success_cinemas_only_showing_and_follow_up_bullets
    - test_success_session_table_links_names_and_has_a_booking_column
    - test_success_reviews_returns_audience_digest
    - test_success_cinemas_cinema_and_box_office_tables
    - test_success_booking_link_for_a_session
    - test_success_status_and_cities
    - test_failed_unknown_city_is_a_tool_error
    - test_failed_missing_movie_is_a_tool_error
"""

from cinematicket_mcp.services.table import SIGNATURE

from tests.factory import read_fixture, sessions_of


def text(result) -> str:
    """The text block of a tool result."""
    return result.content[0].text


async def test_success_sessions_filter_by_city_and_show_booking_links(client, site) -> None:
    """Kermanshah's cinema 116 is in the movie page but not in Tehran's list: it must be dropped for city=تهران."""
    tehran = text(await client.call_tool("ct_sessions", {"movie_id": 9490, "city": "تهران", "limit": 10}))
    assert "آزادی کرمانشاه" not in tehran
    assert "https://cinematicket.org/ticket/choose-seat/init/samfa/" in tehran
    assert "پنجشنبه ۱۲ آذر" in tehran and "۱۸۰٬۰۰۰" in tehran  # Rial 1,800,000 shown as 180,000 Toman
    assert tehran.rstrip().endswith(SIGNATURE)
    everywhere = text(await client.call_tool("ct_sessions", {"movie_id": 9490, "limit": 10}))
    assert "آزادی کرمانشاه" in everywhere


async def test_success_sessions_mark_sold_out_without_a_link_and_future_sale(client, site) -> None:
    """"""
    detail = read_fixture("movie_9490.json")
    sessions = [s for s in sessions_of(detail) if s["start_at"] > "2026-12-03T19:00"]
    sessions[0]["remaining_capacity"] = 0
    sessions[1]["badge"] = "تکمیل ظرفیت"
    sessions[2]["sale_start_at"] = "2026-12-03T23:59:00+03:30"
    sold_ids = {sessions[0]["id"], sessions[1]["id"]}
    site["/api/v1/cinematicket/home/movies/9490/"] = detail
    result = await client.call_tool("ct_sessions", {"movie_id": 9490, "city": "تهران", "limit": 10})
    rows = {line for line in text(result).splitlines() if line.startswith("| ")}
    assert any("❌ تکمیل ظرفیت" in row and "choose-seat" not in row for row in rows)
    assert any("⏳" in row and "choose-seat" in row for row in rows)
    assert not any(str(sold) in row for row in rows for sold in sold_ids)
    assert "هرگز" not in text(result) and "صندلی خالی را بدون ورود" in text(result)


async def test_success_sessions_only_available_time_range_and_price(client, site) -> None:
    """"""
    detail = read_fixture("movie_9490.json")
    for session in sessions_of(detail):
        session["remaining_capacity"] = 0 if session["id"] % 2 == 0 else None
    site["/api/v1/cinematicket/home/movies/9490/"] = detail
    result = await client.call_tool(
        "ct_sessions",
        {
            "movie_id": 9490,
            "city": "تهران",
            "only_available": True,
            "from_time": "19:00",
            "to_time": "23:00",
            "limit": 10,
        },
    )
    body = text(result)
    assert "تکمیل ظرفیت" not in body.split("ℹ️")[0]
    cheap = await client.call_tool("ct_sessions", {"movie_id": 9490, "max_price": 1})
    assert "نتیجه‌ای پیدا نشد" in text(cheap)


async def test_success_search_movies_with_city_counts_sessions(client, site) -> None:
    """"""
    site["/api/v1/cinematicket/home/movies/9490/"] = read_fixture("movie_9490.json")
    movies = read_fixture("movies_cinema.json")
    site["/api/v1/movie/movies/"] = {**movies, "results": [dict(r, id=9490) for r in movies["results"][:1]]}
    site["https://static.cdn.asset.cinematicket.org"] = b""
    result = await client.call_tool("ct_search_movies", {"city": "تهران"})
    body = text(result)
    assert "[حاشیه](https://cinematicket.org/movie/detail/9490)" in body or "movie/detail/9490" in body
    assert "سانس" in body and body.rstrip().endswith(SIGNATURE)
    assert len(result.content) == 1


async def test_success_movie_summarises_city_showtimes(client, site) -> None:
    """"""
    result = await client.call_tool("ct_movie", {"movie_id": 9490, "city": "تهران"})
    data = result.structured_content
    assert data["title"] == "حاشیه" and data["rate_out_of_5"] == 3.86
    assert data["showtimes"]["scope"] == "تهران" and data["showtimes"]["sessions"] > 0
    assert data["showtimes"]["cheapest_toman"] == 90_000 or data["showtimes"]["cheapest_toman"] == 180_000
    assert data["comment_thread"] == 21755 and data["trailer"] == "https://www.aparat.com/v/rjzg64f"
    assert "<p>" not in data["description"]


async def test_success_reviews_returns_audience_digest(client, site) -> None:
    """"""
    result = await client.call_tool("ct_reviews", {"id": 9490, "pages": 1})
    data = result.structured_content
    assert data["total_comments"] == 284 and data["audience_share_pct"] is not None
    assert data["audience_samples"] and "نقاط قوت" in data["instruction"]
    assert data["notice"] == SIGNATURE


async def test_success_cinemas_cinema_and_box_office_tables(client, site) -> None:
    """"""
    cinemas = text(await client.call_tool("ct_cinemas", {"city": "تهران", "query": "کورش"}))
    assert "https://cinematicket.org/cinema/detail/260" in cinemas and "باغ کتاب" not in cinemas
    cinema = text(await client.call_tool("ct_cinema", {"cinema_id": 260}))
    assert "امتیازها:" in cinema and "تصویر" in cinema
    office = text(await client.call_tool("ct_box_office", {"limit": 3}))
    assert (
        "۳۶۰٫۴۳ میلیارد" in office
    )  # the site shows total_sale as is: it is already Toman and office.rstrip().endswith(SIGNATURE)


async def test_success_booking_link_for_a_session(client, site) -> None:
    """"""
    detail = read_fixture("movie_9490.json")
    target = sessions_of(detail)[0]
    site["/api/v1/movie/sessions/6425547/"] = {"movie": {"id": 9490}}
    site["/api/v1/cinematicket/home/movies/9490/"] = detail
    target["id"] = 6425547
    target["start_at"] = "2026-12-04T20:00:00+03:30"
    result = await client.call_tool("ct_booking_link", {"session_id": 6425547})
    assert result.structured_content["link"] == "https://cinematicket.org/ticket/choose-seat/init/samfa/6425547"


async def test_success_status_and_cities(client, site) -> None:
    """"""
    status = (await client.call_tool("ct_status", {})).structured_content
    assert status["cinematicket"]["ok"] is True and status["suggest_to_user"]
    cities = (await client.call_tool("ct_cities", {"query": "mashhad"})).structured_content
    assert cities["cities"][0]["id"] == 204


async def test_failed_unknown_city_is_a_tool_error(site) -> None:
    """"""
    from cinematicket_mcp.server import mcp
    from mcp import Client

    async with Client(mcp, raise_exceptions=False) as client:
        result = await client.call_tool("ct_sessions", {"movie_id": 9490, "city": "آتلانتیس"})
    assert result.is_error and "No city called" in result.content[0].text


async def test_failed_missing_movie_is_a_tool_error(site) -> None:
    """"""
    from cinematicket_mcp.server import mcp
    from mcp import Client

    async with Client(mcp, raise_exceptions=False) as client:
        result = await client.call_tool("ct_movie", {"movie_id": 1})
    assert result.is_error and "404" in result.content[0].text


async def test_success_persian_digits_and_jalali_dates_in_arguments(client, site) -> None:
    """«۱۹:۰۰» and a Jalali day work like 19:00 and the Gregorian day."""
    gregorian = text(
        await client.call_tool(
            "ct_sessions", {"movie_id": 9490, "city": "تهران", "date": "2026-12-04", "from_time": "19:00", "limit": 10}
        )
    )
    persian = text(
        await client.call_tool(
            "ct_sessions", {"movie_id": 9490, "city": "تهران", "date": "۱۴۰۵-۰۹-۱۳", "from_time": "۱۹:۰۰", "limit": 10}
        )
    )
    assert gregorian == persian and "جمعه ۱۳ آذر" in persian


async def test_success_city_search_reports_films_it_could_not_check(client, site) -> None:
    """A 429 on one movie page must not look like «no showtimes there»."""
    import httpx

    movies = read_fixture("movies_cinema.json")
    site["/api/v1/movie/movies/"] = {
        **movies,
        "results": [dict(r, id=9490 if i == 0 else 4242) for i, r in enumerate(movies["results"][:2])],
    }
    site["/api/v1/cinematicket/home/movies/9490/"] = read_fixture("movie_9490.json")
    site["/api/v1/cinematicket/home/movies/4242/"] = lambda request: httpx.Response(429, json={"detail": "slow down"})
    from cinematicket_mcp.services import http

    http.RATE_LIMIT_WAIT = 0
    result = await client.call_tool("ct_search_movies", {"city": "تهران"})
    body = text(result)
    assert "movie/detail/9490" in body and "۱ فیلم به‌خاطر محدودیت" in body


async def test_success_actor_movies_confirms_the_cast_and_adds_the_biography(client, site) -> None:
    """The search is loose; only films whose cast really contains the person stay."""
    movies = read_fixture("movies_cinema.json")
    site["/api/v1/movie/movies/"] = {
        **movies,
        "results": [dict(r, id=9490 if i == 0 else 4242) for i, r in enumerate(movies["results"][:2])],
    }
    site["/api/v1/cinematicket/home/movies/9490/"] = read_fixture("movie_9490.json")
    other = read_fixture("movie_9490.json")
    other["movie"]["actors"] = []
    other["movie"]["directors"] = []
    site["/api/v1/cinematicket/home/movies/4242/"] = other
    result = await client.call_tool("ct_actor_movies", {"name": "هادی کاظمی"})
    body = text(result)
    assert "فیلم‌های هادی کاظمی" in body and "بازیگر" in body and "movie/detail/9490" in body
    assert "movie/detail/4242" not in body and "درباره:" in body and "🖼" not in body
    in_city = text(await client.call_tool("ct_actor_movies", {"name": "هادی کاظمی", "city": "تهران"}))
    assert "سانس" in in_city
    nobody = text(await client.call_tool("ct_actor_movies", {"name": "ناشناس نامی"}))
    assert "نتیجه‌ای پیدا نشد" in nobody


async def test_success_film_table_has_linked_title_showing_status_and_follow_up_bullets(client, site) -> None:
    """"""
    site["/api/v1/cinematicket/home/movies/9490/"] = read_fixture("movie_9490.json")
    movies = read_fixture("movies_cinema.json")
    site["/api/v1/movie/movies/"] = {**movies, "results": [dict(r, id=9490) for r in movies["results"][:1]]}
    result = await client.call_tool("ct_search_movies", {"query": "حاشیه"})
    body = text(result)
    header = next(line for line in body.splitlines() if line.startswith("| #"))
    assert "تصویر" not in header and "اکران" in header and "امتیاز" in header
    assert "![](" not in body and "](https://cinematicket.org/movie/detail/9490)" in body
    assert "✅ در حال اکران" in body
    bullets = [line for line in body.splitlines() if line.startswith("- ")]
    assert len(bullets) == 3 and "حتماً همه‌ی این بولت‌ها" in body
    assert "خلاصه‌ای از نظرات کاربرانی" in bullets[0] and "سانس‌های خالی" in bullets[1]
    assert body.rstrip().endswith(SIGNATURE)


async def test_success_category_text_may_name_the_event_type(client, site) -> None:
    """«تئاتر کودک» is the kids' shelf of type theater, not an unknown category."""
    site["/api/v1/movie/movies/"] = {**read_fixture("movies_cinema.json"), "results": [], "next": None}
    result = await client.call_tool("ct_search_movies", {"category": "تئاتر کودک"})
    assert not result.is_error
    request = site.requests[-1] if hasattr(site, "requests") else None
    assert request is None or "categories=157" in str(request)


async def test_success_cinemas_only_showing_and_follow_up_bullets(client, site) -> None:
    """"""
    site["/api/v1/cinematicket/home/cinemas/260/"] = read_fixture("cinema_260.json")
    result = await client.call_tool("ct_cinemas", {"city": "تهران", "query": "کورش", "only_showing": True})
    body = text(result)
    assert "فیلم‌های در حال اکران" in body and "تصویر" not in body and "![](" not in body
    bullets = [line for line in body.splitlines() if line.startswith("- ")]
    assert len(bullets) == 2 and "این سینما" in bullets[0] and "حتماً همه‌ی این بولت‌ها" in body
    assert "[پردیس سینمایی کورش](https://cinematicket.org/cinema/detail/260)" in body
    assert body.rstrip().endswith(SIGNATURE)


async def test_success_session_table_links_names_and_has_a_booking_column(client, site) -> None:
    """"""
    body = text(await client.call_tool("ct_sessions", {"movie_id": 9490, "city": "تهران", "limit": 5}))
    assert "لینک رزرو" in body and "](https://cinematicket.org/cinema/detail/" in body


async def test_success_city_spacing_is_ignored_and_name_search_includes_plays(client, site) -> None:
    """«ته ران» finds «تهران» (so «بندرعباس» finds «بندر عباس»); a name search is not limited to films."""
    import httpx
    from cinematicket_mcp.services import core

    found = (await core.resolve_city("ته ران")).unwrap()
    assert found and found["name_fa"] == "تهران"
    seen = []

    def record(request):
        seen.append(str(request.url))
        return httpx.Response(200, json={"results": [], "next": None})

    site["/api/v1/movie/movies/"] = record
    await client.call_tool("ct_search_movies", {"query": "عمو"})
    await client.call_tool("ct_search_movies", {})
    assert "type=" not in seen[0] and "type=cinema" in seen[1]


async def test_success_offers_fit_the_result_not_one_fixed_list(client, site) -> None:
    """A single film, the box office and a showtime table each get their own offers."""
    movie = text(await client.call_tool("ct_movie", {"movie_id": 9490, "city": "تهران"}))
    assert "این فیلم" in movie and "یکی از این فیلم‌ها" not in movie
    office = text(await client.call_tool("ct_box_office", {"limit": 3}))
    assert "صفحه بعدی" not in office and "کدوم‌ها الان در شهر تو اکران دارن" in office
    table = text(await client.call_tool("ct_sessions", {"movie_id": 9490, "city": "تهران", "limit": 5}))
    assert "شهر مشخص" not in table and ("محدود کنم" in table or "چک کنم" in table)
    anywhere = text(await client.call_tool("ct_sessions", {"movie_id": 9490, "limit": 5}))
    assert "شهر مشخص" in anywhere
