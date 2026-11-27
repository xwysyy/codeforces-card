import asyncio
from contextlib import contextmanager
from importlib.util import find_spec
from pathlib import Path
from xml.etree import ElementTree

import httpx
import pytest
from fastapi.testclient import TestClient

# The pytest console script can run outside the repo's Python import path.
with pytest.MonkeyPatch.context() as repo_path:
    repo_path.syspath_prepend(str(Path(__file__).resolve().parents[1]))
    from api.index import app

    if find_spec("api.codeforces") is None:
        from api import service

        PREFIX = ""
    else:
        from api.codeforces import service

        PREFIX = "/codeforces"

NS = {"svg": "http://www.w3.org/2000/svg", "html": "http://www.w3.org/1999/xhtml"}
DEFAULT_CACHE = (
    "public, max-age=300, s-maxage=3600, "
    "stale-while-revalidate=86400, stale-if-error=86400"
)
AVATAR_URL = "https://userpic.codeforces.org/123/avatar.jpg"
PROXY_AVATAR_URL = "https://codeforces.com/userpic.codeforces.org/123/avatar.jpg"
TITLE_PHOTO_URL = "https://codeforces.com/123/title.jpg"
TITLE_PHOTO_HOST_URL = "https://userpic.codeforces.org/123/title.jpg"
PROXY_TITLE_PHOTO_URL = "https://codeforces.com/userpic.codeforces.org/123/title.jpg"


@pytest.fixture
def run_api(monkeypatch):
    @contextmanager
    def open_api(respond):
        upstream_clients = []

        def create_http_client():
            client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
            upstream_clients.append(client)
            return client

        monkeypatch.setattr(service, "create_http_client", create_http_client)
        service.clear_cache()
        try:
            with TestClient(app) as client:
                yield client, upstream_clients
        finally:
            service.clear_cache()

    return open_api


def cf_result(value):
    return httpx.Response(200, json={"status": "OK", "result": value})


def card_upstream(info, *, ratings=(), submissions=()):
    def respond(request):
        path = request.url.path
        if path == "/api/user.info":
            return cf_result([info])
        if path == "/api/user.rating":
            return cf_result([
                {"newRating": rating, "ratingUpdateTimeSeconds": 1748736000 + 86400 * index}
                for index, rating in enumerate(ratings)
            ])
        assert path == "/api/user.status"
        return cf_result(list(submissions))

    return respond


def profile_meta(card):
    return card.find(".//html:span[@class='profile-meta']", NS).text.strip()


@pytest.mark.parametrize(
    ("rating", "label", "width"),
    [(0, "0", "125.1"), (987, "987", "125.1"), (1234, "1234", "125.1"), (None, "Unrated", None)],
)
def test_badge_rating_and_dimensions(run_api, rating, label, width):
    info = {"handle": "Tester"}
    if rating is not None:
        info["rating"] = rating
    with run_api(lambda request: cf_result([info])) as (client, _):
        response = client.get(f"{PREFIX}/badge", params={"user": "Tester"})

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/svg+xml"
    badge = ElementTree.fromstring(response.content)
    assert badge.find("svg:title", NS).text == f"Codeforces: {label}"
    rating_text = badge.find(".//svg:text[@id='rating']", NS)
    assert rating_text.text == label
    assert "textLength" not in rating_text.attrib
    assert badge.find(".//svg:rect[@fill='url(#smooth)']", NS) is not None
    badge_width = badge.get("width")
    if width is None:
        assert float(badge_width) > 125.1
    else:
        assert badge_width == width
    assert badge.get("height") == "20"
    assert badge.get("viewBox") == f"0 0 {badge_width} 20"


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        (None, DEFAULT_CACHE),
        (
            604800,
            "public, max-age=604800, s-maxage=604800, stale-while-revalidate=86400, stale-if-error=86400",
        ),
        (0, "no-store"),
    ],
)
def test_badge_cache_headers(run_api, seconds, expected):
    params = {"user": "Tester"}
    if seconds is not None:
        params["cache_seconds"] = seconds
    with run_api(lambda request: cf_result([{"handle": "Tester", "rating": 987}])) as (client, _):
        response = client.get(f"{PREFIX}/badge", params=params)

    assert response.status_code == 200
    assert response.headers["cache-control"] == expected


