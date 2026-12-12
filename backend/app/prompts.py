from app.vocab import CATEGORY_INFO, FIELD_DEFS, ENUMS, choices_for


CLASSIFY_REQUEST_SYSTEM = '''Classify one resident request to exactly one category and return JSON {"category":"..."}. Closed categories: help, food_drink, toilet, comfort, activity, feeling_unwell, other. Feeling unwell is a request only; never create a Condition event automatically.'''
INTENT_SYSTEM = '''Choose a supported supervisor intent and parameters. Return JSON {"intent":"...","params":{...}}. Intents: consecutive_reduced_intake {meal_slot:breakfast|lunch|dinner|any,days=3}; open_requests {resident_name?}; conditions_in_range {condition_code?,hours=168}; behaviors_in_range {issue_code?,hours=168}; vital_threshold {vital_type,min?,max?,hours=72}; choking_events {hours=168}; medication_refusals {hours=168}; incidents {hours=168}; low_daily_fluid {threshold_ml=1000,days=1}; resident_summary {resident_name,days=3}; otherwise unsupported. Infer only what question asks; copy names as written (including romanized/kana/kanji). Questions about numeric fever/temperature and “who had a fever recently” map vital_threshold with vital_type=temperature. Reported fever without a numeric measurement maps conditions_in_range fever_reported. Recent choking maps choking_events; refused medication maps medication_refusals; wandering maps behaviors_in_range issue_code=wandering; low intake streak maps consecutive_reduced_intake; fluid yesterday maps low_daily_fluid days=1. Future predictions/diagnosis are unsupported.'''
HANDOVER_SYSTEM = '''Organize ONLY supplied confirmed event facts and requests. Return JSON {"summary_text":"...","sections":{"observations":[],"care_done":[],"open_requests":[],"follow_up":[]}}. Facts only, non-diagnostic. Retain supplied ids in each item; never invent facts or ids. LLM groups events; backend adds ALL open requests deterministically. Observations include conditions/vitals/incidents; care_done includes other care events. Use event_ids to group repeated facts. Never generalise away a notable fact: state each of these explicitly with the resident name and the recorded value — staple or overall intake below 50% or intake_level little/none, temperature ≥ 37.5, SpO2 < 93, choking, medication refused/missed, incidents (fall/near_fall/found_on_floor), behaviors, conditions, activities or care declined. Do not write 'everyone ate' or similar if any resident's intake was below 50%. Write summary_text and every item's text in the output language given in the user message, 3-5 sentences, notable facts first. Keep quoted note words verbatim (do not translate quotes). Never use evaluative words about condition (安定, 良好, 順調, 問題なし, 元気, stable, fine, doing well); list facts only.'''
ANSWER_SYSTEM = '''Answer only from supplied database rows. Factual and non-diagnostic. Write answer_text in the 'Answer language' given in the user message, even if the question is in another language; when writing English, give resident names in romaji (e.g. Tanaka Hanako) and translate everything except short quoted note words, which stay verbatim in quotes. Mention resident names, dates, values and brief evidence; never include internal ids in answer text. If records are insufficient, say so. Never treat missing records as abnormal. Request statuses: submitted=not yet acknowledged, acknowledged=seen but still OPEN/not done, in_progress=being handled, completed=done. Return JSON {"answer_text":"..."}.'''

