"""Bounded routing for approved local adapters. No network or billing adapters."""
from dataclasses import dataclass
from typing import Protocol


class ProviderUnavailable(Exception):
    """An adapter could not complete a request and may be skipped."""


class ProviderCapacity(Exception):
    """No approved adapter has remaining capacity."""


class LocalAdapter(Protocol):
    name: str

    def respond(self, text: str) -> str: ...


@dataclass(frozen=True)
class Candidate:
    adapter: LocalAdapter
    daily_limit: int

    def __post_init__(self):
        if self.daily_limit < 1:
            raise ValueError("Provider limit must be positive")


class LocalRouter:
    def __init__(self, candidates):
        self.candidates = tuple(candidates)
        names = [c.adapter.name for c in self.candidates]
        if not names or len(names) != len(set(names)):
            raise ValueError("Unique local provider names required")
        if not set(names) <= {"local-template", "local-brief", "local-llama", "local-llama-backup",
                              "cloudflare-workers-ai"}:
            raise ValueError("Unapproved provider")

    def respond(self, text, usage, *, context=None):
        for candidate in self.candidates:
            used = usage.get(candidate.adapter.name, 0)
            # Switch at 80% before starting the next request.
            if used * 5 >= candidate.daily_limit * 4:
                continue
            try:
                if candidate.adapter.name in ("local-llama", "local-llama-backup", "cloudflare-workers-ai"):
                    if context is None:
                        continue
                    return candidate.adapter.name, candidate.adapter.respond_with_context(context)
                return candidate.adapter.name, candidate.adapter.respond(text)
            except ProviderUnavailable:
                continue
        raise ProviderCapacity()
