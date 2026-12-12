from datetime import datetime, timedelta, time
from uuid import uuid4
import re
from fastapi import APIRouter, HTTPException
from app.config import settings
from app.graph import driver
from app.llm import chat_json
from app.prompts import EXTRACTION_SYSTEM
from app.schemas import DraftEvent, ExtractRequest, ConfirmRequest, ExtractionResult, coerce_event
from app.vocab import CATEGORY_INFO, form_fields_for_event, FORM_FIELD_LABELS, CONDITION_LABELS, CARE_ISSUE_LABELS

router = APIRouter(prefix="/notes", tags=["notes"])
SLOT_HOUR={"early_morning":5,"morning":9,"noon":12,"afternoon":15,"evening":18,"night":2}
UNITS={"temperature":"C","blood_pressure":"mmHg","pulse":"bpm","spo2":"%","respiration":"/min","body_weight":"kg"}

def _time_for_event(raw, evidence, recorded):
    text=evidence or ""
    m=re.search(r"(?<!\d)([01]?\d|2[0-3])\s*(?:時|:)(?:([0-5]\d))?", text)
    if m:
        hour=int(m.group(1)); minute=int(m.group(2) or 0)
        stated_at=datetime.combine(recorded.date(),time(hour,minute),settings.zone)
        # A reported event already happened: a clock time later than now means the previous day.
        if stated_at>recorded: stated_at-=timedelta(days=1)
        return stated_at,True,None
    slot=raw.get("time_slot")
    if slot is None:
        for token, name in [("早朝","early_morning"),("朝","morning"),("午前","morning"),("昼","noon"),("お昼","noon"),("午後","afternoon"),("夕方","evening"),("夜中","night"),("深夜","night"),("夜","night")]:
            if token in text: slot=name; break
    if slot in SLOT_HOUR:
        day=recorded.date()
        if slot=="night" and recorded.hour<12: day-=timedelta(days=1)
        # A period later than now (e.g. "お昼" said at 11:50) is capped at the note time, never in the future.
        return min(datetime.combine(day,time(SLOT_HOUR[slot]),settings.zone),recorded),False,slot
    return recorded,False,None

HELP_WORDS=re.compile(r"自立|見守|介助|一人で|ひとりで|独力|自力|independent|supervis|assist|by (?:her|him)self|on (?:her|his) own",re.I)
MEAL_WORDS=[("おやつ","snack"),("間食","snack"),("朝","breakfast"),("breakfast","breakfast"),("昼","lunch"),("ランチ","lunch"),("lunch","lunch"),("夕","dinner"),("晩","dinner"),("夜ごはん","dinner"),("夜ご飯","dinner"),("dinner","dinner"),("snack","snack")]

def _meal_slot(quote, recorded):
    """Backup when the LLM leaves meal_slot empty: a meal word in the quote, else the time the note was recorded."""
    text=(quote or "").lower()
    for word,slot in MEAL_WORDS:
        if word in text: return slot
    minutes=recorded.hour*60+recorded.minute
    return "breakfast" if minutes<10*60+30 else "lunch" if minutes<14*60+30 else "snack" if minutes<16*60+30 else "dinner"

def _resident_context(session, resident_id):
    """Profile facts that help the LLM understand words (diet form, drug names). Never copied into events."""
    row=session.run("""MATCH (r:Resident {id:$id})
        OPTIONAL MATCH (r)-[:HAS_CARE_PLAN]->(p:CarePlan) WHERE p.valid_to IS NULL
        OPTIONAL MATCH (r)-[rx:PRESCRIBED]->(d:Drug)
        RETURN r.name AS name, p.staple_form AS staple, p.side_dish_form AS side, p.thickener AS thickener, p.mobility_method AS mobility, p.toileting_method AS toileting,
               collect(DISTINCT d.name + ' ' + coalesce(reduce(t='', x IN rx.times | t + x + ' '), '')) AS drugs""",id=resident_id).single()
    if not row: return None
    return (f"Resident: {row['name']}. Care plan: staple {row['staple']}, side dishes {row['side']}, thickener {row['thickener']}, "
            f"mobility {row['mobility']}, toileting {row['toileting']}. Prescribed: {', '.join(x.strip() for x in row['drugs']) or 'none'}.")

@router.post("/extract")
async def extract(body: ExtractRequest):
    with driver.session() as session:
        context=_resident_context(session,body.resident_id)
        if context is None: raise HTTPException(404,"Resident not found")
        if not session.run("MATCH (s:Staff {id:$id}) RETURN s",id=body.staff_id).single(): raise HTTPException(404,"Staff not found")
    now=datetime.now(settings.zone); drafts=[]
    message=f"Note recorded at: {now:%Y-%m-%d %H:%M} (Asia/Tokyo)\nResident profile (context only, never copy into events): {context}\nNote: {body.text}"
    result=await chat_json(EXTRACTION_SYSTEM,message,ExtractionResult)
    for raw in result.events:
        if raw.get("category")=="meal" and not raw.get("meal_slot"):
            raw["meal_slot"]=_meal_slot(raw.get("evidence_quote") or body.text,now)
        # Decision 25: the help level is stored only when the speaker says it; guiding (誘導) or accompanying is not a level.
        if raw.get("assistance_level") and not HELP_WORDS.search(raw.get("evidence_quote") or ""): raw["assistance_level"]=None
        clean=coerce_event(raw,body.text,demote=False)
        occurred,stated,slot=_time_for_event(clean,clean.get("evidence_quote"),now)
        clean["occurred_at"]=occurred.isoformat(); clean["time_stated"]=stated; clean["time_slot"]=slot
        clean.setdefault("temp_id",str(uuid4()))
        try: drafts.append(DraftEvent.model_validate(clean))
        except Exception:
            drafts.append(DraftEvent(category="other",note=clean.get("evidence_quote") or body.text,evidence_quote=clean.get("evidence_quote") or body.text,occurred_at=occurred,time_stated=stated,time_slot=slot))
    note_id=str(uuid4()); created=now.isoformat()
    with driver.session() as session:
        session.run("""MATCH (r:Resident {id:$rid}),(s:Staff {id:$sid}) CREATE (n:SourceNote {id:$id,text:$text,normalized_text:$norm,author_type:'staff',language:$lang,created_at:datetime($created),status:'draft'}) CREATE (n)-[:ABOUT]->(r) CREATE (n)-[:RECORDED_BY]->(s)""",rid=body.resident_id,sid=body.staff_id,id=note_id,text=body.text,lang="ja" if any(ord(c)>127 for c in body.text) else "en",created=created,norm=result.normalized_text).consume()
    return {"note_id":note_id,"resident_id":body.resident_id,"text":body.text,"normalized_text":result.normalized_text,"events":[e.model_dump(mode="json") for e in drafts]}

