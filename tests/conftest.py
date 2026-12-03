"""Fixtures shared by every test module: a fake cinematicket.org, a frozen clock and an MCP client."""

import inspect
import json
from collections.abc import AsyncIterator, Iterator
from typing import Any

import httpx
import pytest
from cinematicket_mcp.server import mcp
from cinematicket_mcp.services import core, http
from mcp import Client

from tests.factory import FROZEN_NOW, read_fixture


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Run every coroutine test on the anyio plugin without a per-module marker (like `asyncio_mode = auto`)."""
    for item in items:
        if getattr(item, "function", None) and inspect.iscoroutinefunction(item.function):
            item.add_marker(pytest.mark.anyio)


@pytest.fixture
def anyio_backend() -> str:
    """"""
    return "asyncio"


@pytest.fixture(autouse=True)
def isolated_state(monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest) -> Iterator[None]:
    """Each test gets empty caches, a frozen clock, no jitter and no retry delay."""
    http.set_transport(None)
    core._CACHE.clear()
    monkeypatch.setattr(http, "RETRY_DELAY", 0)
    monkeypatch.setattr(http, "JITTER", (0, 0))
    if "integration" not in request.keywords:
        monkeypatch.setattr(core, "now", lambda: FROZEN_NOW)
    yield
    http.set_transport(None)


class FakeApi(dict):
    """Route table for a fake cinematicket.org.

    Keys are URL paths (`/api/v1/geo/cities`); values are a dict or list (JSON), bytes (an image) or a callable
    `(request) -> httpx.Response`. Unknown paths answer 404 like the real site. Every call is recorded in `calls`.
    """

    calls: list[httpx.Request]

    def paths(self) -> list[str]:
        """The paths requested so far, in order."""
        return [call.url.path for call in self.calls]


@pytest.fixture(name="fake_api")
def build_fake_api() -> FakeApi:
    """"""
    routes = FakeApi()
    routes.calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        """"""
        routes.calls.append(request)
        target = routes.get(request.url.path)
        if target is None:
            return httpx.Response(404, json={"detail": "Not found."})
        if callable(target):
            return target(request)
        if isinstance(target, bytes):
            return httpx.Response(200, content=target, headers={"content-type": "image/jpeg"})
        return httpx.Response(200, json=target)

    http.set_transport(httpx.MockTransport(handler))
    return routes


@pytest.fixture(name="site")
def build_site(fake_api: FakeApi) -> FakeApi:
    """The fake site with the recorded reference data and the movie 9490 / cinema 260 pages."""
    api = "/api/v1/"
    fake_api[api + "geo/cities"] = read_fixture("cities.json")

    def cinemas(request: httpx.Request) -> httpx.Response:
        """Tehran (city=235) has four cinemas; no city lists them plus Kermanshah's."""
        name = "cinemas_tehran.json" if request.url.params.get("city") == "235" else "cinemas_all.json"
        if request.url.params.get("city") == "204":
            return httpx.Response(200, json={"next": None, "previous": None, "results": []})
        return httpx.Response(200, json=read_fixture(name))

    fake_api[api + "cinematicket/home/cinemas/"] = cinemas
    fake_api[api + "cinematicket/home/cinemas/260/"] = read_fixture("cinema_260.json")
    fake_api[api + "cinematicket/home/movies/"] = read_fixture("home_categories.json")
    fake_api[api + "cinematicket/home/movies/9490/"] = read_fixture("movie_9490.json")
    fake_api[api + "movie/movies/"] = read_fixture("movies_cinema.json")
    fake_api[api + "movie/sessions/6425547/"] = read_fixture("session_6425547.json")
    fake_api[api + "comment/comments/"] = read_fixture("comments_9490.json")
    fake_api[api + "movie/new-boxoffice/"] = read_fixture("box_office.json")
    fake_api[api + "artist/profile/694/"] = read_fixture("artist_694.json")
    fake_api[api + "cinematicket/config"] = {"gateways": [], "broadcast": []}
    return fake_api


@pytest.fixture(name="client")
async def build_client() -> AsyncIterator[Client]:
    """An in-memory MCP client whose `call_tool` results carry parsed JSON in `structured_content`, when the answer is JSON."""
    async with Client(mcp, raise_exceptions=True) as client:
        original_call_tool = client.call_tool

        async def call_and_parse(*arguments: Any, **keyword_arguments: Any) -> Any:
            """"""
            result = await original_call_tool(*arguments, **keyword_arguments)
            if not result.is_error:
                try:
                    result.structured_content = json.loads(result.content[0].text)
                except ValueError:  # a table answer is markdown, not JSON: read it from `content`
                    result.structured_content = None
            return result

        client.call_tool = call_and_parse
        yield client
