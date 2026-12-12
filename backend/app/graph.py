from neo4j import GraphDatabase
from app.config import settings

driver = GraphDatabase.driver(settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password))

EVENT_LABELS = ["Meal","Fluid","Choking","Vital","Excretion","Mobility","Bathing","Hygiene","Dressing","MedicationAdmin","Sleep","Behavior","Condition","Incident","Activity","Other"]
PROFILE_LABELS = ["Facility","Staff","Resident","SourceNote","Event",*EVENT_LABELS,"Request","RequestUpdate","Handover","CareLevelCert","Assessment","CarePlan","Diagnosis","Drug","Allergen","Doctor","CareManager","Contact","MedicalProcedure","ConditionType","CareIssueType","FormField"]

def initialize_graph() -> None:
    with driver.session() as session:
        for label in PROFILE_LABELS:
            session.run(f"CREATE CONSTRAINT {label.lower()}_id_unique IF NOT EXISTS FOR (n:{label}) REQUIRE n.id IS UNIQUE").consume()
        for label,prop,key in [("ConditionType","code","condition_type_code_unique"),("CareIssueType","code","care_issue_type_code_unique"),("FormField","id","form_field_id_unique"),("MedicalProcedure","code","medical_procedure_code_unique")]:
            session.run(f"CREATE CONSTRAINT {key} IF NOT EXISTS FOR (n:{label}) REQUIRE n.{prop} IS UNIQUE").consume()
        session.run("CREATE INDEX event_occurred_at IF NOT EXISTS FOR (n:Event) ON (n.occurred_at)").consume()
        session.run("CREATE INDEX event_status IF NOT EXISTS FOR (n:Event) ON (n.status)").consume()
        session.run("CREATE INDEX request_status IF NOT EXISTS FOR (n:Request) ON (n.status)").consume()

def close_graph() -> None:
    driver.close()

def iso_value(value):
    if value is not None and hasattr(value,"iso_format"): return value.iso_format()
    if value is not None and value.__class__.__module__.startswith("neo4j.time"): return str(value)
    return value

def node_record(node) -> dict:
    return {k:iso_value(v) for k,v in dict(node).items()}
