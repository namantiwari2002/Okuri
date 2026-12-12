"""Printable, pre-filled official forms (draft for staff to complete and sign).

Form 1 = LIFE 別紙様式2 「科学的介護推進に関する評価（施設サービス）」.
Every field says where its value came from:
  profile    - staff-entered resident profile / care plan
  assessment - the previous staff assessment (shown as reference, never as the new score)
  logs       - computed from confirmed daily events in the period, with the rule stated
  staff      - a judgment staff must make on the form (Okuri never fills it)
A missing record is never written as "なし"; it is left for staff with "no records in period".
"""
from collections import defaultdict
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, HTTPException, Query

from app.config import settings
from app.graph import driver, node_record
from app.routers.core import resident_profile, summarize_field

router = APIRouter(tags=["forms"])

L = lambda ja, en: {"ja": ja, "en": en}
CARE_LEVEL = {"jigyo_taisho": L("事業対象者", "Eligible for support services"), "support_1": L("要支援1", "Support 1"), "support_2": L("要支援2", "Support 2"),
              **{f"care_{i}": L(f"要介護{i}", f"Care level {i}") for i in range(1, 6)}, "applying": L("申請中", "Applying"), "change_pending": L("区分変更中", "Change pending")}
SEX = {"male": L("男", "Male"), "female": L("女", "Female")}
FAMILY = {"lives_with_family": L("同居", "Lives with family"), "lives_alone": L("独居", "Lives alone")}
PHYSICAL = {"independent": L("自立", "Independent"), **{c: L(c, c) for c in ["J1", "J2", "A1", "A2", "B1", "B2", "C1", "C2"]}}
DEMENTIA = {"independent": L("自立", "Independent"), "I": L("Ⅰ", "I"), "IIa": L("Ⅱa", "IIa"), "IIb": L("Ⅱb", "IIb"), "IIIa": L("Ⅲa", "IIIa"), "IIIb": L("Ⅲb", "IIIb"), "IV": L("Ⅳ", "IV"), "M": L("M", "M")}
TIMING = {"start": L("サービス利用開始時", "Start of service"), "during": L("サービス利用中", "During service"), "end": L("サービス利用終了時", "End of service")}
RISK = {"low": L("低", "Low"), "medium": L("中", "Medium"), "high": L("高", "High")}
ROUTE = {"oral_only": L("経口のみ", "Oral only"), "partly_oral": L("一部経口", "Partly oral"), "enteral": L("経腸栄養", "Enteral"), "parenteral": L("静脈栄養", "Parenteral")}
DYSPHAGIA = {"regular": L("常食", "Regular diet"), **{c: L(f"嚥下調整食 コード{c}", f"Dysphagia diet code {c}") for c in ["4", "3", "2-2", "2-1", "1j", "0t", "0j"]}}
THICKENER = {"none": L("なし", "None"), "thin": L("薄いとろみ", "Thin"), "medium": L("中間のとろみ", "Medium"), "thick": L("濃いとろみ", "Thick")}
DEMENTIA_DX = {"alzheimer": L("アルツハイマー病", "Alzheimer's disease"), "vascular": L("血管性認知症", "Vascular dementia"), "lewy_body": L("レビー小体病", "Lewy body disease"), "other_dementia": L("その他", "Other")}
INTAKE_WORDS = {"all": L("全部", "all"), "most": L("ほとんど", "most"), "half": L("半分", "half"), "little": L("少し", "little"), "none": L("なし", "none")}
YES_NO = {True: L("あり", "Yes"), False: L("なし", "No")}
# Each Barthel item lists its boxes in the order printed on 別紙様式2 (value, qualifier). The print template ticks by position.
IND, PART, FULL = L("自立", "independent"), L("一部介助", "partial help"), L("全介助", "full help")
STD = [(10, IND), (5, PART), (0, FULL)]
BARTHEL = [("eating", "食事", "Eating", STD),
           ("transfer", "椅子とベッド間の移乗", "Bed–chair transfer", [(15, IND), (10, L("監視下", "supervised")), (5, L("座れるが移れない", "can sit, cannot transfer")), (0, FULL)]),
           ("grooming", "整容", "Grooming", [(5, IND), (0, PART), (0, FULL)]), ("toileting", "トイレ動作", "Toileting", STD),
           ("bathing", "入浴", "Bathing", [(5, IND), (0, PART), (0, FULL)]),
           ("walking", "平地歩行", "Walking", [(15, IND), (10, L("歩行器等", "with walker etc.")), (5, L("車椅子操作が可能", "can operate wheelchair")), (0, FULL)]),
           ("stairs", "階段昇降", "Stairs", STD), ("dressing", "更衣", "Dressing", STD), ("bowel", "排便コントロール", "Bowel control", STD), ("bladder", "排尿コントロール", "Bladder control", STD)]
