"""Integration smoke tests against the real cinematicket.org (run with `pytest -m integration`)."""

import pytest
from cinematicket_mcp.services import core
from cinematicket_mcp.services.table import SIGNATURE

pytestmark = pytest.mark.integration


async def test_success_real_site_cities_and_movies(client) -> None:
    """"""
    assert (await core.resolve_city("تهران")).unwrap()["id"] == 235
    result = await client.call_tool("ct_search_movies", {"city": "تهران", "with_posters": False})
    assert result.content[0].text.rstrip().endswith(SIGNATURE)
