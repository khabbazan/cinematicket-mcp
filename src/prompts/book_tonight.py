"""Find a bookable session and give the booking link."""

NAME = "ct_book_tonight"
TITLE = "Find a session and book"
DESCRIPTION = "Find bookable sessions of a film in a city for a day and hour range and give the booking link."


def prompt(movie: str, city: str = "تهران", date: str = "today", from_time: str = "18:00") -> str:
    """The starting message for finding a session."""
    return (
        f"I want to see «{movie}» in {city} on {date} after {from_time}.\n"
        "1. ct_search_movies (query) for the id, then ct_sessions with city, date, from_time, only_available=true.\n"
        "2. Show the table; for the session I pick, give its `لینک رزرو` link from the table. Remind me I must pick seats "
        "and pay on cinematicket.org (you cannot book).\n"
        "Answer in Persian. Do not state a number of free seats unless a row has one."
    )
