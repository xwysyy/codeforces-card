"""Configuration and rendering helpers for Codeforces SVG endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import Response
from jinja2 import Environment, FileSystemLoader, select_autoescape


TEMPLATES_DIR = Path(__file__).with_name("templates")

TEMPLATE_ENV = Environment(
    loader=FileSystemLoader(str(TEMPLATES_DIR)),
    autoescape=select_autoescape(enabled_extensions=("svg",)),
    trim_blocks=True,
    lstrip_blocks=True,
)

DEFAULT_THEME: Dict[str, str] = {
    "title_color": "2f80ed",
    "icon_color": "4c71f2",
    "text_color": "434d58",
    "bg_color": "fffefe",
    "border_color": "e4e2e2",
}


def build_rating_chart(history: list[dict[str, Any]], width: int) -> dict[str, Any] | None:
    if not history:
        return None

    contests = sorted(history, key=lambda contest: contest["ratingUpdateTimeSeconds"])
    start = contests[0]["ratingUpdateTimeSeconds"]
    end = contests[-1]["ratingUpdateTimeSeconds"]
    left, right = 26, width - 6
    bottom = 98
    ratings = [contest["newRating"] for contest in contests]
    min_rating = min(0, min(ratings))
    rating_limit = max(2300, max(ratings) * 1.08)

    def x(timestamp: int | float) -> float:
        if start == end:
            return (left + right) / 2
        return left + (timestamp - start) * (right - left) / (end - start)

    def y(rating: int) -> float:
        return bottom - (rating - min_rating) * 91 / (rating_limit - min_rating)

    points = ""
    if len(contests) > 1:
        points = " ".join(
            f'{x(contest["ratingUpdateTimeSeconds"]):.2f},{y(contest["newRating"]):.2f}'
            for contest in contests
        )
    step = max(500, round(rating_limit / 2000) * 500)
    ticks = [
        (y(value), f"{value / 1000:g}k")
        for value in range(step, int(rating_limit) + 1, step)[-3:]
    ]

    first_date = datetime.fromtimestamp(start, timezone.utc)
    last_date = datetime.fromtimestamp(end, timezone.utc)
    first_label = first_date.strftime("%b ’%y")
    last_label = last_date.strftime("%b ’%y")
    if first_label == last_label:
        dates = [((left + right) / 2, first_label, "middle")]
    else:
        dates = [(left, first_label, "start"), (right, last_label, "end")]
        middle = datetime.fromtimestamp((start + end) / 2, timezone.utc)
        year_start = datetime(middle.year, 1, 1, tzinfo=timezone.utc)
        middle_x = x(year_start.timestamp())
        if left + 50 < middle_x < right - 50:
            dates.insert(1, (middle_x, str(middle.year), "middle"))

    return {
        "width": width,
        "left": left,
        "right": right,
        "bottom": bottom,
        "points": points,
        "start_x": x(start),
        "end_x": x(end),
        "end_y": y(contests[-1]["newRating"]),
        "ticks": ticks,
        "dates": dates,
    }


def render_template(template_name: str, context: Dict[str, Any]) -> str:
    """Render an SVG template with the provided context."""

    template = TEMPLATE_ENV.get_template(template_name)
    return template.render(**context)


def svg_response(
    svg: str, cache_seconds: Optional[int] = None, *, degraded: bool = False
) -> Response:
    """Return an SVG response with browser and shared cache lifetimes."""

    if cache_seconds == 0:
        cache_control = "no-store"
    elif degraded:
        ttl = 60 if cache_seconds is None else min(cache_seconds, 60)
        cache_control = f"public, max-age={ttl}, s-maxage={ttl}"
    else:
        max_age = 300 if cache_seconds is None else cache_seconds
        shared_max_age = 3600 if cache_seconds is None else cache_seconds
        cache_control = (
            f"public, max-age={max_age}, s-maxage={shared_max_age}, "
            "stale-while-revalidate=86400, stale-if-error=86400"
        )

    return Response(
        content=svg, media_type="image/svg+xml", headers={"Cache-Control": cache_control}
    )

