# Codeforces Card

[English](README.md) | 中文

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Vercel](https://img.shields.io/badge/Vercel-deploy-000000?logo=vercel)](https://vercel.com/)

将 Codeforces 用户的数据渲染成可嵌入的 SVG rating 徽章或资料卡。数据来自 Codeforces 公开 API，无需 token。

## 效果

![badge](assets/badge.svg)

```markdown
![](https://<your-deployment>.vercel.app/badge?user=<handle>)
```

![card](assets/card.png)

## 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/badge?user=<handle>` | shields 风格的 rating 徽章（SVG）|
| `GET` | `/card?user=<handle>` | SVG 资料卡，展示 rating、历史最高 rating、段位、计分比赛场次、解题数，有历史记录时显示 Rating History 图表 |
| `GET` | `/health` | 健康检查 |

两个图片接口的 `cache_seconds` 可设为 `0` 至 `604800`（7 天）。省略时，浏览器缓存默认 5 分钟，CDN 等共享缓存默认 1 小时。正值同时设置两者的缓存时长。刷新期间或刷新出错时，缓存可以继续提供完整的响应，最晚到过期后 24 小时。设为 `0` 会跳过服务端内存缓存的读取，并返回 `Cache-Control: no-store`。

Codeforces 提交记录暂时不可用时，资料卡会省略解题数，缓存时长最多为 60 秒。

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

## 许可协议

本项目采用 [MIT 许可协议](LICENSE)，改编自 [RedHeadphone/codeforces-readme-stats](https://github.com/RedHeadphone/codeforces-readme-stats)。
