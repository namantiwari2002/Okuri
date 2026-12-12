from collections import defaultdict
from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException, Query
from app.config import settings
from app.graph import driver, node_record
from app.vocab import registry_for_api, FORM_FIELD_LABELS

router=APIRouter()
OPEN="['submitted','acknowledged','in_progress']"

def _normalize(value):
    if isinstance(value,dict): return {k:_normalize(v) for k,v in value.items()}
    if isinstance(value,list): return [_normalize(v) for v in value]
    if hasattr(value,"iso_format"): return value.iso_format()
    if value is not None and value.__class__.__module__.startswith("neo4j.time"): return str(value)
    return value

def _event_flags(events):
    """Part D facility rules. One flag per rule, listing every matching event and the days involved."""
    hits=defaultdict(list); fluids=defaultdict(list)
    today=datetime.now(settings.zone).date().isoformat()
    for e in events:
        cat=e.get("category"); day=str(e.get("occurred_at",""))[:10]
        if cat=="meal":
            staple, overall = e.get("staple_percent"), e.get("overall_percent")
            reduced=(staple is not None and staple<50) or (staple is None and overall is not None and overall<50) or e.get("intake_level") in {"little","none"}
            if reduced: hits["reduced_meal_intake"].append((day,e["id"]))
        if cat=="vital" and e.get("vital_type")=="temperature" and e.get("value") is not None and e["value"]>=37.5:
            hits["high_temperature"].append((day,e["id"]))
        if cat=="vital" and e.get("vital_type")=="spo2" and e.get("value") is not None and e["value"]<93:
            hits["low_spo2"].append((day,e["id"]))
        # Today is still in progress, so its fluid total is not judged.
        if cat=="fluid" and e.get("amount_ml") is not None and day!=today:
            fluids[day].append(e)
    for day,rows in fluids.items():
        if sum(e["amount_ml"] for e in rows)<1000:
            hits["low_daily_fluid"].extend((day,e["id"]) for e in rows)
    labels={"reduced_meal_intake":"Reduced meal intake","high_temperature":"Temperature ≥ 37.5 °C","low_spo2":"SpO₂ below 93%","low_daily_fluid":"Daily fluid below 1000 ml"}
    flags=[]
    for rule,items in hits.items():
        days=sorted({d for d,_ in items})
        flags.append({"rule":rule,"label":f"{labels[rule]} ({', '.join(d[5:].replace('-','/') for d in days)})","days":days,"event_ids":[i for _,i in items]})
    return flags

@router.get("/schema/categories")
def categories(): return registry_for_api()

@router.get("/residents")
def residents():
    with driver.session() as session:
        people=session.run(f"MATCH (r:Resident) RETURN r AS resident,COUNT {{ MATCH (r)-[:HAS_REQUEST]->(q:Request) WHERE q.status IN {OPEN} }} AS open_requests ORDER BY r.name").data()
        result=[]
        for row in people:
            resident=node_record(row["resident"])
            events=session.run("MATCH (r:Resident {id:$id})-[:HAS_EVENT]->(e:Event) WHERE e.status='confirmed' AND e.occurred_at >= datetime()-duration({days:8}) RETURN e ORDER BY e.occurred_at DESC",id=resident["id"]).data()
            evs=[node_record(x["e"]) for x in events]
            result.append({"id":resident["id"],"name":resident["name"],"name_kana":resident.get("name_kana",""),"name_en":resident.get("name_en",""),"room":resident.get("room",""),"open_requests":row["open_requests"],"flags":_event_flags(evs)})
        return result

