# Okuri — Build Contract v2 (source of truth for all builders)

Ports: API `http://localhost:8012`, UI `http://localhost:5180`, Neo4j bolt `7687` / browser `7474`.
Config: `/home/mac/naman/okuri/.env`. Timestamps ISO-8601 with +09:00. "Day" = calendar date in Asia/Tokyo.
Ground rules: record facts only, never diagnose, never assign scores (ADL/Barthel, independence levels, risk) from voice. LLM output is a DRAFT until a human confirms.
Field basis: `docs/Real Japanese care forms — fields and sources.pdf`
- **LIFE** = Form 1, 別紙様式2 科学的介護推進に関する評価（施設サービス）
- **F2** = Form 2, 入院時情報提供書 (hospital admission info sheet)
- **DAILY** = facility daily record (no national field)

Every enum below is closed. Code validates it, and anything outside an enum is rejected or coerced to `null`/`other`. No free-form categories.

---
## Part A — Resident profile (slow-changing; entered by office/supervisor from forms; NEVER written by voice extraction)

### A1. Nodes
| Label | Properties (type) | Source |
|---|---|---|
| Facility | id, name, tz | — |
| Staff | id, name, role (`care_worker`\|`supervisor`\|`office`) | — |
| Resident | id, name, name_kana, name_en, sex (`male`\|`female`), birth_date (date), room, admission_date (date), insurer_number (str), insured_number (str), family_situation (`lives_with_family`\|`lives_alone`, pre-admission), active (bool) | LIFE 利用者情報/総論 |
| CareLevelCert | id, level (`jigyo_taisho`\|`support_1`\|`support_2`\|`care_1`..`care_5`\|`applying`\|`change_pending`), valid_from (date), valid_to (date) | LIFE 要介護度, F2 要介護度等+有効期間 |
| Assessment | id, assessed_on (date), timing (`start`\|`during`\|`end`), physical_independence (`independent`\|`J1`\|`J2`\|`A1`\|`A2`\|`B1`\|`B2`\|`C1`\|`C2`), dementia_independence (`independent`\|`I`\|`IIa`\|`IIb`\|`IIIa`\|`IIIb`\|`IV`\|`M`), height_cm (float), weight_kg (float), malnutrition_risk (`low`\|`medium`\|`high`), barthel_eating (10/5/0), barthel_transfer (15/10/5/0), barthel_grooming (5/0), barthel_toileting (10/5/0), barthel_bathing (5/0), barthel_walking (15/10/5/0), barthel_stairs (10/5/0), barthel_dressing (10/5/0), barthel_bowel (10/5/0), barthel_bladder (10/5/0), required_kcal, required_protein_g, served_kcal, served_protein_g (numbers), pressure_sore, denture_use, choking, dirty_teeth, gum_swelling_bleeding (bool each) | LIFE 基本情報/ADL/口腔・栄養 — **filled by staff**, Okuri only pre-fills evidence |
| CarePlan | id, valid_from (date), valid_to (date\|null = current). Diet: nutrition_route (`oral_only`\|`partly_oral`\|`enteral`\|`parenteral`), diet_type (`regular`\|`therapeutic`\|`diabetic`\|`low_salt`\|`renal`), therapeutic_kcal (int\|null), staple_form (`rice`\|`full_porridge`\|`blended`), side_dish_form (`regular`\|`bite_size`\|`chopped`\|`minced`\|`blended`), dysphagia_code (`regular`\|`4`\|`3`\|`2-2`\|`2-1`\|`1j`\|`0t`\|`0j`), thickener (`none`\|`thin`\|`medium`\|`thick`). Methods: mobility_method (`independent_walk`\|`cane`\|`walker`\|`wheelchair`\|`bedridden`), uses_braces (bool), toileting_method (`toilet`\|`portable_toilet`\|`urinal`\|`diaper`\|`rehab_pants`), toileting_method_scope (`always`\|`night_only`), bathing_method (`general_bath`\|`machine_bath`\|`shower`\|`bed_bath`). ADL help levels (each `independent`\|`supervised`\|`partial_assist`\|`full_assist`): adl_mobility, adl_eating, adl_oral_care, adl_dressing, adl_bathing, adl_toileting, adl_medication | LIFE 栄養補給法/食事形態/とろみ; F2 ADL, 移動方法, 食事, 入浴, 排泄, 服薬管理 |
| Diagnosis | id, name_ja, name_en, kind (`general`\|`dementia`) — dementia names: `alzheimer`\|`vascular`\|`lewy_body`\|`other_dementia` | LIFE 診断名 (up to 3), 認知症の診断 |
| Drug | id, name (generic/brand as written) | LIFE 服薬情報, F2 |
| Allergen | id, name, kind (`drug`\|`food`\|`other`) | F2 薬物アレルギー |
| Doctor | id, name, clinic, tel, fax, visit_type (`outpatient`\|`home_visit`) | F2 かかりつけ医 |
| CareManager | id, name, office, tel, fax | F2 header |
| Contact | id, name, relationship (`spouse`\|`child`\|`child_in_law`\|`sibling`\|`grandchild`\|`other`), phone, address | F2 緊急連絡先 |
| MedicalProcedure | code (`home_oxygen`\|`suction`\|`tracheostomy`\|`gastrostomy`\|`tube_feeding`\|`self_injection`\|`urinary_catheter`\|`stoma`\|`pressure_sore_care`), label_ja | F2 医療措置 |

