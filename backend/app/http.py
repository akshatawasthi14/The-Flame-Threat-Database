import logging
from uuid import uuid4

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError, SQLAlchemyError, TimeoutError

MAX_BODY_BYTES = 256 * 1024
LOG = logging.getLogger("flame.api")


class ApiProtection:
    def __init__(self, app, production=False):
        self.app = app
        self.production = production

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request_id = uuid4().hex
        scope.setdefault("state", {})["request_id"] = request_id

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", ()))
                headers.extend([
                    (b"x-request-id", request_id.encode()),
                    (b"cache-control", b"no-store"),
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"strict-origin-when-cross-origin"),
                    (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
                ])
                if self.production:
                    headers.append((b"strict-transport-security", b"max-age=31536000"))
                message["headers"] = headers
            await send(message)

        if scope["method"] in {"POST", "PUT", "PATCH", "DELETE"}:
            def too_large():
                return JSONResponse({"detail": "Request body is too large."}, status_code=413)
            header = dict(scope.get("headers", ())).get(b"content-length", b"0")
            try:
                length = int(header)
                if length < 0:
                    raise ValueError
            except ValueError:
                return await JSONResponse({"detail": "Invalid content length."}, status_code=400)(
                    scope, receive, send_with_headers,
                )
            if length > MAX_BODY_BYTES:
                return await too_large()(scope, receive, send_with_headers)

            body = bytearray()
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                body.extend(message.get("body", b""))
                if len(body) > MAX_BODY_BYTES:
                    return await too_large()(scope, receive, send_with_headers)
                if not message.get("more_body", False):
                    break

            original_receive = receive

            async def replay():
                nonlocal body
                if body is None:
                    return await original_receive()
                buffered, body = bytes(body), None
                return {"type": "http.request", "body": buffered, "more_body": False}

            return await self.app(scope, replay, send_with_headers)

        return await self.app(scope, receive, send_with_headers)


async def invalid_request(_request: Request, exc: RequestValidationError):
    errors = [
        {"loc": tuple(item["loc"]), "msg": item["msg"], "type": item["type"]}
        for item in exc.errors()
    ]
    return JSONResponse({"detail": errors}, status_code=422)


async def database_error(request: Request, exc: SQLAlchemyError):
    LOG.error("Database failure request_id=%s type=%s",
              getattr(request.state, "request_id", "-"), type(exc).__name__)
    if isinstance(exc, (InterfaceError, OperationalError, TimeoutError)):
        return JSONResponse({"detail": "The database is temporarily unavailable."},
                            status_code=503, headers={"Retry-After": "5"})
    return JSONResponse({"detail": "The database request could not be completed."}, status_code=500)
