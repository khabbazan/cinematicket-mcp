"""Verdict on one film from the audience."""

NAME = "ct_movie_verdict"
TITLE = "Is this film worth it?"
DESCRIPTION = "Rate, audience share and a strengths / weaknesses digest of the comments for one film."


def prompt(movie: str) -> str:
    """The starting message for judging a film."""
    return (
        f"Is «{movie}» worth watching?\n"
        "1. ct_search_movies with query to get the id, then ct_movie.\n"
        "2. ct_reviews (pages=4). Write نقاط قوت and نقاط ضعف from audience_samples, say what percent of the analysed "
        "comments came from real audience (people who bought a ticket) and the site rate out of 5.\n"
        "3. End with a one-line recommendation and who it suits. Answer in Persian; do not invent comments."
    )
