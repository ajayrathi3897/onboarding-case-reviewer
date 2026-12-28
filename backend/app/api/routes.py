"""HTTP routes."""

from fastapi import APIRouter, HTTPException, Request

from app.db.pool import database_is_healthy

router = APIRouter(prefix="/api")


@router.get("/health")
def health(request: Request) -> dict[str, str]:
    if not database_is_healthy(request.app.state.pool):
        raise HTTPException(status_code=503, detail="Database unavailable")
    return {"status": "ok", "database": "ok"}
