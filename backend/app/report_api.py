"""Local-only synthetic OCR. Images and extracted text are never persisted."""
from contextlib import closing

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.concurrency import run_in_threadpool

from .profile_api import local_only
from .profile_vault import InvalidLogin, ProfileVault
from .report_ocr import InvalidImage, MAX_BYTES, OcrBusy, OcrUnavailable, TesseractOcr


def report_router(vault: ProfileVault, engine: TesseractOcr) -> APIRouter:
    router = APIRouter(prefix="/local/profiles/{profile}/reports", dependencies=[Depends(local_only)],
                       tags=["local synthetic reports"])
    bearer = HTTPBearer(auto_error=False)

    @router.post("/scan")
    async def scan(profile: str, request: Request,
                   credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
        if not credentials or credentials.scheme.lower() != "bearer" or len(credentials.credentials) > 128:
            raise HTTPException(401, "Session required")
        try:
            session = vault._session(credentials.credentials)
        except InvalidLogin:
            raise HTTPException(401, "Invalid session") from None
        with closing(vault._connect()) as con:
            if not con.execute("SELECT 1 FROM profiles WHERE id=? AND owner=?", (profile, session.owner)).fetchone():
                raise HTTPException(404, "Profile not found")
        if (request.headers.get("content-type", "").lower() != "image/png"
                or request.headers.get("x-synthetic-only") != "true"
                or request.headers.get("x-consent-version") != "synthetic-ocr-v1"):
            raise HTTPException(422, "Synthetic PNG consent required")
        length = request.headers.get("content-length")
        if length is not None:
            try:
                declared = int(length)
            except ValueError:
                raise HTTPException(400, "Invalid length") from None
            if declared < 0 or declared > MAX_BYTES:
                raise HTTPException(413, "Image too large")
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > MAX_BYTES:
                raise HTTPException(413, "Image too large")
            body.extend(chunk)
        try:
            return await run_in_threadpool(engine.scan, bytes(body))
        except InvalidImage:
            raise HTTPException(422, "Invalid synthetic image") from None
        except OcrBusy:
            raise HTTPException(429, "OCR is busy") from None
        except OcrUnavailable:
            raise HTTPException(503, "Local OCR unavailable") from None

    return router
