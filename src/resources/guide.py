"""Static usage guide."""

from ..services.table import RULE

GUIDE = """\
# Cinematicket MCP guide

1. Names and ids: ct_cities, ct_categories.
2. Find films: ct_search_movies (add `city` to keep only films with showtimes there); ct_actor_movies for an actor or director.
3. One film: ct_movie, ct_sessions (availability + booking links), ct_reviews (audience digest).
4. Cinemas: ct_cinemas, ct_cinema, ct_reviews kind='cinema'.
5. Extras: ct_box_office, ct_booking_link, ct_status.

A session is bookable / sold out / not on sale yet; the exact free seats need a login on the site. Prices are Toman.
"""


def read() -> str:
    """The usage guide as markdown."""
    return f"{GUIDE}\n{RULE}\n"
