"""Local synthetic MA endpoints. No model, tools or clinical actions are enabled."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import StrictBool, field_validator

from .assistant_store import AssistantStore, QuotaExceeded
from .health_context_api import HealthContextCreate
from .ma_context import HealthContextStore
from .profile_api import StrictModel, local_only
from .profile_vault import Busy, Conflict, InvalidLogin, Missing, ProfileVault

Topic = Literal["wellness", "visit_prep", "medication_questions", "general"]


class SyntheticInput(StrictModel):
    synthetic_only: StrictBool

    @field_validator("synthetic_only")
    @classmethod
    def synthetic_required(cls, value):
        if not value:
            raise ValueError("Synthetic data required")
        return value


class ConsentInput(SyntheticInput):
    consent: StrictBool

    @field_validator("consent")
    @classmethod
    def consent_required(cls, value):
        if not value:
            raise ValueError("Explicit consent required")
        return value


class ThreadCreate(ConsentInput):
    title: str
    topic: Topic
    consent_version: Literal["synthetic-thread-v1"]

    @field_validator("title")
    @classmethod
    def synthetic_title(cls, value):
        import re
        if not re.fullmatch(r"synthetic_[a-z0-9_]{1,32}", value):
            raise ValueError("Synthetic title required")
        return value


class TextInput(SyntheticInput):
    text: str

    @field_validator("text")
    @classmethod
    def synthetic_text(cls, value):
        if not 12 <= len(value) <= 500 or not value.startswith("Synthetic: ") or not value[11:].strip():
            raise ValueError("Use a short synthetic example")
        return value


class MessageInput(TextInput):
    use_reviewed_reports: StrictBool = False


class MemoryCreate(TextInput, ConsentInput):
    topic: Topic
    consent_version: Literal["synthetic-memory-v1"]


def assistant_router(vault: ProfileVault) -> APIRouter:
    store = AssistantStore(vault)
    health_context = HealthContextStore(store)
    router = APIRouter(prefix="/local/profiles/{profile}/ma", dependencies=[Depends(local_only)],
                       tags=["local synthetic MA"])
    bearer = HTTPBearer(auto_error=False)

    def token(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
        if not credentials or credentials.scheme.lower() != "bearer" or len(credentials.credentials) > 128:
            raise HTTPException(401, "Session required")
        return credentials.credentials

    def call(operation, *args):
        try:
            return operation(*args)
        except InvalidLogin:
            raise HTTPException(401, "Invalid session") from None
        except Missing:
            raise HTTPException(404, "Resource not found") from None
        except Conflict:
            raise HTTPException(409, "Local limit reached") from None
        except Busy:
            raise HTTPException(429, "Try again later") from None
        except QuotaExceeded:
            raise HTTPException(429, "Daily local usage limit reached") from None

    @router.post("/threads", status_code=201)
    def create_thread(profile: str, data: ThreadCreate, session: str = Depends(token)):
        return call(store.create_thread, session, profile, data.title, data.topic)

    @router.get("/threads")
    def threads(profile: str, session: str = Depends(token)):
        return {"threads": call(store.list_threads, session, profile)}

    @router.get("/threads/{thread}/messages")
    def messages(profile: str, thread: str, session: str = Depends(token)):
        return {"messages": call(store.messages, session, profile, thread)}

    @router.post("/threads/{thread}/messages", status_code=201)
    def reply(profile: str, thread: str, data: MessageInput, session: str = Depends(token)):
        return {"messages": call(store.reply, session, profile, thread, data.text, data.use_reviewed_reports)}

    @router.get("/threads/{thread}/context")
    def context(profile: str, thread: str, session: str = Depends(token)):
        return {"memories": call(store.context, session, profile, thread)}

    @router.delete("/threads/{thread}", status_code=204)
    def delete_thread(profile: str, thread: str, session: str = Depends(token)):
        call(store.delete_thread, session, profile, thread)
        return Response(status_code=204)

    @router.post("/health-context", status_code=201)
    def create_health_context(profile: str, data: HealthContextCreate, session: str = Depends(token)):
        payload = data.model_dump(exclude={"synthetic_only", "consent", "consent_version"})
        return call(health_context.create, session, profile, payload)

    @router.get("/health-context")
    def read_health_context(profile: str, session: str = Depends(token)):
        return {"health_context": call(health_context.get, session, profile)}

    @router.post("/memories", status_code=201)
    def add_memory(profile: str, data: MemoryCreate, session: str = Depends(token)):
        return call(store.add_memory, session, profile, data.topic, data.text)

    @router.get("/memories")
    def memories(profile: str, session: str = Depends(token)):
        return {"memories": call(store.memories, session, profile)}

    @router.delete("/memories/{item}", status_code=204)
    def delete_memory(profile: str, item: str, session: str = Depends(token)):
        call(store.delete_memory, session, profile, item)
        return Response(status_code=204)

    @router.get("/usage")
    def usage(profile: str, session: str = Depends(token)):
        return call(store.usage, session, profile)

    @router.get("/consent")
    def consent(profile: str, session: str = Depends(token)):
        return {"events": call(store.events, session, profile)}

    return router
