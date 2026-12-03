"""The only HTTP code: one shared, GET-only client for cinematicket.org.

Cinematicket's web app talks to a public JSON API under `https://cinematicket.org/api/v1` (no token or cookie is needed
for the read endpoints used here). Every call is a GET against an allow-list of read paths; anything else is refused
before a request is made. Concurrency is capped, timeouts, dropped connections, 429 and 5xx are retried with jittered
backoff, and HTTP failures become `Err` results whose message the model can act on.

Never called from here, by design: `payment/*` (baskets, pay, wallet), `users/*` (login, OTP, profile),
`cinematicket/select-seat`, `cinematicket/rate`, `cinematicket/like`, `cinema/rates` and `comment/comments` writes,
and `v2/sessions/<id>/plan` (the seat map: it needs a login). Poster images are fetched only from the site's CDN.
"""

import asyncio
import os
import random
from collections.abc import Sequence
from typing import Any

import httpx

from .result import Err, Ok, Result

SITE = "https://cinematicket.org"
API = f"{SITE}/api/v1"
IMAGE_HOSTS = ("static.cdn.asset.cinematicket.org",)
IMAGE_MAX_BYTES = 1_500_000

# Read-only endpoints (paths under /api/v1/) this server may GET. Everything else is refused.
ALLOWED_PREFIXES = (
    "movie/movies/",
    "movie/sessions/",
    "movie/new-boxoffice/",
    "cinematicket/home/movies/",
    "cinematicket/home/cinemas/",
    "cinematicket/config",
    "geo/cities",
    "comment/comments/",
    "categories/",
    "artist/profile/",
)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36",
    "Accept-Language": "fa-IR,fa;q=0.9,en;q=0.8",
}
MAX_CONCURRENCY = 2
JITTER = (0.1, 0.3)
RETRY_DELAY = 0.6
MAX_RETRIES = 2
MAX_RETRY_WAIT = 10
RATE_LIMIT_WAIT = 2.0  # a 429 waits at least this long x the attempt number

type Params = Sequence[tuple[str, str]]

_transport: httpx.AsyncBaseTransport | None = None
_client: httpx.AsyncClient | None = None
_limit: asyncio.Semaphore | None = None


def set_transport(transport: httpx.AsyncBaseTransport | None) -> None:
    """Swap the transport (tests use httpx.MockTransport) and drop the current client."""
    global _transport, _client, _limit
    _transport, _client, _limit = transport, None, None


def _get_client() -> tuple[httpx.AsyncClient, asyncio.Semaphore]:
    """The shared client and its concurrency limit, created on first use."""
    global _client, _limit
    if _client is None:
        proxy = os.environ.get("CINEMATICKET_MCP_PROXY") or None
        _client = httpx.AsyncClient(
            transport=_transport,
            proxy=proxy if _transport is None else None,
            headers=HEADERS,
            timeout=30,
            follow_redirects=False,
            trust_env=False,
        )
        _limit = asyncio.Semaphore(MAX_CONCURRENCY)
    assert _limit is not None
    return _client, _limit


def _message(response: httpx.Response) -> str:
    """A message the model can act on for a failed HTTP status."""
    code = response.status_code
    if code == 400:
        return "cinematicket.org rejected the parameters (HTTP 400). Check the ids and filters."
    if code in (401, 403):
        return f"cinematicket.org refused the request (HTTP {code}): this data needs a login or a different network."
    if code == 404:
        return "Not found on cinematicket.org (HTTP 404). The movie, cinema or session may no longer exist."
    if code == 429:
        return "cinematicket.org is rate limiting requests (HTTP 429). Wait a minute before retrying."
    if code >= 500:
        return f"cinematicket.org had a server error (HTTP {code}). Try again later."
    return f"cinematicket.org rejected the request (HTTP {code})."


async def _send(url: str, params: Params | None, accept: tuple[int, ...] = ()) -> Result[httpx.Response]:
    """GET with a concurrency cap and retries; `Err` once the retries are spent."""
    client, limit = _get_client()
    for attempt in range(MAX_RETRIES + 1):
        retry_after = 0.0
        try:
            async with limit:
                await asyncio.sleep(random.uniform(*JITTER))
                response = await client.get(url, params=list(params) if params else None)
        except httpx.TimeoutException:
            failure = Err("cinematicket.org did not answer in time. Try again in a moment.")
        except httpx.RequestError as error:
            failure = Err(f"Could not reach cinematicket.org ({type(error).__name__}). Check the internet connection.")
        else:
            if response.status_code < 400 or response.status_code in accept:
                return Ok(response)
            failure = Err(_message(response), response.status_code)
            retry_after = (
                float(response.headers.get("retry-after", 0))
                if response.headers.get("retry-after", "").isdigit()
                else 0.0
            )
        retry = failure.status is None or failure.status == 429 or failure.status >= 500
        if attempt == MAX_RETRIES or not retry:
            return failure
        wait = RETRY_DELAY * 2**attempt * random.uniform(1, 1.5)
        if failure.status == 429:
            wait = max(wait, RATE_LIMIT_WAIT * (attempt + 1), retry_after)
        await asyncio.sleep(min(wait, MAX_RETRY_WAIT))
    raise AssertionError("unreachable")


def allowed(path: str) -> bool:
    """Whether `path` (relative to /api/v1/) is a read endpoint on the allow-list, without traversal tricks."""
    return not path.startswith(("/", "http")) and ".." not in path and path.startswith(ALLOWED_PREFIXES)


async def api(path: str, params: Params | None = None) -> Result[Any]:
    """GET `/api/v1/<path>` and return the parsed JSON. `path` has no leading slash; query values are encoded by httpx."""
    if not allowed(path):
        return Err(f"Refused: '{path}' is not a read-only Cinematicket endpoint this server may call.")
    match await _send(f"{API}/{path}", params):
        case Err() as error:
            return error
        case Ok(response):
            try:
                return Ok(response.json())
            except ValueError:
                return Err(f"cinematicket.org returned a non-JSON response for {path}.", response.status_code)


async def next_page(url: str) -> Result[Any]:
    """GET a `next` link from a paged answer. Only links under the API base are followed."""
    if not url.startswith(f"{API}/"):
        return Err("Refused: the next-page link points outside cinematicket.org.")
    return await api(url.removeprefix(f"{API}/"))


async def image(url: str) -> Result[tuple[bytes, str]]:
    """Download a poster from the site's CDN host only; returns (bytes, mime type). Size is capped."""
    host = httpx.URL(url).host
    if not url.startswith("https://") or host not in IMAGE_HOSTS:
        return Err("Refused: images are fetched only from the Cinematicket CDN.")
    match await _send(url, None):
        case Err() as error:
            return error
        case Ok(response):
            mime = response.headers.get("content-type", "image/jpeg").split(";")[0]
            if not mime.startswith("image/") or len(response.content) > IMAGE_MAX_BYTES:
                return Err("The poster is not an image or is too large.")
            return Ok((response.content, mime))
