"""Loopback-only Flutter preview with a disposable synthetic demonstration account."""
import argparse
import hashlib
import json
import logging
import os
from contextlib import closing
from pathlib import Path
import secrets
from time import perf_counter

from fastapi import Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles

from .assistant_store import AssistantStore
from .ma_context import HealthContextStore
from .main import create_app, configured_ocr
from .profile_api import local_only
from .profile_vault import ProfileVault
from .report_history import ReportHistory
from .windows_credentials import read_token, save_token

log = logging.getLogger("care.preview")


def preview_app(database, web_directory):
    build_hash = hashlib.sha256((web_directory / "main.dart.js").read_bytes()).hexdigest()
    index = (web_directory / "index.html").read_text(encoding="utf-8").replace(
        'src="flutter_bootstrap.js"', f'src="flutter_bootstrap.js?v={build_hash[:16]}"')
    bootstrap = (web_directory / "flutter_bootstrap.js").read_text(encoding="utf-8").replace(
        '"mainJsPath":"main.dart.js"', f'"mainJsPath":"main.dart.js?v={build_hash[:16]}"')
    vault = ProfileVault(database)
    handle = "synthetic_preview_demo"
    if os.name == "nt":
        suffix = hashlib.sha256(str(database.resolve()).casefold().encode()).hexdigest()[:16]
        target = "AutomaCare/LocalPreview/" + suffix
        try:
            password = read_token(target=target)
        except OSError as exc:
            if exc.errno != 1168 and getattr(exc, "winerror", None) != 1168:
                raise
            password = secrets.token_urlsafe(32)
            save_token(password, target=target, username="Synthetic preview")
    else:
        handle = "synthetic_preview_" + secrets.token_hex(4)
        password = secrets.token_urlsafe(32)
    with closing(vault._connect()) as con:
        exists = con.execute("SELECT 1 FROM accounts WHERE handle=?", (handle,)).fetchone() is not None
    if not exists:
        vault.register(handle, password)
    session = vault.login(handle, password)
    if not exists:
        profile = vault.create_profile(session, {"label": "synthetic_preview", "age_band": "adult"},
                                       "synthetic-profile-v1")["id"]
        HealthContextStore(AssistantStore(vault)).create(session, profile, {
            "conditions": ["synthetic_example"], "communication_style": "step_by_step"})
        ReportHistory(vault).save(session, profile, {"test": "Synthetic example", "result": "42"})
    vault.logout(session)
    app = create_app(vault=vault, ocr=configured_ocr())

    @app.middleware("http")
    async def sanitized_request_log(request: Request, call_next):
        started = perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Care-Build"] = build_hash[:16]
            return response
        finally:
            route = request.scope.get("route")
            # Route templates exclude identifiers, query strings and request bodies.
            log.info(json.dumps({"event": "request", "method": request.method,
                                 "route": getattr(route, "path", "unmatched"), "status": status,
                                 "latency_ms": round((perf_counter() - started) * 1000)}))

    @app.post("/local/preview/session", dependencies=[Depends(local_only)])
    def preview_session(request: Request):
        if (request.headers.get("origin") != "http://127.0.0.1:8000" or
                request.headers.get("x-care-preview") != "synthetic-only"):
            raise HTTPException(403, "Local preview required")
        return {"token": vault.login(handle, password)}

    @app.get("/local/preview/build", dependencies=[Depends(local_only)])
    def preview_build():
        return {"sha256": build_hash}

    @app.get("/", response_class=HTMLResponse)
    def preview_index():
        return HTMLResponse(index)

    @app.get("/flutter_bootstrap.js")
    def preview_bootstrap():
        return Response(bootstrap, media_type="application/javascript")

    app.mount("/", StaticFiles(directory=web_directory, html=True), name="care-preview")
    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--web-directory", type=Path, required=True)
    args = parser.parse_args()
    if not args.database.is_absolute() or not args.database.parent.is_dir():
        parser.error("Use an absolute database path in an existing private directory")
    import uvicorn
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    uvicorn.run(preview_app(args.database, args.web_directory), host="127.0.0.1", port=8000,
                access_log=False)


if __name__ == "__main__":
    main()
