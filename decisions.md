# Decisions log

| # | Date | Decision | Why |
|---|---|---|---|
| 1 | 2026-12-12 | Product = Okuri: 3 role UIs (care worker, resident, supervisor) on one shared resident graph | One care history; roles are views, not separate apps |
| 2 | 2026-12-12 | No medical judgment; LLM output is a draft until a human confirms | Safety + trust; core ground rule |
| 3 | 2026-12-12 | No stored "health status"; fixed 10 event categories mirroring 介護記録 (食事, 水分, バイタル, 排泄, 睡眠, 入浴, 活動, 様子・症状, 服薬, その他) | Queryable, familiar to staff, no LLM-invented categories |
| 4 | 2026-12-12 | Store measurements not conclusions (37.9°C, not "fever") ; thresholds live in code | Keeps judgments out of data |
| 5 | 2026-12-12 | Observations link to shared `ObservationType` nodes; values are properties | Cross-resident graph queries ("who coughed this week") |
| 6 | 2026-12-12 | Supervisor Q&A = LLM picks intent → fixed read-only Cypher templates (not free LLM Cypher) | Reliable, safe, evidence-backed |
| 7 | 2026-12-12 | LLM for now: Qwen3.8-Flash via OpenAI-compatible LiteLLM endpoint; swap to Nebius via .env | Available now; provider-agnostic client |
| 8 | 2026-12-12 | LLM calls use JSON mode + `enable_thinking: false`, temp 0 | Tested: clean JSON, no reasoning tokens, faster |
| 9 | 2026-12-12 | Neo4j 5 community in Docker (`okuri-neo4j`, ports 7474/7687) | Local, zero setup |
| 10 | 2026-12-12 | Stack: FastAPI (uv) backend :8010, Vite+React+TS frontend :5180 | 8000/5173 already taken on this machine |
| 11 | 2026-12-12 | Speech-to-text v1 = browser Web Speech API (ja-JP) + editable transcript; server STT later | No extra API dependency for MVP |
| 12 | 2026-12-12 | Resident is selected before recording (no AI identity guessing) | Avoids wrong-resident records |
| 13 | 2026-12-12 | FAX flow deferred until core 3 roles work | Scope control |
| 14 | 2026-12-12 | API port 8012 (8010 occupied by unrelated app) | Avoid touching other services |
| 15 | 2026-12-12 | Resident names stored as kanji + kana + romaji (`name_en`); lookups space/case-insensitive across all three | Supervisors type names in any script |
| 16 | 2026-12-12 | Supervisor answers: no internal ids in text, sources shown separately; status meanings fixed in prompt (acknowledged = still open) | LLM mislabelled 確認済み as 対応済み |
| 17 | 2026-12-12 | Handover open-requests section built in code, includes all open requests regardless of age | Carry-over must never be dropped by LLM or time window |
| 18 | 2026-12-12 | Seed uses realistic times (breakfast 8, lunch 12, dinner 18) and never future timestamps | Today's events were landing after "now" |
| 19 | 2026-12-12 | Selected resident is shared app-wide (lifted to App), not per tab; resident page shows「〇〇 さん · 号室」 | Selection reset on tab switch and the resident page never showed whose screen it was |
| 20 | 2026-12-12 | Project folder renamed to `/home/mac/naman/okuri`; servers restarted from there | User renamed the repo |
| 21 | 2026-12-12 | Schema v2 follows official forms: LIFE 別紙様式2 (Form 1) + 入院時情報提供書 (Form 2); every field has a closed enum/unit | Data must later fill official forms without retyping; no ambiguous fields |
| 22 | 2026-12-12 | Two layers: **profile** (care level, assessment, care plan, diagnoses, drugs, doctor, contacts; entered by staff) vs **daily events** (voice). Voice never writes profile | Profile is official/slow-changing; daily notes are evidence |
| 23 | 2026-12-12 | 16 daily event categories (meal, fluid, choking, vital, excretion, mobility, bathing, hygiene, dressing, medication, sleep, behavior, condition, incident, activity, other) replace the 10 v1 categories | Each maps to a LIFE/F2 field or the facility daily record |
| 24 | 2026-12-12 | Meal intake split into overall / staple (主食) / side (副食) %. Follows the PDF: an unqualified amount ("お昼半分") → **staple %**; overall only if "全体" is said; 完食 → staple 100 + side 100. Reduced intake = staple < 50 (overall used only if staple is missing) | User chose the form PDF mapping; staple is what LIFE tracks most closely |
| 25 | 2026-12-12 | Okuri never assigns Barthel/ADL scores, independence levels or risk; it only stores `assistance_level` when the speaker says it, and shows evidence in a LIFE preview | Scoring is a staff judgment |
| 26 | 2026-12-12 | Graph links created by code: Event→FormField (MAPS_TO), →ConditionType/CareIssueType (OF_TYPE), →CarePlan (UNDER_PLAN), →Drug (OF_DRUG), Choking→Meal (DURING) | Connects daily facts to forms, plans and shared entities |
| 27 | 2026-12-12 | Category registry defined once in backend; frontend renders editors from `GET /schema/categories` | One source of truth; no drift between UI and DB |
| 28 | 2026-12-12 | Refusal = outcome `declined` on that event, never `care_resistance`; "眠れなかった" = sleep quality, not insomnia behavior | Removes overlapping categories |
| 29 | 2026-12-12 | Reported times are never in the future: a clock time later than now → previous day; a later period (お昼 said at 11:50) → capped at note time | 「14時の薬を拒否」 said at 11:48 was saved as a future event |
| 30 | 2026-12-12 | Excretion type gets `unspecified`; urine/stool only when said | The few-shot example invented "urine" for 「トイレまで」 |
| 31 | 2026-12-12 | Flags: one per rule listing all days/events; today's fluid total isn't judged until the day ends | 3 duplicate chips; a partial day would falsely flag |
| 32 | 2026-12-12 | Seed note text = the actual spoken words (concatenated evidence quotes), and the values match the words | Placeholder text and mismatched numbers broke the evidence trail |
| 33 | 2026-12-12 | Handover summary: Japanese, notable facts first, no evaluative words (安定/順調/stable) | The LLM wrote 「全員が摂取」, hiding a 40% staple intake |
| 34 | 2026-12-12 | UI language switch 日本語/English (i18n dictionaries, persisted); generated text (handover, answers, LIFE preview) follows a `lang` param | Bilingual teams/judges; one language at a time is easier to read than dual labels |
| 35 | 2026-12-12 | Recorded content (notes, quotes, requests, names) is never machine-translated; English answers use stored romaji names | Records are evidence; translation could change their meaning |
| 36 | 2026-12-12 | Seed never wipes by default: it only seeds an empty DB; wiping requires `--reset` | Re-running the seed deleted every recorded note (`DETACH DELETE` on each run) |
| 37 | 2026-12-12 | Supervisor Q&A (revises #6): ONE LLM call gets a schema context built from vocab.py and returns its interpretation plus Cypher (a 2nd call only repairs a failed query); it runs only after a read-only validator, in a read transaction with a 10 s timeout and row cap. If generation fails or finds nothing, the fixed templates run as fallback | Fixed intents missed phrasing: "fever" only searched reported fever, not temperatures >= 37.5 |
| 38 | 2026-12-12 | Extraction stays ONE LLM call but gets graph context (how each category is stored, built from vocab.py), a care vocabulary by meaning (ご飯/お粥/パン = staple, 残した = remainder, ほとんど食べなかった = little), STT-mishearing fixes, note time and the resident's plan/drugs (context only). It returns `normalized_text` (stored on SourceNote; the original stays the record). Drafts keep their category when a required field is missing (worker fills it); a missing meal_slot comes from the meal word or note time; assistance_level is dropped unless a help word is in the quote; intake_level is dropped when a % is given | Meals without a named meal (ご飯は半分…) were silently turned into Other because meal_slot was required |
| 39 | 2026-12-12 | FAX intake/reply flow dropped from scope (supersedes #13 "deferred") | User decision; focus on floor notes, supervisor Q&A and forms |
| 40 | 2026-12-12 | Printable LIFE 別紙様式2 = pre-filled DRAFT (`GET /residents/{id}/forms/life`, FormPrint.tsx). Each field tagged profile / previous assessment / daily records (rule stated) / staff. Scores, independence, risk, energy needs stay blank for staff with the previous value and evidence beside them; no record ≠ なし; word-only meals are reported, not averaged. Staff entries print but are not saved yet | Real LIFE submission is electronic (CSV/web) and judgment fields are staff work; the printout is for review, signing and filing |
| 41 | 2026-12-12 | Form sources, notes, previous values and the draft stamp are screen-only; the print/PDF is a separate clean document with only official fields, options as ☑/□ checkboxes | User: the exported form must look like the official form, with no Okuri annotations |
| 42 | 2026-12-12 | Printout reproduces the official 別紙様式2 layout from `docs/Form.pdf` (2 A4 pages, same grid, ☑/□ boxes, ADL columns 自立/一部介助/全介助 with the 監視下/歩行器等 rows). Always printed in Japanese; boxes ticked by option position. Barthel staff choices are per box (e.g. 0（一部介助） vs 0（全介助）); energy/protein split into 4 entries; Vitality uses the official sentences | User supplied the official form; the export must look like it |
