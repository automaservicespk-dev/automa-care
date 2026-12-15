import os
from pathlib import Path
import unittest

from app.report_ocr import TesseractOcr


@unittest.skipUnless(os.environ.get("AUTOMA_CARE_TEST_OCR"), "Native OCR engine not configured")
class NativeOcrTests(unittest.TestCase):
    def test_synthetic_fixture(self):
        engine = TesseractOcr(Path(os.environ["AUTOMA_CARE_TEST_OCR"]))
        image = (Path(__file__).parent / "fixtures/synthetic_report.png").read_bytes()
        result = engine.scan(image)
        self.assertIn("SYNTHETIC AUTOMA CARE", result["text"].upper())
        self.assertGreaterEqual(len(result["explanations"]), 3)
