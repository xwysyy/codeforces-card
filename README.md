# Codeforces Card

English | [中文](README_zh.md)

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Vercel](https://img.shields.io/badge/Vercel-deploy-000000?logo=vercel)](https://vercel.com/)

Embed Codeforces stats as an SVG rating badge or profile card. The service uses the public Codeforces API and requires no token.

## Preview

![badge](assets/badge.svg)

```markdown
![](https://<your-deployment>.vercel.app/badge?user=<handle>)
```

![card](assets/card.png)

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/badge?user=<handle>` | Shields-style rating badge (SVG) |
| `GET` | `/card?user=<handle>` | SVG profile card with rating, max rating, rank, rated contests, problems solved, and a Rating History chart when available |
| `GET` | `/health` | Health check |

Both image endpoints accept `cache_seconds` from `0` to `604800` (7 days). By default, responses stay fresh for 5 minutes in browsers and 1 hour in shared caches such as CDNs. A positive value sets both lifetimes. Caches may serve a complete response for up to one day past expiry while refreshing it or if the refresh fails. Use `0` to skip reading the in-memory cache and receive `Cache-Control: no-store`.

If Codeforces submissions are unavailable, the card omits the solved count and limits cache freshness to 60 seconds.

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

## License

Distributed under the [MIT License](LICENSE). Adapted from [RedHeadphone/codeforces-readme-stats](https://github.com/RedHeadphone/codeforces-readme-stats).
