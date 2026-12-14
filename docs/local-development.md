# Local development

## Readiness snapshot (2026-12-14)

Observed in the available Windows session: Windows 10 build 19045, 11th Gen Intel Core i5-1145G7, 8 logical CPUs, Python 3.13.17, Git installed, VS Code installed, about 7.4 GiB RAM visible to the session (about 0.4 GiB available at inspection), and about 90.6 GiB free on C:. The Windows app inventory shows VS Code and Python. WMI and `systeminfo` were denied, so Dell model, installed RAM modules, GPU, and full software inventory could not be independently confirmed. `C:\Automa\Automa-Care` is present.

Flutter/Dart, Android SDK/build tools, GitHub CLI and Ollama were not found on PATH or at the checked common locations. VS Code extension listing could not complete because VS Code could not write its profile log directory. Python runs; Git runs. A GitHub connector is authenticated as `automaservicespk-dev`; it lists private `automa-hq` only. A shell GitHub probe failed to connect to github.com:443.

## Next steps when network and machine access are available

1. Install the current stable Flutter SDK from the [official Flutter Windows guide](https://docs.flutter.dev/install/manual). Install Android Studio or the official Android command-line tools, then accept SDK licenses and install the platform/build tools required by Flutter.
2. Add Flutter `bin` to the user PATH; run `flutter doctor -v` and `flutter doctor --android-licenses`. Install the official Flutter and Dart extensions from the VS Code Marketplace. Add Microsoft's Python extension.
3. From this directory run `python -m venv .venv`, activate it, `python -m pip install -e ".[dev]"`, then `python -m unittest discover -s backend/tests -t backend`.
4. Run `flutter pub get`, `flutter analyze`, `flutter test`, then `flutter build apk --debug`. A connected Android device is sufficient; the emulator is optional and needs extra disk/RAM.
5. Install Ollama from its official distribution only after confirming sufficient free RAM. Keep one small quantized model loaded at a time.

The shell currently has no outbound network route and WMI inventory access is denied. These checks and installs were therefore not claimed as complete.
