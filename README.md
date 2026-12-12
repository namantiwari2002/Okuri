# Okuri（送り）

**Voice-to-care-record for Japanese nursing homes.** Care workers speak a short note instead of writing records. Okuri turns it into structured care events that a person checks and confirms, then stores them in a Neo4j graph with each resident at the centre.

The name comes from 申し送り (shift handover) and 送る (to send).

> **Ground rule:** Okuri records facts. It never diagnoses or scores. Every AI output is a draft until a human confirms it.

## What it does

| Screen | What happens |
|---|---|
| **Care worker (介護職員)** | Speak or type a note (「お昼半分、お茶でむせた、熱37.4」). The AI drafts events (meal staple 50%, choking on liquid, temperature 37.4 °C). The worker edits and confirms. Also shows the resident's timeline, profile, open requests and an AI shift handover. |
| **Resident (利用者)** | Big buttons or voice for requests (water, toilet, 具合が悪い…). Staff move each request through submitted → acknowledged → in progress → completed. |
| **Supervisor (管理者)** | Automatic flags (low intake 3 days running, temperature ≥ 37.5, SpO₂ < 93, low daily fluid). Plain-language questions answered from the graph, with the source notes. Full care profile. **Printable LIFE form (別紙様式2)** pre-filled from the daily records. |

**How it works:**
- **Data model:** follows the official forms (LIFE 別紙様式2 and 入院時情報提供書). 16 closed event categories, every field a number with a unit or one value from a fixed list.
- **Extraction:** a single LLM call that gets the graph context and a Japanese care vocabulary, and corrects common speech-recognition mistakes.
- **Supervisor questions:** the LLM writes Cypher, which runs only after a read-only check, inside a read-only transaction. If that fails, a set of vetted fixed queries is used instead.
- **Forms:** values come from the profile or the daily records. Scores and judgments are always left for staff. The printout copies the official layout.
- **Language:** the UI switches between 日本語 and English. Recorded words are never machine-translated.

## Tech stack

- **Backend:** Python 3.12, FastAPI, Neo4j 5 (Docker), any OpenAI-compatible LLM with JSON mode
- **Frontend:** React 19 + TypeScript + Vite, browser Web Speech API for voice

## Quick start

Prerequisites: Docker, [uv](https://docs.astral.sh/uv/), Node 20+, Chrome or Edge (for voice).

```bash
# 1. Configure: fill in your LLM endpoint/key and choose a Neo4j password
cp .env.example .env

# 2. Neo4j (persistent volume). Use the same password as NEO4J_PASSWORD in .env
docker run -d --name okuri-neo4j --restart unless-stopped \
  -p 7474:7474 -p 7687:7687 -v okuri_neo4j_data:/data \
  -e NEO4J_AUTH="neo4j/<your NEO4J_PASSWORD>" neo4j:5-community

# 3. Backend → http://localhost:8012
cd backend
uv sync
uv run python -m app.seed          # fictional demo data; only runs on an empty database
uv run uvicorn app.main:app --host 0.0.0.0 --port 8012 --reload

# 4. Frontend (new terminal) → http://localhost:5180
cd frontend
npm ci
npm run dev -- --host 0.0.0.0
```

Open http://localhost:5180 and switch between the three roles in the top bar.

See **[SETUP.md](SETUP.md)** for the full guide: environment variables, LLM requirements, backups, ports/CORS and troubleshooting.

## Project layout

```
backend/app/     FastAPI app: vocab.py (category/field registry), prompts.py, routers/, seed.py
frontend/src/    React screens, event editor, profile, LIFE preview, printable form, i18n
docs/            CONTRACT.md (data contract), Form.pdf (official 別紙様式2), research notes
context.md       current state  ·  decisions.md: design decisions  ·  graph_info.md: graph guide
```

## Notes

- All residents, staff and records in the seed data are **fictional**. Real resident data needs an on-premise or contracted deployment with proper privacy controls.
- Never commit `.env`. API keys live only there.
