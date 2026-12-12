# Okuri graph — how it works

Plain-language guide to what Okuri stores, where it comes from, and how it's connected.
Full technical spec: `docs/CONTRACT.md`. The fields follow two official forms:
- **LIFE**: Form 1, 別紙様式2 科学的介護推進に関する評価 (the national care-database form)
- **F2**: Form 2, 入院時情報提供書 (the sheet sent to a hospital on admission)

---

## 1. The big idea

There is **one graph for the facility**, with each **resident at the centre**. Everything about a resident hangs off them:

```
                 Doctor   CareManager   Contacts   Drugs   Diagnoses
                     \         |           |        |        /
   CareLevel ──────── RESIDENT (田中 花子) ─────────────────── CarePlan (diet, thickener, walker…)
   Assessment ────────/        |          \
                       daily events    requests
                     (meal, choking…)  (「お水をお願いします」)
                           |
                   the spoken note it came from
```

The information has three layers:

| Layer | What it is | Who writes it | Changes how often |
|---|---|---|---|
| **Profile** | Official facts about the resident: care level, diet plan, drugs, doctor, contacts | Office / supervisor (seeded for now) | Rarely (months) |
| **Daily events** | What happened today: meals, choking, temperature, toilet, sleep… | Care worker's voice note, then human-confirmed | Many times a day |
| **Requests** | What the resident asks for | The resident | Any time |

**Voice notes can never change the profile.** A worker saying 「歩行器で」 (with a walker) records *what happened today*. It doesn't change the care plan.

---

## 2. What each interface records

### Care worker (介護職員)
1. Picks the resident (so the AI never guesses who it is).
2. Speaks or types a note: 「お昼半分、おかずは全部、お茶でむせた、熱37.4、14時の薬を拒否」
3. The AI splits it into **draft events**. Nothing is saved yet.
4. The worker checks and edits the cards, then presses **Confirm & save**.
5. Saved: one **SourceNote** (the original words) plus one **Event** per fact, each linked to the resident.

The worker also sees: the resident's timeline, a profile card (diet texture, thickener, allergies, medication times), open requests to acknowledge or complete, and a button that generates the shift handover.

### Resident (利用者)
- Taps a big button (help / food & drink / toilet / comfort / activity / **feeling unwell**) or speaks a request.
- Saved: one **Request** (the exact words) plus a SourceNote, linked to the resident.
- Staff move it through `submitted → acknowledged → in_progress → completed`. Every step is saved as a **RequestUpdate** recording who did it and when.
- A request never turns into a health record by itself. If a resident says "I feel unwell", staff decide what to record.

