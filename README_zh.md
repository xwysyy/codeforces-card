# Codeforces Card

[English](README.md) | 中文

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Vercel](https://img.shields.io/badge/Vercel-deploy-000000?logo=vercel)](https://vercel.com/)

把任意 Codeforces 用户的数据渲染成可嵌入的 SVG——紧凑的 rating 徽章，或一张完整的资料卡。不需要 token，数据来自 Codeforces 公开 API。

## 效果

徽章——可直接嵌入 Markdown：

![badge](assets/badge.svg)

```markdown
![](https://<your-deployment>.vercel.app/badge?user=<handle>)
```

资料卡：

![card](assets/card.png)

## 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/badge?user=<handle>` | shields 风格的 rating 徽章（SVG）|
| `GET` | `/card?user=<handle>` | 资料卡：rating、max rating、rank、rated contests、problems solved（SVG）|
| `GET` | `/health` | 健康检查 |

两个图片接口都接受可选的 `cache_seconds`（0–86400），用于设置响应的 `Cache-Control` 缓存时长。

## 本地运行

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn api.index:app --reload --port 8000

# 试一下
curl "http://localhost:8000/badge?user=tourist"
```

## 部署到 Vercel

仓库自带 `vercel.json`，会把所有请求重写到 Python 函数入口 `api/index.py`。把仓库导入 Vercel 即可。

## 致谢

改编自 [RedHeadphone/codeforces-readme-stats](https://github.com/RedHeadphone/codeforces-readme-stats)（MIT）。