### A2. Profile relationships
```
(Resident)-[:BELONGS_TO]->(Facility)          (Staff)-[:WORKS_AT]->(Facility)
(Staff)-[:ASSIGNED_TO]->(Resident)
(Resident)-[:HAS_CARE_LEVEL]->(CareLevelCert)                 # history; current = valid_from<=today<=valid_to
(Resident)-[:HAS_ASSESSMENT]->(Assessment)-[:ASSESSED_BY]->(Staff)
(Resident)-[:HAS_CARE_PLAN]->(CarePlan)                       # history; current = valid_to IS NULL
(Resident)-[:HAS_DIAGNOSIS {rank:1..3, since:date}]->(Diagnosis)
(Resident)-[:PRESCRIBED {since:date, until:date|null, times:["08:00","14:00"]}]->(Drug)
(Resident)-[:ALLERGIC_TO {reaction:str}]->(Allergen)
(Resident)-[:HAS_PRIMARY_DOCTOR]->(Doctor)
(Resident)-[:HAS_CARE_MANAGER]->(CareManager)
(Resident)-[:HAS_EMERGENCY_CONTACT {priority:1|2, key_person:bool, main_carer:bool}]->(Contact)
(Resident)-[:RECEIVES_PROCEDURE {since:date}]->(MedicalProcedure)
```
Drug, Diagnosis, Allergen, Doctor, CareManager, MedicalProcedure are **shared** nodes. Two residents with the same doctor point at one Doctor node.

---
## Part B — Daily care events (from the care-worker voice note; human-confirmed)

### B1. Common Event properties (every category)
`id, category, status (draft|confirmed), occurred_at (datetime), time_stated (bool), time_slot (early_morning|morning|noon|afternoon|evening|night|null), recorded_at (datetime), reporting_basis (staff_observed|resident_reported), evidence_quote (verbatim words from the note), note (str|null; only for details no field covers)`
- If the speaker gives a time ("14時"), occurred_at = that time today and time_stated = true. If that time is later than now, it means yesterday. Events are never in the future. If they give only a period ("夜中"), set time_slot, occurred_at = the slot's default hour (early_morning 05, morning 09, noon 12, afternoon 15, evening 18, night 02; night means the night before the note if the note is recorded before 12:00), and time_stated = false. A slot hour later than now is capped at the note time. Otherwise occurred_at = the note's time and time_stated = false.
- `assistance_level` (`independent`\|`supervised`\|`partial_assist`\|`full_assist`\|null) only when the speaker states the level of help. Never inferred.

