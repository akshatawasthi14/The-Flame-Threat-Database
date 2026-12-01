"""Domain errors and the uniform {error, detail} response body."""
from app.utils.logging import get_logger

log = get_logger("errors")


class AppError(Exception):
    status_code = 400
    error = "bad_request"

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class Unauthorized(AppError):
    status_code, error = 401, "unauthorized"


class Forbidden(AppError):
    status_code, error = 403, "forbidden"


class NotFound(AppError):
    # also used for records above the caller's clearance, so existence is not revealed
    status_code, error = 404, "not_found"


class Conflict(AppError):
    status_code, error = 409, "conflict"


class Invalid(AppError):
    status_code, error = 422, "validation_error"


class RateLimited(AppError):
    status_code, error = 429, "rate_limited"


class ServiceUnavailable(AppError):
    status_code, error = 503, "service_unavailable"


def register_exception_handlers(app) -> None:
    # imported here so services and tests can use the errors without the web framework
    from fastapi import Request
    from fastapi.exceptions import RequestValidationError
    from fastapi.responses import JSONResponse
    from sqlalchemy.exc import DataError, IntegrityError, OperationalError
    from starlette.exceptions import HTTPException

    def body(status: int, error: str, detail, headers=None):
        return JSONResponse({"error": error, "detail": detail}, status_code=status, headers=headers)

    @app.exception_handler(AppError)
    async def _app(_r: Request, exc: AppError):
        headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
        return body(exc.status_code, exc.error, exc.detail, headers)

    @app.exception_handler(RequestValidationError)
    async def _validation(_r: Request, exc: RequestValidationError):
        # never echo the submitted values back: they may contain a password
        problems = [{"field": ".".join(str(p) for p in e["loc"]), "message": e["msg"]} for e in exc.errors()]
        return body(422, "validation_error", problems)

    @app.exception_handler(HTTPException)
    async def _http(_r: Request, exc: HTTPException):
        return body(exc.status_code, "http_error", exc.detail, exc.headers)

    @app.exception_handler(IntegrityError)
    async def _integrity(_r: Request, exc: IntegrityError):
        log.warning("integrity error: %s", exc.orig)
        return body(409, "conflict", "The change conflicts with existing data")

    @app.exception_handler(DataError)
    async def _data(_r: Request, exc: DataError):
        log.warning("data error: %s", exc.orig)
        return body(422, "validation_error", "A value is out of range for the database")

    @app.exception_handler(OperationalError)
    async def _down(_r: Request, exc: OperationalError):
        log.error("database unavailable: %s", exc.orig)
        return body(503, "service_unavailable", "Database is unavailable")

    @app.exception_handler(Exception)
    async def _unexpected(_r: Request, exc: Exception):
        log.error("unhandled error", exc_info=exc)       # details go to the log, not the client
        return body(500, "internal_error", "Something went wrong")
