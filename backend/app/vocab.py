"""Single source of truth for care-event and form-field vocabularies."""
from __future__ import annotations

# Field spec: name, wire type, required, optional enum values, unit, min, max.
ENUMS = {
    "meal_slot": ["breakfast", "lunch", "dinner", "snack"],
    "intake_level": ["all", "most", "half", "little", "none"],
    "drink": ["water", "tea", "juice", "milk", "soup", "supplement", "other"],
    "thickener": ["none", "thin", "medium", "thick"],
    "trigger": ["liquid", "solid", "saliva", "unknown"],
    "vital_type": ["temperature", "blood_pressure", "pulse", "spo2", "respiration", "body_weight"],
    "excretion_type": ["urine", "stool", "unspecified"],
    "method": ["toilet", "portable_toilet", "urinal", "diaper", "rehab_pants", "independent_walk", "cane", "walker", "wheelchair", "bedridden"],
    "amount": ["small", "normal", "large"],
    "stool_form": ["hard", "normal", "soft", "watery"],
    "movement": ["walking", "transfer", "stairs"],
    "bath_type": ["general_bath", "machine_bath", "shower", "bed_bath"],
    "task": ["oral_care", "denture_care", "face_wash", "hair", "shaving", "nail_care"],
    "outcome": ["done", "partial", "declined", "cancelled", "taken", "refused", "missed"],
    "sleep_type": ["night", "nap"],
    "quality": ["slept_well", "woke_during", "could_not_sleep"],
    "issue_code": ["hallucination", "agitation", "restlessness", "delusion", "violence", "care_resistance", "wandering", "dangerous_behavior", "unhygienic_behavior", "communication_difficulty"],
    "condition_code": ["cough", "phlegm", "runny_nose", "nausea", "vomiting", "pain_reported", "fever_reported", "itching", "rash", "pressure_sore", "bruise_or_skin_tear", "swelling", "dizziness", "shortness_of_breath", "dirty_teeth", "gum_swelling_bleeding", "other"],
    "incident_type": ["fall", "near_fall", "found_on_floor"],
    "activity_type": ["rehab", "recreation", "walk_exercise", "outing", "family_visit"],
    "assistance_level": ["independent", "supervised", "partial_assist", "full_assist"],
}

# Common Japanese labels for API editors.
JA = {
    "breakfast":"朝食", "lunch":"昼食", "dinner":"夕食", "snack":"間食", "all":"全部", "most":"ほとんど", "half":"半分", "little":"少し", "none":"なし",
    "water":"水", "tea":"お茶", "juice":"ジュース", "milk":"牛乳", "soup":"汁物", "supplement":"栄養補助飲料", "other":"その他", "none":"なし", "thin":"薄い", "medium":"中間", "thick":"濃い",
    "liquid":"液体", "solid":"固形物", "saliva":"唾液", "unknown":"不明", "temperature":"体温", "blood_pressure":"血圧", "pulse":"脈拍", "spo2":"血中酸素飽和度", "respiration":"呼吸数", "body_weight":"体重",
    "urine":"尿", "stool":"便", "unspecified":"不明（未記載）", "toilet":"トイレ", "portable_toilet":"ポータブルトイレ", "urinal":"尿器", "diaper":"おむつ", "rehab_pants":"リハビリパンツ", "independent_walk":"独歩", "cane":"杖", "walker":"歩行器", "wheelchair":"車椅子", "bedridden":"寝たきり",
    "small":"少量", "normal":"普通", "large":"多量", "hard":"硬便", "soft":"軟便", "watery":"水様便", "walking":"歩行", "transfer":"移乗", "stairs":"階段", "general_bath":"一般浴", "machine_bath":"機械浴", "shower":"シャワー浴", "bed_bath":"清拭",
    "oral_care":"口腔ケア", "denture_care":"義歯ケア", "face_wash":"洗顔", "hair":"整髪", "shaving":"ひげそり", "nail_care":"爪切り", "done":"実施", "partial":"一部実施", "declined":"拒否", "cancelled":"中止", "taken":"服用", "refused":"拒薬", "missed":"未服用",
    "night":"夜間", "nap":"昼寝", "slept_well":"よく眠れた", "woke_during":"途中覚醒", "could_not_sleep":"眠れなかった", "hallucination":"幻覚", "agitation":"興奮", "restlessness":"落ち着きのなさ", "delusion":"妄想", "violence":"暴力", "care_resistance":"介護抵抗", "wandering":"徘徊", "dangerous_behavior":"危険行動", "unhygienic_behavior":"不潔行為", "communication_difficulty":"意思疎通困難",
    "cough":"咳", "phlegm":"痰", "runny_nose":"鼻水", "nausea":"吐き気", "vomiting":"嘔吐", "pain_reported":"痛み", "fever_reported":"発熱の訴え", "itching":"かゆみ", "rash":"発疹", "pressure_sore":"褥瘡", "bruise_or_skin_tear":"あざ・皮膚損傷", "swelling":"腫れ", "dizziness":"めまい", "shortness_of_breath":"息切れ", "dirty_teeth":"歯の汚れ", "gum_swelling_bleeding":"歯肉の腫れ・出血", "fall":"転倒", "near_fall":"転倒しかけ", "found_on_floor":"床上発見", "rehab":"リハビリ", "recreation":"レクリエーション", "walk_exercise":"散歩・歩行運動", "outing":"外出", "family_visit":"家族面会", "independent":"自立", "supervised":"見守り", "partial_assist":"一部介助", "full_assist":"全介助"
}

