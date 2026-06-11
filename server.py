"""
Shorts Player — topic-driven short-video feed.

LLM efficiency design:
  * ONE small LLM call per topic (expands topic -> 5 diverse search queries).
  * Result cached to disk forever (topic_cache.json) — repeat topics cost 0 tokens.
  * max_tokens=200, temperature=0.8, cheap model by default.
  * If no API key configured, a heuristic expander is used (0 tokens, still good).
  * Video search results cached for 30 min — no LLM involved in pagination.
"""

import asyncio
import json
import os
import random
import re
import time
from pathlib import Path

import httpx
from fastapi import FastAPI, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from yt_dlp import YoutubeDL

ROOT = Path(__file__).parent
CACHE_FILE = ROOT / "topic_cache.json"

app = FastAPI(title="Shorts Player")

# ---------------------------------------------------------------- LLM layer

LLM_PROVIDERS = [
    # (env var, base_url, default model)
    ("GROQ_API_KEY", "https://api.groq.com/openai/v1", "llama-3.1-8b-instant"),
    ("OPENROUTER_API_KEY", "https://openrouter.ai/api/v1", "meta-llama/llama-3.1-8b-instruct"),
    ("OPENAI_API_KEY", "https://api.openai.com/v1", "gpt-4o-mini"),
]

def _load_cache() -> dict:
    try:
        return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}

def _save_cache(c: dict) -> None:
    CACHE_FILE.write_text(json.dumps(c, indent=1), encoding="utf-8")

_topic_cache = _load_cache()


async def llm_expand(topic: str) -> list[str] | None:
    """One cheap LLM call: topic -> 5 diverse YouTube Shorts search queries."""
    for env_var, base_url, default_model in LLM_PROVIDERS:
        key = os.environ.get(env_var)
        if not key:
            continue
        model = os.environ.get("LLM_MODEL", default_model)
        prompt = (
            f'Topic: "{topic}". Generate 5 diverse, specific YouTube Shorts '
            "search queries covering different sub-angles of this topic. "
            'Return ONLY a JSON array of 5 strings, nothing else.'
        )
        try:
            async with httpx.AsyncClient(timeout=20) as cx:
                r = await cx.post(
                    f"{base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {key}"},
                    json={
                        "model": model,
                        "messages": [{"role": "user", "content": prompt}],
                        "max_tokens": 200,
                        "temperature": 0.8,
                    },
                )
                r.raise_for_status()
                text = r.json()["choices"][0]["message"]["content"]
            m = re.search(r"\[.*\]", text, re.S)
            queries = json.loads(m.group(0)) if m else None
            if queries and isinstance(queries, list):
                return [str(q) for q in queries][:5]
        except Exception as e:
            print(f"[llm] {env_var} failed: {e}")
    return None


def heuristic_expand(topic: str) -> list[str]:
    """Zero-token fallback: template-based query diversification."""
    t = topic.strip()
    angles = [
        f"{t} shorts",
        f"best {t} moments shorts",
        f"{t} explained shorts",
        f"amazing {t} compilation shorts",
        f"{t} tips tricks shorts",
        f"satisfying {t} shorts",
        f"{t} funny shorts",
    ]
    random.shuffle(angles)
    return angles[:5]


async def expand_topic(topic: str) -> tuple[list[str], str]:
    key = topic.lower().strip()
    if key in _topic_cache:
        return _topic_cache[key], "cache (0 tokens)"
    queries = await llm_expand(topic)
    source = "llm"
    if not queries:
        queries = heuristic_expand(topic)
        source = "heuristic (no LLM key set — 0 tokens)"
    _topic_cache[key] = queries
    _save_cache(_topic_cache)
    return queries, source


# ------------------------------------------------------------- video search

_pool_cache: dict[str, tuple[float, list[dict]]] = {}  # topic -> (ts, videos)
POOL_TTL = 1800  # 30 min

YDL_OPTS = {
    "quiet": True,
    "no_warnings": True,
    "extract_flat": True,
    "skip_download": True,
    "playlist_items": "1-15",
}


def _search_one(query: str) -> list[dict]:
    """Flat (fast, metadata-only) YouTube search for shorts."""
    out = []
    try:
        with YoutubeDL(YDL_OPTS) as ydl:
            info = ydl.extract_info(f"ytsearch15:{query} #shorts", download=False)
        for e in info.get("entries") or []:
            dur = e.get("duration")
            url = e.get("url", "")
            # keep only plausible shorts: <= 3.5 min or unknown short-form
            if dur is not None and dur > 210:
                continue
            vid = e.get("id")
            if not vid or "youtube" not in (e.get("ie_key") or "Youtube").lower():
                continue
            out.append({
                "id": vid,
                "title": e.get("title") or "",
                "channel": e.get("channel") or e.get("uploader") or "",
                "duration": dur,
                "views": e.get("view_count"),
            })
    except Exception as ex:
        print(f"[search] '{query}' failed: {ex}")
    return out


async def build_pool(topic: str) -> tuple[list[dict], str]:
    key = topic.lower().strip()
    now = time.time()
    if key in _pool_cache and now - _pool_cache[key][0] < POOL_TTL:
        return _pool_cache[key][1], "cache"

    queries, src = await expand_topic(topic)
    print(f"[topic] '{topic}' -> {queries}  (source: {src})")

    # run the 5 searches concurrently in threads
    results = await asyncio.gather(*[asyncio.to_thread(_search_one, q) for q in queries])

    # interleave across queries for variety, dedupe by id
    seen, pool = set(), []
    for group in zip(*[r for r in results if r] or [[]]):
        for v in group:
            if v["id"] not in seen:
                seen.add(v["id"])
                pool.append(v)
    # append leftovers (groups have unequal lengths)
    for r in results:
        for v in r:
            if v["id"] not in seen:
                seen.add(v["id"])
                pool.append(v)

    _pool_cache[key] = (now, pool)
    return pool, src


# ----------------------------------------------------------------- routes

PAGE_SIZE = 8

@app.get("/api/feed")
async def feed(topic: str = Query(..., min_length=1), page: int = 0):
    pool, src = await build_pool(topic)
    start = page * PAGE_SIZE
    items = pool[start:start + PAGE_SIZE]
    return JSONResponse({
        "topic": topic,
        "page": page,
        "videos": items,
        "has_more": start + PAGE_SIZE < len(pool),
        "total": len(pool),
        "query_source": src,
    })

@app.get("/")
async def index():
    return FileResponse(ROOT / "static" / "index.html")

app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
