# Codeforces Card

English | [中文](README_zh.md)

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Vercel](https://img.shields.io/badge/Vercel-deploy-000000?logo=vercel)](https://vercel.com/)

Render any Codeforces user's stats as an embeddable SVG — a compact rating badge or a full profile card. No token required; data comes from the public Codeforces API.

## Preview

Badge — embed it directly in Markdown:

![badge](assets/badge.svg)

```markdown
![](https://<your-deployment>.vercel.app/badge?user=<handle>)
```

Card:

![card](assets/card.png)

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/badge?user=<handle>` | Shields-style rating badge (SVG) |
| `GET` | `/card?user=<handle>` | Profile card: rating, max rating, rank, rated contests, problems solved (SVG) |
| `GET` | `/health` | Health check |

Both image endpoints accept an optional `cache_seconds` (0–86400) that sets the `Cache-Control` max-age on the response.

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn api.index:app --reload --port 8000

# try it
curl "http://localhost:8000/badge?user=tourist"
```

## Deploy to Vercel

The repo ships with `vercel.json`, which rewrites every request to the Python entry point `api/index.py`. Import the repo into Vercel and it runs as-is.

## Credits

Adapted from [RedHeadphone/codeforces-readme-stats](https://github.com/RedHeadphone/codeforces-readme-stats) (MIT).