FIELD_DEFS = {
    "meal": [("meal_slot","enum",True,"meal_slot",None,None,None),("overall_percent","int",False,None,"%",0,100),("staple_percent","int",False,None,"%",0,100),("side_percent","int",False,None,"%",0,100),("intake_level","enum",False,"intake_level",None,None,None),("assistance_level","enum",False,"assistance_level",None,None,None)],
    "fluid": [("amount_ml","int",False,None,"ml",0,None),("drink","enum",False,"drink",None,None,None),("thickener","enum",False,"thickener",None,None,None)],
    "choking": [("trigger","enum",True,"trigger",None,None,None),("item_text","text",False,None,None,None,None)],
    "vital": [("vital_type","enum",True,"vital_type",None,None,None),("value","float",True,None,None,None,None),("value2","float",False,None,"mmHg",None,None),("unit","text",True,None,None,None,None)],
    "excretion": [("excretion_type","enum",True,"excretion_type",None,None,None),("method","enum",False,"method",None,None,None),("incontinence","bool",False,None,None,None,None),("amount","enum",False,"amount",None,None,None),("stool_form","enum",False,"stool_form",None,None,None),("assistance_level","enum",False,"assistance_level",None,None,None)],
    "mobility": [("movement","enum",True,"movement",None,None,None),("method","enum",False,"method",None,None,None),("destination","text",False,None,None,None,None),("assistance_level","enum",False,"assistance_level",None,None,None)],
    "bathing": [("bath_type","enum",False,"bath_type",None,None,None),("outcome","enum",True,"outcome",None,None,None),("assistance_level","enum",False,"assistance_level",None,None,None)],
    "hygiene": [("task","enum",True,"task",None,None,None),("outcome","enum",True,"outcome",None,None,None),("assistance_level","enum",False,"assistance_level",None,None,None)],
    "dressing": [("outcome","enum",True,"outcome",None,None,None),("assistance_level","enum",False,"assistance_level",None,None,None)],
    "medication": [("outcome","enum",True,"outcome",None,None,None),("scheduled_time","time",False,None,None,None,None),("drug_text","text",False,None,None,None,None),("assistance_level","enum",False,"assistance_level",None,None,None)],
    "sleep": [("sleep_type","enum",True,"sleep_type",None,None,None),("quality","enum",False,"quality",None,None,None),("wake_count","int",False,None,None,0,None),("hours","float",False,None,"hours",0,None)],
    "behavior": [("issue_code","enum",True,"issue_code",None,None,None)],
    "condition": [("condition_code","enum",True,"condition_code",None,None,None),("body_site","text",False,None,None,None,None),("severity_words","text",False,None,None,None,None)],
    "incident": [("incident_type","enum",True,"incident_type",None,None,None),("location","text",False,None,None,None,None),("injury_observed","bool",False,None,None,None,None)],
    "activity": [("activity_type","enum",True,"activity_type",None,None,None),("outcome","enum",True,"outcome",None,None,None)],
    "other": [("note","text",True,None,None,None,None)],
}

CATEGORY_INFO = {
    "meal":("Meal","食事"),"fluid":("Fluid","水分"),"choking":("Choking","むせ"),"vital":("Vital","バイタル"),"excretion":("Excretion","排泄"),"mobility":("Mobility","移動・移乗"),"bathing":("Bathing","入浴"),"hygiene":("Hygiene","整容・口腔"),"dressing":("Dressing","更衣"),"medication":("MedicationAdmin","服薬"),"sleep":("Sleep","睡眠"),"behavior":("Behavior","療養上の問題"),"condition":("Condition","身体の様子"),"incident":("Incident","事故・ヒヤリ"),"activity":("Activity","活動"),"other":("Other","その他")
}

