"""Logging: one line per request and per event, with the time and who caused it.

Never log passwords, keys, tokens, codes or cookies. The email typed into a failed login isn't
logged either unless the account exists, because people sometimes type their password there.
"""

import logging
import logging.config
import time
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import datetime
from secrets import token_hex
from urllib.parse import quote

from fastapi import Request, Response

from .config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class RequestInfo:
    client_ip: str
    user: str = "-"
    # Found in every line of the same request.
    id: str = field(default_factory=lambda: token_hex(4))


_current_request: ContextVar[RequestInfo | None] = ContextVar("current_request", default=None)


def set_user(email: str) -> None:
    """Name the logged-in user in the remaining lines of this request."""
    if info := _current_request.get():
        info.user = email


class Formatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        info = _current_request.get()
        record.request = f" [{info.id} {info.client_ip} {info.user}]" if info else ""
        return super().format(record)

    def formatTime(self, record: logging.LogRecord, datefmt: str | None = None) -> str:
        # ISO 8601 with the offset to UTC, for example 2026-12-27T14:03:11.123+01:00
        return (
            datetime.fromtimestamp(record.created).astimezone().isoformat(timespec="milliseconds")
        )


def configure_logging() -> None:
    """Use one format for everything, uvicorn and Alembic included."""
    logging.config.dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "default": {
                    "()": Formatter,
                    "format": "%(asctime)s %(levelname)-7s %(name)s%(request)s %(message)s",
                }
            },
            "handlers": {"stderr": {"class": "logging.StreamHandler", "formatter": "default"}},
            "root": {"handlers": ["stderr"], "level": "INFO"},
            "loggers": {
                "pps_access_manager": {"level": get_settings().log_level},
                "uvicorn": {"handlers": [], "propagate": True},
                "alembic.runtime.plugins": {"level": "WARNING"},  # several lines at every start
                # Replaced by log_request, which adds the duration and user, and omits the query.
                "uvicorn.access": {"handlers": [], "propagate": False},
            },
        }
    )


async def log_request(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    _current_request.set(RequestInfo(request.client.host if request.client else "unknown"))
    start = time.perf_counter()
    status = 500  # stays if an exception gets through; uvicorn then logs the details
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        # Quoted, so that nobody can fake log lines with a line break in the address. Without the
        # query, because it can contain email addresses and the state of a project's login.
        path = quote(request.scope["path"])
        level = logging.DEBUG if path == "/health" and status < 400 else logging.INFO
        duration = (time.perf_counter() - start) * 1000
        logger.log(level, "%s %s %d in %.0f ms", request.method, path, status, duration)
