# Physical Android testing

Use synthetic examples only. A current debug APK must first be built on an approved Flutter build host. The existing Windows launcher is restricted by the project's execution-policy checks. Follow [the build guidance](flutter-windows.md) and do not bypass those checks.

1. Enable USB debugging on a test Android device and approve its connection on the device. Use the official Android SDK platform tools.
2. Install the freshly built debug APK with `adb install -r <debug-apk-path>`. Use a dedicated test device or confirm any existing app data can be retained before installing.
3. Start the documented loopback-only local profile server. For OCR, configure a trusted local Tesseract executable as described in [local OCR](local-ocr.md).
4. Run `adb reverse tcp:8000 tcp:8000`. Open the debug app, create a synthetic account and profile, then create separate MA conversations.
5. Check consent, health-context revocation, report scan and review, and per-message report opt-in. Verify an emergency phrase displays escalation wording. Check another synthetic profile cannot see the first profile's records.
6. Check reminders, Care Circle and Health Map using synthetic entries. Record which actions are manual and which notifications actually arrive. Test accessibility with TalkBack and large text.
7. Remove the reverse mapping with `adb reverse --remove tcp:8000` and stop the local server. Revoke test profiles through the app. Keep device and build evidence free of real patient information.

Physical device execution and notification delivery remain unverified until a test device is available. A debug APK build alone cannot establish these results.
