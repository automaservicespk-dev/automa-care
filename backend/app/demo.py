"""Ephemeral, synthetic-only workspace for local development. No patient input."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from hashlib import sha256
from secrets import token_urlsafe
from threading import Lock
from time import monotonic
from uuid import uuid4

from fastapi import APIRouter, Header, HTTPException, Response
from pydantic import BaseModel, ConfigDict, StrictBool


class EventKind(str, Enum):
    check_in = "check_in"
    appointment_note = "appointment_note"
    document_received = "document_received"


class Consent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    synthetic_only: StrictBool


class NewEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: EventKind


@dataclass
class Workspace:
    expires: float
    events: list[dict] = field(default_factory=list)


class DemoStore:
    """Bounded process memory; a restart discards every workspace."""

    def __init__(self, ttl: float = 1800, capacity: int = 128):
        self.ttl = ttl
        self.capacity = capacity
        self._items: dict[str, Workspace] = {}
        self._lock = Lock()

    @staticmethod
    def _key(token: str) -> str:
        return sha256(token.encode("utf-8")).hexdigest()

    def _get(self, token: str) -> Workspace:
        now = monotonic()
        self._items = {k: v for k, v in self._items.items() if v.expires > now}
        key = self._key(token)
        item = self._items.get(key)
        if item is None or item.expires <= monotonic():
            self._items.pop(key, None)
            raise HTTPException(401, "Session expired or invalid")
        return item

    @staticmethod
    def _view(item: Workspace) -> dict:
        return {"profile": "Synthetic profile A", "events": [e.copy() for e in item.events]}

    def create(self) -> dict:
        with self._lock:
            now = monotonic()
            self._items = {k: v for k, v in self._items.items() if v.expires > now}
            if len(self._items) >= self.capacity:
                raise HTTPException(503, "Local demo capacity reached")
            token = token_urlsafe(32)
            item = Workspace(now + self.ttl)
            self._items[self._key(token)] = item
            return {"token": token, "workspace": self._view(item)}

    def read(self, token: str) -> dict:
        with self._lock:
            return self._view(self._get(token))

    def add(self, token: str, kind: EventKind) -> dict:
        with self._lock:
            item = self._get(token)
            if len(item.events) >= 50:
                raise HTTPException(409, "Demo timeline is full")
            item.events.append({"id": str(uuid4()), "kind": kind.value,
                                "recorded_at": datetime.now(timezone.utc).isoformat()})
            return self._view(item)

    def close(self, token: str) -> None:
        with self._lock:
            self._get(token)
            del self._items[self._key(token)]


def demo_router(store: DemoStore) -> APIRouter:
    router = APIRouter(prefix="/demo", tags=["local synthetic demo"])

    def bearer(authorization: str | None) -> str:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(401, "Bearer session required")
        token = authorization[7:]
        if not token or len(token) > 128:
            raise HTTPException(401, "Invalid session")
        return token

    @router.post("/sessions", status_code=201)
    def create(consent: Consent, response: Response):
        if not consent.synthetic_only:
            raise HTTPException(422, "Synthetic-only consent is required")
        response.headers["Cache-Control"] = "no-store"
        return store.create()

    @router.get("/session")
    def read(response: Response, authorization: str | None = Header(default=None)):
        response.headers["Cache-Control"] = "no-store"
        return store.read(bearer(authorization))

    @router.post("/session/events")
    def add(event: NewEvent, response: Response, authorization: str | None = Header(default=None)):
        response.headers["Cache-Control"] = "no-store"
        return store.add(bearer(authorization), event.kind)

    @router.delete("/session", status_code=204)
    def close(authorization: str | None = Header(default=None)):
        store.close(bearer(authorization))
        return Response(status_code=204, headers={"Cache-Control": "no-store"})

    return router
