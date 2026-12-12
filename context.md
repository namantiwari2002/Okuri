# Okuri — context

**What:** Voice-to-care-record (介護記録) for nursing homes. Care workers speak notes, residents state needs, supervisors ask questions. One Neo4j graph per facility, resident at the centre. Facts only, never diagnosis or scoring.

**Status (2026-12-12):** Schema v2 built and verified. The data model follows the official forms (LIFE 別紙様式2 + 入院時情報提供書). Spec: `docs/CONTRACT.md`. Plain-language guide: `graph_info.md`. Decisions: `decisions.md`.

## Data model (v2)
- **Profile** (staff-entered, never from voice): CareLevelCert, Assessment (LIFE scores), CarePlan (diet/thickener/mobility/toileting), Diagnosis, Drug, Allergen, Doctor, CareManager, Contact, MedicalProcedure.
- **Daily events** (voice → human-confirmed): 16 closed categories, each mapped to LIFE/F2 fields. Meals use 主食/副食/全体 %, following the PDF (「お昼半分」 → 主食 50%).
- **Links created by code:** MAPS_TO FormField, UNDER_PLAN CarePlan, OF_TYPE vocab, OF_DRUG, Choking DURING Meal.
- **Flags** (code rules): reduced staple intake, temp ≥ 37.5, SpO2 < 93, daily fluid < 1000 ml (completed days only).

## System flow
1. **Care worker** picks resident → speaks/types → `POST /notes/extract` (one LLM call with graph context + care vocabulary + note time + resident plan; returns `normalized_text` and typed drafts; backend validates enums, fills meal_slot, resolves times) → edits cards (schema-driven from `GET /schema/categories`) → `POST /notes/{id}/confirm` → events + links saved.
2. **Resident** taps a button (incl. 具合が悪い) or speaks → `POST /requests` → worker queue → `PATCH /requests/{id}` → resident sees status.
3. **Supervisor** sees flags, full profile and LIFE preview (`/residents/{id}/profile`, `/life-preview`) → asks a question → one LLM call with the graph schema (`GRAPH_CONTEXT`/`QUERY_SYSTEM` in prompts.py) interprets it and writes Cypher → validated read-only, run in a read transaction → factual answer + sources. Fallback: LLM picks a fixed template. Handover: LLM groups events (notable facts first, no evaluative words), and all open requests are added in code.

## Layout
- `backend/app/vocab.py`: the single category/field/enum registry (drives validation, prompt, API schema, form mapping)
- `backend/` FastAPI + Neo4j + OpenAI-compatible LLM; `app/seed.py` gives deterministic fictional data
- `frontend/src/` App.tsx, EventEditor.tsx, ProfilePanel.tsx, LifePreview.tsx, i18n.tsx (ja/en dictionaries, ~230 keys)
- `.env` secrets, not committed

## Run
- Neo4j: `docker start okuri-neo4j` (http://localhost:7474, user `neo4j`, password = `NEO4J_PASSWORD` in your `.env`)
- API: `cd backend && uv run uvicorn app.main:app --host 0.0.0.0 --port 8012 --reload` (8000/8010 belong to other apps)
- Data persists in Docker volume `okuri_neo4j_data` (survives container/API restarts).
- Seed: `cd backend && uv run python -m app.seed` only fills an EMPTY database; it does nothing if data exists. `--reset` wipes ALL data (incl. recorded notes) and reseeds.
- UI: `cd frontend && npm run dev -- --host 0.0.0.0` → http://localhost:5180

## Verified (v2)
- Extraction: お昼半分 → 主食 50%; おかずは全部 → 副食 100%; お茶でむせた → choking liquid; 熱37.4 → temp; 14時の薬を拒否 said at 11:48 → refused yesterday 14:00; トイレまで歩行器で → mobility + excretion (type unspecified).
- Graph: all relationship types from the contract present; shared Doctor/Drug/Diagnosis nodes.
- Flags: 田中花子 reduced intake (3 days), 鈴木由紀 temp, 小林恵美 low fluid; missing-day resident not flagged.
- Supervisor questions, request flow incl. feeling_unwell, handover (~30 s) all work. UI renders without errors (Playwright).

## Language
- 日本語 | English toggle in the top bar (persisted). UI, schema labels, flags and result tables follow it; the handover, supervisor answers and LIFE preview are generated in the chosen language (`lang` param). Recorded words are never translated.

## Forms
- Supervisor → 「LIFE様式を印刷」: pre-filled 別紙様式2 draft (`GET /residents/{id}/forms/life?assessed_on&days&lang`, `frontend/src/FormPrint.tsx`), browser print → A4/PDF. Screen shows sources/evidence; the print is a clean copy of the official layout (`docs/Form.pdf`), always Japanese. Staff-judgment fields are filled on screen before printing (not saved).

## Next
- Save confirmed forms (FormSubmission node citing events); Form 2 (入院時情報提供書) print; LIFE CSV export.
- Profile/assessment edit screens; correction flow (SUPERSEDES) in UI.
- Real-browser mic test; swap LLM to Nebius; server-side STT.
- Out of scope: FAX flow (decision 39).
