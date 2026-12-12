from datetime import datetime, timedelta, time
import logging
import re
from fastapi import APIRouter
from neo4j import unit_of_work
from neo4j.exceptions import Neo4jError
from app.config import settings
from app.graph import driver
from app.llm import chat_json
from app.prompts import ANSWER_SYSTEM, INTENT_SYSTEM, QUERY_SYSTEM
from app.schemas import AnswerText, IntentParams, QueryPlan, SupervisorRequest

log=logging.getLogger("okuri.supervisor")


JA_CHARS=re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
FIXED={
    "unsupported":{"ja":"記録されたケアの出来事と依頼についてはお答えできますが、予測や診断はできません。","en":"I can answer questions about recorded care events and requests, but not predictions or diagnoses."},
    "need_resident":{"ja":"利用者の名前を指定してください。","en":"Please specify a resident for a resident summary."},
    "no_reduced":{"ja":"指定した連続日数のすべてで摂取量低下が確認された利用者はいません。記録のない日は低下として扱っていません。","en":"No resident has confirmed reduced intake for every day in the requested consecutive period; missing records were not treated as low intake."},
    "no_fluid":{"ja":"指定した基準を下回る1日の水分合計はありません。記録のない日は少ないとは扱っていません。","en":"No recorded daily fluid total was below the requested threshold. Days with no fluid records were not counted as low."},
    "none":{"ja":"指定した期間に該当する確定済みの記録はありません。","en":"No matching confirmed records were found in the requested period."},
}
def _name_hint(lang):
    """English answers must use the stored romaji names, not LLM transliterations."""
    if lang!="en": return ""
    with driver.session() as session:
        names={r["name"]:r["name_en"] for r in session.run("MATCH (r:Resident) WHERE r.name_en IS NOT NULL RETURN r.name AS name, r.name_en AS name_en")}
    return f"Resident names in English (use exactly): {names}\n"

def _answer_lang(body):
    """Explicit UI language wins; otherwise answer in the language of the question."""
    return body.lang or ("ja" if JA_CHARS.search(body.question) else "en")

