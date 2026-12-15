# Local development

Use synthetic examples only. The local demo is temporary, contains no free text and is disabled by default. Do not enter real patient information.

## Setup

Use Python 3.13, Flutter 3.50.3, JDK 17 and the Android SDK. Install the Android platform and build tools requested by Flutter. Follow the [Flutter Android guide](https://docs.flutter.dev/platform-integration/android/setup) and [Windows PATH guide](https://docs.flutter.dev/install/add-to-path). Restart terminals after changing PATH.

From the repository root in PowerShell:

```powershell
python -m venv .venv
& "$PWD/.venv/Scripts/python.exe" -m pip install -r requirements-dev.lock
& "$PWD/.venv/Scripts/python.exe" -m pip install --no-build-isolation --no-deps -e .
& "$PWD/.venv/Scripts/python.exe" -m unittest discover -s backend/tests -t backend
cd mobile
flutter pub get --enforce-lockfile
flutter analyze --no-pub
flutter test --no-pub
flutter build apk --debug --no-pub
```

## Try the synthetic workspace

Start the API from the repository root:

```powershell
$env:AUTOMA_CARE_SYNTHETIC_DEMO = '1'
& "$PWD/.venv/Scripts/python.exe" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

For a connected, authorized Android device, run `adb reverse tcp:8000 tcp:8000`, then from `mobile` run `flutter run --dart-define=CARE_DEMO=true`. Remove the reverse mapping with `adb reverse --remove tcp:8000` after testing. The app uses fixed loopback transport only in debug builds. Sessions expire after 30 minutes and are reclaimed on the next access or creation; ending a session revokes its token immediately. Restarting the server discards all sessions. Stop the server and clear the environment variable when finished.

VS Code has launch configurations for the local API and tests. Select the project virtual environment if the debugger cannot find Python. Debugger launch and physical device behavior require separate verification.

## Limits

Local synthetic profiles, conversations, consented Circle snapshots, reminders
and appointment notes can be enabled as described in [local profiles](local-profiles.md).
The [OCR preview](local-ocr.md) requires a separately configured local executable.
Real patient data, clinical advice, external AI, device monitoring and payments
remain disabled. See the [roadmap](roadmap.md). Release signing is deliberately
not configured. The Android debug build is not a production release.

## Verify the prepared environment

After installing the pinned dependencies, run the following from the repository
root. The script checks Python dependencies, runs the backend and Flutter
tests and analysis, and checks that dependency locks and the Gradle wrapper
stay unchanged. It does not install dependencies or deploy anything.

```powershell
& "$PWD/.venv/Scripts/python.exe" scripts/verify_local.py --build
```

Use `--flutter` with the installed Flutter executable path if it is not on PATH.
Omit `--build` to skip the Android build. Optional native OCR verification
requires `AUTOMA_CARE_TEST_OCR` to point to the trusted Tesseract executable.
The Flutter launcher may bootstrap its own SDK tools. The verification
script refuses the detected Windows launcher when it contains an execution
policy bypass. Review the [Windows launcher diagnostics](flutter-windows.md)
and use an approved build host. Physical-device testing and independent
clinical and privacy review remain outstanding.

The Windows Codex sandbox may run as a different account from the SDK owner. Git can then reject the Flutter SDK as having dubious ownership. Use the supported approval route for host commands where required; do not disable Git ownership checks globally. Network access is controlled by the active Codex permission profile and managed policy.