@router.post("/{note_id}/confirm")
def confirm(note_id: str, body: ConfirmRequest):
    now=datetime.now(settings.zone)
    with driver.session() as session:
        note=session.run("MATCH (n:SourceNote {id:$id}) RETURN n",id=note_id).single()
        if not note: raise HTTPException(404,"Note not found")
        prior=session.run("MATCH (n:SourceNote {id:$id})<-[:DERIVED_FROM]-(e:Event) RETURN e.id AS id ORDER BY id",id=note_id).data()
        if note["n"].get("status")=="confirmed" or prior: return {"note_id":note_id,"saved_event_ids":[r["id"] for r in prior]}
        resident=session.run("MATCH (n:SourceNote {id:$id})-[:ABOUT]->(r:Resident) RETURN r.id AS id",id=note_id).single()["id"]
        saved=[]; meal_ids=[]; choking_ids=[]
        for ix,event in enumerate(body.events):
            data=coerce_event(event.model_dump(mode="python",exclude_none=False,exclude={"temp_id"}),event.evidence_quote)
            category=data["category"]; label=CATEGORY_INFO[category][0]
            eid=f"{note_id}:{event.temp_id or ix}"; occurred=data.get("occurred_at") or now
            if isinstance(occurred,str): occurred=datetime.fromisoformat(occurred)
            if occurred.tzinfo is None: occurred=occurred.replace(tzinfo=settings.zone)
            props={k:v for k,v in data.items() if k not in {"category","temp_id"} and v is not None}
            props.update({"id":eid,"category":category,"status":"confirmed","occurred_at":occurred.isoformat(),"recorded_at":now.isoformat()})
            session.run(f"""MATCH (n:SourceNote {{id:$nid}})-[:ABOUT]->(r:Resident) MERGE (e:Event:{label} {{id:$eid}}) SET e += $props, e.occurred_at=datetime($occurred),e.recorded_at=datetime($recorded) MERGE (r)-[:HAS_EVENT]->(e) MERGE (e)-[:DERIVED_FROM]->(n)""",nid=note_id,eid=eid,props=props,occurred=occurred.isoformat(),recorded=now.isoformat()).consume()
            for field_id in form_fields_for_event(category,data):
                session.run("MATCH (e:Event {id:$eid}) MATCH (f:FormField {id:$fid}) MERGE (e)-[:MAPS_TO]->(f)",eid=eid,fid=field_id).consume()
            if category in {"condition","behavior"}:
                vocab=CONDITION_LABELS if category=="condition" else CARE_ISSUE_LABELS
                code=data.get("condition_code" if category=="condition" else "issue_code")
                ja,en=vocab[code]
                lab="ConditionType" if category=="condition" else "CareIssueType"
                session.run(f"MATCH (e:Event {{id:$eid}}) MERGE (v:{lab} {{code:$code}}) ON CREATE SET v.label_ja=$ja,v.label_en=$en MERGE (e)-[:OF_TYPE]->(v)",eid=eid,code=code,ja=ja,en=en).consume()
            if category in {"meal","fluid","choking","mobility","excretion","bathing"}:
                session.run("MATCH (r:Resident {id:$rid})-[:HAS_CARE_PLAN]->(p:CarePlan) WHERE p.valid_from <= date($day) AND (p.valid_to IS NULL OR p.valid_to >= date($day)) WITH p ORDER BY p.valid_from DESC LIMIT 1 MATCH (e:Event {id:$eid}) MERGE (e)-[:UNDER_PLAN]->(p)",rid=resident,day=occurred.date().isoformat(),eid=eid).consume()
            if category=="medication" and data.get("drug_text"):
                session.run("MATCH (r:Resident {id:$rid})-[p:PRESCRIBED]->(d:Drug) WHERE toLower(replace(d.name,' ',''))=toLower(replace($name,' ','')) AND (p.until IS NULL OR date(p.until)>=date($day)) WITH d MATCH (e:Event {id:$eid}) MERGE (e)-[:OF_DRUG]->(d)",rid=resident,name=data["drug_text"],day=occurred.date().isoformat(),eid=eid).consume()
            if category=="meal": meal_ids.append(eid)
            if category=="choking": choking_ids.append(eid)
            saved.append(eid)
        for cid in choking_ids:
            for mid in meal_ids: session.run("MATCH (c:Event:Choking {id:$cid}),(m:Event:Meal {id:$mid}) MERGE (c)-[:DURING]->(m)",cid=cid,mid=mid).consume()
        session.run("MATCH (n:SourceNote {id:$id}) SET n.status='confirmed'",id=note_id).consume()
    return {"note_id":note_id,"saved_event_ids":sorted(saved)}