VITALITY = [("communication", "意思疎通", "Communication", [L("自分から挨拶する、話し掛ける", "Greets or talks to others unprompted"), L("挨拶、呼びかけに対して返答や笑顔が見られる", "Responds or smiles when greeted"), L("反応がない", "No response")]),
            ("waking", "起床（※）", "Waking up (optional)", [L("いつも定時に起床している", "Always gets up on time"), L("起こさないと起床しないことがある", "Sometimes needs waking"), L("自分から起床することはない", "Never gets up unprompted")]),
            ("eating", "食事（※）", "Eating (optional)", [L("自分から進んで食べようとする", "Eats willingly"), L("促されると食べようとする", "Eats when prompted"), L("食事に関心がない、全く食べようとしない", "No interest in food, does not eat")]),
            ("toileting", "排せつ（※）", "Toileting (optional)", [L("いつも自ら便意尿意を伝える、あるいは自分で排尿、排便を行う", "Always reports the urge or toilets independently"), L("時々、尿意便意を伝える", "Sometimes reports the urge"), L("排せつに全く関心がない", "No interest in toileting")]),
            ("activity", "リハビリ・活動（※）", "Rehab and activity (optional)", [L("自らリハビリに向かう、活動を求める", "Goes to rehab or seeks activity"), L("促されて向かう", "Goes when prompted"), L("拒否、無関心", "Refuses or uninterested")])]
TEXT = {
    "ja": {"no_records": "期間内の記録なし（職員が確認）", "prev": "前回評価", "avg": "期間内の平均（数値のある記録 {n}件）", "wordy": "。数値のない記録 {n}件（{words}）は平均に含めず", "any": "期間内に記録 {n}件（1件以上で「あり」）",
           "latest_weight": "期間内の最新の測定（{d}）", "from_assessment": "前回評価（{d}）の値。期間内の測定なし", "more_drugs": "ほか {n}剤（様式は3剤まで）",
           "denture_logs": "義歯ケアの記録 {n}件", "no_admission": "入院の記録は Okuri にありません。職員が記入", "staff": "職員が判断・記入",
           "separate": "別紙（様式3・4・5）で評価"},
    "en": {"no_records": "No records in the period (staff to check)", "prev": "Previous assessment", "avg": "Average over the period ({n} records with a number)", "wordy": "; {n} record(s) without a number ({words}) not averaged", "any": "{n} record(s) in the period (any record = Yes)",
           "latest_weight": "Latest measurement in the period ({d})", "from_assessment": "From the previous assessment ({d}); no measurement in the period", "more_drugs": "plus {n} more (the form lists up to 3)",
           "denture_logs": "{n} denture-care record(s)", "no_admission": "Okuri has no hospital admission records. Staff to fill in", "staff": "Staff judgment",
           "separate": "Assessed on separate forms 3, 4 and 5"},
}


def _label(table, code, lang):
    return table.get(code, L(code, code))[lang] if code not in (None, "") else None


def field(fid, ja, en, value=None, source="staff", note=None, previous=None, options=None, unit=None, event_count=None):
    return {"id": fid, "label_ja": ja, "label_en": en, "value": value, "unit": unit, "source": source, "note": note,
            "previous": previous, "options": options, "event_count": event_count}


