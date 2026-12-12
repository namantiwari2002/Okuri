# Okuri — setup on a new machine

Okuri turns care workers' spoken notes into structured care records (介護記録) in a Neo4j graph.
It has three screens (care worker, resident, supervisor), live voice dictation, plain-language supervisor questions, and a printable LIFE form (別紙様式2).

```
browser (React, :5180) ──► Vite dev server ──/api──► FastAPI backend (:8012) ──► Neo4j (Docker, :7687)
   │  (same origin; /api and the                         ├──────────────────► LLM (any OpenAI-compatible endpoint, e.g. Nebius)
   │   voice WebSocket are proxied)                      └──────────────────► Whisper speech-to-text (on this machine)
   └── other devices: Tailscale Serve, https://<mac>.<tailnet>.ts.net:8443 ──► :5180
```

## 1. Prerequisites

| Tool | Version used | Notes |
|---|---|---|
| Docker | 27+ (tested 29.7) | runs Neo4j |
| Python | 3.12+ | managed by `uv` |
| [uv](https://docs.astral.sh/uv/) | 0.8+ | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| Node.js / npm | Node 20+ (tested 26.5), npm 10+ | frontend |
| A recent browser | Safari (incl. iPhone), Chrome, Edge, Firefox | voice is transcribed on the backend, so any browser with microphone access works |
| [Tailscale](https://tailscale.com/download) | optional | only for opening the app on a phone or another computer (section 10) |

- **Apple Silicon Mac recommended.** Voice transcription runs on its GPU (about 0.4 s per phrase). Other machines fall back to the CPU (about 5 s per 7 s of speech), which works but is not live.
- **Disk:** about 1.5 GB for Python packages (PyTorch comes in with mlx-whisper) plus 1.6 GB for the Whisper model.
- **LLM:** an endpoint that speaks the OpenAI `/chat/completions` API with JSON mode (section 8).

## 2. Get the code and create `.env`

```bash
git clone <your-repo-url> okuri
cd okuri
cp .env.example .env
chmod 600 .env
```

Edit `.env` and fill in every value:

| Key | What to put |
|---|---|
| `LLM_BASE_URL` | Base URL of the OpenAI-compatible endpoint, up to `/v1` (the app appends `/chat/completions`). Nebius Token Factory: `https://api.tokenfactory.us-north1.nebius.com/v1` |
| `LLM_API_KEY` | Your key for that endpoint |
| `LLM_MODEL` | Model name the endpoint expects, e.g. `zai-org/GLM-5.4` on Nebius |
| `NEO4J_URI` | `bolt://localhost:7687` for the local container |
| `NEO4J_USER` | `neo4j` |
| `NEO4J_PASSWORD` | A password you choose (e.g. `openssl rand -hex 16`). Use the **same** value in step 3 |
| `FACILITY_TZ` | `Asia/Tokyo` (all "today", meal-time and flag logic uses it) |

Optional speech-to-text settings (section 9): `STT_ENGINE`, `MLX_WHISPER_MODEL`, `WHISPER_MODEL`.

`.env` is git-ignored. Never commit it, and never put keys in any other file. The backend reads `.env` only at startup: restart it after changing a value.

## 3. Start Neo4j (persistent, one time)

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

## 4. Install and seed (one time)

```bash
cd backend
uv sync                                   # creates .venv and installs exact versions from uv.lock
uv run python -m app.seed                 # fictional demo facility (5 residents, 7 days)
cd ../frontend
npm ci                                    # exact versions from package-lock.json
cd ..
```

**About the seed:**
- `python -m app.seed` only fills an **empty** database. If data exists, it prints a message and changes nothing.
- `python -m app.seed --reset` **deletes everything**, including all notes recorded through the app, and reseeds.
- Seed dates are relative to the day you run it ("3 days of reduced intake" means the last 3 days).

## 5. Start the app

```bash
./start.sh
```

It starts Docker Desktop if needed, Neo4j, the backend (:8012) and the frontend (:5180), both with hot reload, and, if Tailscale is running, mounts the app on your tailnet. It prints the addresses:

- This machine: http://localhost:5180
- Tailnet: `https://<mac>.<tailnet>.ts.net:8443`

The first start downloads the Whisper model (~1.6 GB) in the background; voice input waits for it.

## 6. Check it works

1. Open http://localhost:5180. The resident list should load.
2. **Care worker:** pick a resident, type `お昼半分、おかずは全部、お茶でむせた、熱37.4` → **Extract events**. You should get draft events (meal / choking / vital). Confirm to save.
3. **Voice:** tap **録音する**, allow the microphone, say a sentence, pause. The text appears in the note about a second after the pause. Tap **録音を停止** to finish.
4. **Supervisor:** ask `熱がある人は？`. You should get an answer with source notes.
5. **Supervisor → 「LIFE様式を印刷」:** the form opens. **Print / save as PDF** gives the official 2-page layout.

From the command line: `./status.sh` should show every line `[up]`, and `curl http://localhost:5180/api/health` should return `{"ok":true,"neo4j":true,...}`. API docs: http://localhost:8012/docs

## 7. Everyday start and stop

```bash
./start.sh      # Docker + Neo4j, backend, frontend (hot reload), Tailscale Serve
./status.sh     # what's up, including the tailnet URL
./stop.sh       # backend, frontend, Tailscale mount; Neo4j keeps running
./stop.sh --all # also stops Neo4j (data is kept)
```

`start.sh` is safe to run again: it skips what is already running. Logs go to `.run/backend.log` and `.run/frontend.log`. To run the pieces by hand instead:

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

The prompts were tuned on Qwen3.8-Flash. **Nebius Token Factory with `zai-org/GLM-5.4`** is tested and works as-is (extraction ~3 s, supervisor questions ~5 s). After switching models, check the extraction results (section 6, step 2).

## 9. Voice input (live speech-to-text)

Voice input is live: text appears in the note about 1 s after each pause while you keep talking. Audio never leaves the machine.

- **Browser** (`frontend/src/voice.ts`): captures the mic with an AudioWorklet, downsamples to 16 kHz 16-bit PCM and streams it over a WebSocket to `/api/speech/stream?lang=ja|en` (Vite proxies it with `ws: true`; Tailscale Serve passes WebSockets through). Tapping Stop sends `end`; the last phrase is transcribed, then the server replies `done`. Recording stops by itself after 5 minutes.
- **Server** (`backend/app/routers/speech.py`): splits the stream into phrases at pauses (700 ms of quiet, adaptive noise floor), checks each with Silero VAD so noise never reaches Whisper, and transcribes phrases in order.
- **Engine** (`backend/app/stt.py`): Whisper `large-v3-turbo` (multilingual, good on Japanese), with a short care-vocabulary prompt.
  - Apple Silicon: GPU via mlx-whisper, about 0.4 s for a 7 s Japanese clip.
  - Elsewhere: CPU via faster-whisper, about 5 s for the same clip.
  - Override in `.env`: `STT_ENGINE=mlx|faster-whisper`, `MLX_WHISPER_MODEL`, `WHISPER_MODEL`. Avoid `.en` models (English only) and small multilingual ones (weak on Japanese).
- **Language** follows the speech-language selector next to the Record button (日本語 / English).
- **First start** downloads the model (~1.6 GB) to `~/.cache/huggingface` and loads it in the background.
- `POST /api/speech/transcribe?lang=ja|en` (raw audio body: mp4, webm, wav…) transcribes a whole recording, for scripts and tests.
- The browser's own speech recognition (Web Speech API) is not used: it is unreliable on iPhone (it stops after pauses).

## 10. Ports and access from other machines

| Service | Port | Where it's set |
|---|---|---|
| UI (Vite) | 5180 | `frontend/vite.config.ts` (`strictPort`) |
| API | 8012 (localhost only) | `start.sh` (`uvicorn --port`) |
| Neo4j browser / bolt | 7474 / 7687 | `docker run -p` |
| Tailnet HTTPS | 8443 | `OKURI_TS_PORT` in `start.sh` / `stop.sh` / `status.sh` |

- **Same origin:** the browser only ever talks to the UI's origin. `/api/*` (HTTP and the voice WebSocket) is proxied by Vite to the backend, so no CORS setup is needed for other hostnames. Set `VITE_API_URL` only if the UI is hosted apart from the backend.
- **Tailscale (phone or another computer):**
  1. Install Tailscale on the Mac (`brew install --cask tailscale-app`) and on the other device, signed in to the same account.
  2. In the [Tailscale admin console](https://login.tailscale.com/admin/dns) → DNS, enable **HTTPS Certificates**.
  3. Run `./start.sh`. It runs `tailscale serve --bg --https=8443 http://127.0.0.1:5180` and prints `https://<mac>.<tailnet>.ts.net:8443`. Only devices on your tailnet can reach it, not the public internet.
  - Port 8443 leaves anything already served on the tailnet's port 443 (another app) untouched.
  - The first request after setup can take ~20 s while the certificate is issued.
  - The other device must have Tailscale switched on.
- **Microphone:** browsers only allow microphone access on `localhost` or HTTPS. The Tailscale URL is HTTPS, so voice works there; a plain `http://<ip>:5180` from another device won't have the mic.

## 11. Troubleshooting

| Symptom | Fix |
|---|---|
| `KeyError: 'LLM_BASE_URL'` on start | `.env` is missing or not at the repo root (the backend reads `../.env`) |
| `/health` shows `"neo4j": false` | `docker start okuri-neo4j`; the password in `.env` must match the one the volume was created with |
| UI shows "Could not load directory" | API not running on 8012 (`./status.sh`, `.run/backend.log`) |
| Extraction or questions fail with "LLM JSON response failed validation" | Endpoint, key or model wrong, endpoint lacks JSON mode, or see the `chat_template_kwargs` note in section 8. Changed `.env`? Restart the backend |
| Record shows "Microphone access is blocked" | Allow the mic for the site (iPhone Safari: **aA** → Website Settings → Microphone); open the app over HTTPS or localhost |
| Record shows "connection failed" / "connection closed" | Backend down or restarting (`./status.sh`); after editing `vite.config.ts`, the voice WebSocket needs `ws: true` on the `/api` proxy |
| Record shows "No speech was heard" | Mic too quiet or muted; speak closer, check the right input device is selected |
| First recording is slow | The Whisper model is still downloading or loading; see `.run/backend.log` |
| Tailnet URL times out | Tailscale off on the Mac or the phone (`tailscale status`); first request can take ~20 s for the certificate; `./start.sh` re-applies the mount |
| Tailnet URL shows "Blocked request. This host is not allowed" | Vite's `allowedHosts` in `vite.config.ts` must include `.ts.net` |
| Seed prints "Database already has … nodes" | Expected: it won't overwrite data. Use `--reset` only if you really want to wipe |
| Port 5180 already in use | Another app has it; stop it, or change the port in `vite.config.ts` and `start.sh` together |

## Project map

```
start.sh · stop.sh · status.sh   run everything (section 7); logs and pids in .run/
backend/app/
  vocab.py        single registry of event categories, fields, enums, form-field mapping
  prompts.py      LLM prompts (graph context for extraction and supervisor Cypher)
  llm.py          OpenAI-compatible JSON chat client
  stt.py          Whisper speech-to-text (mlx-whisper on Apple Silicon, faster-whisper elsewhere)
  routers/        notes (extract/confirm), supervisor (Q&A), requests, handovers, core (residents, profile, LIFE preview), forms (LIFE form), speech (live voice WebSocket, upload)
  seed.py         fictional demo data (never wipes without --reset)
frontend/src/     App.tsx (3 role screens), voice.ts (live dictation), EventEditor, ProfilePanel, LifePreview, FormPrint, i18n (日本語/English)
docs/             CONTRACT.md (data contract), Form.pdf (official 別紙様式2), research PDFs
context.md        current state · decisions.md: why things are the way they are · graph_info.md: plain-language graph guide
```

All residents, staff and records in the seed are fictional. Real resident data needs an on-premise or contracted deployment with proper privacy controls.