@pytest.mark.parametrize("ratings", [[], [4009], [4009, 3800], [-100, 300, -500]])
def test_card_rating_history(run_api, ratings):
    info = {"handle": "Tester"}
    if ratings:
        info.update(rating=ratings[-1], maxRating=max(ratings))
    with run_api(card_upstream(info, ratings=ratings)) as (client, _):
        response = client.get(f"{PREFIX}/card", params={"user": "Tester"})

    assert response.status_code == 200
    assert response.headers["cache-control"] == DEFAULT_CACHE
    card = ElementTree.fromstring(response.content)
    chart = card.find(".//html:div[@class='stat rating-history']/svg:svg", NS)
    assert card.find(".//html:span[@class='brand-name']", NS).text == "Codeforces"
    assert profile_meta(card) == f"{len(ratings)} rated contests · 0 problems solved"
    if not ratings:
        assert (card.get("width"), card.get("height")) == ("420", "260")
        assert chart is None
        values = card.findall(".//html:span[@class='stat-value highlight']", NS)
        assert [value.text for value in values] == ["Unrated", "Unrated"]
        return

    assert (card.get("width"), card.get("height")) == ("450", "346")
    assert chart is not None
    dot = chart.find("svg:circle", NS)
    assert 26 <= float(dot.get("cx")) <= 250
    assert 7 <= float(dot.get("cy")) <= 98
    line = chart.find("svg:polyline", NS)
    area = chart.find("svg:path[@fill='url(#rating-fill)']", NS)
    if len(ratings) == 1:
        assert float(dot.get("cx")) == (26 + 250) / 2
        assert line is None
        assert area is None
        return

    assert area is not None
    points = [tuple(map(float, point.split(","))) for point in line.get("points").split()]
    assert len(points) == len(ratings)
    assert all(26 <= x <= 250 and 7 <= y <= 98 for x, y in points)
    if min(ratings) < 0:
        assert points[-1][1] == 98
        assert points[1][1] < points[0][1] < points[-1][1]


def test_card_uses_canonical_handle_and_fetches_dependencies_concurrently(run_api):
    calls = []
    info_finished = False
    all_started = asyncio.Event()
    solved = {"verdict": "OK", "problem": {"contestId": 1, "index": "A"}}
    submissions = [
        solved,
        solved,
        {"verdict": "OK", "problem": {"contestId": 2, "index": "A"}},
        {"verdict": "WRONG_ANSWER", "problem": {"contestId": 1, "index": "B"}},
    ]
    info = {"handle": "Tester", "avatar": AVATAR_URL, "titlePhoto": TITLE_PHOTO_URL}
    api_response = card_upstream(info, ratings=[1200], submissions=submissions)

    async def respond(request):
        nonlocal info_finished
        calls.append(request.url.path)
        if request.url.path == "/api/user.info":
            assert request.url.params["handles"] == "tester"
            await asyncio.sleep(0)
            info_finished = True
            return api_response(request)
        assert info_finished
        if len(calls) == 4:
            all_started.set()
        await asyncio.wait_for(all_started.wait(), timeout=2)
        if str(request.url) == AVATAR_URL:
            return httpx.Response(200, headers={"Content-Type": "image/jpeg"}, content=b"avatar")
        assert request.url.params["handle"] == "Tester"
        return api_response(request)

    # The mock must record completion of user.info before the other requests start.
    with run_api(respond) as (client, _):
        response = client.get(f"{PREFIX}/card", params={"user": " tester "})

    assert response.status_code == 200
    assert calls[0] == "/api/user.info"
    assert set(calls[1:]) == {"/api/user.rating", "/api/user.status", "/123/avatar.jpg"}
    card = ElementTree.fromstring(response.content)
    assert profile_meta(card) == "1 rated contests · 2 problems solved"
    assert card.find(".//html:span[@class='profile-name']", NS).text == "Tester"
    assert card.find(".//html:img", NS).get("src") == "data:image/jpeg;base64,YXZhdGFy"


