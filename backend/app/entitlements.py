"""Server-side subscription policy. No billing or client-supplied grants."""
from dataclasses import dataclass
from typing import Protocol

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .profile_vault import InvalidLogin


@dataclass(frozen=True)
class Plan:
    id: str
    indicative_monthly_usd: int
    features: frozenset[str]


# Safety, privacy and access to existing records remain available on Free.
FREE_FEATURES = frozenset({"profiles", "assistant", "knowledge", "reports",
                           "circle", "reminders", "health_map"})
PLANS = {
    "free": Plan("free", 0, FREE_FEATURES),
    "premium": Plan("premium", 18, FREE_FEATURES | {"extended_exports"}),
    "family": Plan("family", 25, FREE_FEATURES | {"extended_exports", "household_dashboard"}),
}
# Proposed benefits remain unavailable until implemented and approved.
AVAILABLE_FEATURES = FREE_FEATURES


class PlanSource(Protocol):
    def plan_for(self, owner: str) -> str | None: ...


class FreePlanSource:
    def plan_for(self, owner: str) -> str:
        return "free"


class Entitlements:
    def __init__(self, source: PlanSource | None = None):
        self.source = source if source is not None else FreePlanSource()

    def resolve(self, owner: str) -> tuple[str | None, frozenset[str]]:
        plan_id = self.source.plan_for(owner)
        plan = PLANS.get(plan_id)
        if plan is None:
            return None, frozenset()
        return plan.id, plan.features & AVAILABLE_FEATURES

    def allows(self, owner: str, feature: str) -> bool:
        return feature in self.resolve(owner)[1]


def catalog():
    return {"currency": "USD", "checkout_enabled": False, "prices_are_illustrative": True,
            "plans": [{"id": plan.id, "monthly_price": plan.indicative_monthly_usd,
                       "available_features": sorted(plan.features & AVAILABLE_FEATURES),
                       "proposed_features": sorted(plan.features - AVAILABLE_FEATURES)}
                      for plan in PLANS.values()]}


def entitlement_dependencies(vault, policy):
    bearer = HTTPBearer(auto_error=False)

    def current(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
        if not credentials or credentials.scheme.lower() != "bearer" or len(credentials.credentials) > 128:
            raise HTTPException(401, "Session required")
        try:
            return vault._session(credentials.credentials).owner
        except InvalidLogin:
            raise HTTPException(401, "Invalid session") from None

    def require(feature):
        def check(owner: str = Depends(current)):
            try:
                allowed = policy.allows(owner, feature)
            except Exception:
                raise HTTPException(503, "Entitlement service unavailable") from None
            if not allowed:
                raise HTTPException(403, "Feature unavailable")
        return check

    def view(owner: str = Depends(current)):
        try:
            plan, features = policy.resolve(owner)
        except Exception:
            raise HTTPException(503, "Entitlement service unavailable") from None
        return {"plan": plan, "features": sorted(features), "checkout_enabled": False}

    return require, view