router=APIRouter(prefix="/supervisor",tags=["supervisor"])
OPEN=["submitted","acknowledged","in_progress"]
NAME="(replace(toLower(r.name),' ','') CONTAINS replace(toLower($resident_name),' ','') OR replace(toLower(coalesce(r.name_kana,'')),' ','') CONTAINS replace(toLower($resident_name),' ','') OR replace(toLower(coalesce(r.name_en,'')),' ','') CONTAINS replace(toLower($resident_name),' ',''))"
TEMPLATES={
"consecutive_reduced_intake":f"""MATCH (r:Resident)-[:HAS_EVENT]->(e:Event:Meal) WHERE e.status='confirmed' AND e.occurred_at>=datetime($start) AND e.occurred_at<datetime($end) AND ($meal_slot='any' OR e.meal_slot=$meal_slot) RETURN r.id AS resident_id,r.name AS resident_name,e.id AS event_id,e.meal_slot AS meal_slot,e.overall_percent AS overall_percent,e.staple_percent AS staple_percent,e.intake_level AS intake_level,date(e.occurred_at) AS day,e.occurred_at AS occurred_at,e.evidence_quote AS quote ORDER BY r.name,day""",
"open_requests":f"""MATCH (r:Resident)-[:HAS_REQUEST]->(q:Request) WHERE q.status IN $statuses AND ($resident_name IS NULL OR {NAME}) OPTIONAL MATCH (q)-[:DERIVED_FROM]->(n:SourceNote) RETURN q.id AS request_id,r.name AS resident_name,q.text AS quote,q.category AS category,q.status AS status,q.created_at AS occurred_at,n.text AS note_text ORDER BY q.created_at DESC""",
"conditions_in_range":f"""MATCH (r:Resident)-[:HAS_EVENT]->(e:Event:Condition)-[:OF_TYPE]->(t:ConditionType) WHERE e.status='confirmed' AND e.occurred_at>=datetime($since) AND ($code IS NULL OR t.code=$code) RETURN e.id AS event_id,r.name AS resident_name,e.category AS category,e.condition_code AS code,t.label_ja AS type_label,e.occurred_at AS occurred_at,e.evidence_quote AS quote ORDER BY e.occurred_at DESC""",
"behaviors_in_range":f"""MATCH (r:Resident)-[:HAS_EVENT]->(e:Event:Behavior)-[:OF_TYPE]->(t:CareIssueType) WHERE e.status='confirmed' AND e.occurred_at>=datetime($since) AND ($code IS NULL OR t.code=$code) RETURN e.id AS event_id,r.name AS resident_name,e.category AS category,e.issue_code AS code,t.label_ja AS type_label,e.time_slot AS time_slot,e.occurred_at AS occurred_at,e.evidence_quote AS quote ORDER BY e.occurred_at DESC""",
"vital_threshold":f"""MATCH (r:Resident)-[:HAS_EVENT]->(e:Event:Vital) WHERE e.status='confirmed' AND e.vital_type=$vital_type AND e.occurred_at>=datetime($since) AND ($minimum IS NULL OR e.value >= $minimum) AND ($maximum IS NULL OR e.value <= $maximum) RETURN e.id AS event_id,r.name AS resident_name,e.vital_type AS vital_type,e.value AS value,e.value2 AS value2,e.unit AS unit,e.occurred_at AS occurred_at,e.evidence_quote AS quote ORDER BY e.occurred_at DESC""",
"choking_events":f"""MATCH (r:Resident)-[:HAS_EVENT]->(e:Event:Choking) WHERE e.status='confirmed' AND e.occurred_at>=datetime($since) RETURN e.id AS event_id,r.name AS resident_name,e.trigger AS trigger,e.item_text AS item_text,e.occurred_at AS occurred_at,e.evidence_quote AS quote ORDER BY e.occurred_at DESC""",
"medication_refusals":f"""MATCH (r:Resident)-[:HAS_EVENT]->(e:Event:MedicationAdmin) WHERE e.status='confirmed' AND e.outcome='refused' AND e.occurred_at>=datetime($since) OPTIONAL MATCH (e)-[:OF_DRUG]->(d:Drug) RETURN e.id AS event_id,r.name AS resident_name,e.scheduled_time AS scheduled_time,e.drug_text AS drug_text,d.name AS drug_name,e.occurred_at AS occurred_at,e.evidence_quote AS quote ORDER BY e.occurred_at DESC""",
"incidents":f"""MATCH (r:Resident)-[:HAS_EVENT]->(e:Event:Incident) WHERE e.status='confirmed' AND e.occurred_at>=datetime($since) RETURN e.id AS event_id,r.name AS resident_name,e.incident_type AS incident_type,e.location AS location,e.injury_observed AS injury_observed,e.occurred_at AS occurred_at,e.evidence_quote AS quote ORDER BY e.occurred_at DESC""",
"low_daily_fluid":f"""MATCH (r:Resident)-[:HAS_EVENT]->(e:Event:Fluid) WHERE e.status='confirmed' AND e.amount_ml IS NOT NULL AND date(e.occurred_at)>=date($start) AND date(e.occurred_at)<date($end) WITH r,date(e.occurred_at) AS day,sum(e.amount_ml) AS total,collect(e.id) AS event_ids,collect(e.evidence_quote) AS quotes WHERE total<$threshold RETURN r.id AS resident_id,r.name AS resident_name,day,total,event_ids,quotes ORDER BY day DESC,r.name""",
"resident_summary":f"""MATCH (r:Resident) WHERE {NAME} OPTIONAL MATCH (r)-[:HAS_EVENT]->(e:Event) WHERE e.status='confirmed' AND e.occurred_at>=datetime($since) RETURN r.id AS resident_id,r.name AS resident_name,e.id AS event_id,e.category AS category,e.occurred_at AS occurred_at,e.evidence_quote AS quote,e.meal_slot AS meal_slot,e.overall_percent AS overall_percent,e.staple_percent AS staple_percent,e.amount_ml AS amount_ml,e.vital_type AS vital_type,e.value AS value,e.unit AS unit,e.outcome AS outcome,e.issue_code AS issue_code,e.condition_code AS condition_code ORDER BY e.occurred_at DESC"""
}

def _normalize(x):
    if isinstance(x,dict): return {k:_normalize(v) for k,v in x.items()}
    if isinstance(x,list): return [_normalize(v) for v in x]
    if hasattr(x,"iso_format"): return x.iso_format()
    if x is not None and x.__class__.__module__.startswith("neo4j.time"): return str(x)
    return x

def _read(tx,query,params): return [_normalize(r) for r in tx.run(query,**params).data()]
def _sources(rows):
    out=[]; seen=set()
    for row in rows:
        ids=row.get("event_ids") or ([row.get("event_id")] if row.get("event_id") else ([row.get("request_id")] if row.get("request_id") else []))
        for ident in ids:
            if ident in seen: continue
            seen.add(ident); s={k:row.get(k) for k in ("resident_name","occurred_at","quote","day","total") if row.get(k) is not None}; s["event_id" if row.get("event_id") or row.get("event_ids") else "request_id"]=ident; out.append(s)
    return out

def _int(raw,key,default,low=1,high=2160):
    try:return min(high,max(low,int(raw.get(key,default))))
    except (TypeError,ValueError):return default