@router.get("/residents/{resident_id}/profile")
def resident_profile(resident_id:str):
    with driver.session() as session:
        r=session.run("MATCH (r:Resident {id:$id}) RETURN r",id=resident_id).single()
        if not r: raise HTTPException(404,"Resident not found")
        resident=node_record(r["r"])
        def one(q):
            row=session.run(q,id=resident_id).single()
            return node_record(row["x"]) if row and row["x"] is not None else None
        def many(q): return [node_record(x["x"]) for x in session.run(q,id=resident_id).data() if x["x"] is not None]
        care=one("MATCH (r:Resident {id:$id})-[:HAS_CARE_LEVEL]->(x:CareLevelCert) WHERE x.valid_from<=date() AND x.valid_to>=date() RETURN x ORDER BY x.valid_from DESC LIMIT 1")
        assessment=one("MATCH (r:Resident {id:$id})-[:HAS_ASSESSMENT]->(x:Assessment) RETURN x ORDER BY x.assessed_on DESC LIMIT 1")
        plan=one("MATCH (r:Resident {id:$id})-[:HAS_CARE_PLAN]->(x:CarePlan) WHERE x.valid_to IS NULL RETURN x ORDER BY x.valid_from DESC LIMIT 1")
        diagnoses=many("MATCH (r:Resident {id:$id})-[rel:HAS_DIAGNOSIS]->(x:Diagnosis) RETURN x ORDER BY rel.rank")
        prescriptions=session.run("MATCH (r:Resident {id:$id})-[p:PRESCRIBED]->(d:Drug) RETURN d AS drug,p.times AS times,p.since AS since ORDER BY d.name",id=resident_id).data()
        allergies=session.run("MATCH (r:Resident {id:$id})-[a:ALLERGIC_TO]->(x:Allergen) RETURN x,a.reaction AS reaction",id=resident_id).data()
        doctor=one("MATCH (r:Resident {id:$id})-[:HAS_PRIMARY_DOCTOR]->(x:Doctor) RETURN x")
        manager=one("MATCH (r:Resident {id:$id})-[:HAS_CARE_MANAGER]->(x:CareManager) RETURN x")
        contacts=session.run("MATCH (r:Resident {id:$id})-[rel:HAS_EMERGENCY_CONTACT]->(x:Contact) RETURN x,rel.priority AS priority,rel.key_person AS key_person,rel.main_carer AS main_carer ORDER BY priority",id=resident_id).data()
        procedures=many("MATCH (r:Resident {id:$id})-[:RECEIVES_PROCEDURE]->(x:MedicalProcedure) RETURN x ORDER BY x.code")
    return {"resident":resident,"care_level":care,"latest_assessment":assessment,"care_plan":plan,"diagnoses":diagnoses,"prescriptions":[{"drug":node_record(x["drug"]),"times":x["times"],"since":_normalize(x["since"])} for x in prescriptions],"allergies":[{"allergen":node_record(x["x"]),"reaction":x["reaction"]} for x in allergies],"doctor":doctor,"care_manager":manager,"contacts":[{"contact":node_record(x["x"]),"priority":x["priority"],"key_person":x["key_person"],"main_carer":x["main_carer"]} for x in contacts],"procedures":procedures}

# LIFE preview summary templates. Facts only: averages, counts, latest values. Never scores.
PREVIEW_TEXT={
    "ja":{"avg":"{what} 平均 {avg}% ({n}件)","count":"記録 {n}件","yes":"{what} あり {n}件","weight":"最新体重 {v} kg",
          "assist":"介助区分 {items}","fluid":"水分日合計 {items}","item":"{k} {v}件",
          "overall":"全体","staple":"主食","side":"副食","choking":"むせ","pressure_sore":"褥瘡の記録","dirty_teeth":"歯の汚れの記録","gum":"歯肉の腫れ・出血の記録",
          "note":"スコアは職員が評価します。Okuri は記録された根拠のみを示します。",
          "levels":{"independent":"自立","supervised":"見守り","partial_assist":"一部介助","full_assist":"全介助"}},
    "en":{"avg":"{what} avg {avg}% ({n} record(s))","count":"{n} record(s)","yes":"{what}: yes, {n} record(s)","weight":"Latest weight {v} kg",
          "assist":"Help level: {items}","fluid":"Daily fluid totals: {items}","item":"{k} {v}",
          "overall":"Overall","staple":"Staple","side":"Side dishes","choking":"Choking","pressure_sore":"Pressure sore","dirty_teeth":"Dirty teeth","gum":"Gum swelling/bleeding",
          "note":"Scores are assigned by staff; Okuri lists recorded evidence only.",
          "levels":{"independent":"independent","supervised":"supervised","partial_assist":"partial help","full_assist":"full help"}},
}

PERCENT_FIELDS={"intake_overall":("overall_percent","overall"),"intake_staple":("staple_percent","staple"),"intake_side":("side_percent","side")}
YES_FIELDS={"LIFE.oral.choking":"choking","LIFE.oral.pressure_sore":"pressure_sore","LIFE.oral.dirty_teeth":"dirty_teeth","LIFE.oral.gum":"gum"}

