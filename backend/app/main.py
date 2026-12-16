from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .routers import admin, auth, dashboard, query, schemes

app = FastAPI(
    title="Smart Krishi Access API",
    description="AI-powered multilingual agricultural market information (RAG)",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(query.router)
app.include_router(dashboard.router)
app.include_router(schemes.router)
app.include_router(admin.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
