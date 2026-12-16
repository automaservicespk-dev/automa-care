# Review evidence

The source inventory scans backend application Python, mobile Dart library files and Android Kotlin files for a small set of unsafe execution, dynamic SQL and certificate-bypass patterns. Run `python tools/security_source_review.py` from the repository root. This is a targeted review aid and does not certify the whole application.

The scan found two locations in 72 files. The Circle query chooses its column from the fixed owner/recipient alternatives and binds the other values. OCR launches an explicitly configured executable with a fixed argument list, bounded input and timeout. Both require continued review if changed.

The review also identified an escalation gap when a conversation reached its message limit. Emergency guidance is now returned without persistence at the limit. Ordinary requests remain rejected. The mobile client displays the transient guidance. A regression test covers both cases.

The Dart HTTP integration test runs the actual client against a disposable local API. It exercises account creation, login, profile creation, conversation and context, wellness, notification preferences, appointment timeline, entitlements, reminder deletion, public directory, revocation and logout. It uses a non-Android notification stub. This verifies transport and data contracts, not Flutter rendering or device delivery. Set `AUTOMA_CARE_TEST_DART` to the absolute Dart executable and run the backend test suite to enable it.

Known risks remain. Emergency keyword detection is incomplete. Local inference can hold a SQLite write transaction for up to the socket timeout. Android cancellation is best effort when signing out or revoking a profile, and changes made outside the app cannot immediately cancel device alarms. Independent security and clinical review remain necessary.

CI run 49846989142 passed Python. Flutter stopped during action resolution because the upload-artifact pin did not exist. The pin now points to the verified [v4.6.2 release commit](https://github.com/actions/upload-artifact/commit/ea165f8d65b6e75b540449e92b4886f43607fa02). The corrected run is documented below.

## Verified build on 16 December 2026

[CI run 49848894388](https://github.com/automaservicespk-dev/automa-care/actions/runs/49848894388) passed for `4c6dc06`. The Python job ran 77 tests. Flutter analysis and 17 widget/unit tests passed, and the debug APK built successfully. The private artifact `automa-care-debug-apk` was downloaded and its ZIP SHA-256 matched GitHub's digest `5f1fc88bab00f226492a5386552e21693fd4cc106e7a88c1b03c7ada8bec3ba6`. The extracted APK SHA-256 is `33d4eead83010562cb02d8794eee0f80e757592677f3c089a8078157e88945fa`.

The artifact expires on 23 December. No Android device was attached when `adb devices -l` ran. Background delivery, cancellation, reboot behavior and physical end-to-end use remain unverified. The CI run does not test real model inference.
