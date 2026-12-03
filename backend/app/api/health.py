"""Health and readiness endpoints."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/v1/status")
async def status() -> dict[str, str]:
    return {"status": "ready"}
