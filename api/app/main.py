"""Credit Assist API.

    cd assist/api
    uvicorn app.main:app --port 8001
"""
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import applications, auth, chat, corpus, report, upload
from app.config import settings
from app.observability import api as observability_api
from app.observability import logs as observability_logs
from app.observability.traffic import TrafficMiddleware
from app.services import users

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
observability_logs.install()  # save INFO and above in app_logs, for the Admin Logs page
log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        await asyncio.to_thread(users.ensure_demo_users)  # rm1 / uw1, created when missing
    except Exception:
        log.exception("Could not create the demo accounts; sign-in will fail until MongoDB is reachable.")
    yield


app = FastAPI(title="Credit Assist API", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["GET", "POST"],
                   allow_headers=["*"])
app.add_middleware(TrafficMiddleware)  # records every API request for the Admin API traffic page
for r in (auth.router, chat.router, upload.router, applications.router, report.router, corpus.router,
          observability_api.router):
    app.include_router(r)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}
