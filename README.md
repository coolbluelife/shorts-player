# ⚡ Shorts Player

A TikTok/Reels-style **vertical short-video feed** for any topic you type.
Type a topic → an LLM expands it into 5 diverse search queries → real YouTube
Shorts stream in an endless swipe-up feed.

![player](https://img.shields.io/badge/stack-FastAPI%20%2B%20yt--dlp%20%2B%20vanilla%20JS-blue)

## Features

- 🔍 **Topic → feed**: type anything ("street food", "F1 racing", "sneaker collecting")
- 📱 **Shorts-style player**: vertical 9:16, snap-scroll, swipe up / scroll / ↓ / spacebar for next
- ♾️ **Infinite feed** with automatic pagination and prefetch
- 🧠 **Efficient LLM usage**:
  - exactly **one** small LLM call per *new* topic (expands it into 5 diverse queries)
  - cached to disk forever — repeat topics cost **0 tokens**
  - `max_tokens=200`, cheap models (llama-3.1-8b / gpt-4o-mini)
  - **works with no API key at all** via a zero-token heuristic fallback
- 🪶 **Light player**: only 3 YouTube iframes alive at any time (current ± 1)

## Quick start

```bash
git clone https://github.com/coolbluelife/shorts-player.git
cd shorts-player
```

**Windows** — double-click `run.bat` (or run it in a terminal).

**macOS / Linux / git-bash:**

```bash
bash run.sh
```

First run creates a virtualenv and installs dependencies automatically; after
that it just starts the server. Your browser opens at **http://127.0.0.1:8777**.

### Manual setup (if you prefer)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn server:app --port 8777
```

Requires **Python 3.10+**.

## Deploy to the cloud (access from any phone)

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/coolbluelife/shorts-player)

This repo includes a `render.yaml` blueprint — one click deploys it on
[Render](https://render.com)'s free tier and gives you a permanent public URL
(e.g. `https://shorts-player.onrender.com`) usable from any mobile browser.

Notes on the free tier:
- The service **sleeps after 15 min idle**; the first request after that takes
  ~30–60 s to wake up. Subsequent loads are fast.
- Videos play via YouTube's official iframe embeds, so playback is **not**
  proxied through the server — it stays fast even on the free tier.

## Optional: enable the LLM query expander

Without a key the app uses a built-in heuristic expander (works fine).
For smarter topical diversity, set **one** of these environment variables
before launching:

| Variable | Provider | Default model |
|---|---|---|
| `GROQ_API_KEY` | Groq (free tier) | `llama-3.1-8b-instant` |
| `OPENROUTER_API_KEY` | OpenRouter | `meta-llama/llama-3.1-8b-instruct` |
| `OPENAI_API_KEY` | OpenAI | `gpt-4o-mini` |

Override the model with `LLM_MODEL=<model-name>`. Example (Windows cmd):

```bat
set GROQ_API_KEY=gsk_.....
run.bat
```

## How it works

```
topic ──► LLM (1 cheap call, disk-cached) ──► 5 diverse search queries
                                                    │
                              yt-dlp flat search (5 queries in parallel)
                                                    │
                       interleave + dedupe ──► video pool (30-min cache)
                                                    │
                 /api/feed?topic=X&page=N ──► snap-scroll frontend
                                              (YouTube IFrame API, lazy 3-player window)
```

| File | Role |
|---|---|
| `server.py` | FastAPI backend: LLM topic expansion, yt-dlp search, caching, feed API |
| `static/index.html` | Frontend: topic screen + vertical snap-scroll player |
| `run.bat` / `run.sh` | One-click setup + launch |

## Controls

| Action | Input |
|---|---|
| Next / previous video | swipe, scroll, `↓`/`↑`, spacebar |
| Back to topic picker | `Esc` or "← Topic" button |

## Notes

- Videos play through the official YouTube IFrame embed (no downloading).
- `topic_cache.json` (LLM query cache) is created at runtime and git-ignored.
- Video search results are cached in memory for 30 minutes per topic.