FIELD_CHOICES = {
    ("excretion","method"): ["toilet","portable_toilet","urinal","diaper","rehab_pants"],
    ("mobility","method"): ["independent_walk","cane","walker","wheelchair","bedridden"],
    ("bathing","outcome"): ["done","partial","declined","cancelled"],
    ("hygiene","outcome"): ["done","partial","declined"],
    ("dressing","outcome"): ["done","partial","declined"],
    ("medication","outcome"): ["taken","partial","refused","missed"],
    ("activity","outcome"): ["done","partial","declined"],
}


def choices_for(category, name, enum):
    return FIELD_CHOICES.get((category,name), ENUMS[enum])

CATEGORY_MAPS = {
    "meal":["LIFE.nutrition.intake_overall","LIFE.nutrition.intake_staple","LIFE.nutrition.intake_side","LIFE.adl.eating"],
    "fluid":["DAILY.fluids"], "choking":["LIFE.oral.choking"], "vital":["DAILY.vitals","LIFE.nutrition.weight"],
    "excretion":["LIFE.adl.toileting","LIFE.adl.bowel","LIFE.adl.bladder","F2.adl.excretion"],
    "mobility":["LIFE.adl.walking","LIFE.adl.transfer","LIFE.adl.stairs","F2.adl.mobility"],
    "bathing":["LIFE.adl.bathing","F2.adl.bathing"],"hygiene":["LIFE.adl.grooming","F2.adl.oral"],"dressing":["LIFE.adl.dressing"],
    "medication":["F2.adl.medication"],"sleep":["DAILY.sleep"],"behavior":["F2.care_issues"],
    "condition":["LIFE.oral.pressure_sore","LIFE.oral.dirty_teeth","LIFE.oral.gum","DAILY.condition"],"incident":["DAILY.incident"],
    "activity":["LIFE.vitality.activity"],"other":[]
}

FORM_FIELD_LABELS = {
    "LIFE.nutrition.intake_overall":("LIFE","栄養・食事","食事摂取量（全体）","Meal intake (overall)"),"LIFE.nutrition.intake_staple":("LIFE","栄養・食事","食事摂取量（主食）","Meal intake (staple)"),"LIFE.nutrition.intake_side":("LIFE","栄養・食事","食事摂取量（副食）","Meal intake (side dish)"),"LIFE.adl.eating":("LIFE","ADL","食事","Eating"),"DAILY.fluids":("DAILY","水分","水分摂取","Fluid intake"),"LIFE.oral.choking":("LIFE","口腔","むせ","Choking"),"DAILY.vitals":("DAILY","バイタル","バイタル測定","Vital signs"),"LIFE.nutrition.weight":("LIFE","栄養・食事","体重","Body weight"),"LIFE.adl.toileting":("LIFE","ADL","トイレ動作","Toileting"),"LIFE.adl.bowel":("LIFE","ADL","排便","Bowel movement"),"LIFE.adl.bladder":("LIFE","ADL","排尿","Urination"),"F2.adl.excretion":("F2","ADL","排泄","Excretion"),"LIFE.adl.walking":("LIFE","ADL","平地歩行","Walking"),"LIFE.adl.transfer":("LIFE","ADL","移乗","Transfer"),"LIFE.adl.stairs":("LIFE","ADL","階段","Stairs"),"F2.adl.mobility":("F2","ADL","移動方法","Mobility"),"LIFE.adl.bathing":("LIFE","ADL","入浴","Bathing"),"F2.adl.bathing":("F2","ADL","入浴","Bathing"),"LIFE.adl.grooming":("LIFE","ADL","整容","Grooming"),"F2.adl.oral":("F2","ADL","口腔清潔","Oral care"),"LIFE.adl.dressing":("LIFE","ADL","更衣","Dressing"),"F2.adl.medication":("F2","ADL","服薬管理","Medication management"),"DAILY.sleep":("DAILY","睡眠","睡眠","Sleep"),"F2.care_issues":("F2","療養上の問題","療養上の問題","Care issues"),"LIFE.oral.pressure_sore":("LIFE","口腔・栄養","褥瘡","Pressure sore"),"LIFE.oral.dirty_teeth":("LIFE","口腔","歯の汚れ","Dirty teeth"),"LIFE.oral.gum":("LIFE","口腔","歯肉","Gums"),"DAILY.condition":("DAILY","身体の様子","身体の様子","Condition"),"DAILY.incident":("DAILY","事故","事故・ヒヤリ","Incident"),"LIFE.vitality.activity":("LIFE","Vitality Index","活動","Activity")
}