@pytest.mark.parametrize(
    ("failure", "seconds", "expected"),
    [
        ("timeout", None, "public, max-age=60, s-maxage=60"),
        ("upstream_error", 604800, "public, max-age=60, s-maxage=60"),
        ("upstream_error", 10, "public, max-age=10, s-maxage=10"),
        ("timeout", 0, "no-store"),
    ],
)
def test_card_degrades_when_user_status_fails(run_api, failure, seconds, expected):
    api_response = card_upstream({"handle": "Tester", "rating": 1234}, ratings=[1234])
    attempts = 0

    def respond(request):
        nonlocal attempts
        if request.url.path == "/api/user.status":
            attempts += 1
            if failure == "timeout":
                raise httpx.ReadTimeout("private upstream timeout details", request=request)
            return httpx.Response(503)
        return api_response(request)

    params = {"user": "Tester"}
    if seconds is not None:
        params["cache_seconds"] = seconds
    with run_api(respond) as (client, _):
        for _ in range(2):
            response = client.get(f"{PREFIX}/card", params=params)
            assert response.status_code == 200
            assert response.headers["cache-control"] == expected
            card = ElementTree.fromstring(response.content)
            assert profile_meta(card) == "1 rated contests"
            values = card.findall(".//html:span[@class='stat-value highlight']", NS)
            assert [value.text for value in values] == ["1234", "Unrated"]
    assert attempts == 2


@pytest.mark.parametrize("endpoint", ["badge", "card"])
@pytest.mark.parametrize("handle", ["tourist;kmsgk", "", "  ", "a" * 65])
def test_invalid_handle_does_not_reach_codeforces(run_api, endpoint, handle):
    def respond(request):
        pytest.fail(f"Unexpected upstream request to {request.url}")

    with run_api(respond) as (client, _):
        response = client.get(f"{PREFIX}/{endpoint}", params={"user": handle})
    assert response.status_code == 400


@pytest.mark.parametrize(
    ("failure", "expected_status"),
    [("not_found", 404), ("upstream_error", 502), ("network_error", 502), ("timeout", 504)],
)
def test_user_info_error_stops_card_and_hides_upstream_details(run_api, failure, expected_status):
    private_detail = "private upstream details"

    def respond(request):
        assert request.url.path == "/api/user.info"
        if failure == "not_found":
            return httpx.Response(
                400, json={"status": "FAILED", "comment": f"Handle not found: {private_detail}"}
            )
        if failure == "timeout":
            raise httpx.ReadTimeout(private_detail, request=request)
        if failure == "network_error":
            raise httpx.ConnectError(private_detail, request=request)
        return httpx.Response(503, text=private_detail)

    with run_api(respond) as (client, _):
        response = client.get(f"{PREFIX}/card", params={"user": "Tester"})
    assert response.status_code == expected_status
    assert private_detail not in response.text


def test_non_user_info_not_found_is_an_upstream_error(run_api):
    api_response = card_upstream({"handle": "Tester"})

    def respond(request):
        if request.url.path == "/api/user.rating":
            return httpx.Response(400, json={"status": "FAILED", "comment": "Handle not found"})
        return api_response(request)

    with run_api(respond) as (client, _):
        response = client.get(f"{PREFIX}/card", params={"user": "Tester"})
    assert response.status_code == 502


