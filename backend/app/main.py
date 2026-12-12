from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.graph import close_graph, driver, initialize_graph
from app import stt
from app.routers import core, forms, handovers, notes, requests, speech, supervisor


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_graph()
    stt.warm_up()
    yield
    close_graph()


app = FastAPI(title="Okuri API", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5180"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(core.router)
app.include_router(forms.router)
app.include_router(notes.router)
app.include_router(requests.router)
app.include_router(handovers.router)
app.include_router(supervisor.router)
app.include_router(speech.router)


@app.get("/health")
def health():
    try:
        with driver.session() as session:
            session.run("RETURN 1").consume()
        ok = True
    except Exception:
        ok = False
    return {"ok": ok, "neo4j": ok, "llm_model": settings.llm_model}
