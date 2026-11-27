"""Fetch and cache Codeforces data for the SVG endpoints."""

from __future__ import annotations

import asyncio
import base64
import re
from collections import OrderedDict
from time import monotonic
from typing import Any

import httpx
from fastapi import HTTPException


CF_BASE_URL = "https://codeforces.com/api"
HANDLE_PATTERN = re.compile(r"[A-Za-z0-9_.-]{1,64}")
CACHE_TTL_SECONDS = 300
CACHE_MAX_ENTRIES = 256
AVATAR_HOSTS = {"userpic.codeforces.org", "codeforces.com", "codeforces.org"}
AVATAR_MIME_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
AVATAR_MAX_BYTES = 256 * 1024

_http_client: httpx.AsyncClient | None = None
_cache: OrderedDict[tuple[str, str], tuple[float, dict[str, Any]]] = OrderedDict()


def validate_handle(user: str) -> str:
    handle = user.strip()
    if not HANDLE_PATTERN.fullmatch(handle):
        raise HTTPException(400, detail="Invalid Codeforces handle")
    return handle


def create_http_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=10, follow_redirects=False)


def get_http_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = create_http_client()
    return _http_client


async def close_http_client() -> None:
    global _http_client
    client = _http_client
    _http_client = None
    if client is not None:
        await client.aclose()


def clear_cache() -> None:
    _cache.clear()


def _get_cached(key: tuple[str, str]) -> dict[str, Any] | None:
    entry = _cache.get(key)
    if entry is None:
        return None
    expires_at, payload = entry
    if expires_at <= monotonic():
        del _cache[key]
        return None
    _cache.move_to_end(key)
    return payload


def _store_cached(key: tuple[str, str], payload: dict[str, Any]) -> None:
    _cache[key] = (monotonic() + CACHE_TTL_SECONDS, payload)
    _cache.move_to_end(key)
    if len(_cache) > CACHE_MAX_ENTRIES:
        _cache.popitem(last=False)


def rating_color(rating: int | None) -> str:
    value = rating or 0
    if value < 1200:
        return "#8b898b"
    if value < 1400:
        return "#0fdb0f"
    if value < 1600:
        return "#55d3ab"
    if value < 1900:
        return "#2e2eff"
    if value < 2100:
        return "#fc3dff"
    if value < 2300:
        return "#ffbd66"
    if value < 2400:
        return "#ffaf38"
    if value < 2600:
        return "#fe5858"
    return "#ff0000"


def count_unique_accepted(submissions: list[dict[str, Any]]) -> int:
    solved = set()
    for submission in submissions:
        if submission.get("verdict") != "OK":
            continue
        problem = submission.get("problem") or {}
        contest_id = problem.get("contestId")
        index = problem.get("index")
        if contest_id is None or index is None:
            continue
        solved.add((contest_id, index))
    return len(solved)


def normalize_avatar_url(raw_url: str | None) -> str | None:
    if not isinstance(raw_url, str) or not raw_url:
        return None
    if raw_url.startswith("//"):
        return f"https:{raw_url}"
    if raw_url.startswith("/"):
        return f"https://codeforces.com{raw_url}"
    return raw_url


async def fetch_avatar_data(
    client: httpx.AsyncClient, *raw_urls: str | None
) -> str | None:
    tried_urls = set()
    for raw_url in raw_urls:
        url = normalize_avatar_url(raw_url)
        if url is None:
            continue
        try:
            avatar_url = httpx.URL(url)
        except httpx.InvalidURL:
            continue
        if avatar_url.scheme != "https" or avatar_url.host not in AVATAR_HOSTS:
            continue

        candidates = [avatar_url]
        if avatar_url.host == "userpic.codeforces.org":
            # The main site can serve the same image when the image host fails.
            candidates.append(
                avatar_url.copy_with(
                    host="codeforces.com",
                    port=None,
                    raw_path=b"/userpic.codeforces.org" + avatar_url.raw_path,
                )
            )

        for candidate in candidates:
            if candidate in tried_urls:
                continue
            tried_urls.add(candidate)

            try:
                async with client.stream("GET", candidate, follow_redirects=False) as response:
                    content_type = response.headers.get("content-type", "").split(";", 1)[0]
                    content_type = content_type.strip().lower()
                    if not response.is_success or content_type not in AVATAR_MIME_TYPES:
                        continue

                    body = bytearray()
                    async for chunk in response.aiter_bytes():
                        if len(body) + len(chunk) > AVATAR_MAX_BYTES:
                            break
                        body.extend(chunk)
                    else:
                        if body:
                            encoded = base64.b64encode(body).decode("ascii")
                            return f"data:{content_type};base64,{encoded}"
            except httpx.RequestError:
                continue
    return None


