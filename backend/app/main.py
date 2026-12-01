from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.config import settings
from app.policies import AuthorizationError

app = FastAPI(title=settings.app_name, debug=settings.debug)
app.include_router(api_router)


@app.exception_handler(AuthorizationError)
def authorization_error_handler(
    _request: Request,
    exc: AuthorizationError,
) -> JSONResponse:
    """Map centralized PBAC denials to HTTP 403."""
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.get("/health")
def health_check() -> dict[str, str]:
    """Return service health status without external dependencies."""
    return {"status": "ok"}