@pytest.mark.parametrize("use_title_photo", [False, True])
def test_card_avatar_uses_codeforces_proxy_and_title_photo_fallback(run_api, use_title_photo):
    urls = []
    api_response = card_upstream(
        {"handle": "Tester", "avatar": AVATAR_URL, "titlePhoto": TITLE_PHOTO_HOST_URL}
    )

    def respond(request):
        if request.url.path.startswith("/api/"):
            return api_response(request)
        url = str(request.url)
        urls.append(url)
        if url == (PROXY_TITLE_PHOTO_URL if use_title_photo else PROXY_AVATAR_URL):
            return httpx.Response(200, headers={"Content-Type": "image/jpeg"}, content=b"avatar")
        return httpx.Response(503)

    with run_api(respond) as (client, _):
        response = client.get(f"{PREFIX}/card", params={"user": "Tester"})

    assert response.status_code == 200
    expected_urls = [AVATAR_URL, PROXY_AVATAR_URL]
    if use_title_photo:
        expected_urls.extend([TITLE_PHOTO_HOST_URL, PROXY_TITLE_PHOTO_URL])
    assert urls == expected_urls
    card = ElementTree.fromstring(response.content)
    assert card.find(".//html:img", NS).get("src") == "data:image/jpeg;base64,YXZhdGFy"


class OversizedAvatar(httpx.AsyncByteStream):
    async def __aiter__(self):
        yield b"x" * (256 * 1024 + 1)
        pytest.fail("Avatar body was read beyond the 256 KiB limit")


@pytest.mark.parametrize("failure", ["offsite", "http", "redirect", "svg", "oversized"])
def test_card_rejects_unsafe_avatars(run_api, failure):
    avatar_url = {
        "offsite": "https://codeforces.com.example.com/avatar.jpg",
        "http": "http://codeforces.com/avatar.jpg",
    }.get(failure, "https://codeforces.com/avatar.jpg")
    api_response = card_upstream({"handle": "Tester", "avatar": avatar_url})

    def respond(request):
        if request.url.path.startswith("/api/"):
            return api_response(request)
        assert failure not in {"offsite", "http"}
        assert str(request.url) == avatar_url
        if failure == "redirect":
            return httpx.Response(302, headers={"Location": "https://example.com/avatar.jpg"})
        if failure == "svg":
            return httpx.Response(200, headers={"Content-Type": "image/svg+xml"}, content=b"<svg/>")
        return httpx.Response(200, headers={"Content-Type": "image/jpeg"}, stream=OversizedAvatar())

    with run_api(respond) as (client, _):
        response = client.get(f"{PREFIX}/card", params={"user": "Tester"})

    assert response.status_code == 200
    card = ElementTree.fromstring(response.content)
    assert card.find(".//html:img", NS) is None
    assert card.find(".//html:div[@class='avatar avatar-placeholder']", NS).text.strip() == "T"


@pytest.mark.parametrize("endpoint", ["badge", "card"])
def test_ttl_cache_hit_expiry_and_forced_refresh(run_api, monkeypatch, endpoint):
    requests = []
    now = 100.0
    monkeypatch.setattr(service, "monotonic", lambda: now)
    api_response = card_upstream({"handle": "Tester", "rating": 1234})

    def respond(request):
        requests.append(request.url.path)
        return api_response(request)

    route = f"{PREFIX}/{endpoint}"
    params = {"user": "Tester"}
    with run_api(respond) as (client, upstream_clients):
        assert client.get(route, params=params).status_code == 200
        request_count = len(requests)
        assert request_count > 0
        now += 299
        assert client.get(route, params=params).status_code == 200
        assert len(requests) == request_count
        now += 2
        assert client.get(route, params=params).status_code == 200
        assert len(requests) > request_count
        request_count = len(requests)
        assert client.get(route, params={**params, "cache_seconds": 0}).status_code == 200
        assert len(requests) > request_count
        assert len(upstream_clients) == 1
    assert upstream_clients[0].is_closed
