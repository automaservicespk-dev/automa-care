# Synthetic report scanning

The optional local OCR endpoint extracts text from a bounded synthetic PNG using a trusted Tesseract executable. The debug mobile screen generates its own synthetic example after explicit consent. Camera capture, file selection and real patient uploads are disabled.

## Enable locally

Install Tesseract from a trusted distribution and verify its version. Start the local profile server as described in [local profiles](local-profiles.md), with an absolute executable path set before startup.

```powershell
$env:AUTOMA_CARE_OCR_EXECUTABLE = 'C:\\path\\to\\tesseract.exe'
```

Clear this variable when finished. The endpoint is absent when it is unset. Open a profile and select **Synthetic report scan** in the debug app. The [mobile setup](local-profiles.md) describes the loopback connection.

## Limits

The API accepts only authenticated, profile-scoped requests with explicit synthetic consent headers. PNG input is limited to 1 MiB and two million pixels. The parser checks dimensions, chunk types, checksums and bounded decompression. Only one OCR process runs at a time, with a 15-second timeout. Data passes through process pipes and is not stored by the application.

The image must contain the recognized words SYNTHETIC AUTOMA CARE. This marker cannot prove that content is synthetic. Only use generated examples. English OCR can misread text. The explanation describes report labels only and never interprets values, diagnoses or changes treatment. There is no clinical validation or production upload security review.

The configured executable is trusted local code. Protect its directory and use a maintained distribution. Native image processing still carries risk. Production scanning requires isolation, malware controls, consent and retention review, and independent clinical validation.

Automated tests cover the API with a simulated OCR process, PNG validation, and Flutter-generated PNG interoperability. A real Tesseract 5.4.0 synthetic image was also verified through the authenticated HTTP API on Windows. The optional native test runs with `AUTOMA_CARE_TEST_OCR` set to the absolute executable path. The bundled fixture is generated from synthetic text.

## References

- [Tesseract documentation](https://tesseract-ocr.github.io/tessdoc/Home.html)
- [Tesseract source and Apache-2.0 license](https://github.com/tesseract-ocr/tesseract)
- [OWASP file upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)
