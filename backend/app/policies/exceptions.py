class AuthorizationError(Exception):
    """Domain exception raised when the PBAC policy engine denies access."""

    def __init__(self, detail: str = "Permission denied", status_code: int = 403) -> None:
        self.detail = detail
        self.status_code = status_code
        super().__init__(detail)