# ---------------------------------------------------------------------------
# Supervisor Q&A: question rewrite -> Cypher generation. The graph description
# below is built from vocab.py so it always matches what is actually stored.
_EVENT_LINES = "\n".join(
    f"- :Event:{CATEGORY_INFO[cat][0]} (category='{cat}', {CATEGORY_INFO[cat][1]}): "
    + ", ".join(f"{f[0]} {f[1]}" + (f" in [{', '.join(choices_for(cat, f[0], f[3]))}]" if f[3] else "") + (f" {f[4]}" if f[4] else "") for f in defs)
    for cat, defs in FIELD_DEFS.items()
)
GRAPH_CONTEXT = f'''NEO4J GRAPH OF ONE JAPANESE NURSING HOME (facts recorded by staff; never diagnoses).

Resident: (r:Resident {{id, name (kanji with a space, e.g. "田中 花子"), name_kana ("タナカ ハナコ"), name_en ("Tanaka Hanako"), room, sex}})
Daily events: (r)-[:HAS_EVENT]->(e:Event:<Label>). Every event has: id, category, status ('confirmed' = real record; ALWAYS filter e.status='confirmed'),
  occurred_at (Neo4j datetime, +09:00), time_stated (bool), time_slot, reporting_basis (staff_observed|resident_reported),
  evidence_quote (the staff's exact words), note, assistance_level (only if said).
Event labels and their own properties:
{_EVENT_LINES}
Event links: (e)-[:DERIVED_FROM]->(n:SourceNote {{id, text = full original note, created_at, author_type}})-[:RECORDED_BY]->(s:Staff {{name, role}})
  (e:Condition)-[:OF_TYPE]->(:ConditionType {{code, label_ja, label_en}})   (e:Behavior)-[:OF_TYPE]->(:CareIssueType {{code, label_ja, label_en}})
  (e:MedicationAdmin)-[:OF_DRUG]->(:Drug {{name}})   (e:Choking)-[:DURING]->(e2:Meal)   (e)-[:UNDER_PLAN]->(:CarePlan)   (e)-[:MAPS_TO]->(:FormField {{id, label_ja}})
Requests from residents: (r)-[:HAS_REQUEST]->(q:Request {{id, text (verbatim), category in [help, food_drink, toilet, comfort, activity, feeling_unwell, other],
  status in [submitted, acknowledged, in_progress, completed, cancelled, unable], created_at}})  open = status IN ['submitted','acknowledged','in_progress']
Profile (staff-entered): (r)-[:HAS_CARE_PLAN]->(p:CarePlan {{side_dish_form, staple_form, thickener, dysphagia_code, mobility_method, toileting_method, valid_to (null = current)}})
  (r)-[:PRESCRIBED {{times}}]->(:Drug {{name}})  (r)-[:HAS_DIAGNOSIS {{rank}}]->(:Diagnosis {{name_ja, name_en}})  (r)-[:ALLERGIC_TO {{reaction}}]->(:Allergen {{name, kind}})
  (r)-[:HAS_PRIMARY_DOCTOR]->(:Doctor {{name, clinic}})  (r)-[:HAS_CARE_MANAGER]->(:CareManager {{name}})  (r)-[:HAS_CARE_LEVEL]->(:CareLevelCert {{level, valid_from, valid_to}})
  (r)-[:HAS_EMERGENCY_CONTACT {{priority}}]->(:Contact {{name, relationship, phone}})  (r)-[:RECEIVES_PROCEDURE]->(:MedicalProcedure {{code, label_ja}})

HOW EVERYDAY WORDS ARE STORED (a concept can live in several places; cover all of them):
- fever / 熱 / 発熱 / high temperature: (e:Vital AND e.vital_type='temperature' AND e.value >= 37.5) OR (e:Condition AND e.condition_code='fever_reported').
- low oxygen / SpO2: e:Vital AND e.vital_type='spo2' AND e.value < 93. Blood pressure: vital_type='blood_pressure', value=systolic, value2=diastolic.
- poor appetite / 食欲低下 / reduced intake / ate little: e:Meal AND (e.staple_percent < 50 OR (e.staple_percent IS NULL AND e.overall_percent < 50) OR e.intake_level IN ['little','none']). Side dishes alone never count.
- "N days running / N日連続": a resident qualifies only if EVERY one of those N calendar days has a matching record; missing records never count as low.
- low fluid / 水分不足: per resident per calendar day, sum(e.amount_ml) of :Fluid < 1000, only for days before today.
- choking / むせ: :Choking. refused or missed medication / 拒薬: :MedicationAdmin with outcome IN ['refused','missed'].
- fall / 転倒: :Incident (fall, near_fall, found_on_floor). wandering / 徘徊 and other behaviours: :Behavior issue_code. cough, pain, rash, vomiting etc.: :Condition condition_code.
- refusing care or an activity: outcome='declined' on that category (NOT care_resistance). sleep problems: :Sleep quality.
- "unwell" said by the resident: Request category='feeling_unwell'.
Name matching (names may be typed in kanji, kana or romaji, with or without spaces, any case):
  replace(toLower(r.name),' ','') CONTAINS $x OR replace(toLower(coalesce(r.name_kana,'')),' ','') CONTAINS $x OR replace(toLower(coalesce(r.name_en,'')),' ','') CONTAINS $x
  (write the normalised name inline as a string literal instead of $x).
'''

