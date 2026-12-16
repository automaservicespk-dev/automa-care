"""Approved local provider settings. Hosted providers and billing are unavailable."""
from dataclasses import dataclass
import os
import unicodedata
from typing import Protocol

from .local_inference import LocalLlamaProvider
from .provider_router import Candidate, LocalRouter


class ResponseProvider(Protocol):
    name: str
    def respond(self, text: str) -> str: ...


def possible_emergency(text: str) -> bool:
    normalized = unicodedata.normalize("NFKC", text).casefold().replace("’", "'")
    return any(word in normalized for word in
               ("chest pain", "can't breathe", "cannot breathe", "trouble breathing",
                "shortness of breath", "suicid", "overdose", "unconscious", "severe bleeding", "stroke"))


@dataclass(frozen=True)
class LocalTemplateProvider:
    name: str = "local-template"
    def respond(self, text):
        if possible_emergency(text):
            return ("If this may be an emergency, contact local emergency services now. "
                    "I cannot assess or diagnose emergencies.")
        return ("I can help organize synthetic notes and questions for a qualified clinician. "
                "I cannot diagnose, prescribe or change treatment. "
                "If this could be an emergency, contact local emergency services now.")


@dataclass(frozen=True)
class LocalBriefProvider:
    name: str = "local-brief"
    def respond(self, text):
        if possible_emergency(text):
            return LocalTemplateProvider().respond(text)
        return ("I can help organize questions for a qualified clinician. "
                "I cannot diagnose, prescribe or change treatment. "
                "For a possible emergency, contact local emergency services now.")


@dataclass(frozen=True)
class ProviderSettings:
    daily_limit: int
    provider: ResponseProvider
    template_limit: int
    brief_limit: int
    llama: LocalLlamaProvider | None = None
    llama_limit: int = 100
    backup: LocalLlamaProvider | None = None
    backup_limit: int = 100

    def router(self):
        candidates = [Candidate(self.provider, self.template_limit),
                      Candidate(LocalBriefProvider(), self.brief_limit)]
        if self.backup:
            candidates.insert(0, Candidate(self.backup, self.backup_limit))
        if self.llama:
            candidates.insert(0, Candidate(self.llama, self.llama_limit))
        return LocalRouter(candidates)

    @classmethod
    def from_environment(cls):
        name = os.environ.get("AUTOMA_CARE_MA_PROVIDER", "local-template")
        if name not in ("local-template", "local-llama"):
            raise ValueError("Only approved local providers are supported")
        def bounded(key, default, low=1, high=1000):
            try:
                value = int(os.environ.get(key, str(default)))
            except ValueError:
                raise ValueError("Provider setting must be an integer") from None
            if not low <= value <= high:
                raise ValueError("Provider setting outside allowed range")
            return value
        limit = bounded("AUTOMA_CARE_MA_DAILY_LIMIT", 100)
        llama = None
        if name == "local-llama":
            if "AUTOMA_CARE_LLAMA_PORT" not in os.environ:
                raise ValueError("Explicit local inference port required")
            llama = LocalLlamaProvider(bounded("AUTOMA_CARE_LLAMA_PORT", 0, 1024, 65535))
        backup = None
        if "AUTOMA_CARE_LLAMA_BACKUP_PORT" in os.environ:
            if not llama:
                raise ValueError("Backup requires an enabled local inference provider")
            port = bounded("AUTOMA_CARE_LLAMA_BACKUP_PORT", 0, 1024, 65535)
            if port == llama.port:
                raise ValueError("Backup must use a distinct local port")
            backup = LocalLlamaProvider(port, backup=True)
        return cls(limit, LocalTemplateProvider(), bounded("AUTOMA_CARE_MA_TEMPLATE_LIMIT", limit),
                   bounded("AUTOMA_CARE_MA_BRIEF_LIMIT", limit), llama,
                   bounded("AUTOMA_CARE_MA_LLAMA_LIMIT", limit), backup,
                   bounded("AUTOMA_CARE_MA_LLAMA_BACKUP_LIMIT", limit))