def summarize_field(fid,evs,lang):
    """Factual one-line summary of the events mapped to one form field (newest first). Shared by the LIFE preview and the printable form."""
    T=PREVIEW_TEXT[lang]
    count_text=T["count"].format(n=len(evs))
    suffix=fid.rsplit(".",1)[-1]
    if fid.startswith("LIFE.nutrition.") and suffix in PERCENT_FIELDS:
        prop,what=PERCENT_FIELDS[suffix]
        values=[e[prop] for e in evs if e.get(prop) is not None]
        return T["avg"].format(what=T[what],avg=f"{sum(values)/len(values):.0f}",n=len(values)) if values else count_text
    if fid in YES_FIELDS: return T["yes"].format(what=T[YES_FIELDS[fid]],n=len(evs))
    if fid=="LIFE.nutrition.weight": return T["weight"].format(v=evs[0].get("value"))
    if fid=="F2.adl.mobility" or fid.startswith("LIFE.adl."):
        counts=defaultdict(int)
        for e in evs:
            if e.get("assistance_level"): counts[e["assistance_level"]]+=1
        items=", ".join(T["item"].format(k=T["levels"].get(k,k),v=v) for k,v in sorted(counts.items()))
        return T["assist"].format(items=items) if counts else count_text
    if fid=="DAILY.fluids":
        totals=defaultdict(int)
        for e in evs:
            if e.get("amount_ml") is not None: totals[str(e.get("occurred_at",""))[:10]]+=e["amount_ml"]
        items=", ".join(f"{d[5:].replace('-','/')}: {n}ml" for d,n in sorted(totals.items()))
        return T["fluid"].format(items=items) if totals else count_text
    return count_text

@router.get("/residents/{resident_id}/life-preview")
def life_preview(resident_id:str,days:int=Query(default=30,ge=1,le=365),lang:str=Query(default="ja",pattern="^(ja|en)$")):
    T=PREVIEW_TEXT[lang]
    with driver.session() as session:
        resident=session.run("MATCH (r:Resident {id:$id}) RETURN r",id=resident_id).single()
        if not resident: raise HTTPException(404,"Resident not found")
        rows=session.run("MATCH (r:Resident {id:$id})-[:HAS_EVENT]->(e:Event)-[:MAPS_TO]->(f:FormField) WHERE e.status='confirmed' AND e.occurred_at>=datetime()-duration({days:$days}) RETURN f.id AS fid,e ORDER BY e.occurred_at DESC",id=resident_id,days=days).data()
    grouped=defaultdict(list)
    for row in rows: grouped[row["fid"]].append(node_record(row["e"]))
    fields=[]
    for fid,evs in grouped.items():
        summary=summarize_field(fid,evs,lang)
        labels=FORM_FIELD_LABELS.get(fid,("","",fid,fid))
        fields.append({"form_field_id":fid,"label_ja":labels[2],"label_en":labels[3],"summary":summary,"event_count":len(evs),"event_ids":[e["id"] for e in evs],"latest_at":evs[0].get("occurred_at")})
    return {"fields":fields,"note":T["note"]}

@router.get("/residents/{resident_id}/timeline")
def resident_timeline(resident_id:str,days:int=Query(default=7,ge=1,le=365)):
    with driver.session() as session:
        resident=session.run("MATCH (r:Resident {id:$id}) RETURN r",id=resident_id).single()
        if not resident: raise HTTPException(404,"Resident not found")
        evs=session.run("MATCH (r:Resident {id:$id})-[:HAS_EVENT]->(e:Event) WHERE e.occurred_at>=datetime()-duration({days:$days}) RETURN e ORDER BY e.occurred_at DESC",id=resident_id,days=days).data()
        reqs=session.run("MATCH (r:Resident {id:$id})-[:HAS_REQUEST]->(q:Request) WHERE q.created_at>=datetime()-duration({days:$days}) RETURN q ORDER BY q.created_at DESC",id=resident_id,days=days).data()
    return {"resident":node_record(resident["r"]),"events":[node_record(x["e"]) for x in evs],"requests":[node_record(x["q"]) for x in reqs]}

@router.get("/staff")
def staff():
    with driver.session() as session: rows=session.run("MATCH (s:Staff) RETURN s ORDER BY s.name").data()
    return [node_record(x["s"]) for x in rows]