async def _answer(question,rows,sources,lang,rewritten=None):
    """LLM writes the answer only from the returned rows; internal ids are stripped from the text."""
    asked=f"Question: {question}\n"+(f"Precise question: {rewritten}\n" if rewritten else "")
    answer=await chat_json(ANSWER_SYSTEM,f"Answer language: {'Japanese' if lang=='ja' else 'English'} (write answer_text only in this language; keep quoted note text verbatim)\n{_name_hint(lang)}{asked}Database rows: {rows[:ANSWER_ROW_CAP]}\nSources: {sources[:ANSWER_ROW_CAP]}",AnswerText)
    text=answer.answer_text
    for row in rows:
        for key in ("event_id","request_id","resident_id"):
            ident=row.get(key)
            if ident: text=text.replace(str(ident),"")
    return text

# --- LLM-generated Cypher (question rewrite -> Cypher), guarded to be read-only -------------
ANSWER_ROW_CAP=60; ROW_CAP=200; QUERY_TIMEOUT_S=10
FORBIDDEN=re.compile(r"\b(CREATE|MERGE|DELETE|DETACH|SET|REMOVE|DROP|CALL|FOREACH|LOAD\s+CSV|USE|GRANT|DENY|REVOKE|ALTER|RENAME|START|STOP|TERMINATE|SHOW|IMPORT)\b",re.I)
STRINGS=re.compile(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"")

class CypherRejected(ValueError): pass

def _validate_cypher(cypher):
    """Defence in depth on top of Neo4j's read-only transaction: plain reads only, one statement, bounded output."""
    q=cypher.strip().rstrip(";").strip()
    code=STRINGS.sub("''",q)   # ignore keywords that only appear inside string literals
    if ";" in code: raise CypherRejected("only one statement is allowed")
    if "//" in code or "/*" in code: raise CypherRejected("comments are not allowed")
    bad=FORBIDDEN.search(code)
    if bad: raise CypherRejected(f"{bad.group(0).upper()} is not allowed (read-only queries only)")
    if not re.match(r"(?i)^(OPTIONAL\s+MATCH|MATCH|WITH|UNWIND)\b",code): raise CypherRejected("query must start with MATCH, OPTIONAL MATCH, WITH or UNWIND")
    if not re.search(r"(?i)\bRETURN\b",code): raise CypherRejected("query must RETURN columns")
    for name in re.findall(r"\$(\w+)",code):
        if name not in {"now","today_start"}: raise CypherRejected(f"unknown parameter ${name}; only $now and $today_start exist")
    if not re.search(r"(?i)\bLIMIT\s+\d+\s*$",code): q+=f" LIMIT {ROW_CAP}"
    return q

@unit_of_work(timeout=QUERY_TIMEOUT_S)
def _read_generated(tx,query,params): return [_normalize(r) for r in tx.run(query,**params).data()[:ROW_CAP]]

async def _plan_and_run(question,now):
    """ONE LLM call interprets the question and writes Cypher. A second call happens only to repair a rejected/failed query."""
    today_start=datetime.combine(now.date(),time.min,settings.zone)
    params={"now":now.isoformat(),"today_start":today_start.isoformat()}
    prompt=f"Now: {params['now']} (Asia/Tokyo)\nQuestion: {question}"
    plan=await chat_json(QUERY_SYSTEM,prompt,QueryPlan)
    if not plan.supported or not plan.cypher: return plan,None,[]
    for attempt in range(2):
        try:
            safe=_validate_cypher(plan.cypher)
            with driver.session() as session: rows=session.execute_read(_read_generated,safe,params)
            return plan,safe,rows
        except (CypherRejected,Neo4jError) as exc:
            error=f"{type(exc).__name__}: {exc}"[:600]
            log.warning("generated cypher failed (attempt %s): %s | %s",attempt+1,error,plan.cypher)
            if attempt==1: raise CypherRejected(error)
            repaired=await chat_json(QUERY_SYSTEM,f"{prompt}\n\nYour previous query:\n{plan.cypher}\nfailed with: {error}\nReturn a corrected query.",QueryPlan)
            if not repaired.cypher: raise CypherRejected(error)
            plan=repaired

@router.post("/ask")
async def ask(body:SupervisorRequest):
    lang=_answer_lang(body); now=datetime.now(settings.zone)
    plan=None; cypher=None; rows=[]
    try: plan,cypher,rows=await _plan_and_run(body.question,now)
    except (CypherRejected,RuntimeError) as exc: log.warning("falling back to fixed templates: %s",exc)
    interpreted=plan.interpreted if plan else None
    if plan and not plan.supported:
        return {"intent":"unsupported","mode":"generated","rewritten_question":plan.reason or interpreted,"params":{},"lang":lang,"answer_text":FIXED["unsupported"][lang],"rows":[],"sources":[],"cypher_template":None}
    if not rows:
        # Nothing found (or generation failed): the vetted templates get a second look before saying "none".
        fallback=await _template_route(body,lang)
        if fallback["rows"] or cypher is None:
            return {**fallback,"mode":"template","rewritten_question":interpreted}
        return {"intent":"generated","mode":"generated","rewritten_question":interpreted,"params":{},"lang":lang,"answer_text":FIXED["none"][lang],"rows":[],"sources":[],"cypher_template":cypher}
    sources=_sources(rows)
    text=await _answer(body.question,rows,sources,lang,interpreted)
    return {"intent":"generated","mode":"generated","rewritten_question":interpreted,"params":{},"lang":lang,"answer_text":text,"rows":rows,"sources":sources,"cypher_template":cypher}

