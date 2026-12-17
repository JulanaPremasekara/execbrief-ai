from fastapi import APIRouter

from execbrief.core.runtime import execution_mode

router = APIRouter()


@router.get("/api/health")
def health() -> dict[str, str]:
    """Report API availability and the configured execution mode."""

    return {"status": "ok", "mode": execution_mode()}

