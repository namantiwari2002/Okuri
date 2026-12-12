from datetime import datetime
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query

from app.config import settings
from app.graph import driver, node_record
from app.llm import chat_json
from app.prompts import CLASSIFY_REQUEST_SYSTEM
from app.schemas import CreateRequest, RequestCategoryResult, UpdateRequest

router = APIRouter(prefix="/requests", tags=["requests"])
VALID_CATEGORIES = {"help", "food_drink", "toilet", "comfort", "activity", "feeling_unwell", "other"}
OPEN = {"submitted", "acknowledged", "in_progress"}
NEXT = {"submitted": {"acknowledged", "cancelled", "unable"}, "acknowledged": {"in_progress", "cancelled", "unable"}, "in_progress": {"completed", "cancelled", "unable"}}


@router.post("")
async def create_request(body: CreateRequest):
    category = body.category
    if category is None:
        result = await chat_json(CLASSIFY_REQUEST_SYSTEM, body.text, RequestCategoryResult)
        category = result.category
    if category not in VALID_CATEGORIES:
        category = "other"
    request_id, note_id = str(uuid4()), str(uuid4())
    now = datetime.now(settings.zone).isoformat()
    with driver.session() as session:
        resident = session.run("MATCH (r:Resident {id:$id}) RETURN r", id=body.resident_id).single()
        if not resident:
            raise HTTPException(404, "Resident not found")
        session.run('''MATCH (r:Resident {id:$resident_id})
          CREATE (n:SourceNote {id:$note_id,text:$text,author_type:'resident',language:$language,created_at:datetime($now),status:'confirmed'})
          CREATE (n)-[:ABOUT]->(r)
          CREATE (q:Request {id:$id,text:$text,category:$category,status:'submitted',created_at:datetime($now),updated_at:datetime($now)})
          CREATE (r)-[:HAS_REQUEST]->(q) CREATE (q)-[:DERIVED_FROM]->(n)''', resident_id=body.resident_id, note_id=note_id, text=body.text, language="ja" if any(ord(c) > 127 for c in body.text) else "en", id=request_id, category=category, now=now).consume()
        row = session.run("MATCH (q:Request {id:$id}) RETURN q", id=request_id).single()
    return {**node_record(row["q"]), "resident_name": resident["r"]["name"]}


@router.get("")
def list_requests(status: str = Query(default="open"), resident_id: str | None = None):
    if status not in {"open", "all"}:
        raise HTTPException(400, "status must be open or all")
    query = "MATCH (r:Resident)-[:HAS_REQUEST]->(q:Request) WHERE ($resident_id IS NULL OR r.id=$resident_id)"
    if status == "open":
        query += " AND q.status IN ['submitted','acknowledged','in_progress']"
    query += " RETURN q, r.name AS resident_name ORDER BY q.created_at DESC"
    with driver.session() as session:
        rows = session.run(query, resident_id=resident_id).data()
    return [{**node_record(row["q"]), "resident_name": row["resident_name"]} for row in rows]


@router.patch("/{request_id}")
def update_request(request_id: str, body: UpdateRequest):
    if body.status not in {"submitted", "acknowledged", "in_progress", "completed", "cancelled", "unable"}:
        raise HTTPException(400, "Invalid request status")
    if body.status in {"unable"} and not (body.note and body.note.strip()):
        raise HTTPException(400, "A note is required for unable status")
    update_id, now = str(uuid4()), datetime.now(settings.zone).isoformat()
    with driver.session() as session:
        result = session.run("MATCH (q:Request {id:$id}) RETURN q", id=request_id).single()
        if not result:
            raise HTTPException(404, "Request not found")
        old = result["q"]["status"]
        if body.status not in NEXT.get(old, set()):
            raise HTTPException(400, f"Invalid status transition: {old} -> {body.status}")
        staff = session.run("MATCH (s:Staff {id:$id}) RETURN s", id=body.staff_id).single()
        if not staff:
            raise HTTPException(404, "Staff not found")
        session.run('''MATCH (q:Request {id:$id}), (s:Staff {id:$staff_id})
          CREATE (u:RequestUpdate {id:$update_id,from_status:$old,to_status:$new,at:datetime($now),note:$note})
          CREATE (q)-[:HAS_UPDATE]->(u) CREATE (u)-[:PERFORMED_BY]->(s)
          SET q.status=$new, q.updated_at=datetime($now)''', id=request_id, staff_id=body.staff_id, update_id=update_id, old=old, new=body.status, now=now, note=body.note).consume()
        row = session.run("MATCH (r:Resident)-[:HAS_REQUEST]->(q:Request {id:$id}) RETURN q,r.name AS resident_name", id=request_id).single()
    return {**node_record(row["q"]), "resident_name": row["resident_name"]}
