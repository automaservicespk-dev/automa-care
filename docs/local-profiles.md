# Local synthetic profiles

This feature is for synthetic development data only. It is disabled unless explicitly enabled. No clinical service or production identity system is available.

## Run locally

Install the pinned dependencies using [local development](local-development.md). In PowerShell, from the repository root, choose a private directory owned by the current Windows user.

```powershell
$careDir = Join-Path $env:LOCALAPPDATA 'AutomaCare/synthetic'
New-Item -ItemType Directory -Force -Path $careDir | Out-Null
$env:AUTOMA_CARE_LOCAL_PROFILES = '1'
$env:AUTOMA_CARE_DB_PATH = Join-Path $careDir 'care.db'
& "$PWD/.venv/Scripts/python.exe" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
```

Stop the server after testing and clear both environment variables. Use one server process because sessions and rate limits live in memory. Never expose this development server to a network. The database path must be absolute and its parent must already exist.

## Workflow

1. POST synthetic credentials to `/local/accounts`. Handles start with `synthetic_` and passwords require 12 to 128 characters. Use a unique synthetic passphrase.
2. POST the same credentials to `/local/sessions` and send the returned token as a Bearer authorization header.
3. POST to `/local/profiles` with a synthetic label, age band, `synthetic_only: true`, `consent: true` and `consent_version: "synthetic-profile-v1"`.
4. GET or PUT profiles through `/local/profiles` and `/local/profiles/{id}`. DELETE revokes consent and removes the profile. GET `/local/consent` shows the account's consent events.
5. DELETE `/local/sessions/current` to sign out. Sessions expire after 30 minutes and disappear on restart.

## Protection and limits

SQLite stores account handles, salts, password verifiers, IDs, timestamps and consent events as metadata. Profile contents are encrypted with AES-GCM and a fresh random nonce for each write. The encryption key is derived from the passphrase using scrypt and held in server memory during a session. Separate keys are derived for verification and encryption. The profile ID and owner are authenticated with the ciphertext to detect row substitution.

Each account can access only its own profiles. Authentication is rate limited and only one memory-intensive password calculation runs at a time. Revocation deletes the encrypted row and records a consent event. SQLite secure deletion is enabled, but filesystem snapshots and backups may retain old data. Protect the directory with operating system permissions.

There is no password recovery, account deletion, multi-factor authentication, production identity, backup policy or approved clinical use. Losing the passphrase loses access to the encrypted profile. A compromised running server can access active session keys. This is field encryption, not full database encryption. Review these limitations before designing any production system.

## Technical references

- [Python SQLite transactions and parameters](https://docs.python.org/3.13/library/sqlite3.html)
- [OWASP password storage guidance](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- [OWASP session management guidance](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [Cryptography AES-GCM documentation](https://cryptography.io/en/stable/hazmat/primitives/aead/)

The pinned cryptography package is free and licensed under Apache-2.0 or BSD-3-Clause. It provides maintained authenticated encryption with Windows wheels. No hosted service or paid key management is used.

## Mobile preview

The debug-only profile screen connects to the loopback API. Start the server as described above. For a connected Android device, run `adb reverse tcp:8000 tcp:8000` and start Flutter with `flutter run --dart-define=CARE_PROFILES=true`. Remove the reverse rule with `adb reverse --remove tcp:8000` when finished. Use synthetic passphrases and labels only.

The app keeps the bearer token in memory and signs out when the profile screen closes. Android cleartext access is limited to the debug network configuration. The release build does not enable this screen. Widget tests cover consent, revocation and expiry. A Dart HTTP integration probe exercises the local API. Physical-device behavior still requires device testing.