CONDITION_LABELS = {"cough":("咳","Cough"),"phlegm":("痰","Phlegm"),"runny_nose":("鼻水","Runny nose"),"nausea":("吐き気","Nausea"),"vomiting":("嘔吐","Vomiting"),"pain_reported":("痛み","Pain reported"),"fever_reported":("発熱の訴え","Fever reported"),"itching":("かゆみ","Itching"),"rash":("発疹","Rash"),"pressure_sore":("褥瘡","Pressure sore"),"bruise_or_skin_tear":("あざ・皮膚損傷","Bruise or skin tear"),"swelling":("腫れ","Swelling"),"dizziness":("めまい","Dizziness"),"shortness_of_breath":("息切れ","Shortness of breath"),"dirty_teeth":("歯の汚れ","Dirty teeth"),"gum_swelling_bleeding":("歯肉の腫れ・出血","Gum swelling or bleeding"),"other":("その他","Other")}
CARE_ISSUE_LABELS = {"hallucination":("幻覚","Hallucination"),"agitation":("興奮","Agitation"),"restlessness":("落ち着きのなさ","Restlessness"),"delusion":("妄想","Delusion"),"violence":("暴力","Violence"),"care_resistance":("介護抵抗","Care resistance"),"wandering":("徘徊","Wandering"),"dangerous_behavior":("危険行動","Dangerous behavior"),"unhygienic_behavior":("不潔行為","Unhygienic behavior"),"communication_difficulty":("意思疎通困難","Communication difficulty")}


def form_fields_for_event(category, values):
    """Return only mappings backed by a fact actually present in the event."""
    fields = list(CATEGORY_MAPS[category])
    if category == "meal":
        fields = []
        if values.get("overall_percent") is not None or values.get("intake_level") is not None: fields.append("LIFE.nutrition.intake_overall")
        if values.get("staple_percent") is not None: fields.append("LIFE.nutrition.intake_staple")
        if values.get("side_percent") is not None: fields.append("LIFE.nutrition.intake_side")
        if values.get("assistance_level") is not None: fields.append("LIFE.adl.eating")
    elif category == "vital":
        fields = ["DAILY.vitals"]
        if values.get("vital_type") == "body_weight": fields.append("LIFE.nutrition.weight")
    elif category == "excretion":
        fields = ["LIFE.adl.toileting", "F2.adl.excretion"]
        bladder_or_bowel = {"urine": "LIFE.adl.bladder", "stool": "LIFE.adl.bowel"}.get(values.get("excretion_type"))
        if bladder_or_bowel: fields.append(bladder_or_bowel)
    elif category == "mobility":
        fields = ["F2.adl.mobility"]
        movement = values.get("movement")
        fields.append({"walking":"LIFE.adl.walking","transfer":"LIFE.adl.transfer","stairs":"LIFE.adl.stairs"}.get(movement))
        fields = [f for f in fields if f]
    elif category == "condition":
        fields = ["DAILY.condition"]
        code = values.get("condition_code")
        specific = {"pressure_sore":"LIFE.oral.pressure_sore","dirty_teeth":"LIFE.oral.dirty_teeth","gum_swelling_bleeding":"LIFE.oral.gum"}.get(code)
        if specific: fields.append(specific)
    elif category == "fluid" and values.get("amount_ml") is None:
        fields = []
    return fields


def registry_for_api():
    result=[]
    for category,(label,label_ja) in CATEGORY_INFO.items():
        fields=[]
        for name,typ,required,enum,unit,minimum,maximum in FIELD_DEFS[category]:
            spec={"name":name,"type":typ,"required":required}
            if enum:
                spec["options"]=[{"value":v,"label_ja":JA.get(v,v),"label_en":v.replace("_"," ").title()} for v in choices_for(category,name,enum)]
            if unit: spec["unit"]=unit
            if minimum is not None: spec["min"]=minimum
            if maximum is not None: spec["max"]=maximum
            fields.append(spec)
        result.append({"category":category,"label":label,"label_ja":label_ja,"label_en":label,"fields":fields,"maps_to":CATEGORY_MAPS[category]})
    return result
