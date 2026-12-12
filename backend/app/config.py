import os
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


class Settings:
    llm_base_url = os.environ["LLM_BASE_URL"].rstrip("/")
    llm_api_key = os.environ["LLM_API_KEY"]
    llm_model = os.environ.get("LLM_MODEL", "")
    neo4j_uri = os.environ.get("NEO4J_URI", "bolt://localhost:7687")
    neo4j_user = os.environ.get("NEO4J_USER", "neo4j")
    neo4j_password = os.environ.get("NEO4J_PASSWORD", "")
    facility_tz = os.environ.get("FACILITY_TZ", "Asia/Tokyo")

    @property
    def zone(self) -> ZoneInfo:
        return ZoneInfo(self.facility_tz)


settings = Settings()
