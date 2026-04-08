"""
AI PDF Form Filler - FastAPI Backend

Serves the React frontend as static files and exposes /api/* endpoints
that wrap the existing Python utils for PDF processing, LLM field detection,
Sarvam AI voice I/O, and Delta Lake analytics.
"""

import os

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from api.pdf import router as pdf_router
from api.voice import router as voice_router
from api.analytics import router as analytics_router

app = FastAPI(title="AI PDF Form Filler", version="2.0.0")

app.include_router(pdf_router)
app.include_router(voice_router)
app.include_router(analytics_router)


@app.get("/api/config")
async def config():
    """Return runtime configuration status for the frontend."""
    return {
        "openrouter_configured": bool(os.environ.get("OPENROUTER_API_KEY")),
        "sarvam_configured": bool(os.environ.get("SARVAM_API_KEY")),
        "sql_warehouse_configured": bool(
            os.environ.get("SQL_WAREHOUSE_ID") or os.environ.get("SQL_WAREHOUSE_HTTP_PATH")
        ),
    }


@app.get("/api/health")
async def health():
    return {"status": "ok"}


STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")

if os.path.isdir(STATIC_DIR):
    app.mount("/assets", StaticFiles(directory=os.path.join(STATIC_DIR, "assets")), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(request: Request, full_path: str):
        """Catch-all: serve index.html for SPA client-side routing."""
        file_path = os.path.join(STATIC_DIR, full_path)
        if os.path.isfile(file_path):
            return FileResponse(file_path)
        return FileResponse(os.path.join(STATIC_DIR, "index.html"))
