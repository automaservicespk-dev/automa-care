import asyncio
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zlib

import httpx
from app.main import create_app
from app.profile_vault import ProfileVault
from app.report_ocr import InvalidImage, MAX_BYTES, OcrUnavailable, TesseractOcr, validate_png


def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)


def png(width=2, height=2, pixels=None):
    if pixels is None:
        pixels = (b"\0" + b"\xff" * width) * height
    header = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b""))


class ReportOcrTests(unittest.TestCase):
    def test_png_validation_and_bomb_rejection(self):
        validate_png(png())
        image = png()
        validate_png(image[:33] + chunk(b"sBIT", bytes([8])) + image[33:])
        with self.assertRaises(InvalidImage):
            validate_png(image[:33] + chunk(b"sBIT", bytes([9])) + image[33:])
        for image in (b"not png", png()[:-1], png() + b"trailing",
                      png(4097, 1), png(2, 2, b"\0" * 10000), png(2, 2, b"\x05" * 6),
                      png()[:-5] + b"xxxxx", b"x" * (MAX_BYTES + 1)):
            with self.subTest(size=len(image)), self.assertRaises(InvalidImage):
                validate_png(image)

    def test_process_failure_and_synthetic_marker(self):
        engine = TesseractOcr(Path(sys.executable))
        with patch("app.report_ocr.subprocess.run", side_effect=subprocess.TimeoutExpired("ocr", 15)):
            with self.assertRaises(OcrUnavailable):
                engine.scan(png())
        with patch("app.report_ocr.subprocess.run",
                   return_value=subprocess.CompletedProcess([], 0, stdout=b"unmarked report")):
            with self.assertRaises(InvalidImage):
                engine.scan(png())
        with patch("app.report_ocr.subprocess.run",
                   return_value=subprocess.CompletedProcess([], 0, stdout=b"SYNTHETIC AUTOMA CARE\nTest Result Units")):
            result = engine.scan(png())
            self.assertEqual(len(result["explanations"]), 3)

    def test_api_auth_consent_size_and_no_persistence(self):
        with TemporaryDirectory() as temp, patch("app.profile_vault.derive", return_value=b"x" * 32):
            vault = ProfileVault(Path(temp) / "care.db")
            vault.register("synthetic_one", "synthetic passphrase")
            token = vault.login("synthetic_one", "synthetic passphrase")
            profile = vault.create_profile(token, {"label": "synthetic_one"}, "synthetic-profile-v1")["id"]
            app = create_app(vault=vault, ocr=TesseractOcr(Path(sys.executable)))
            url = f"/local/profiles/{profile}/reports/scan"
            headers = {"Authorization": "Bearer " + token, "Content-Type": "image/png",
                       "X-Synthetic-Only": "true", "X-Consent-Version": "synthetic-ocr-v1"}
            async def run():
                transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 5000))
                async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
                    self.assertEqual((await client.post(url, content=png())).status_code, 401)
                    self.assertEqual((await client.post(url, headers={"Authorization": "Bearer " + token},
                                                        content=png())).status_code, 422)
                    self.assertEqual((await client.post(url, headers=headers, content=b"x" * (MAX_BYTES + 1))).status_code, 413)
                    self.assertEqual((await client.post(url, headers=headers, content=b"invalid")).status_code, 422)
                    with patch("app.report_ocr.subprocess.run", return_value=subprocess.CompletedProcess(
                            [], 0, stdout=b"SYNTHETIC AUTOMA CARE\nTest Result Units")):
                        response = await client.post(url, headers=headers, content=png())
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.headers["cache-control"], "no-store")
                    self.assertIn("SYNTHETIC", response.json()["text"])
                    self.assertEqual((await client.post(url.replace(profile, "other"), headers=headers,
                                                        content=png())).status_code, 404)
            asyncio.run(run())
            self.assertNotIn(b"SYNTHETIC AUTOMA CARE", (Path(temp) / "care.db").read_bytes())
