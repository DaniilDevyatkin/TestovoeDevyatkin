class AppException(Exception):
    def __init__(self, detail: str, status_code: int = 400, error_code: str | None = None):
        self.detail = detail
        self.status_code = status_code
        self.error_code = error_code


class NotFoundException(AppException):
    def __init__(self, detail: str = "Not found"):
        super().__init__(detail=detail, status_code=404, error_code="not_found")


class ConflictException(AppException):
    def __init__(self, detail: str = "Conflict"):
        super().__init__(detail=detail, status_code=409, error_code="conflict")


class ForbiddenException(AppException):
    def __init__(self, detail: str = "Forbidden"):
        super().__init__(detail=detail, status_code=403, error_code="forbidden")
