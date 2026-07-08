"""FastAPI entrypoint. Run from the backend/ directory:

    uvicorn app.main:app --reload

On startup it creates the SQLite schema and seeds demo users.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import FRONTEND_DIST, FRONTEND_ORIGIN
from .db import init_db
from .seed import seed
from .routes import agent, chat, documents, search, users, workspaces

app = FastAPI(title="Collaborative Workspace")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_ORIGIN],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _startup() -> None:
    init_db()
    seed()


@app.get("/api/health")
def health():
    return {"ok": True}


app.include_router(users.router)
app.include_router(workspaces.router)
app.include_router(documents.router)
app.include_router(search.router)
app.include_router(chat.router)
app.include_router(agent.router)

# Serve the built frontend at / (single-port POC). API routes are registered
# above, so they take precedence; everything else falls through to the SPA.
if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
