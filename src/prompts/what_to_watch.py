"""Pick something to watch in a city."""

NAME = "ct_what_to_watch"
TITLE = "What to watch"
DESCRIPTION = "Suggest films showing in a city by category and rate, with posters and where seats are still available."


def prompt(city: str = "تهران", category: str = "") -> str:
    """The starting message for choosing a film."""
    kind = f" in the category «{category}»" if category else ""
    return (
        f"Help me choose a film{kind} in {city}.\n"
        f"1. ct_search_movies with city='{city}'"
        + (f", category='{category}'" if category else "")
        + ", only_available=true, sort='rate'.\n"
        "2. Show the table as is (posters included).\n"
        "3. Ask which film interests me, then use ct_reviews for it and summarise the audience's strengths and weaknesses.\n"
        "Answer in Persian."
    )