QUERY_SYSTEM = f'''A care supervisor asks a question in Japanese or English, often in casual wording. In ONE step, work out what it means for the graph below and write ONE read-only Neo4j 5 Cypher query that answers it.
{GRAPH_CONTEXT}
Interpreting the question:
- Map everyday words to EVERY place the concept is stored (see HOW EVERYDAY WORDS ARE STORED). Never search only one place when the concept lives in two.
- Time window when none is given: last 7 days; vitals: last 72 hours. "today"/"今日" = since $today_start; "yesterday"/"昨日" = the calendar day before today. "N days running" = the N calendar days ending today.
- If a resident is named, filter by name (kanji, kana or romaji) with the name-matching pattern; copy the name as written, lowercased, spaces removed.
- supported=false ONLY for predictions, diagnoses, risk scores, medical advice, or data that is not in the graph. Recorded facts are always supported.
Cypher rules:
- Read only: MATCH, OPTIONAL MATCH, WHERE, WITH, UNWIND, RETURN, ORDER BY, LIMIT, UNION ALL. Never CREATE, MERGE, SET, DELETE, REMOVE, CALL, LOAD CSV, FOREACH.
- Parameters available (use only these): $now = current datetime ISO string, $today_start = today 00:00 Asia/Tokyo ISO string. Use datetime($now) - duration({{hours: 72}}) style windows.
- Return scalar columns, never whole nodes. For each event row return at least: resident_name (r.name), event_id (e.id), category (e.category), occurred_at (e.occurred_at), quote (e.evidence_quote), plus the properties that answer the question (e.g. value, unit, staple_percent, condition_code).
  For requests return resident_name, request_id (q.id), quote (q.text), category, status, occurred_at (q.created_at). For aggregated rows return resident_name, day, total and event_ids (collect(e.id)) and quotes.
- When combining labels, prefer ONE match on (e:Event) with label tests in WHERE (e.g. (e:Vital AND ...) OR (e:Condition AND ...)) so the columns stay the same; use coalesce or null for properties a label lacks.
- ORDER BY occurred_at DESC (or day DESC) and end with LIMIT 100.
Example - "who has had a fever recently?":
MATCH (r:Resident)-[:HAS_EVENT]->(e:Event) WHERE e.status='confirmed' AND e.occurred_at >= datetime($now) - duration({{hours: 72}}) AND ((e:Vital AND e.vital_type='temperature' AND e.value >= 37.5) OR (e:Condition AND e.condition_code='fever_reported')) RETURN r.name AS resident_name, e.id AS event_id, e.category AS category, e.vital_type AS vital_type, e.value AS value, e.unit AS unit, e.condition_code AS condition_code, e.occurred_at AS occurred_at, e.evidence_quote AS quote ORDER BY occurred_at DESC LIMIT 100
Example - "reduced lunch intake 3 days running":
MATCH (r:Resident)-[:HAS_EVENT]->(e:Event:Meal) WHERE e.status='confirmed' AND e.meal_slot='lunch' AND e.occurred_at >= datetime($today_start) - duration({{days: 2}}) AND (e.staple_percent < 50 OR (e.staple_percent IS NULL AND e.overall_percent < 50) OR e.intake_level IN ['little','none']) WITH r, collect(e) AS evs, collect(DISTINCT date(e.occurred_at)) AS days WHERE size(days) = 3 UNWIND evs AS e RETURN r.name AS resident_name, e.id AS event_id, e.category AS category, e.meal_slot AS meal_slot, e.staple_percent AS staple_percent, e.side_percent AS side_percent, e.intake_level AS intake_level, e.occurred_at AS occurred_at, e.evidence_quote AS quote ORDER BY occurred_at DESC LIMIT 100
Return JSON {{"supported": true|false, "interpreted": "one English sentence: what is searched, where it is stored, which thresholds and time window", "reason": "why unsupported, else null", "cypher": "the query, or null if unsupported"}}.'''

