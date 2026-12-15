"""Run local checks using installed tools. Never deploy."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
LOCKS = ("requirements-dev.lock", "mobile/pubspec.lock",
         "mobile/android/gradle/wrapper/gradle-wrapper.properties",
         "mobile/android/gradle/wrapper/gradle-wrapper.jar")


def fingerprints():
    return {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in LOCKS}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--flutter", default="flutter", help="Path to the Flutter executable")
    parser.add_argument("--build", action="store_true", help="Also build the debug Android APK")
    args = parser.parse_args()
    flutter = shutil.which(args.flutter)
    if not flutter:
        parser.error("Flutter was not found. Provide --flutter with the installed executable path.")
    # The Windows Flutter launcher can invoke PowerShell with a process-scoped
    # policy bypass. Leave managed security decisions to the host owner.
    launcher = Path(flutter)
    shared = launcher.parent / "internal" / "shared.bat"
    if sys.platform == "win32" and launcher.suffix.lower() in {".bat", ".cmd"} and shared.is_file():
        if "-executionpolicy bypass" in shared.read_text(encoding="utf-8", errors="replace").lower():
            parser.error("This Flutter launcher uses PowerShell execution-policy bypass. "
                         "Use an approved build host or a reviewed launcher without bypass. "
                         "See docs/flutter-windows.md.")
    before = fingerprints()

    def run(command, cwd):
        print("+", subprocess.list2cmdline(command), flush=True)
        subprocess.run(command, cwd=cwd, check=True)

    try:
        run([sys.executable, "-m", "pip", "check"], ROOT)
        run([sys.executable, "-m", "unittest", "discover", "-s", "backend/tests", "-t", "backend"], ROOT)
        run([flutter, "analyze", "--no-pub"], ROOT / "mobile")
        run([flutter, "test", "--no-pub"], ROOT / "mobile")
        if args.build:
            run([flutter, "build", "apk", "--debug", "--no-pub", "--dart-define=CARE_PROFILES=true"],
                ROOT / "mobile")
    finally:
        if fingerprints() != before:
            raise SystemExit("A dependency lock or Gradle wrapper changed. Review it before proceeding.")
    print("Local verification passed. Physical-device and clinical validation remain separate.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        raise SystemExit(exc.returncode) from None