@router.get("/residents/{resident_id}/forms/life")
def life_form(resident_id: str, assessed_on: date | None = None, days: int = Query(default=30, ge=7, le=180), lang: str = Query(default="ja", pattern="^(ja|en)$")):
    T = TEXT[lang]
    today = datetime.now(settings.zone).date()
    assessed_on = min(assessed_on or today, today)
    start = assessed_on - timedelta(days=days - 1)
    profile = resident_profile(resident_id)  # 404s if the resident does not exist
    with driver.session() as session:
        rows = session.run("""MATCH (r:Resident {id:$id})-[:HAS_EVENT]->(e:Event)
            WHERE e.status='confirmed' AND e.occurred_at >= datetime($start) AND e.occurred_at < datetime($end)
            OPTIONAL MATCH (e)-[:MAPS_TO]->(f:FormField)
            RETURN e, collect(f.id) AS fids ORDER BY e.occurred_at DESC""", id=resident_id,
            start=datetime.combine(start, time.min, settings.zone).isoformat(), end=datetime.combine(assessed_on + timedelta(days=1), time.min, settings.zone).isoformat()).data()
    by_field, by_category = defaultdict(list), defaultdict(list)
    for row in rows:
        e = node_record(row["e"])
        by_category[e.get("category")].append(e)
        for fid in row["fids"]: by_field[fid].append(e)
    cited = sorted({e["id"] for evs in by_field.values() for e in evs})

    opts = lambda table: [v[lang] for v in table.values()]
    r, plan, a = profile["resident"], profile.get("care_plan") or {}, profile.get("latest_assessment") or {}
    a_date = a.get("assessed_on")
    prev = lambda value: f"{T['prev']} ({a_date}): {value}" if value not in (None, "") and a_date else None
    evidence = lambda fid: summarize_field(fid, by_field[fid], lang) if by_field.get(fid) else T["no_records"]

    # 利用者情報 / 基本情報
    care = profile.get("care_level") or {}
    resident_info = [
        field("name", "氏名", "Name", f"{r.get('name')}（{r.get('name_kana')}）" if lang == "ja" else f"{r.get('name_en')} ({r.get('name')})", "profile"),
        field("birth_date", "生年月日", "Date of birth", r.get("birth_date"), "profile"),
        field("sex", "性別", "Sex", _label(SEX, r.get("sex"), lang), "profile", options=opts(SEX)),
        field("insurer_number", "保険者番号", "Insurer number", r.get("insurer_number"), "profile"),
        field("insured_number", "被保険者番号", "Insured person number", r.get("insured_number"), "profile"),
    ]
    basic = [
        field("care_level", "要介護度", "Care level", _label(CARE_LEVEL, care.get("level"), lang), "profile",
              note=f"{care.get('valid_from')} – {care.get('valid_to')}" if care else None, options=opts({k: CARE_LEVEL[k] for k in ["support_1", "support_2", "care_1", "care_2", "care_3", "care_4", "care_5"]})),
        field("physical_independence", "障害高齢者の日常生活自立度", "Physical independence (bedridden level)", source="staff", note=T["staff"],
              previous=prev(_label(PHYSICAL, a.get("physical_independence"), lang)), options=[_label(PHYSICAL, c, lang) for c in PHYSICAL]),
        field("dementia_independence", "認知症高齢者の日常生活自立度", "Dementia independence", source="staff", note=T["staff"],
              previous=prev(_label(DEMENTIA, a.get("dementia_independence"), lang)), options=[_label(DEMENTIA, c, lang) for c in DEMENTIA]),
        field("assessed_on", "評価日", "Assessment date", assessed_on.isoformat(), "form"),
        field("timing", "評価時点", "Assessment timing", source="staff", previous=prev(_label(TIMING, a.get("timing"), lang)), options=[_label(TIMING, c, lang) for c in TIMING]),
    ]

    # 総論
    general_dx = [d for d in profile.get("diagnoses", []) if d.get("kind") != "dementia"] + [d for d in profile.get("diagnoses", []) if d.get("kind") == "dementia"]
    drugs = [p["drug"].get("name") for p in profile.get("prescriptions", [])]
    overview = [
        field("diagnoses", "診断名（任意・3つまで）", "Diagnoses (optional, up to 3)",
              "、".join((d.get("name_ja") if lang == "ja" else d.get("name_en")) or "" for d in general_dx[:3]) or None, "profile"),
        field("emergency_admission", "緊急入院の状況（任意）", "Emergency admissions (optional)", source="staff", note=T["no_admission"],
              options=[L("発熱", "Fever")[lang], L("転倒", "Fall")[lang], L("その他", "Other")[lang]]),
        field("medications", "服薬情報（任意・3剤まで）", "Medications (optional, up to 3)", "、".join(drugs[:3]) or None, "profile",
              note=T["more_drugs"].format(n=len(drugs) - 3) if len(drugs) > 3 else None),
        field("family_situation", "家族の状況（任意）", "Family situation (optional)", _label(FAMILY, r.get("family_situation"), lang), "profile", options=opts(FAMILY)),
    ]

    # ADL (Barthel) — always staff; daily-log help levels shown as evidence next to the previous score.
    adl = [field(f"barthel_{key}", ja, en, source="staff", note=evidence(f"LIFE.adl.{key}"), previous=prev(a.get(f"barthel_{key}")),
                 options=[f"{v}（{q[lang]}）" if lang == "ja" else f"{v} ({q[lang]})" for v, q in boxes], event_count=len(by_field.get(f"LIFE.adl.{key}", [])))
           for key, ja, en, boxes in BARTHEL]

    # 口腔・栄養
    def intake(prop, fid, ja, en):
        values = [e[prop] for e in by_field.get(fid, []) if e.get(prop) is not None]
        # Meals recorded only in words (ほとんど, 少し) have no number: say so instead of silently averaging around them.
        wordy = defaultdict(int)
        for e in by_category.get("meal", []):
            if e.get(prop) is None and e.get("intake_level"): wordy[e["intake_level"]] += 1
        words = "、".join(f"{INTAKE_WORDS.get(k, L(k, k))[lang]} {n}" for k, n in sorted(wordy.items()))
        extra = T["wordy"].format(n=sum(wordy.values()), words=words) if wordy else ""
        if not values: return field(fid.rsplit(".", 1)[-1], ja, en, None, "staff", T["no_records"] + extra, unit="%")
        return field(fid.rsplit(".", 1)[-1], ja, en, round(sum(values) / len(values)), "logs", T["avg"].format(n=len(values)) + extra, unit="%", event_count=len(values))

    def yes_if_recorded(fid, ja, en, prev_key):
        evs = by_field.get(fid, [])
        if evs: return field(fid.rsplit(".", 1)[-1], ja, en, YES_NO[True][lang], "logs", T["any"].format(n=len(evs)), event_count=len(evs), options=[YES_NO[False][lang], YES_NO[True][lang]])
        return field(fid.rsplit(".", 1)[-1], ja, en, None, "staff", T["no_records"], previous=prev(_label(YES_NO, a.get(prev_key), lang)),
                     options=[YES_NO[False][lang], YES_NO[True][lang]])

    weights = [e for e in by_category.get("vital", []) if e.get("vital_type") == "body_weight" and e.get("value") is not None]
    if weights: weight = field("weight", "体重", "Weight", weights[0]["value"], "logs", T["latest_weight"].format(d=str(weights[0].get("occurred_at", ""))[:10]), unit="kg", event_count=len(weights))
    elif a.get("weight_kg") is not None: weight = field("weight", "体重", "Weight", a.get("weight_kg"), "assessment", T["from_assessment"].format(d=a_date), unit="kg")
    else: weight = field("weight", "体重", "Weight", None, "staff", T["no_records"], unit="kg")
    dentures = [e for e in by_category.get("hygiene", []) if e.get("task") == "denture_care"]
    denture = (field("denture_use", "義歯の使用", "Denture use", YES_NO[True][lang], "logs", T["denture_logs"].format(n=len(dentures)), event_count=len(dentures), options=[YES_NO[False][lang], YES_NO[True][lang]]) if dentures else
               field("denture_use", "義歯の使用", "Denture use", None, "staff", T["no_records"], previous=prev(_label(YES_NO, a.get("denture_use"), lang)), options=[YES_NO[False][lang], YES_NO[True][lang]]))
    nutrition = [
        field("height", "身長", "Height", a.get("height_cm"), "assessment" if a.get("height_cm") is not None else "staff",
              f"{T['prev']} ({a_date})" if a.get("height_cm") is not None else T["no_records"], unit="cm"),
        weight,
        field("malnutrition_risk", "低栄養状態のリスクレベル", "Malnutrition risk level", source="staff", note=T["staff"],
              previous=prev(_label(RISK, a.get("malnutrition_risk"), lang)), options=[_label(RISK, c, lang) for c in RISK]),
        field("nutrition_route", "栄養補給法", "Feeding route", _label(ROUTE, plan.get("nutrition_route"), lang), "profile", options=opts(ROUTE)),
        field("diet_form", "食事形態", "Food texture", _label(DYSPHAGIA, plan.get("dysphagia_code"), lang), "profile", options=opts(DYSPHAGIA)),
        field("thickener", "とろみ", "Thickener", _label(THICKENER, plan.get("thickener"), lang), "profile", options=opts(THICKENER)),
        intake("overall_percent", "LIFE.nutrition.intake_overall", "食事摂取量（全体）", "Meal intake (overall)"),
        intake("staple_percent", "LIFE.nutrition.intake_staple", "食事摂取量（主食）", "Meal intake (staple)"),
        intake("side_percent", "LIFE.nutrition.intake_side", "食事摂取量（副食）", "Meal intake (side dishes)"),
        field("required_kcal", "必要栄養量：エネルギー", "Required energy", source="staff", note=T["staff"], unit="kcal", previous=prev(a.get("required_kcal"))),
        field("required_protein", "必要栄養量：たんぱく質", "Required protein", source="staff", note=T["staff"], unit="g", previous=prev(a.get("required_protein_g"))),
        field("served_kcal", "提供栄養量：エネルギー", "Energy served", source="staff", note=T["staff"], unit="kcal", previous=prev(a.get("served_kcal"))),
        field("served_protein", "提供栄養量：たんぱく質", "Protein served", source="staff", note=T["staff"], unit="g", previous=prev(a.get("served_protein_g"))),
        yes_if_recorded("LIFE.oral.pressure_sore", "褥瘡", "Pressure sore", "pressure_sore"),
        denture,
        yes_if_recorded("LIFE.oral.choking", "むせ", "Choking", "choking"),
        yes_if_recorded("LIFE.oral.dirty_teeth", "歯の汚れ", "Dirty teeth", "dirty_teeth"),
        yes_if_recorded("LIFE.oral.gum", "歯肉の腫れ・出血", "Swollen or bleeding gums", "gum_swelling_bleeding"),
    ]

    # 認知症
    dementia_dx = [d for d in profile.get("diagnoses", []) if d.get("kind") == "dementia"]
    dx_code = (dementia_dx[0].get("id") or "").split(":")[-1] if dementia_dx else None
    activity_evs = by_category.get("activity", [])
    dementia = [
        field("dementia_diagnosis", "認知症の診断", "Dementia diagnosis",
              _label(DEMENTIA_DX, dx_code if dx_code in DEMENTIA_DX else "other_dementia", lang) if dementia_dx else None, "profile" if dementia_dx else "staff",
              None if dementia_dx else T["staff"], options=[v[lang] for v in DEMENTIA_DX.values()]),
        *[field(f"vitality_{key}", f"Vitality index：{ja}", f"Vitality index: {en}", source="staff",
                note=(summarize_field("LIFE.vitality.activity", by_field["LIFE.vitality.activity"], lang) if key == "activity" and by_field.get("LIFE.vitality.activity") else T["staff"]),
                options=[o[lang] for o in choices], event_count=len(activity_evs) if key == "activity" else None) for key, ja, en, choices in VITALITY],
        field("dementia_scales", "生活・認知機能尺度、DBD13、ICFステージング", "Daily-life cognitive scale, DBD13, ICF staging", source="staff", note=T["separate"]),
    ]

    sections = [("resident", "利用者情報", "Resident", resident_info), ("basic", "基本情報", "Basic information", basic), ("overview", "総論", "Overview", overview),
                ("adl", "ADL（Barthel Index）", "ADL (Barthel Index)", adl), ("nutrition", "口腔・栄養", "Mouth and nutrition", nutrition), ("dementia", "認知症", "Dementia", dementia)]
    return {
        "form": "LIFE", "form_ref": "別紙様式2", "title_ja": "科学的介護推進に関する評価（施設サービス）", "title_en": "Assessment for scientific care promotion (facility services)",
        "resident_id": resident_id, "resident_name": r.get("name"), "resident_name_en": r.get("name_en"), "room": r.get("room"),
        "assessed_on": assessed_on.isoformat(), "period": {"start": start.isoformat(), "end": assessed_on.isoformat(), "days": days},
        "generated_at": datetime.now(settings.zone).isoformat(), "event_count": len(rows), "cited_event_ids": cited,
        "sections": [{"id": sid, "title_ja": ja, "title_en": en, "fields": fields} for sid, ja, en, fields in sections],
    }