async def _cf_request(
    client: httpx.AsyncClient, endpoint: str, params: dict[str, str]
) -> list[dict[str, Any]]:
    try:
        response = await client.get(f"{CF_BASE_URL}/{endpoint}", params=params)
    except httpx.TimeoutException as exc:
        raise HTTPException(504, detail="Codeforces API timed out") from exc
    except httpx.RequestError as exc:
        raise HTTPException(502, detail="Could not reach Codeforces") from exc

    check_user_not_found = endpoint == "user.info" and response.status_code in (400, 404)
    if not response.is_success and not check_user_not_found:
        raise HTTPException(502, detail="Codeforces API error")

    try:
        data = response.json()
    except ValueError as exc:
        raise HTTPException(502, detail="Invalid Codeforces API response") from exc
    if not isinstance(data, dict):
        raise HTTPException(502, detail="Invalid Codeforces API response")
    if not response.is_success or data.get("status") != "OK":
        comment = data.get("comment")
        if endpoint == "user.info" and isinstance(comment, str) and "not found" in comment.lower():
            raise HTTPException(404, detail="User not found")
        raise HTTPException(502, detail="Codeforces API error")

    result = data.get("result")
    if not isinstance(result, list) or any(not isinstance(item, dict) for item in result):
        raise HTTPException(502, detail="Invalid Codeforces API response")
    return result


async def fetch_cf_user(handle: str, *, refresh: bool = False) -> dict[str, Any]:
    key = ("user", handle.lower())
    cached = None if refresh else _get_cached(key)
    if cached is not None:
        return cached

    result = await _cf_request(get_http_client(), "user.info", {"handles": handle})
    if not result:
        raise HTTPException(404, detail="User not found")

    info = result[0]
    canonical_handle = info.get("handle")
    if not isinstance(canonical_handle, str) or not HANDLE_PATTERN.fullmatch(canonical_handle):
        raise HTTPException(502, detail="Invalid Codeforces user info")
    _store_cached(key, info)
    return info


async def fetch_problems_solved(client: httpx.AsyncClient, handle: str) -> int | None:
    try:
        submissions = await _cf_request(client, "user.status", {"handle": handle})
    except HTTPException:
        return None
    return count_unique_accepted(submissions)


async def fetch_user_stats(handle: str, *, refresh: bool = False) -> dict[str, Any]:
    key = ("stats", handle.lower())
    cached = None if refresh else _get_cached(key)
    if cached is not None:
        return cached

    info = await fetch_cf_user(handle, refresh=refresh)
    canonical_handle = info["handle"]
    avatar_urls = (info.get("avatar"), info.get("titlePhoto"))
    client = get_http_client()
    rating_history, problems_solved, avatar = await asyncio.gather(
        _cf_request(client, "user.rating", {"handle": canonical_handle}),
        fetch_problems_solved(client, canonical_handle),
        fetch_avatar_data(client, *avatar_urls),
    )

    first_name = info.get("firstName") or ""
    last_name = info.get("lastName") or ""
    rank = info.get("rank") or "Unrated"
    degraded = problems_solved is None or (avatar is None and any(avatar_urls))
    stats = {
        "handle": canonical_handle,
        "full_name": f"{first_name} {last_name}".strip(),
        "rating": info.get("rating"),
        "max_rating": info.get("maxRating"),
        "rank": rank.title(),
        "contests_count": len(rating_history),
        "rating_history": rating_history,
        "problems_solved": problems_solved,
        "avatar": avatar,
        "degraded": degraded,
    }
    if not degraded:
        _store_cached(key, stats)
    return stats
