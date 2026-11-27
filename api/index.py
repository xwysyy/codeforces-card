"""Codeforces badge and profile card routes."""

from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware

from .svg_render import DEFAULT_THEME, build_rating_chart, render_template, svg_response
from .service import close_http_client, fetch_cf_user, fetch_user_stats, rating_color, validate_handle


@asynccontextmanager
async def lifespan(_app):
    try:
        yield
    finally:
        await close_http_client()


router = APIRouter(lifespan=lifespan)


@router.get("/badge")
async def badge(
    user: str = Query(..., description="Codeforces handle"),
    cache_seconds: int | None = Query(None, ge=0, le=604800),
):
    handle = validate_handle(user)
    info = await fetch_cf_user(handle, refresh=cache_seconds == 0)
    rating = info.get("rating")
    svg = render_template(
        "badge.svg",
        {
            "rating": "Unrated" if rating is None else rating,
            "color": rating_color(rating),
        },
    )
    return svg_response(svg, cache_seconds)


@router.get("/card")
async def card(
    user: str = Query(..., description="Codeforces handle"),
    cache_seconds: int | None = Query(None, ge=0, le=604800),
):
    handle = validate_handle(user)
    stats = await fetch_user_stats(handle, refresh=cache_seconds == 0)
    display_name = stats["full_name"] or stats["handle"]
    history = stats["rating_history"]
    width = max(450 if history else 420, 70 + len(display_name) * 12)
    # Subtract the card margins, rating column, gap, and chart padding and border.
    chart = build_rating_chart(history, width - 40 - 120 - 12 - 22)
    rating = stats["rating"]
    max_rating = stats["max_rating"]

    svg = render_template(
        "card.svg",
        {
            "name": display_name,
            "rating": "Unrated" if rating is None else rating,
            "maxRating": "Unrated" if max_rating is None else max_rating,
            "rank": stats["rank"],
            "height": 346 if chart else 260,
            "width": width,
            "contestsCount": stats["contests_count"],
            "problemsSolved": stats["problems_solved"],
            "rankColor": rating_color(rating),
            "theme": DEFAULT_THEME,
            "avatar": stats["avatar"],
            "chart": chart,
        },
    )
    return svg_response(svg, cache_seconds, degraded=stats["degraded"])


@router.get("/health")
async def health():
    return {"ok": True}


app = FastAPI(title="codeforces-card")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)
app.include_router(router)
