"""Codeforces 徽章与资料卡 SVG API。"""

from __future__ import annotations

from typing import Optional

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware

from .svg_render import DEFAULT_THEME, render_template, svg_response
from .service import fetch_cf_user, fetch_user_stats, rating_color


app = FastAPI(title="codeforces-card")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.get("/health")
async def health():
    return {"ok": True}


@app.get("/badge")
async def badge(
    user: str = Query(..., description="Codeforces handle"),
    cache_seconds: Optional[int] = Query(None, ge=0, le=86400),
):
    info = await fetch_cf_user(user)
    rating_value = info.get("rating") or 0
    svg = render_template(
        "badge.svg",
        {"rating": rating_value, "color": rating_color(rating_value)},
    )
    return svg_response(svg, cache_seconds)


@app.get("/card")
async def card(
    user: str = Query(..., description="Codeforces handle"),
    cache_seconds: Optional[int] = Query(None, ge=0, le=86400),
):
    stats = await fetch_user_stats(user)
    display_name = stats["full_name"] or user
    width = max(420, 70 + len(display_name) * 12)
    height = 260

    svg = render_template(
        "card.svg",
        {
            "name": display_name,
            "rating": stats["rating"],
            "maxRating": stats["max_rating"],
            "rank": stats["rank"],
            "height": height,
            "width": width,
            "contestsCount": stats["contests_count"],
            "problemsSolved": stats["problems_solved"],
            "rankColor": rating_color(stats["rating"]),
            "theme": DEFAULT_THEME,
            "avatar": stats["avatar"],
        },
    )
    return svg_response(svg, cache_seconds)