### B2. Categories (closed list; Neo4j label = `:Event:<Label>`)
| category | Label | ja | fields (all nullable unless noted) | maps to |
|---|---|---|---|---|
| meal | Meal | 食事 | meal_slot* (`breakfast`\|`lunch`\|`dinner`\|`snack`), overall_percent, staple_percent, side_percent (int 0-100), intake_level (`all`\|`most`\|`half`\|`little`\|`none`; only when no number is stated), assistance_level | LIFE 食事摂取量 (全体/主食/副食 %) |
| fluid | Fluid | 水分 | amount_ml (int), drink (`water`\|`tea`\|`juice`\|`milk`\|`soup`\|`supplement`\|`other`), thickener (`none`\|`thin`\|`medium`\|`thick`) | DAILY 水分 ; LIFE とろみ |
| choking | Choking | むせ | trigger* (`liquid`\|`solid`\|`saliva`\|`unknown`), item_text (what was consumed, verbatim e.g. お茶) | LIFE むせ |
| vital | Vital | バイタル | vital_type* (`temperature`\|`blood_pressure`\|`pulse`\|`spo2`\|`respiration`\|`body_weight`), value* (float), value2 (diastolic; blood_pressure only), unit* fixed by type (`C`,`mmHg`,`bpm`,`%`,`/min`,`kg`) | DAILY ; body_weight → LIFE 体重 |
| excretion | Excretion | 排泄 | excretion_type* (`urine`\|`stool`\|`unspecified` when not said), method (`toilet`\|`portable_toilet`\|`urinal`\|`diaper`\|`rehab_pants`), incontinence (bool), amount (`small`\|`normal`\|`large`), stool_form (`hard`\|`normal`\|`soft`\|`watery`; stool only), assistance_level | LIFE トイレ動作/排便/排尿 ; F2 排泄 |
| mobility | Mobility | 移動・移乗 | movement* (`walking`\|`transfer`\|`stairs`), method (`independent_walk`\|`cane`\|`walker`\|`wheelchair`\|`bedridden`), destination (verbatim, e.g. トイレ), assistance_level | LIFE 平地歩行/移乗/階段 ; F2 移動方法 |
| bathing | Bathing | 入浴 | bath_type (`general_bath`\|`machine_bath`\|`shower`\|`bed_bath`), outcome* (`done`\|`partial`\|`declined`\|`cancelled`), assistance_level | LIFE 入浴 ; F2 入浴 |
| hygiene | Hygiene | 整容・口腔 | task* (`oral_care`\|`denture_care`\|`face_wash`\|`hair`\|`shaving`\|`nail_care`), outcome* (`done`\|`partial`\|`declined`), assistance_level | LIFE 整容 ; F2 口腔清潔 |
| dressing | Dressing | 更衣 | outcome* (`done`\|`partial`\|`declined`), assistance_level | LIFE 更衣 ; F2 更衣 |
| medication | MedicationAdmin | 服薬 | outcome* (`taken`\|`partial`\|`refused`\|`missed`), scheduled_time ("HH:MM"), drug_text (verbatim name), assistance_level | F2 服薬管理 |
| sleep | Sleep | 睡眠 | sleep_type* (`night`\|`nap`), quality (`slept_well`\|`woke_during`\|`could_not_sleep`), wake_count (int), hours (float) | DAILY ; F2 不眠/昼夜逆転 (derived by staff, not by AI) |
| behavior | Behavior | 療養上の問題 | issue_code* (`hallucination`\|`agitation`\|`restlessness`\|`delusion`\|`violence`\|`care_resistance`\|`wandering`\|`dangerous_behavior`\|`unhygienic_behavior`\|`communication_difficulty`) | F2 療養上の問題 |
| condition | Condition | 身体の様子 | condition_code* (`cough`\|`phlegm`\|`runny_nose`\|`nausea`\|`vomiting`\|`pain_reported`\|`fever_reported`\|`itching`\|`rash`\|`pressure_sore`\|`bruise_or_skin_tear`\|`swelling`\|`dizziness`\|`shortness_of_breath`\|`dirty_teeth`\|`gum_swelling_bleeding`\|`other`), body_site (verbatim), severity_words (verbatim e.g. 少し) | LIFE 褥瘡/歯の汚れ/歯肉 ; DAILY |
| incident | Incident | 事故・ヒヤリ | incident_type* (`fall`\|`near_fall`\|`found_on_floor`), location (verbatim), injury_observed (bool) | LIFE 緊急入院 主訴=転倒 (context) ; DAILY |
| activity | Activity | 活動 | activity_type* (`rehab`\|`recreation`\|`walk_exercise`\|`outing`\|`family_visit`), outcome* (`done`\|`partial`\|`declined`) | LIFE Vitality index リハビリ・活動 |
| other | Other | その他 | note* | — |
(* = required for that category)

### B3. Extraction rules (deterministic, no ambiguity)
1. **Meal amounts (follows the form PDF).** An unqualified amount ("お昼半分", "ate half") goes to `staple_percent` (主食). 主食/ご飯/お粥/パン also go to `staple_percent`. おかず/副食 go to `side_percent`. Use `overall_percent` (全体) ONLY when the speaker explicitly says 全体/全体で/overall. A whole meal eaten (完食, "全部食べた" with no dish named) sets staple_percent=100 AND side_percent=100. Words map to numbers: 全部=100, 半分=50, 食べなかった=0. ほとんど becomes intake_level `most` and 少し becomes intake_level `little`, with no number. Vague words never become numbers.
2. **Refusing a planned thing** ("散歩拒否") sets outcome=`declined` on that category. It is NEVER `care_resistance`. Use `care_resistance` only when the speaker says 抵抗 / 介護拒否 / 払いのける.
3. **"眠れなかった"** is Sleep quality=`could_not_sleep`. Insomnia and day–night reversal are judgments for F2 and are not extracted.
4. **"熱がある" with no number** is Condition `fever_reported`. With a number, it's Vital temperature only.
5. **"トイレまで歩行器で"** is two events: Mobility (walking, walker, destination トイレ) and Excretion (method toilet). They are linked by the shared SourceNote.
6. **"お茶でむせた"** is Choking (trigger liquid, item_text お茶). It also becomes a Fluid event only if an amount is stated.
7. No diagnoses, no scores, no risk levels. Leave a field null if it wasn't said.

