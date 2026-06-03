"""Configuration and rendering helpers for Codeforces SVG endpoints."""

from __future__ import annotations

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


def render_template(template_name: str, context: Dict[str, Any]) -> str:
    """Render an SVG template with the provided context."""

    template = TEMPLATE_ENV.get_template(template_name)
    return template.render(**context)


def svg_response(svg: str, cache_seconds: Optional[int] = None) -> Response:
    """Return an SVG response with optional cache headers."""

    headers = {"Content-Type": "image/svg+xml"}
    if cache_seconds is None:
        headers["Cache-Control"] = "no-cache"
    else:
        headers["Cache-Control"] = f"public, max-age={cache_seconds}"

    return Response(content=svg, media_type="image/svg+xml", headers=headers)

