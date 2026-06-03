"""Codeforces API client helpers."""

from __future__ import annotations

import asyncio
import base64
from typing import Any, Dict, Iterable, Optional

import httpx
from fastapi import HTTPException


CF_BASE_URL = "https://codeforces.com/api"


def rating_color(rating: Optional[int]) -> str:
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


def capitalize_words(text: Optional[str]) -> str:
    if not text:
        return "Unrated"
    return " ".join(word.capitalize() for word in str(text).split())


def count_unique_accepted(submissions: Iterable[Dict[str, Any]]) -> int:
    solved = set()
    for submission in submissions:
        if submission.get("verdict") != "OK":
            continue
        problem = submission.get("problem") or {}
        contest_id = problem.get("contestId")
        index = problem.get("index")
        if contest_id is None or index is None:
            continue
        solved.add(f"{contest_id}-{index}")
    return len(solved)


def normalize_avatar_url(raw_url: Optional[str]) -> Optional[str]:
    if not raw_url:
        return None
    url = str(raw_url)
    if url.startswith("//"):
        return f"https:{url}"
    if url.startswith("/"):
        return f"https://codeforces.com{url}"
    return url


async def fetch_avatar_data(
    client: httpx.AsyncClient, raw_url: Optional[str]
) -> Optional[str]:
    url = normalize_avatar_url(raw_url)
    if not url:
        return None
    try:
        response = await client.get(url)
        response.raise_for_status()
    except httpx.HTTPStatusError:
        return None
    except httpx.RequestError:
        return None

    content_type = response.headers.get("Content-Type", "image/jpeg")
    try:
        encoded = base64.b64encode(response.content).decode("ascii")
    except Exception:
        return None
    return f"data:{content_type};base64,{encoded}"


def _failed_comment(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return ""
    return body.get("comment", "") if isinstance(body, dict) else ""


async def _cf_request(
    client: httpx.AsyncClient, endpoint: str, params: Dict[str, Any]
) -> Any:
    try:
        response = await client.get(f"{CF_BASE_URL}/{endpoint}", params=params)
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        if "not found" in _failed_comment(exc.response).lower():
            raise HTTPException(status_code=404, detail="User not found") from exc
        raise HTTPException(status_code=502, detail="Codeforces API error") from exc
    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail="Could not reach Codeforces") from exc

    data = response.json()
    if not isinstance(data, dict) or data.get("status") != "OK":
        comment = (data.get("comment") or "") if isinstance(data, dict) else ""
        if "not found" in comment.lower():
            raise HTTPException(status_code=404, detail="User not found")
        raise HTTPException(status_code=502, detail="Codeforces API error")
    return data.get("result")


async def fetch_cf_user(handle: str) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        result = await _cf_request(client, "user.info", {"handles": handle})
    if not result:
        raise HTTPException(status_code=404, detail="User not found")
    return result[0]


async def fetch_user_stats(handle: str) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        info_task = _cf_request(client, "user.info", {"handles": handle})
        rating_task = _cf_request(client, "user.rating", {"handle": handle})
        status_task = _cf_request(client, "user.status", {"handle": handle})
        info_result, rating_result, status_result = await asyncio.gather(
            info_task, rating_task, status_task
        )

        if not info_result:
            raise HTTPException(status_code=404, detail="User not found")

        info = info_result[0]

        avatar_data = await fetch_avatar_data(
            client, info.get("titlePhoto") or info.get("avatar")
        )

    first_name = info.get("firstName") or ""
    last_name = info.get("lastName") or ""
    full_name = f"{first_name} {last_name}".strip()

    rating = info.get("rating") or 0
    max_rating = info.get("maxRating") or 0
    rank = capitalize_words(info.get("rank"))
    max_rank = capitalize_words(info.get("maxRank"))

    contests_count = len(rating_result or [])
    submissions = status_result or []
    submission_count = len(submissions)
    problems_solved = count_unique_accepted(submissions)
    return {
        "handle": handle,
        "full_name": full_name,
        "rating": rating,
        "max_rating": max_rating,
        "rank": rank,
        "max_rank": max_rank,
        "contests_count": contests_count,
        "problems_solved": problems_solved,
        "submissions": submission_count,
        "avatar": avatar_data,
    }

