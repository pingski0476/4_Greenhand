# Greenhand 🌱

**Making Farming Accessible to Everyone**

Greenhand is a web application designed to help beginners grow plants with confidence. It combines AI-powered gardening guidance, plant tracking, and a community platform into one accessible space.

## Features

* 🤖 **AI Gardening Tutor**: get personalized answers to plant-care questions. It runs locally on open models and is grounded in Greenhand's plant-care guides (see [README_AI.md](README_AI.md)).
* 🌿 **Plant Database**: explore plant information, care guides, and suitability for your climate.
* 📸 **My Garden**: track plant growth through photos, notes, and lifecycle timelines.
* 📅 **Care Calendar**: record watering, germination, and other important events with reminders.
* 💬 **Community Posts**: share gardening experiences, ask questions, and learn from other growers.

## Setup

Requirements: **Python 3.12+**, about **8 GB free RAM** for the AI tutor, and about **7 GB of disk** for the model weights. The weights are downloaded once, outside the repo. Tested on macOS (Apple M4, MPS) with the versions pinned in `requirements.txt`. CUDA GPUs and CPU-only machines also work; CPU-only is slower.

```bash
git clone https://github.com/lexxieliu/4_Greenhand.git
cd 4_Greenhand

# 1. Create an environment (venv or conda) and install dependencies
python3.12 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. System libraries for the PostGIS database backend (macOS; on Linux: apt install gdal-bin libgeos-dev)
brew install gdal geos

# 3. Settings: copy the example env file, set SECRET_KEY to any long random string and
#    DATABASE_URL to the team's Supabase connection string
cp .env.example .env

# 4. Database: apply migrations, then load the plant catalog (50 plants) and the demo garden
python manage.py migrate
python manage.py seed_plants
python manage.py seed_demo_garden
```

`seed_plants` is safe to run again (it updates plants by slug). `seed_demo_garden` replaces the demo account's garden, so only run it when you want to reset the demo. Plant data can be edited in Django admin at `/admin/` (create an account with `python manage.py createsuperuser`). `python manage.py import_perenual` optionally links plants to Perenual species when `PERENUAL_API_KEY` is set.

## Run the server

```bash
python manage.py runserver
```

Open <http://127.0.0.1:8000/>. `manage.py` uses `greenhand.settings.development` by default, with DEBUG on and the database from `DATABASE_URL`.

The plant catalog and My Garden are stored in the database. Until login is wired up, every visitor acts as the demo account *Maya (balcony_maya, Chicago, zone 5b)*. Weather, community posts and notifications still come from mock data (`greenhand/mock_data.py`), and the app's "today" is fixed to Oct 13, 2026 (`greenhand/clock.py`) so the garden lines up with the mock forecast.

## Use the AI feature

The AI Gardening Tutor is reachable from three places in the UI:

| Where | URL | What it does |
|---|---|---|
| **AI Tutor page** (sidebar → *Learn* → *AI Tutor*, or *Tutor* in the mobile bar) | `/tutor/` | Full form: question, optional plant scope, the answer with steps, the cited guides with similarity scores, safety warnings, and recent questions |
| **Dashboard chat** ("This week in your garden" card) | `/garden/` | Quick questions about the whole garden; the plant is detected from the question |
| **My Garden → a plant → "Ask about this plant"** | `/garden/my-garden/` | Drawer chat scoped to that plant (its stage, logs and problems) |

There is also a JSON endpoint, `POST /tutor/api/ask/`, with body `{"question": "...", "plant": "<garden id or empty>"}`.

Questions to try: *"Why are the lower leaves on my basil turning yellow?"*, *"How do I protect my tomato plant from the frost this week?"*, or, scoped to Butterhead Lettuce, *"Should I water today?"*.

## AI tutor service (separate from the web app)

The web app loads no model. The LLM and the embedding model run in their own service that speaks the OpenAI-compatible API, so the app container stays small and the model can sit on a GPU or large-RAM machine. Set these in `.env` (or the host's app settings):

| Setting | Meaning |
|---|---|
| `LLM_BASE_URL` | Service URL **including `/v1`**, e.g. `http://10.0.1.4:8001/v1` |
| `LLM_API_KEY` | Bearer key the service requires (empty for none) |
| `LLM_MODEL_ID` | Chat model name on the service, e.g. `Qwen/Qwen2.5-3B-Instruct` |
| `EMBEDDING_MODEL_ID` | Embedding model name on the service (default `all-MiniLM-L6-v2`; keep it, because `MIN_SCORE` in `tutor/knowledge.py` was tuned on it) |

* **Local dev:** `ollama pull qwen2.5:3b-instruct`, `ollama pull all-minilm`, then keep the defaults in `.env.example`.
* **Production (e.g. Azure VM):** run `vllm/vllm-openai --model Qwen/Qwen2.5-3B-Instruct --api-key $KEY --enable-prefix-caching` (chat) and an embedding server such as vLLM `--task embed` or Hugging Face TEI for `all-MiniLM-L6-v2`. If both share one `LLM_BASE_URL`, put them behind one reverse proxy. Do not expose the service publicly: use a VNet or firewall so only the web app can reach it.
* Check the connection with `python manage.py warmup_model`.
* If the service is down, the tutor shows "unavailable" and answers without notes when only embeddings fail; nothing crashes.
* Photo diagnosis still uses the Claude API (`ANTHROPIC_API_KEY`).
* `evaluate_retrieval` compares retrievers locally and needs `pip install -r requirements-eval.txt`.

## Tests and evaluation

```bash
python manage.py test --settings=greenhand.settings.test   # all tests on in-memory SQLite (no Supabase, no model weights)
python manage.py evaluate_tutor --label me    # runs the real models on 11 test cases -> docs/ai_eval/results_me.md
python manage.py evaluate_retrieval           # TF-IDF vs. embedding retrievers -> docs/ai_eval/retrieval.md
```

## Project structure

```
greenhand/            settings (base / development / production), urls, mock data, context processors
garden/ plants/ weather/ community/ post/ userprofile/   the app's Django apps
tutor/                AI Gardening Tutor (where AI enters the app)
  views.py            /tutor/ page + /tutor/api/ask/ JSON endpoint (thin views)
  services.py         ask_tutor(): guardrails -> context -> retrieval -> LLM -> validation -> log
  guardrails.py       input checks, rate limit, JSON/schema validation, safety warning
  context.py          the user's garden + weather context for the prompt
  knowledge.py        knowledge-base chunking, embeddings and semantic search
  knowledge_base/     curated plant-care guides (Markdown) the tutor retrieves from
  prompts.py          system prompt and worked examples
  llm.py              local Hugging Face model loading + generation (prefix cache, timeout)
  eval/               test cases and labeled retrieval queries
  management/commands/ warmup_model, evaluate_tutor, evaluate_retrieval
templates/ static/    UI (Tailwind); static/js/tutor_client.js connects the chat widgets to the tutor
docs/ai_eval/         evaluation reports (before / after the improvement, retrieval comparison)
```

## Team

Greenhand, Team 4. All team members are equal contributors.
