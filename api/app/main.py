from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import applications, auth, chats, corpus, eligibility, extraction, products, rag

app = FastAPI(title="Credit Assist API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(auth.router)
app.include_router(rag.router)
app.include_router(corpus.router)
app.include_router(chats.router)
app.include_router(products.router)
app.include_router(extraction.router)
app.include_router(eligibility.router)
app.include_router(applications.router)


@app.get("/api/health")
@app.get("/health", include_in_schema=False)  # many tools and probes check this path by default
def health() -> dict[str, str]:
    return {"status": "ok"}