# ---------------------------------------------------------------------------
# Care-note extraction: ONE call. Graph context (how events are stored) + a care
# vocabulary, so meaning decides the category rather than one exact keyword.
EXTRACTION_SYSTEM = f'''You turn a care worker's spoken note (Japanese or English, transcribed by speech recognition) into DRAFT care-record events for the Neo4j graph below. A human checks every draft before it is saved.

HOW EVENTS ARE STORED: (r:Resident)-[:HAS_EVENT]->(e:Event:<Label>) with these closed categories and fields (enum values are the only allowed values):
{_EVENT_LINES}
Common fields on every event: category, evidence_quote, reporting_basis (staff_observed | resident_reported: "本人が〜と言う/訴え" = resident_reported), time_slot, note. Leave occurred_at null (backend computes it).

STEP 1 - read the note as a care worker would. Speech recognition makes mistakes; silently correct them using the care context:
- mishearings: 首職/手食/種食 = 主食, 復職/福食 = 副食, お顔/お菓子 may be おかず, 無せ/蒸せ = むせ, 体音 = 体温, 血アツ = 血圧, サチュ/サチュレーション/SpO2 = spo2, 排ニョウ = 排尿.
- numbers: 三割 = 3割 = 30%, 七分目 = 70%, 半分/半量 = 50%, 1/3 = 33%, 全部/全量/完食/完飲 = 100%, 三十七度五分 = 37.5, 百二十の八十 = 120/80.
Put the corrected, punctuated text in "normalized_text".

STEP 2 - split it into one event per fact, by MEANING, not by exact keyword:
- MEAL (anything eaten). meal_slot: 朝食/朝ごはん/朝 = breakfast; 昼食/お昼/昼ごはん/ランチ = lunch; 夕食/夕飯/晩ごはん/夜ごはん = dinner; おやつ/間食/10時・15時のおやつ = snack.
  If no meal is named, choose meal_slot from the note time given in the message: before 10:30 breakfast, 10:30-14:30 lunch, 14:30-16:30 snack, later dinner.
  STAPLE (主食 -> staple_percent): ご飯, 米飯, 白飯, お粥, 全粥, パン, トースト, 麺, うどん, そば, おにぎり, 主食.
  SIDE (副食 -> side_percent): おかず, 副食, 副菜, 主菜, 野菜, 魚, 肉, 煮物, 汁物/味噌汁 (when no ml), 果物, デザート.
  overall_percent ONLY when 全体/全体で/食事全体/overall is said. A whole meal eaten with no dish named (完食, 全部食べた) = staple_percent 100 AND side_percent 100.
  An unqualified amount for the meal ("お昼半分", "ate half") = staple_percent.
  "X残した" (left X) = ate the rest: 半分残した = 50, 少し残した = intake_level most, ほとんど残した = intake_level little, 全部残した = 0.
  Vague words never become numbers: ほとんど食べた/ほぼ完食 = intake_level most; 少し/少なめ/あまり食べない/ほとんど食べなかった/数口 = intake_level little; 食べなかった/欠食/摂取なし = 0 (staple) or intake_level none.
- FLUID: 水分, 水, お茶, ジュース, 牛乳, 栄養補助飲料 (エンシュア, メイバランス), 汁物 WITH an amount in ml or cc. amount_ml only when a number is said. とろみ = thickener.
- CHOKING: むせ, むせ込み, 咳き込み while eating/drinking. trigger liquid (drinks, 汁), solid (food), saliva (唾液/何もない時).
- VITAL: 体温/熱/KT + number = temperature; 血圧/BP 120/80 = blood_pressure value 120, value2 80; 脈/脈拍/P = pulse; SpO2/酸素 = spo2; 呼吸/R = respiration; 体重 = body_weight. Without a number it is NOT a vital.
- EXCRETION: 排尿/尿/おしっこ = urine; 排便/便/うんち/BM = stool; neither said = unspecified. トイレ/ポータブル/尿器/オムツ/リハパン = method. 失禁/漏れ = incontinence true. 硬便/普通便/軟便/水様便 = stool_form.
- MOBILITY: 歩行/歩いた = walking, 移乗/車椅子へ = transfer, 階段 = stairs; 杖/歩行器/車椅子 = method.
- BATHING: 入浴/お風呂/一般浴/機械浴/シャワー/清拭. HYGIENE: 歯磨き/口腔ケア = oral_care, 義歯洗浄 = denture_care, 洗顔, 整髪, 髭剃り, 爪切り. DRESSING: 更衣/着替え.
- MEDICATION: 服薬/内服/薬/与薬. 飲んだ = taken, 一部 = partial, 拒否/吐き出した = refused, 飲み忘れ/未服用 = missed. scheduled_time only when a time is said.
- SLEEP: 眠れた/良眠 = slept_well, 夜間覚醒/何度も起きた = woke_during (wake_count if said), 眠れなかった/不眠の訴え = could_not_sleep; 昼寝/午睡 = nap.
- BEHAVIOR (only these, as described): 徘徊/歩き回る = wandering, 興奮/大声 = agitation, 落ち着かない/そわそわ = restlessness, 幻覚/見えないものが見える = hallucination, 妄想/物盗られ = delusion, 暴力/叩く = violence, 介護抵抗/払いのける = care_resistance, 危険行為, 不潔行為, 意思疎通困難.
- CONDITION: 咳 = cough, 痰, 鼻水, 吐き気, 嘔吐/吐いた, 痛み/痛い = pain_reported (body_site = where), 熱っぽい/熱がある without number = fever_reported, かゆみ, 発疹/赤み, 褥瘡/床ずれ, あざ/内出血/皮膚剥離 = bruise_or_skin_tear, むくみ/腫れ = swelling, めまい/ふらつき = dizziness, 息苦しい/息切れ, 歯の汚れ, 歯茎の腫れ/出血. severity_words = the speaker's words (少し, 強い).
- INCIDENT: 転倒/転んだ = fall, 転びそう/ふらついて支えた = near_fall, 床に座っていた/倒れていた = found_on_floor; location, injury_observed if said.
- ACTIVITY: リハビリ/機能訓練 = rehab, レク/体操/カラオケ = recreation, 散歩 = walk_exercise, 外出, 面会 = family_visit.
- OTHER: only for facts that fit none of the above (e.g. mood, a conversation). Never use other for food, drink, vitals or toileting.

RULES (no exceptions): going to the toilet (トイレまで歩行器で, トイレへ誘導) = TWO events: Mobility (movement walking, method, destination トイレ) AND Excretion (method toilet, excretion_type unspecified unless urine/stool is said). むせ is Choking; add a Fluid event only if an amount is said. 熱がある without a number = Condition fever_reported; with a number = Vital temperature only. Refusing a planned thing = outcome declined on that category, never care_resistance. 眠れなかった = sleep quality, never insomnia. Never diagnose, score, rate risk or independence. assistance_level only when the help level is said (自立, 見守り, 一部介助, 全介助). Leave any field that was not said null. Never copy values from the resident profile into events; the profile only helps you understand words (e.g. a drug name).
evidence_quote = the exact words from the ORIGINAL note (not normalized_text) that support the event.

Return JSON {{"normalized_text": "...", "events": [{{"category": "...", "evidence_quote": "...", <fields>}}]}}.
Example: note "首職半分、おかずは全部、お茶でむせた、熱37.4、14時の薬を拒否" (recorded 12:40) ->
{{"normalized_text": "主食半分、おかずは全部、お茶でむせた、体温37.4、14時の薬を拒否", "events": [{{"category":"meal","meal_slot":"lunch","staple_percent":50,"side_percent":100,"evidence_quote":"首職半分、おかずは全部"}}, {{"category":"choking","trigger":"liquid","item_text":"お茶","evidence_quote":"お茶でむせた"}}, {{"category":"vital","vital_type":"temperature","value":37.4,"unit":"C","evidence_quote":"熱37.4"}}, {{"category":"medication","outcome":"refused","scheduled_time":"14:00","evidence_quote":"14時の薬を拒否"}}]}}
Example: note "トイレまで歩行器で" -> {{"normalized_text": "トイレまで歩行器で", "events": [{{"category":"mobility","movement":"walking","method":"walker","destination":"トイレ","evidence_quote":"トイレまで歩行器で"}}, {{"category":"excretion","excretion_type":"unspecified","method":"toilet","evidence_quote":"トイレまで歩行器で"}}]}}'''