### B4. Event relationships (all created by backend code, not the LLM)
```
(Resident)-[:HAS_EVENT]->(Event)
(Event)-[:DERIVED_FROM]->(SourceNote)-[:ABOUT]->(Resident)
(SourceNote)-[:RECORDED_BY]->(Staff)
(Event:Condition)-[:OF_TYPE]->(ConditionType {code,label_ja,label_en})          # shared vocabulary
(Event:Behavior)-[:OF_TYPE]->(CareIssueType {code,label_ja,label_en})          # shared vocabulary (F2 療養上の問題)
(Event)-[:MAPS_TO]->(FormField {id, form:'LIFE'|'F2'|'DAILY', section, label_ja, label_en})   # deterministic table in code
(Event:Meal|Fluid|Choking|Mobility|Excretion|Bathing)-[:UNDER_PLAN]->(CarePlan)   # the plan current at occurred_at
(Event:MedicationAdmin)-[:OF_DRUG]->(Drug)        # only if drug_text matches a drug the resident is PRESCRIBED (case/space-insensitive)
(Event:Choking)-[:DURING]->(Event:Meal)           # only if the same SourceNote also produced a Meal event
(Event)-[:SUPERSEDES]->(Event)                    # corrections; never overwrite
```
FormField ids, e.g. `LIFE.nutrition.intake_overall`, `LIFE.nutrition.intake_staple`, `LIFE.nutrition.intake_side`, `LIFE.oral.choking`, `LIFE.oral.pressure_sore`, `LIFE.oral.dirty_teeth`, `LIFE.oral.gum`, `LIFE.nutrition.weight`, `LIFE.adl.eating`, `LIFE.adl.toileting`, `LIFE.adl.bowel`, `LIFE.adl.bladder`, `LIFE.adl.walking`, `LIFE.adl.transfer`, `LIFE.adl.stairs`, `LIFE.adl.bathing`, `LIFE.adl.grooming`, `LIFE.adl.dressing`, `LIFE.vitality.activity`, `F2.adl.mobility`, `F2.adl.excretion`, `F2.adl.bathing`, `F2.adl.oral`, `F2.adl.medication`, `F2.care_issues`, `DAILY.vitals`, `DAILY.fluids`, `DAILY.sleep`, `DAILY.incident`, `DAILY.condition`. One event can map to several fields.

---
## Part C — Resident interface (requests) and Supervisor outputs
```
(Resident)-[:HAS_REQUEST]->(Request {id, text (verbatim), category, status, created_at, updated_at})
(Request)-[:DERIVED_FROM]->(SourceNote {author_type:'resident'})
(Request)-[:HAS_UPDATE]->(RequestUpdate {id, from_status, to_status, at, note})-[:PERFORMED_BY]->(Staff)
(Request)-[:RESULTED_IN]->(Event)        # optional: when staff record an event while completing it
(Handover {id, created_at, period_start, period_end, summary_text, status})-[:COVERS]->(Resident)
(Handover)-[:CITES]->(Event)   (Handover)-[:INCLUDES_REQUEST]->(Request)
```
Request category: `help`\|`food_drink`\|`toilet`\|`comfort`\|`activity`\|`feeling_unwell`\|`other`. A request NEVER auto-creates a Condition event. Staff may record one later with reporting_basis=`resident_reported`.
Status: `submitted`→`acknowledged`→`in_progress`→`completed`; also `cancelled`, `unable` (needs a note).

---
## Part D — Facility rules (in code, not LLM)
- Reduced meal intake: staple_percent < 50, OR (staple_percent null AND overall_percent < 50), OR intake_level in (`little`,`none`). Side dishes alone never trigger it.
- Temperature at or above 37.5 °C. SpO2 below 93 %. Daily fluid total below 1000 ml (only on days with at least one Fluid record; a day with no records counts as "insufficient records").
- A missing record is never treated as low/abnormal.

