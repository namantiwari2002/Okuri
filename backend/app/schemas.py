from __future__ import annotations
from datetime import datetime
from typing import Literal, Any
from pydantic import BaseModel, ConfigDict, Field, field_validator
from app.vocab import CATEGORY_INFO, ENUMS, FIELD_DEFS, choices_for

class APIModel(BaseModel):
    model_config = ConfigDict(extra="allow")

class DraftEvent(APIModel):
    temp_id: str | None = None
    category: str
    occurred_at: datetime | None = None
    time_stated: bool = False
    time_slot: str | None = None
    reporting_basis: str = "staff_observed"
    evidence_quote: str
    note: str | None = None

    @field_validator("category")
    @classmethod
    def valid_category(cls, value):
        if value not in CATEGORY_INFO: raise ValueError("invalid event category")
        return value
    @field_validator("reporting_basis")
    @classmethod
    def valid_basis(cls, value):
        if value not in {"staff_observed", "resident_reported"}: raise ValueError("invalid reporting_basis")
        return value
    @field_validator("time_slot")
    @classmethod
    def valid_slot(cls, value):
        if value is not None and value not in {"early_morning","morning","noon","afternoon","evening","night"}: raise ValueError("invalid time_slot")
        return value

class ExtractRequest(APIModel):
    resident_id: str
    staff_id: str
    text: str = Field(min_length=1)
class ConfirmRequest(APIModel):
    events: list[DraftEvent]
class CreateRequest(APIModel):
    resident_id: str
    text: str = Field(min_length=1)
    category: str | None = None
class UpdateRequest(APIModel):
    status: str
    staff_id: str
    note: str | None = None
class HandoverRequest(APIModel):
    period_hours: int = Field(default=12, ge=1, le=168)
    staff_id: str
    lang: Literal["ja", "en"] = "ja"
class SupervisorRequest(APIModel):
    question: str = Field(min_length=1)
    lang: Literal["ja", "en"] | None = None   # None = answer in the question's language
class IntentParams(APIModel):
    intent: str
    params: dict[str, Any] = Field(default_factory=dict)
class RequestCategoryResult(APIModel):
    category: str
class ExtractionResult(APIModel):
    normalized_text: str | None = None
    events: list[dict[str, Any]]
class SourceNoteResult(APIModel):
    note_id: str
    resident_id: str
    text: str
    events: list[DraftEvent]
class HandoverSections(APIModel):
    observations: list[dict[str, Any]] = Field(default_factory=list)
    care_done: list[dict[str, Any]] = Field(default_factory=list)
    open_requests: list[dict[str, Any]] = Field(default_factory=list)
    follow_up: list[dict[str, Any]] = Field(default_factory=list)
class HandoverText(APIModel):
    summary_text: str
    sections: HandoverSections
class AnswerText(APIModel):
    answer_text: str
class QueryPlan(APIModel):
    """One LLM call: interpretation + Cypher (or a refusal)."""
    supported: bool = True
    interpreted: str = ""
    reason: str | None = None
    cypher: str | None = None


def coerce_event(raw: dict[str, Any], fallback_quote: str = "", demote: bool = True) -> dict[str, Any]:
    """Strictly sanitize extracted values; invalid enums are nulled.
    demote=True (saving): a missing/invalid required field turns the event into Other.
    demote=False (drafts): the category is kept and the field stays empty, so the worker fills it in the editor
    (the editor blocks confirming until every required field is set)."""
    item = dict(raw)
    category = item.get("category")
    if category not in CATEGORY_INFO:
        category = "other"
    definitions = {f[0]: f for f in FIELD_DEFS[category]}
    common = {"temp_id", "category", "occurred_at", "time_stated", "time_slot", "reporting_basis", "evidence_quote", "note"}
    item = {k:v for k,v in item.items() if k in common or k in definitions}
    invalid_required = False
    for name, value in list(item.items()):
        definition = definitions.get(name)
        if definition is None or value is None:
            continue
        _, typ, required, enum, unit, minimum, maximum = definition
        bad = False
        if enum:
            bad = value not in choices_for(category,name,enum)
        elif typ == "int":
            bad = isinstance(value, bool) or not isinstance(value, int)
        elif typ == "float":
            bad = isinstance(value, bool) or not isinstance(value, (int,float))
        elif typ == "bool": bad = not isinstance(value, bool)
        elif typ in {"text", "time"}: bad = not isinstance(value, str)
        if typ in {"int","float"} and not bad:
            if minimum is not None and value < minimum: bad=True
            if maximum is not None and value > maximum: bad=True
        if bad:
            item[name] = None
            if required: invalid_required = True
    for name, definition in definitions.items():
        if definition[2] and item.get(name) is None: invalid_required = True
    if category == "vital" and item.get("vital_type"):
        units = {"temperature":"C","blood_pressure":"mmHg","pulse":"bpm","spo2":"%","respiration":"/min","body_weight":"kg"}
        item["unit"] = units[item["vital_type"]]
        if item.get("vital_type") != "blood_pressure": item["value2"] = None
    # Contract B2: intake_level is only for meals described without a number.
    if category == "meal" and any(item.get(k) is not None for k in ("overall_percent", "staple_percent", "side_percent")):
        item["intake_level"] = None
    if not demote: invalid_required = False
    if invalid_required:
        quote = item.get("evidence_quote") or fallback_quote
        item = {k:v for k,v in item.items() if k in common}
        item.update({"category":"other", "note": quote or "Unclassified factual note", "evidence_quote":quote})
    item["category"] = category if not invalid_required else "other"
    item["evidence_quote"] = str(item.get("evidence_quote") or fallback_quote)
    item.setdefault("reporting_basis", "staff_observed")
    item.setdefault("time_stated", False)
    return item


def public_record(record: dict[str, Any]) -> dict[str, Any]:
    return {k: (v.iso_format() if hasattr(v, "iso_format") else v) for k,v in record.items()}
