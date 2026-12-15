import os

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from .demo import DemoStore, demo_router
from .model_router import QUOTA_SWITCH_THRESHOLD
from .safety import clinical_state


def create_app(*, enable_demo: bool = False, store: DemoStore | None = None) -> FastAPI:
    api = FastAPI(title="Automa Care API", version="0.1.0", docs_url="/docs")

    @api.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError):
        # Do not echo submitted values in validation responses.
        return JSONResponse(status_code=422, content={"detail": "Invalid request"},
                            headers={"Cache-Control": "no-store"})

    @api.get("/health")
    def health():
        return {"status": "ok", "environment": "local-development"}

    @api.get("/safety")
    def safety():
        return {"clinical": clinical_state().__dict__, "notice": "Not medical advice. Clinical actions are disabled."}

    @api.get("/plans")
    def plans():
        return {"currency": "USD", "plans": [{"id": "free", "monthly_price": 0}, {"id": "premium", "monthly_price": 18}, {"id": "family", "monthly_price": 25}], "checkout_enabled": False}

    @api.get("/routing-policy")
    def routing_policy():
        return {"external_providers_enabled": False, "quota_switch_threshold": QUOTA_SWITCH_THRESHOLD, "health_data_external_routing": False}

    if enable_demo:
        api.include_router(demo_router(store if store is not None else DemoStore()))
    return api


# Opt in only for a loopback-bound development server with synthetic fixtures.
app = create_app(enable_demo=os.environ.get("AUTOMA_CARE_SYNTHETIC_DEMO") == "1")