---
## Part E — REST API (unchanged routes keep their shapes; new routes marked NEW)
```
GET  /health
GET  /schema/categories            NEW -> [{category, label, label_ja, label_en, fields:[{name, type:'int'|'float'|'bool'|'enum'|'text'|'time', required, options?:[{value,label_ja,label_en}], unit?, min?, max?}], maps_to:[FormField ids]}]
                                        # single source for frontend editors; generated from backend enums
GET  /residents                    -> [{id,name,name_kana,name_en,room,open_requests,flags:[{rule,label,event_ids}]}]  # flags computed from Part D rules
GET  /residents/{id}/profile       NEW -> {resident, care_level, latest_assessment, care_plan, diagnoses[], prescriptions[{drug,times,since}], allergies[], doctor, care_manager, contacts[], procedures[]}
GET  /residents/{id}/timeline?days=7 -> {resident, events:[Event], requests:[Request]}
GET  /residents/{id}/life-preview?days=30  NEW -> {fields:[{form_field_id, label_ja, label_en, summary (str, factual e.g. "主食 平均 46% (21件)"), event_count, event_ids, latest_at}], note:"Scores are assigned by staff; Okuri lists recorded evidence only."}
GET  /staff
POST /notes/extract {resident_id, staff_id, text} -> {note_id, resident_id, text, events:[DraftEvent]}
POST /notes/{note_id}/confirm {events:[DraftEvent]} -> {note_id, saved_event_ids}  (idempotent)
POST /requests, GET /requests, PATCH /requests/{id}   (as v1; new category feeling_unwell)
POST /handovers/generate {period_hours, staff_id}     (as v1)
POST /supervisor/ask {question} -> {intent, params, answer_text, rows, sources, cypher_template}
```
DraftEvent = common fields + that category's fields (flat JSON).

Supervisor intents (LLM picks one plus params; backend runs a fixed read-only template):
`consecutive_reduced_intake {meal_slot: breakfast|lunch|dinner|any, days=3}` · `open_requests {resident_name?}` · `conditions_in_range {condition_code?, hours=168}` · `behaviors_in_range {issue_code?, hours=168}` · `vital_threshold {vital_type, min?, max?, hours=72}` (default min 37.5 for temperature, max 92 for spo2) · `choking_events {hours=168}` · `medication_refusals {hours=168}` · `incidents {hours=168}` · `low_daily_fluid {threshold_ml=1000, days=1}` · `resident_summary {resident_name, days=3}` · else `unsupported`.

## Part F — Seed (deterministic, relative to today, all fictional)
1 facility さくら苑, staff: 2 care workers, 1 supervisor, 1 office. 5 residents, each with a full profile (CareLevelCert, 1 Assessment ~30 days ago, a current CarePlan, 1–3 diagnoses, 1–3 prescriptions with times, allergies on at least 1 resident, Doctor (2 shared doctors across 5 residents), 1 CareManager shared by 3 residents, 1–2 contacts, at least 1 MedicalProcedure on 1 resident). 7 days of events across ALL categories, at realistic times, none in the future. Scenarios:
- 田中 花子: lunch staple (主食) < 50% on each of the last 3 days (side dishes ~70-100%); a cough today; choking on tea (DURING lunch) yesterday; diet plan minced + medium thickener.
- 田中 一郎: similar name, normal intake.
- 鈴木 由紀: temperature 37.8 two days ago; refused 14:00 medication yesterday (OF_DRUG linked).
- 佐藤 太郎: wandering at night (Behavior) 2 nights ago; walks to the toilet with a walker (Mobility + Excretion).
- 小林 恵美: lunch missing on one day (must be "insufficient records"); daily fluid total 800 ml yesterday; on home oxygen (MedicalProcedure).
- 3 open + 2 completed requests (one with category `feeling_unwell`).

## Part G — Language (i18n)
- UI: `frontend/src/i18n.tsx` provides ja/en dictionaries and a toggle in the top bar (persisted in localStorage `okuri.lang`, default `ja`).
- API language params: `POST /handovers/generate {.., lang:'ja'|'en'}` (default ja) · `POST /supervisor/ask {question, lang?}` (omitted = language of the question; the response includes `lang`) · `GET /residents/{id}/life-preview?lang=ja|en`.
- `/residents` flags: `{rule, label, days:['YYYY-MM-DD'], event_ids}`. The frontend builds the chip text from `rule` + `days`.
- Schema labels come with `label_ja`/`label_en`; the frontend picks one.
- **Recorded content is never translated**: note text, evidence quotes, request text and names stay verbatim. English answers use the stored `name_en`.

## Deviations
- 8010 is taken by another app → API is on 8012 permanently.
- (Resolved) Meals follow the form PDF: 「お昼半分」 → 主食 50% (rule B3.1). User decision, 2026-12-12.
