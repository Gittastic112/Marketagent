"""Test-only ASGI entry point. Start in a disposable test process, never in production."""
from contextvars import ContextVar
from functools import wraps
import json
from time import perf_counter
from uuid import uuid4

from fastapi import routing
from sqlalchemy import event

from app.core.config import get_settings
from app.db.session import engine
from app.main import app as application


def create_probe():
    if get_settings().app_env != "test":
        raise RuntimeError("Use a separate test server and a read-only database.")
    current = ContextVar("request_profile", default=None)
    serialize = routing.serialize_response

    @wraps(serialize)
    async def timed_response(*args, **kwargs):
        start = perf_counter()
        try:
            return await serialize(*args, **kwargs)
        finally:
            if (sample := current.get()) is not None:
                sample["serialize_ms"] += (perf_counter() - start) * 1000

    routing.serialize_response = timed_response

    @event.listens_for(engine, "before_cursor_execute")
    def before(conn, cursor, statement, parameters, context, many):
        if current.get() is not None:
            context.probe_start = perf_counter()

    @event.listens_for(engine, "after_cursor_execute")
    def after(conn, cursor, statement, parameters, context, many):
        if (sample := current.get()) is not None:
            sample["queries"] += 1
            sample["sql_ms"] += (perf_counter() - context.probe_start) * 1000

    async def probe(scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "GET":
            return await application(scope, receive, send)
        sample = dict(id=uuid4().hex, queries=0, sql_ms=0, serialize_ms=0, size=0)
        token = current.set(sample)
        start = perf_counter()

        async def sent(message):
            if message["type"] == "http.response.start":
                sample["status"] = message["status"]
            sample["size"] += len(message.get("body", b""))
            await send(message)

        try:
            await application(scope, receive, sent)
        finally:
            current.reset(token)
            # The template contains no issuer, user, query strings or payloads.
            sample["route"] = getattr(scope.get("route"), "path", "unknown")
            sample["ms"] = (perf_counter() - start) * 1000
            print("PROFILE", json.dumps(sample), flush=True)

    return probe