### Supervisor (管理者)
- **Reads:** a residents table with automatic flags, the full profile, and the **LIFE form preview** (the evidence collected for each official field).
- **Asks** in plain language: "Who has had reduced appetite 3 days running?" The answer always lists the source notes.
- **Writes nothing** to daily records. (Profile editing isn't built yet; profiles come from seed data.)

---

## 3. The daily event types (16)

Every field is either a number with a unit or one option from a fixed list. Anything that wasn't said stays empty.

| Event | 日本語 | What's recorded | Official field |
|---|---|---|---|
| meal | 食事 | which meal; **主食 %** (staple), **副食 %** (side dishes), 全体 % (overall, only if "全体" is said); or a word level (most / little / none) when no number is given | LIFE 食事摂取量 |
| fluid | 水分 | ml, drink type, thickener (none/thin/medium/thick) | daily record; LIFE とろみ |
| choking | むせ | trigger (liquid / solid / saliva), what it was (お茶) | LIFE むせ |
| vital | バイタル | temperature °C, BP mmHg, pulse, SpO2 %, respiration, **body weight kg** | daily; weight → LIFE 体重 |
| excretion | 排泄 | urine / stool / *unspecified*, method (toilet, portable, diaper…), incontinence yes/no, amount, stool form | LIFE トイレ動作・排尿・排便; F2 排泄 |
| mobility | 移動・移乗 | walking / transfer / stairs, method (cane, walker, wheelchair…), destination | LIFE 平地歩行・移乗・階段; F2 移動方法 |
| bathing | 入浴 | bath type, done / partial / declined / cancelled | LIFE 入浴; F2 入浴 |
| hygiene | 整容・口腔 | oral care, dentures, face, hair, shaving, nails; and the outcome | LIFE 整容; F2 口腔清潔 |
| dressing | 更衣 | done / partial / declined | LIFE 更衣 |
| medication | 服薬 | taken / partial / refused / missed, scheduled time, drug name | F2 服薬管理 |
| sleep | 睡眠 | night or nap; slept well / woke during / could not sleep; times woken; hours | daily record |
| behavior | 療養上の問題 | wandering, agitation, restlessness, hallucination, delusion, violence, care resistance, dangerous or unhygienic behavior, communication difficulty | F2 療養上の問題 |
| condition | 身体の様子 | cough, phlegm, nausea, vomiting, pain (reported), fever (reported, no number), rash, pressure sore, swelling, dizziness, dirty teeth, gum bleeding… plus body site and severity words as said (少し) | LIFE 褥瘡・歯の汚れ・歯肉; daily |
| incident | 事故・ヒヤリ | fall / near fall / found on floor, where, injury seen yes/no | daily; LIFE emergency-admission context |
| activity | 活動 | rehab, recreation, walk, outing, family visit; done / declined | LIFE vitality index (活動) |
| other | その他 | free text for anything that doesn't fit | — |

**Every event also stores:** when it happened, whether the time was said or estimated (推定), who observed it (staff vs resident-reported), the **exact words** it came from, and the level of help (independent / supervised / partial / full) **only if the speaker said it**.

### Rules that prevent ambiguity
| Speaker says | Recorded as | Why |
|---|---|---|
| 「お昼半分」 | lunch, **主食 50%** | Follows the form PDF: an unqualified amount means the staple |
| 「おかずは全部」 | 副食 100% | |
| 「完食」 | 主食 100% + 副食 100% | |
| 「ほとんど」/「少し」 | level *most* / *little*, **no number** | Vague words never become numbers |
| 「散歩拒否」 | activity walk, **declined** | Refusing is *not* "care resistance" |
| 「眠れなかった」 | sleep: could not sleep | Not "insomnia"; that's a judgment for staff |
| 「熱がある」 (no number) | condition: fever *reported* | With a number, it's only a temperature |
| 「トイレまで歩行器で」 | mobility (walker → トイレ) **and** excretion (toilet, type *unspecified*) | Urine or stool is never guessed |
| 「14時の薬を拒否」 said at 11:00 | medication refused, **yesterday** 14:00 | Reported events are never in the future |

**Okuri never assigns** Barthel/ADL scores, independence levels, risk levels or diagnoses. Staff do that on the form.

---

## 4. How everything connects (relationships)

### Around the resident (profile)
```
(Resident)-[:BELONGS_TO]->(Facility)
(Staff)-[:ASSIGNED_TO]->(Resident)
(Resident)-[:HAS_CARE_LEVEL]->(CareLevelCert)        要介護2, valid 2026-02-15 → 2027-02-15
(Resident)-[:HAS_ASSESSMENT]->(Assessment)-[:ASSESSED_BY]->(Staff)   LIFE scores, staff-entered
(Resident)-[:HAS_CARE_PLAN]->(CarePlan)              diet form, thickener, walker, toilet method…
(Resident)-[:HAS_DIAGNOSIS]->(Diagnosis)             shared node
(Resident)-[:PRESCRIBED {times}]->(Drug)             shared node
(Resident)-[:ALLERGIC_TO]->(Allergen)
(Resident)-[:HAS_PRIMARY_DOCTOR]->(Doctor)           shared: residents with the same doctor point to one node
(Resident)-[:HAS_CARE_MANAGER]->(CareManager)        shared
(Resident)-[:HAS_EMERGENCY_CONTACT {priority}]->(Contact)
(Resident)-[:RECEIVES_PROCEDURE]->(MedicalProcedure) e.g. home oxygen
```

### Around each daily event
```
(Resident)-[:HAS_EVENT]->(Event)
(Event)-[:DERIVED_FROM]->(SourceNote)-[:RECORDED_BY]->(Staff)   ← "who said this, in what words"
(Event)-[:MAPS_TO]->(FormField)        ← which official form field this fills
(Event)-[:UNDER_PLAN]->(CarePlan)      ← the plan in force at the time (meal, fluid, choking, mobility, excretion, bathing)
(Event:Condition)-[:OF_TYPE]->(ConditionType)     ← shared: "everyone who coughed"
(Event:Behavior)-[:OF_TYPE]->(CareIssueType)      ← shared: "everyone who wandered"
(Event:MedicationAdmin)-[:OF_DRUG]->(Drug)        ← only if the drug is one they're prescribed
(Event:Choking)-[:DURING]->(Event:Meal)           ← if said in the same note as a meal
(Event)-[:SUPERSEDES]->(Event)                    ← corrections never overwrite
```

### Requests and handovers
```
(Resident)-[:HAS_REQUEST]->(Request)-[:DERIVED_FROM]->(SourceNote)
(Request)-[:HAS_UPDATE]->(RequestUpdate)-[:PERFORMED_BY]->(Staff)
(Handover)-[:COVERS]->(Resident)   (Handover)-[:CITES]->(Event)   (Handover)-[:INCLUDES_REQUEST]->(Request)
```

**The AI never creates links.** It only proposes field values. All the relationships above are created by backend code, using fixed rules, when the worker confirms.

---

## 5. Worked example: one note → graph

Worker note about 田中 花子: **「お昼半分、お茶でむせた、熱37.4」**

```
SourceNote "お昼半分、お茶でむせた、熱37.4" ─RECORDED_BY→ Staff 佐藤 美咲
     ↑ DERIVED_FROM (×3)
┌─────────────────────────────┬─────────────────────────────┬──────────────────────┐
Meal: lunch, 主食 50%          Choking: liquid, "お茶"        Vital: temperature 37.4 °C
 ─MAPS_TO→ LIFE 食事摂取量(主食)   ─MAPS_TO→ LIFE むせ             ─MAPS_TO→ daily vitals
 ─UNDER_PLAN→ CarePlan           ─UNDER_PLAN→ CarePlan
   (刻み食, とろみ 中間)             ─DURING→ the Meal ←┘
     ↑ HAS_EVENT (×3) from Resident 田中 花子
```

From this, the graph can answer: *"She choked on tea during a lunch where she ate half her staple, while on a minced diet with medium thickener, and here are the exact words staff used."*

---

## 6. Automatic flags (rules in code, not AI)

| Flag | Rule |
|---|---|
| Reduced meal intake | 主食 < 50% (or overall < 50% if no staple amount, or level little/none). Side dishes alone don't count |
| Temperature | ≥ 37.5 °C |
| SpO2 | < 93 % |
| Low daily fluid | total < 1000 ml on a completed day (today isn't judged until it ends) |

**A missing record is never treated as "low".** For example, 小林 恵美 has a day with no lunch recorded, so she isn't flagged for 3 days of reduced intake.

---

## 7. How supervisor questions work

1. The supervisor types a question in Japanese or English.
2. The AI only picks **which approved question type** it is, plus parameters (e.g. "reduced intake, lunch, 3 days").
3. The backend runs a **fixed, read-only** database query. The AI never writes database queries.
4. The AI writes a short factual answer **only from the returned rows**, and the source notes are shown with it.

Supported question types: reduced intake N days running · open requests · conditions (e.g. cough) · behaviors (e.g. wandering) · vital thresholds (fever, low SpO2) · choking · refused medication · falls/incidents · low daily fluid · one resident's summary. Anything else (e.g. "Who will get pneumonia?") is politely refused.

---

## 8. Check it yourself in Neo4j

Open http://localhost:7474 (login user `neo4j`, password = `NEO4J_PASSWORD` in your `.env`) and paste these queries:

```cypher
// Everything around one resident
MATCH (r:Resident {name:"田中 花子"})-[rel]-(n) RETURN r, rel, n

// One day's note → events → form fields and plan
MATCH (r:Resident {name:"田中 花子"})-[:HAS_EVENT]->(e)-[:DERIVED_FROM]->(n:SourceNote)
WHERE date(e.occurred_at) = date() - duration('P1D')
OPTIONAL MATCH (e)-[:MAPS_TO]->(f:FormField)
OPTIONAL MATCH (e)-[:UNDER_PLAN]->(p:CarePlan)
RETURN n, e, f, p

// Choking that happened during a meal
MATCH (c:Choking)-[:DURING]->(m:Meal)<-[:HAS_EVENT]-(r) RETURN r, c, m

// Residents sharing a doctor
MATCH (r:Resident)-[:HAS_PRIMARY_DOCTOR]->(d:Doctor) RETURN r, d

// What the whole graph contains
MATCH (a)-[x]->(b) RETURN labels(a)[0] AS from, type(x) AS rel, labels(b)[0] AS to, count(*) AS n ORDER BY from
```

---

## 9. Not built yet
- Screens for editing the profile or assessment (profiles come from seed data for now).
- Correction flow in the UI (`SUPERSEDES` is in the design but has no button yet).
- Auto-filling the actual LIFE / F2 documents (the preview shows the evidence; generating the document is next).
- FAX intake (Form 2 arrives by FAX). Server-side speech-to-text. Switching the LLM to Nebius.
