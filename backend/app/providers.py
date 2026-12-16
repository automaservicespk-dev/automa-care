"""Local provider contract and hard limits for the synthetic MA prototype."""
from dataclasses import dataclass
import os
import unicodedata
from typing import Protocol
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

    def respond(self, text: str) -> str:
        if possible_emergency(text):
            return ("If this may be an emergency, contact local emergency services now. "
                    "I cannot assess or diagnose emergencies.")
        return ("I can help organize synthetic notes and questions for a qualified clinician. "
                "I cannot diagnose, prescribe or change treatment. "
                "If this could be an emergency, contact local emergency services now.")


@dataclass(frozen=True)
class LocalBriefProvider:
    name: str = "local-brief"

    def respond(self, text: str) -> str:
        if possible_emergency(text):
            return ("If this may be an emergency, contact local emergency services now. "
                    "I cannot assess or diagnose emergencies.")
        return ("I can help organize questions for a qualified clinician. "
                "I cannot diagnose, prescribe or change treatment. "
                "For a possible emergency, contact local emergency services now.")


@dataclass(frozen=True)
class ProviderSettings:
    daily_limit: int
    provider: ResponseProvider
    template_limit: int
    brief_limit: int

    def router(self):
        return LocalRouter((Candidate(self.provider, self.template_limit),
                            Candidate(LocalBriefProvider(), self.brief_limit)))

    @classmethod
    def from_environment(cls):
        name = os.environ.get("AUTOMA_CARE_MA_PROVIDER", "local-template")
        if name != "local-template":
            raise ValueError("Only the local-template provider is approved")
        try:
            limit = int(os.environ.get("AUTOMA_CARE_MA_DAILY_LIMIT", "100"))
        except ValueError:
            raise ValueError("MA daily limit must be an integer") from None
        if not 1 <= limit <= 1000:
            raise ValueError("MA daily limit must be between 1 and 1000")
        def provider_limit(key):
            try:
                value = int(os.environ.get(key, str(limit)))
            except ValueError:
                raise ValueError("Provider limit must be an integer") from None
            if not 1 <= value <= 1000:
                raise ValueError("Provider limit must be between 1 and 1000")
            return value
        return cls(limit, LocalTemplateProvider(),
                   provider_limit("AUTOMA_CARE_MA_TEMPLATE_LIMIT"),
                   provider_limit("AUTOMA_CARE_MA_BRIEF_LIMIT"))
