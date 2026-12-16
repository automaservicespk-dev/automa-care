# Synthetic report scanning and review

The optional local OCR endpoint extracts text from bounded synthetic PNGs using a trusted Tesseract executable. The debug mobile screen generates its own example. Camera capture, file selection and real patient uploads are disabled.

## Enable locally

Start the local profile server as described in [local profiles](local-profiles.md) with `AUTOMA_CARE_OCR_EXECUTABLE` set to the absolute path of the trusted Tesseract executable. Clear the variable when finished. The routes are absent when it is unset.

## Review and history

Scanning requires an authenticated profile and explicit synthetic processing consent. Images and raw OCR text are not saved. The API returns proposed labelled fields and a one-use, profile-bound review ticket valid for ten minutes. The user must verify or correct the fields and explicitly consent to encrypted local storage. Saved fields can be listed and deleted. Deletion and profile revocation record consent events. Tickets expire on server restart. The history routes require the optional OCR configuration.

The PNG parser checks dimensions, chunk types, checksums and bounded decompression. Input is limited to 1 MiB and two million pixels. One OCR process runs at a time with a 15-second timeout. The recognized SYNTHETIC AUTOMA CARE marker is not proof of synthetic content. Use only generated examples.

OCR and field parsing can make mistakes. Explanations describe report labels only. The app does not interpret results, diagnose, prescribe or change treatment. Production scanning requires isolation, privacy and retention review, clinical validation and independent security review. The executable must be maintained and protected from modification.

## References

- [Tesseract documentation](https://tesseract-ocr.github.io/tessdoc/Home.html)
- [Tesseract source and license](https://github.com/tesseract-ocr/tesseract)
- [OWASP file upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)

## Verification

Set `AUTOMA_CARE_TEST_OCR` to the absolute trusted executable path to run the native fixture tests. The loopback HTTP test exercises registration, scanning, review, encrypted storage, replay rejection and deletion using a temporary database. This does not verify a physical Android device or clinical interpretation.
