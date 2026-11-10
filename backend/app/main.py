"""AgentEval Observatory API.

Start from the repository root:

    .\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.core.config import default_store_root
from app.core.errors import ApiError


def create_app(store_root: Path | None = None) -> FastAPI:
    app = FastAPI(
        title="AgentEval Observatory",
        version="0.1.0",
        description="Read-only access to validated evaluation runs.",
    )
    app.state.store_root = store_root or default_store_root()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1:5173",
            "http://localhost:5173",
        ],
        allow_methods=["GET", "OPTIONS"],
        allow_headers=["Accept", "Content-Type"],
    )
    app.include_router(router)

    @app.exception_handler(ApiError)
    async def api_error(_request, exc: ApiError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": exc.code, "message": exc.message},
        )

    return app


app = create_app()
