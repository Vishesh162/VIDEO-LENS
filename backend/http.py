"""The existing origin policy and JSON error format, shared by all routes."""

import os
from urllib.parse import urlparse
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException
from backend import jobs as state

ALLOWED_ORIGINS = {
    value.strip().rstrip("/")
    for value in os.getenv("ALLOWED_ORIGINS", "").split(",")
    if value.strip()
}
INVALID_REQUEST = (
    "Check the recording, YouTube link, language, or question and try again."
)


def origin_allowed(request: Request) -> bool:
    origin = request.headers.get("Origin")
    if not origin or origin.rstrip("/") in ALLOWED_ORIGINS:
        return True
    parsed = urlparse(origin)
    return (
        parsed.scheme in {"http", "https"}
        and not parsed.username
        and not parsed.password
        and (
            parsed.netloc == request.headers.get("Host")
            or parsed.hostname in {"localhost", "127.0.0.1", "::1"}
        )
    )


async def request_policy(request: Request, call_next):
    if request.method != "OPTIONS":
        state.expire_sessions()
    allowed = origin_allowed(request)
    if not allowed:
        response = JSONResponse(
            {"error": "This origin is not allowed."}, status_code=403
        )
    elif request.method == "OPTIONS":
        return Response(
            status_code=204,
            headers={
                "Access-Control-Allow-Origin": request.headers.get(
                    "Origin", "http://127.0.0.1:3000"
                ),
                "Access-Control-Allow-Methods": "GET, POST, DELETE, OPTIONS",
                "Access-Control-Allow-Headers": "Content-Type",
                "Vary": "Origin",
            },
        )
    else:
        try:
            response = await call_next(request)
        except (ValueError, TypeError):
            response = JSONResponse({"error": INVALID_REQUEST}, status_code=400)
        except TimeoutError:
            response = JSONResponse(
                {"error": "The upload stopped sending data. Please try again."},
                status_code=408,
            )
        except Exception:
            state.logger.exception("Assistant request failed")
            response = JSONResponse(
                {
                    "error": "The assistant couldn’t complete this request. Please try again."
                },
                status_code=500,
            )
    response.headers["Cache-Control"] = "no-store"
    origin = request.headers.get("Origin")
    if origin and allowed:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Vary"] = "Origin"
    return response


async def http_error(request: Request, error: StarletteHTTPException):
    status = error.status_code
    missing_route = status == 404 and error.detail == "Not Found"
    legacy_method = status == 405 and request.method in {"GET", "POST", "DELETE"}
    if missing_route or legacy_method:
        message = (
            "This analysis could not be found."
            if request.method == "DELETE"
            else "This endpoint could not be found."
        )
        status = 404
    else:
        message = str(error.detail)
    return JSONResponse({"error": message}, status_code=status)


def configure_http(app: FastAPI) -> None:
    app.middleware("http")(request_policy)
    app.add_exception_handler(StarletteHTTPException, http_error)
