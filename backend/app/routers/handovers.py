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


def _notable(event: dict) -> bool:
    """Facts a handover must never bury (same list the prompt names), decided by rule, not by the LLM."""
    f, cat = event.get("facts") or {}, event.get("category")
    if cat in {"choking", "incident", "behavior", "condition"}:
        return True
    if cat == "meal":
        staple, overall = f.get("staple_percent"), f.get("overall_percent")
        low = staple if staple is not None else overall
        return (low is not None and low < 50) or f.get("intake_level") in {"little", "none"}
    if cat == "vital":
        value = f.get("value")
        if value is None:
            return False
        return (f.get("vital_type") == "temperature" and value >= 37.5) or (f.get("vital_type") == "spo2" and value < 93)
    if cat == "medication":
        return f.get("outcome") in {"refused", "missed"}
    return f.get("outcome") == "declined"


def _annotate(item: dict, by_id: dict) -> dict:
    """Add resident ids, earliest time and the notable flag from the cited events (for display)."""
    ids = [item["event_id"]] if item.get("event_id") else list(item.get("event_ids") or [])
    cited = [by_id[i] for i in ids if i in by_id]
    if not cited:
        return item
    residents = list(dict.fromkeys(e["resident_id"] for e in cited))
    return {**item, "resident_ids": residents, "occurred_at": min(e["occurred_at"] for e in cited),
            "notable": any(_notable(e) for e in cited)}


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
        staff = session.run("MATCH (s:Staff {id:$id}) RETURN s.name AS name, s.name_en AS name_en", id=body.staff_id).single()
        if not staff:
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
    by_id = {e["event_id"]: e for e in events}
    # The LLM sometimes lists the same fact under two headings; keep it where it was first stated.
    seen: set[str] = set()
    for key in ("observations", "follow_up", "care_done"):
        unique = []
        for item in sections[key]:
            ids = set([item["event_id"]] if item.get("event_id") else item.get("event_ids") or [])
            if ids and ids <= seen:
                continue
            seen |= ids
            unique.append(item)
        sections[key] = unique
    for key in ("observations", "care_done", "follow_up"):
        # Notable facts first, then in time order.
        sections[key] = sorted((_annotate(item, by_id) for item in sections[key]), key=lambda item: (not item.get("notable"), item.get("occurred_at") or ""))
    sections["open_requests"] = [
        {"request_id": q["request_id"], "resident_id": q["resident_id"], "resident_name": q["resident_name"], "request_text": q["text"], "category": q["category"], "text": f'{q["resident_name"]}: 「{q["text"]}」 ({STATUS_TEXT[body.lang].get(q["status"], q["status"])})',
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
    return {"id": handover_id, "summary_text": composed.summary_text, "sections": sections, "cited_event_ids": cited_event_ids, "request_ids": request_ids,
            "lang": body.lang, "period_start": start.isoformat(), "period_end": now.isoformat(), "created_at": now.isoformat(),
            "author": {"id": body.staff_id, "name": staff["name"], "name_en": staff["name_en"]}}
