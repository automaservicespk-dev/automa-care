"""Local provider contract and hard limits for the synthetic MA prototype."""
from dataclasses import dataclass
import os
from typing import Protocol


class ResponseProvider(Protocol):
    name: str

    def respond(self, text: str) -> str: ...


def possible_emergency(text: str) -> bool:
    return any(word in text.lower() for word in
               ("chest pain", "can't breathe", "cannot breathe", "suicid", "overdose",
                "unconscious", "severe bleeding", "stroke"))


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
class ProviderSettings:
    daily_limit: int
    provider: ResponseProvider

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
        return cls(limit, LocalTemplateProvider())