async def _template_route(body,lang):
    """The original fixed-template path: LLM picks an intent, backend runs a vetted read-only query."""
    picked=await chat_json(INTENT_SYSTEM,body.question,IntentParams)
    intent=picked.intent; raw=picked.params or {}; now=datetime.now(settings.zone); params={}
    supported=set(TEMPLATES)
    if intent not in supported: return {"intent":"unsupported","params":raw,"lang":lang,"answer_text":FIXED["unsupported"][lang],"rows":[],"sources":[],"cypher_template":None}
    if intent=="consecutive_reduced_intake":
        meal=raw.get("meal_slot",raw.get("meal","any")); meal=meal if meal in {"breakfast","lunch","dinner","any"} else "any"
        days=_int(raw,"days",3,1,14); start=now.date()-timedelta(days=days-1); end=now.date()+timedelta(days=1)
        params={"meal_slot":meal,"start":datetime.combine(start,time.min,settings.zone).isoformat(),"end":datetime.combine(end,time.min,settings.zone).isoformat()}
    elif intent=="open_requests": params={"statuses":OPEN,"resident_name":raw.get("resident_name") or None}
    elif intent in {"conditions_in_range","behaviors_in_range","choking_events","medication_refusals","incidents","vital_threshold"}:
        default=72 if intent=="vital_threshold" else 168
        hours=_int(raw,"hours",default,1,24*90)
        params={"since":(now-timedelta(hours=hours)).isoformat()}
        if intent in {"conditions_in_range","behaviors_in_range"}:
            key="condition_code" if intent=="conditions_in_range" else "issue_code"; params["code"]=raw.get(key)
        if intent=="vital_threshold":
            vt=raw.get("vital_type",raw.get("item","temperature")); vt=vt if vt in {"temperature","blood_pressure","pulse","spo2","respiration","body_weight"} else "temperature"
            minimum=raw.get("min"); maximum=raw.get("max")
            if minimum is None and vt=="temperature": minimum=37.5
            if maximum is None and vt=="spo2": maximum=92
            params.update({"vital_type":vt,"minimum":minimum,"maximum":maximum})
    elif intent=="low_daily_fluid":
        days=_int(raw,"days",1,1,90); end=now.date(); start=end-timedelta(days=days)
        params={"start":start.isoformat(),"end":end.isoformat(),"threshold":_int(raw,"threshold_ml",1000,1,10000)}
    else:
        name=str(raw.get("resident_name") or "").strip()
        if not name:return {"intent":"unsupported","params":raw,"lang":lang,"answer_text":FIXED["need_resident"][lang],"rows":[],"sources":[],"cypher_template":None}
        days=_int(raw,"days",3,1,90); params={"resident_name":name,"since":(now-timedelta(days=days)).isoformat()}
    template=TEMPLATES[intent]
    with driver.session() as session: rows=session.execute_read(_read,template,params)
    if intent=="consecutive_reduced_intake":
        days=_int(raw,"days",3,1,14); today=now.date(); windows=[[str(today-timedelta(days=days-1-i)) for i in range(days)],[str(today-timedelta(days=days-i)) for i in range(days)]]
        by={}
        for row in rows: by.setdefault(row["resident_id"],{"resident_name":row["resident_name"],"events":{}})["events"].setdefault(str(row["day"]),[]).append(row)
        rows=[]
        def reduced(e):
            return (e.get("staple_percent") is not None and e["staple_percent"]<50) or (e.get("staple_percent") is None and e.get("overall_percent") is not None and e["overall_percent"]<50) or e.get("intake_level") in {"little","none"}
        for entry in by.values():
            chosen=None
            for window in windows:
                if all(any(reduced(e) for e in entry["events"].get(day,[])) for day in window):
                    chosen=window
                    break
            if chosen:
                for day in chosen:
                    rows.extend(e for e in entry["events"][day] if reduced(e))
    sources=_sources(rows)
    if rows: text=await _answer(body.question,rows,sources,lang)
    elif intent=="consecutive_reduced_intake": text=FIXED["no_reduced"][lang]
    elif intent=="low_daily_fluid": text=FIXED["no_fluid"][lang]
    else: text=FIXED["none"][lang]
    return {"intent":intent,"params":raw,"lang":lang,"answer_text":text,"rows":rows,"sources":sources,"cypher_template":template}
