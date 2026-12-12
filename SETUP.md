# Okuri — setup on a new machine

Okuri turns care workers' spoken notes into structured care records (介護記録) in a Neo4j graph.
It has three screens (care worker, resident, supervisor), plain-language supervisor questions, and a printable LIFE form (別紙様式2).

```
browser (React, :5180) ──► FastAPI backend (:8012) ──► Neo4j (Docker, :7687)
                                      ├──────────────► LLM (any OpenAI-compatible endpoint)
                                      └──────────────► Whisper speech-to-text (local CPU, faster-whisper)
```

## 1. Prerequisites

| Tool | Version used | Notes |
|---|---|---|
| Docker | 27.x | runs Neo4j |
| Python | 3.12+ | managed by `uv` |
| [uv](https://docs.astral.sh/uv/) | 0.8+ | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| Node.js / npm | Node 20+ (tested 24.5), npm 10+ | frontend |
| A recent browser | Safari, Chrome, Edge, Firefox | voice input records audio in the browser and transcribes it on the backend, so any browser with microphone access works |

You also need access to an **LLM endpoint that speaks the OpenAI `/chat/completions` API with JSON mode** (see section 8).

## 2. Get the code and create `.env`

```bash
git clone <your-repo-url> okuri
cd okuri
cp .env.example .env
```

Edit `.env` and fill in every value:

| Key | What to put |
|---|---|
| `LLM_BASE_URL` | Base URL of the OpenAI-compatible endpoint, up to `/v1` (the app appends `/chat/completions`) |
| `LLM_API_KEY` | Your key for that endpoint |
| `LLM_MODEL` | Model name the endpoint expects |
| `NEO4J_URI` | `bolt://localhost:7687` for the local container |
| `NEO4J_USER` | `neo4j` |
| `NEO4J_PASSWORD` | A password you choose. Use the **same** value in step 3 |
| `FACILITY_TZ` | `Asia/Tokyo` (all "today", meal-time and flag logic uses it) |

`.env` is git-ignored. Never commit it, and never put keys in any other file.

## 3. Start Neo4j (persistent)

```bash
# Use the same password as NEO4J_PASSWORD in .env
docker run -d --name okuri-neo4j --restart unless-stopped \
  -p 7474:7474 -p 7687:7687 \
  -v okuri_neo4j_data:/data \
  -e NEO4J_AUTH="neo4j/<your NEO4J_PASSWORD>" \
  neo4j:5-community
```

- Data lives in the Docker volume `okuri_neo4j_data`. It survives container restarts, reboots and app restarts.
- `NEO4J_AUTH` only applies the first time, on an empty volume. To change the password later, change it in Neo4j itself, then in `.env`.
- Wait about 20 seconds, then open http://localhost:7474 and log in to check it's up.

## 4. Backend

```bash
cd backend
uv sync                                   # creates .venv and installs exact versions from uv.lock
uv run python -m app.seed                 # one-time: fictional demo facility (5 residents, 7 days)
uv run uvicorn app.main:app --host 0.0.0.0 --port 8012 --reload
```

Check: `curl http://localhost:8012/health` should return `{"ok":true,"neo4j":true,...}`.
API docs: http://localhost:8012/docs

**About the seed:**
- `python -m app.seed` only fills an **empty** database. If data exists, it prints a message and changes nothing.
- `python -m app.seed --reset` **deletes everything**, including all notes recorded through the app, and reseeds.
- Seed dates are relative to the day you run it ("3 days of reduced intake" means the last 3 days).

## 5. Frontend

In a second terminal:

```bash
cd frontend
npm ci                                    # exact versions from package-lock.json
npm run dev -- --host 0.0.0.0             # http://localhost:5180
```

The UI calls `/api` on its own origin and Vite proxies it to `http://127.0.0.1:8012` (`frontend/vite.config.ts`). Set `VITE_API_URL` only if the UI is hosted apart from the backend.

## 6. Check it works

1. Open http://localhost:5180. The resident list should load.
2. **Care worker:** pick a resident, type `お昼半分、おかずは全部、お茶でむせた、熱37.4` → **Extract events**. You should get draft events (meal / choking / vital). Confirm to save.
3. **Supervisor:** ask `熱がある人は？`. You should get an answer with source notes.
4. **Supervisor → 「LIFE様式を印刷」:** the form opens. **Print / save as PDF** gives the official 2-page layout.

## 7. Everyday start and stop

```bash
./start.sh      # Docker + Neo4j, backend, frontend (hot reload), Tailscale Serve
./status.sh     # what's up
./stop.sh       # backend, frontend, Tailscale mount; Neo4j keeps running
./stop.sh --all # also stops Neo4j (data is kept)
```

Logs go to `.run/backend.log` and `.run/frontend.log`. To run the pieces by hand instead:

```bash
docker start okuri-neo4j
cd backend  && uv run uvicorn app.main:app --host 127.0.0.1 --port 8012 --reload
cd frontend && npm run dev -- --host 0.0.0.0
```

**Back up the database** (Neo4j Community must be stopped for a dump):

```bash
mkdir -p backups
docker stop okuri-neo4j
docker run --rm -v okuri_neo4j_data:/data -v "$PWD/backups":/backups neo4j:5-community \
  neo4j-admin database dump neo4j --to-path=/backups
docker start okuri-neo4j
```

## 8. LLM requirements

All LLM calls go through `backend/app/llm.py`. Each request sends:

- `response_format: {"type": "json_object"}`. **JSON mode is required.**
- `temperature: 0`
- `chat_template_kwargs: {"enable_thinking": false}`. This turns off reasoning tokens on Qwen models served by vLLM or LiteLLM. Some providers reject unknown fields; if yours returns a 400, delete that one line in `llm.py`.

The prompts were tuned on Qwen3.8-Flash. Other models work, but check the extraction results (section 6, step 2) after switching.

## 8b. Voice input (live speech-to-text)

Voice input is live: text appears in the note about 1 s after each pause while you keep talking. Nothing leaves the machine.

- **Browser** (`frontend/src/voice.ts`): captures the mic with an AudioWorklet, downsamples to 16 kHz 16-bit PCM and streams it over a WebSocket to `/speech/stream?lang=ja|en` (proxied by Vite with `ws: true`, and by Tailscale Serve). Tapping Stop sends `end`; the last phrase is transcribed, then the server replies `done`.
- **Server** (`backend/app/routers/speech.py`): splits the stream into phrases at pauses (700 ms of quiet, adaptive noise floor), checks each with Silero VAD so noise never reaches Whisper, and transcribes phrases in order.
- **Engine** (`backend/app/stt.py`): Whisper `large-v3-turbo` (multilingual, good on Japanese). On Apple Silicon it runs on the GPU with mlx-whisper (about 0.4 s for a 7 s Japanese clip); elsewhere on the CPU with faster-whisper (about 5 s). Override with `STT_ENGINE=mlx|faster-whisper`, `MLX_WHISPER_MODEL`, `WHISPER_MODEL` in `.env`. Avoid `.en` models (English only).
- **First start** downloads the model (~1.6 GB) to `~/.cache/huggingface` and loads it in the background.
- `POST /speech/transcribe?lang=ja|en` (raw audio body) still transcribes a whole recording, for scripts and tests.
- The browser's own speech recognition is not used: it is unreliable on iPhone (it stops after pauses).

## 9. Ports and access from other machines

| Service | Port | Where it's set |
|---|---|---|
| UI (Vite) | 5180 | `frontend/vite.config.ts` (`strictPort`) |
| API | 8012 | the `uvicorn --port` flag |
| Neo4j browser / bolt | 7474 / 7687 | `docker run -p` |

| Tailnet HTTPS | 8443 | `OKURI_TS_PORT` in `start.sh` / `stop.sh` |

- **Same origin:** the browser only ever talks to the UI's origin; `/api/*` is proxied by Vite to the backend, so there is no CORS setup for other hostnames.
- **Tailscale (other devices):** `./start.sh` runs `tailscale serve --bg --https=8443 http://127.0.0.1:5180`, giving `https://<mac>.<tailnet>.ts.net:8443` to devices signed in to your tailnet only (not the public internet). Port 8443 leaves anything already served on the tailnet's port 443 untouched. One-time: install Tailscale on the Mac and the other device with the same account, and enable **HTTPS Certificates** in the Tailscale admin console (DNS settings). The first request after setup can take ~20 s while the certificate is issued.
- **Microphone:** browsers only allow microphone access on `localhost` or HTTPS. The Tailscale URL is HTTPS, so voice works there; a plain `http://<ip>:5180` from another device won't have the mic.

## 10. Troubleshooting

| Symptom | Fix |
|---|---|
| `KeyError: 'LLM_BASE_URL'` on start | `.env` is missing or not at the repo root (the backend reads `../.env`) |
| `/health` shows `"neo4j": false` | `docker start okuri-neo4j`; the password in `.env` must match the one the volume was created with |
| UI shows "Could not load directory" | API not running on 8012 (`./status.sh`, `.run/backend.log`) |
| Record shows "Microphone access is blocked" | Allow the mic for the site (iPhone Safari: **aA** → Website Settings → Microphone); open the app over HTTPS or localhost |
| Record takes long the first time | The Whisper model is still downloading or loading; see `.run/backend.log` |
| Extraction or questions fail with "LLM JSON response failed validation" | Endpoint or model wrong, endpoint lacks JSON mode, or see the `chat_template_kwargs` note in section 8 |
| Seed prints "Database already has … nodes" | Expected: it won't overwrite data. Use `--reset` only if you really want to wipe |
| Port 5180 already in use | Another app has it; stop it, or change the port in `vite.config.ts` and `start.sh` together |
| Tailnet URL shows "Blocked request. This host is not allowed" | Vite's `allowedHosts` in `vite.config.ts` must include `.ts.net` |

## Project map

```
backend/app/
  vocab.py        single registry of event categories, fields, enums, form-field mapping
  prompts.py      LLM prompts (graph context for extraction and supervisor Cypher)
  routers/        notes (extract/confirm), supervisor (Q&A), requests, handovers, core (residents, profile, LIFE preview), forms (LIFE form)
  seed.py         fictional demo data (never wipes without --reset)
frontend/src/     App.tsx (3 role screens), EventEditor, ProfilePanel, LifePreview, FormPrint, i18n (日本語/English)
docs/             CONTRACT.md (data contract), Form.pdf (official 別紙様式2), research PDFs
context.md        current state · decisions.md: why things are the way they are · graph_info.md: plain-language graph guide
```

All residents, staff and records in the seed are fictional. Real resident data needs an on-premise or contracted deployment with proper privacy controls.
