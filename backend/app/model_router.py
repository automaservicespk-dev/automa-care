from dataclasses import dataclass

QUOTA_SWITCH_THRESHOLD = 0.80


@dataclass(frozen=True)
class ProviderCandidate:
    name: str
    local: bool
    suitable: bool
    free_access_confirmed: bool = False
    quota_used_fraction: float | None = None


def select_provider(
    candidates: list[ProviderCandidate], *, contains_health_data: bool, synthetic_data: bool, external_enabled: bool
) -> str | None:
    # Health information stays on device. Never route it to a hosted API.
    eligible = []
    for candidate in candidates:
        if not candidate.suitable:
            continue
        if candidate.local:
            eligible.append(candidate)
            continue
        if contains_health_data or not synthetic_data or not external_enabled:
            continue
        if not candidate.free_access_confirmed or candidate.quota_used_fraction is None:
            continue
        if not 0 <= candidate.quota_used_fraction < QUOTA_SWITCH_THRESHOLD:
            continue
        eligible.append(candidate)
    # Prefer local inference; order among remote candidates is caller-controlled.
    eligible.sort(key=lambda item: not item.local)
    return eligible[0].name if eligible else None
