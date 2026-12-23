import os
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from .demo import DemoStore, demo_router
from .assistant_api import assistant_router
from .circle_api import circle_router
from .appointment_api import appointment_router
from .facility_search import facility_router
from .public_directory import public_directory_router
from .reminder_api import reminder_router
from .notification_api import notification_router
from .wellness_api import wellness_router
from .circle_notification_api import circle_notification_router
from .profile_api import local_only, profile_router
from .report_api import report_router
from .report_ocr import TesseractOcr
from .profile_vault import ProfileVault
from .entitlements import Entitlements, catalog, entitlement_dependencies
from .model_router import QUOTA_SWITCH_THRESHOLD
from .safety import clinical_state


def create_app(*, enable_demo: bool = False, store: DemoStore | None = None, vault: ProfileVault | None = None, ocr: TesseractOcr | None = None) -> FastAPI:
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
        return catalog()

    @api.get("/routing-policy")
    def routing_policy():
        return {"external_providers_enabled": False, "quota_switch_threshold": QUOTA_SWITCH_THRESHOLD, "health_data_external_routing": False}

    @api.middleware("http")
    async def prevent_local_caching(request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/local/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    if ocr is not None and vault is None:
        raise ValueError("Local profiles are required for synthetic OCR")
    if vault is not None:
        require, view = entitlement_dependencies(vault, Entitlements())
        api.add_api_route("/local/entitlements", view, methods=["GET"], dependencies=[Depends(local_only)])
        api.include_router(profile_router(vault))
        api.include_router(assistant_router(vault), dependencies=[Depends(require("assistant")), Depends(require("knowledge"))])
        api.include_router(circle_router(vault), dependencies=[Depends(require("circle"))])
        api.include_router(reminder_router(vault), dependencies=[Depends(require("reminders"))])
        api.include_router(notification_router(vault), dependencies=[Depends(require("reminders"))])
        api.include_router(wellness_router(vault), dependencies=[Depends(require("reminders"))])
        api.include_router(circle_notification_router(vault), dependencies=[Depends(require("circle"))])
        api.include_router(public_directory_router())
        api.include_router(facility_router(vault), dependencies=[Depends(require("health_map"))])
        api.include_router(appointment_router(vault), dependencies=[Depends(require("health_map"))])
        api.include_router(report_router(vault, ocr), dependencies=[Depends(require("reports"))])
    if enable_demo:
        api.include_router(demo_router(store if store is not None else DemoStore()))
    web_dir = os.environ.get("AUTOMA_CARE_WEB_DIR")
    if web_dir:
        directory = Path(web_dir)
        if not directory.is_absolute() or not (directory / "index.html").is_file():
            raise ValueError("A built local Care web directory is required")
        api.mount("/", StaticFiles(directory=directory, html=True), name="care-preview")
    return api


# Opt in only for a loopback-bound development server with synthetic fixtures.
def configured_vault() -> ProfileVault | None:
    if os.environ.get("AUTOMA_CARE_LOCAL_PROFILES") != "1":
        return None
    path = os.environ.get("AUTOMA_CARE_DB_PATH")
    if not path:
        raise ValueError("AUTOMA_CARE_DB_PATH is required for local profiles")
    return ProfileVault(Path(path))


def configured_ocr() -> TesseractOcr | None:
    path = os.environ.get("AUTOMA_CARE_OCR_EXECUTABLE")
    return TesseractOcr(Path(path)) if path else None


_vault = configured_vault()
app = create_app(enable_demo=os.environ.get("AUTOMA_CARE_SYNTHETIC_DEMO") == "1",
                 vault=_vault, ocr=configured_ocr() if _vault is not None else None)
