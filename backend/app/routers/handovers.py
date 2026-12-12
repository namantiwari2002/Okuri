from datetime import datetime, timedelta
from uuid import uuid4

from fastapi import APIRouter, HTTPException

from app.config import settings
from app.graph import driver, node_record
from app.llm import chat_json
from app.prompts import HANDOVER_SYSTEM
from app.schemas import HandoverRequest, HandoverText

STATUS_TEXT={"ja":{"submitted":"未対応","acknowledged":"確認済み","in_progress":"対応中"},"en":{"submitted":"submitted","acknowledged":"acknowledged","in_progress":"in progress"}}

router = APIRouter(prefix="/handovers", tags=["handovers"])


def _normalize(value):
    if isinstance(value, dict):
        return {k: _normalize(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_normalize(v) for v in value]
    if hasattr(value, "iso_format"):
        return value.iso_format()
    if value is not None and value.__class__.__module__.startswith("neo4j.time"):
        return str(value)
    return value


def _get_facts(tx, since):
    events = tx.run('''MATCH (r:Resident)-[:HAS_EVENT]->(e:Event)-[:DERIVED_FROM]->(n:SourceNote)
      WHERE e.status='confirmed' AND e.occurred_at >= datetime($since)
      RETURN e.id AS event_id, r.id AS resident_id, r.name AS resident_name, e.category AS category,
        properties(e) AS facts, e.occurred_at AS occurred_at, e.evidence_quote AS evidence_quote
      ORDER BY e.occurred_at DESC''', since=since).data()
    requests = tx.run('''MATCH (r:Resident)-[:HAS_REQUEST]->(q:Request)
      WHERE q.status IN ['submitted','acknowledged','in_progress']
      RETURN q.id AS request_id, r.id AS resident_id, r.name AS resident_name, q.text AS text, q.category AS category,
        q.status AS status, q.created_at AS created_at ORDER BY q.created_at DESC''', since=since).data()
    return _normalize(events), _normalize(requests)


@router.post("/generate")
async def generate_handover(body: HandoverRequest):
    with driver.session() as session:
        if not session.run("MATCH (s:Staff {id:$id}) RETURN s", id=body.staff_id).single():
            raise HTTPException(404, "Staff not found")
    now = datetime.now(settings.zone)
    start = now - timedelta(hours=body.period_hours)
    with driver.session() as session:
        events, requests = session.execute_read(_get_facts, start.isoformat())
    # Open requests carry over regardless of age and are listed deterministically (never dropped by the LLM).
    facts = {"events": events}
    composed = await chat_json(HANDOVER_SYSTEM, f"Output language: {'Japanese' if body.lang=='ja' else 'English'}\nPeriod: {start.isoformat()} to {now.isoformat()}\nFacts: {facts}", HandoverText)
    valid_event_ids = {e["event_id"] for e in events}
    valid_request_ids = {q["request_id"] for q in requests}
    sections = composed.sections.model_dump()
    for key, items in sections.items():
        kept = []
        for item in items:
            event_id = item.get("event_id")
            event_ids = item.get("event_ids")
            request_id = item.get("request_id")
            if event_id in valid_event_ids:
                kept.append(item)
            elif isinstance(event_ids, list) and event_ids and set(event_ids).issubset(valid_event_ids):
                kept.append(item)
            elif request_id in valid_request_ids:
                kept.append(item)
        sections[key] = kept
    sections["open_requests"] = [
        {"request_id": q["request_id"], "resident_name": q["resident_name"], "text": f'{q["resident_name"]}: 「{q["text"]}」 ({STATUS_TEXT[body.lang].get(q["status"], q["status"])})',
         "status": q["status"], "created_at": q["created_at"]}
        for q in requests
    ]
    cited_event_ids = sorted({event_id for items in sections.values() for item in items for event_id in ([item["event_id"]] if item.get("event_id") else item.get("event_ids", []))})
    request_ids = sorted({item["request_id"] for items in sections.values() for item in items if item.get("request_id")})
    handover_id = str(uuid4())
    with driver.session() as session:
        session.run('''CREATE (h:Handover {id:$id,created_at:datetime($now),period_start:datetime($start),period_end:datetime($end),summary_text:$summary,status:'draft'})''', id=handover_id, now=now.isoformat(), start=start.isoformat(), end=now.isoformat(), summary=composed.summary_text).consume()
        for event_id in cited_event_ids:
            session.run("MATCH (h:Handover {id:$hid}),(e:Event {id:$eid}) MERGE (h)-[:CITES]->(e)", hid=handover_id, eid=event_id).consume()
        for request_id in request_ids:
            session.run("MATCH (h:Handover {id:$hid}),(q:Request {id:$qid}) MERGE (h)-[:INCLUDES_REQUEST]->(q)", hid=handover_id, qid=request_id).consume()
        for resident_id in sorted({fact["resident_id"] for fact in events + requests}):
            session.run("MATCH (h:Handover {id:$hid}),(r:Resident {id:$rid}) MERGE (h)-[:COVERS]->(r)", hid=handover_id, rid=resident_id).consume()
    return {"id": handover_id, "summary_text": composed.summary_text, "sections": sections, "cited_event_ids": cited_event_ids, "request_ids": request_ids}
