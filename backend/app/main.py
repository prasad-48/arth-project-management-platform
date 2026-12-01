from fastapi import FastAPI

from app.api.router import api_router
from app.core.config import settings

app = FastAPI(title=settings.app_name, debug=settings.debug)
app.include_router(api_router)


@app.get("/health")
def health_check() -> dict[str, str]:
    """Return service health status without external dependencies."""
    return {"status": "ok"}
