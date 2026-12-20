"""Local synthetic profiles. Encrypted payloads and process-local sessions."""
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import sqlite3
from threading import BoundedSemaphore, Lock
from time import monotonic
from uuid import uuid4

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class VaultError(Exception):
    pass


class InvalidLogin(VaultError):
    pass


class Conflict(VaultError):
    pass


class Missing(VaultError):
    pass


class Busy(VaultError):
    pass


def timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def derive(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**17, r=8, p=1,
                          maxmem=256 * 1024 * 1024, dklen=32)


def subkey(root: bytes, purpose: bytes) -> bytes:
    return hmac.digest(root, b"automa-care-v1:" + purpose, "sha256")


def token_hash(token: str) -> bytes:
    return hashlib.sha256(token.encode("utf-8")).digest()


@dataclass(frozen=True)
class Session:
    owner: str
    key: bytes
    expires: float


class ProfileVault:
    """Single-process local store. The password-derived key is held in memory only."""

    def __init__(self, path: Path, *, session_seconds: int = 1800):
        if not path.is_absolute() or not path.parent.is_dir() or path.is_symlink():
            raise ValueError("Database requires an absolute path in an existing local directory")
        self.path = path
        self.session_seconds = session_seconds
        self._sessions: dict[bytes, Session] = {}
        self._lock = Lock()
        self._hash_slot = BoundedSemaphore(1)
        self._attempts: list[float] = []
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            if not path.is_file():
                raise ValueError("Database path must be a regular file")
        else:
            os.close(fd)
        self._migrate()

    def _connect(self):
        con = sqlite3.connect(self.path, timeout=5)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys=ON")
        con.execute("PRAGMA secure_delete=ON")
        return con

    def _migrate(self):
        with closing(self._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            version = con.execute("PRAGMA user_version").fetchone()[0]
            application = con.execute("PRAGMA application_id").fetchone()[0]
            if version not in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12) or (version and application != 0x41434152):
                raise ValueError("Unsupported or unrecognized Care database")
            if version == 0:
                if application != 0 or con.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                ).fetchone():
                    raise ValueError("Unsupported or unrecognized Care database")
                statements = [
                    """CREATE TABLE accounts (
                        id TEXT PRIMARY KEY, handle TEXT NOT NULL UNIQUE,
                        salt BLOB NOT NULL, verifier BLOB NOT NULL, created_at TEXT NOT NULL)""",
                    """CREATE TABLE profiles (
                        id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES accounts(id),
                        nonce BLOB NOT NULL, ciphertext BLOB NOT NULL, created_at TEXT NOT NULL)""",
                    "CREATE INDEX profiles_owner ON profiles(owner)",
                    """CREATE TABLE consent_events (
                        id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES accounts(id),
                        profile_id TEXT NOT NULL, action TEXT NOT NULL CHECK(action IN ('grant','revoke')),
                        version TEXT NOT NULL, recorded_at TEXT NOT NULL)""",
                    "PRAGMA application_id=0x41434152",
                    "PRAGMA user_version=1",
                ]
                for statement in statements:
                    con.execute(statement)
                version = 1
            if version == 1:
                from .ma_schema import MA_SCHEMA
                for statement in MA_SCHEMA:
                    con.execute(statement)
                version = 2
            if version == 2:
                from .usage_schema import USAGE_SCHEMA
                for statement in USAGE_SCHEMA:
                    con.execute(statement)
                version = 3
            if version == 3:
                from .circle_schema import CIRCLE_SCHEMA
                for statement in CIRCLE_SCHEMA:
                    con.execute(statement)
                version = 4
            if version == 4:
                from .reminder_schema import REMINDER_SCHEMA
                for statement in REMINDER_SCHEMA:
                    con.execute(statement)
                version = 5
            if version == 5:
                from .appointment_schema import APPOINTMENT_SCHEMA
                for statement in APPOINTMENT_SCHEMA:
                    con.execute(statement)
                version = 6
            if version == 6:
                from .provider_schema import PROVIDER_SCHEMA
                for statement in PROVIDER_SCHEMA:
                    con.execute(statement)
                version = 7

            if version == 7:
                from .report_schema import REPORT_SCHEMA
                for statement in REPORT_SCHEMA:
                    con.execute(statement)
                version = 8
            if version == 8:
                from .inference_schema import INFERENCE_SCHEMA
                for statement in INFERENCE_SCHEMA:
                    con.execute(statement)
                version = 9
            if version == 9:
                from .notification_schema import NOTIFICATION_SCHEMA
                for statement in NOTIFICATION_SCHEMA:
                    con.execute(statement)
                version = 10
            if version == 10:
                from .wellness_schema import WELLNESS_SCHEMA
                for statement in WELLNESS_SCHEMA:
                    con.execute(statement)
                version = 11
            if version == 11:
                from .cloudflare_schema import CLOUDFLARE_SCHEMA
                for statement in CLOUDFLARE_SCHEMA:
                    con.execute(statement)

    def _derive_limited(self, password: str, salt: bytes) -> bytes:
        with self._lock:
            now = monotonic()
            self._attempts = [t for t in self._attempts if t > now - 60]
            if len(self._attempts) >= 20:
                raise Busy("Authentication rate limit reached")
            self._attempts.append(now)
        if not self._hash_slot.acquire(blocking=False):
            raise Busy("Authentication is busy")
        try:
            return derive(password, salt)
        finally:
            self._hash_slot.release()

    def register(self, handle: str, password: str) -> str:
        salt = secrets.token_bytes(16)
        root = self._derive_limited(password, salt)
        owner = str(uuid4())
        try:
            with closing(self._connect()) as con, con:
                con.execute("INSERT INTO accounts VALUES (?, ?, ?, ?, ?)",
                            (owner, handle, salt, subkey(root, b"verify"), timestamp()))
        except sqlite3.IntegrityError as exc:
            raise Conflict("Handle already exists") from exc
        return owner

    def login(self, handle: str, password: str) -> str:
        with closing(self._connect()) as con:
            row = con.execute("SELECT id, salt, verifier FROM accounts WHERE handle=?", (handle,)).fetchone()
        root = self._derive_limited(password, row["salt"] if row else bytes(16))
        verifier = subkey(root, b"verify")
        if not row or not hmac.compare_digest(verifier, row["verifier"]):
            raise InvalidLogin("Invalid credentials")
        token = secrets.token_urlsafe(32)
        with self._lock:
            now = monotonic()
            self._sessions = {k: v for k, v in self._sessions.items() if v.expires > now}
            if len(self._sessions) >= 256:
                raise Busy("Session capacity reached")
            self._sessions[token_hash(token)] = Session(row["id"], subkey(root, b"profile-key"),
                                                         now + self.session_seconds)
        return token

    def _session(self, token: str) -> Session:
        with self._lock:
            key = token_hash(token)
            session = self._sessions.get(key)
            if session is None or session.expires <= monotonic():
                self._sessions.pop(key, None)
                raise InvalidLogin("Session expired or invalid")
            return session

    def logout(self, token: str):
        with self._lock:
            self._sessions.pop(token_hash(token), None)

    @staticmethod
    def _aad(owner: str, profile: str) -> bytes:
        return f"automa-care-profile-v1:{owner}:{profile}".encode()

    def create_profile(self, token: str, payload: dict, consent_version: str) -> dict:
        session = self._session(token)
        profile, nonce, created = str(uuid4()), secrets.token_bytes(12), timestamp()
        ciphertext = AESGCM(session.key).encrypt(
            nonce, json.dumps(payload, separators=(",", ":")).encode(), self._aad(session.owner, profile))
        with closing(self._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            count = con.execute("SELECT count(*) FROM profiles WHERE owner=?", (session.owner,)).fetchone()[0]
            if count >= 20:
                raise Conflict("Profile limit reached")
            con.execute("INSERT INTO profiles VALUES (?, ?, ?, ?, ?)",
                        (profile, session.owner, nonce, ciphertext, created))
            con.execute("INSERT INTO consent_events VALUES (?, ?, ?, 'grant', ?, ?)",
                        (str(uuid4()), session.owner, profile, consent_version, created))
        return {"id": profile, **payload, "created_at": created}

    def list_profiles(self, token: str) -> list[dict]:
        session = self._session(token)
        with closing(self._connect()) as con:
            rows = con.execute("SELECT * FROM profiles WHERE owner=? ORDER BY created_at, id",
                               (session.owner,)).fetchall()
        result = []
        for row in rows:
            clear = AESGCM(session.key).decrypt(row["nonce"], row["ciphertext"],
                                                 self._aad(session.owner, row["id"]))
            result.append({"id": row["id"], **json.loads(clear), "created_at": row["created_at"]})
        return result

    def update_profile(self, token: str, profile: str, payload: dict) -> dict:
        session = self._session(token)
        nonce = secrets.token_bytes(12)
        ciphertext = AESGCM(session.key).encrypt(
            nonce, json.dumps(payload, separators=(",", ":")).encode(), self._aad(session.owner, profile))
        with closing(self._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            changed = con.execute("UPDATE profiles SET nonce=?, ciphertext=? WHERE id=? AND owner=?",
                                  (nonce, ciphertext, profile, session.owner))
            if changed.rowcount != 1:
                raise Missing("Profile not found")
            created = con.execute("SELECT created_at FROM profiles WHERE id=? AND owner=?",
                                  (profile, session.owner)).fetchone()[0]
        return {"id": profile, **payload, "created_at": created}

    def consent_history(self, token: str) -> list[dict]:
        session = self._session(token)
        with closing(self._connect()) as con:
            rows = con.execute("""SELECT profile_id, action, version, recorded_at FROM consent_events
                                  WHERE owner=? ORDER BY recorded_at, id""", (session.owner,)).fetchall()
        return [dict(row) for row in rows]

    def revoke_profile(self, token: str, profile: str):
        session = self._session(token)
        with closing(self._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            shares = con.execute("""SELECT id, recipient FROM circle_shares
                                    WHERE profile_id=? AND owner=? AND status IN ('pending','active')""",
                                 (profile, session.owner)).fetchall()
            reminders = con.execute("SELECT id FROM reminders WHERE profile_id=?", (profile,)).fetchall() if con.execute(
                "SELECT 1 FROM profiles WHERE id=? AND owner=?", (profile, session.owner)).fetchone() else []
            appointments = con.execute("""SELECT a.id FROM appointments a JOIN profiles p ON p.id=a.profile_id
                                          WHERE p.id=? AND p.owner=?""", (profile, session.owner)).fetchall()
            ma_grants = con.execute("""SELECT e.item_id, e.kind, e.version FROM ma_consent_events e
                WHERE e.owner=? AND e.profile_id=? AND e.action='grant' AND
                ((e.kind='thread' AND EXISTS (SELECT 1 FROM ma_threads t WHERE t.id=e.item_id AND t.profile_id=e.profile_id))
                 OR (e.kind='memory' AND EXISTS (SELECT 1 FROM ma_memories m WHERE m.id=e.item_id AND m.profile_id=e.profile_id)))""",
                (session.owner, profile)).fetchall()
            reports = con.execute("""SELECT r.id FROM reports r JOIN profiles p ON p.id=r.profile_id
                WHERE p.id=? AND p.owner=?""", (profile, session.owner)).fetchall()
            from .notification_store import NotificationStore
            from .circle_notifications import revoke_schedule
            if con.execute("""SELECT 1 FROM notification_preferences n JOIN profiles p ON p.id=n.profile_id
                              WHERE p.id=? AND p.owner=?""", (profile, session.owner)).fetchone():
                NotificationStore.audit(con, session, profile, "revoke")
            for share in shares:
                revoke_schedule(con, share["id"], session.owner, share["recipient"])
            from .wellness_store import WellnessStore
            days = con.execute("""SELECT w.day FROM wellness_checkins w JOIN profiles p ON p.id=w.profile_id
                                 WHERE p.id=? AND p.owner=?""", (profile, session.owner)).fetchall()
            for day in days:
                WellnessStore.audit(con, session.owner, profile, day["day"], "revoke")
            deleted = con.execute("DELETE FROM profiles WHERE id=? AND owner=?", (profile, session.owner))
            if deleted.rowcount != 1:
                raise Missing("Profile not found")
            for report in reports:
                con.execute("INSERT INTO report_consent VALUES (?, ?, ?, ?, 'revoke', 'synthetic-report-history-v1', ?)",
                            (str(uuid4()), session.owner, profile, report["id"], timestamp()))
            for grant in ma_grants:
                con.execute("INSERT INTO ma_consent_events VALUES (?, ?, ?, ?, ?, 'revoke', ?, ?)",
                            (str(uuid4()), session.owner, profile, grant["item_id"], grant["kind"], grant["version"], timestamp()))
            for appointment in appointments:
                con.execute("INSERT INTO appointment_consent VALUES (?, ?, ?, ?, 'revoke', 'synthetic-appointment-v1', ?)",
                            (str(uuid4()), session.owner, profile, appointment["id"], timestamp()))
            for reminder in reminders:
                con.execute("INSERT INTO reminder_consent VALUES (?, ?, ?, ?, 'revoke', 'synthetic-reminder-v1', ?)",
                            (str(uuid4()), session.owner, profile, reminder["id"], timestamp()))
            for share in shares:
                con.execute("INSERT INTO circle_audit VALUES (?, ?, ?, ?, ?, 'revoked', 'synthetic-circle-v1', ?)",
                            (str(uuid4()), session.owner, share["recipient"], profile, share["id"], timestamp()))
                con.execute("INSERT INTO circle_events VALUES (?, ?, ?, 'revoked', ?)",
                            (str(uuid4()), share["recipient"], share["id"], timestamp()))
            con.execute("INSERT INTO consent_events VALUES (?, ?, ?, 'revoke', 'synthetic-profile-v1', ?)",
                        (str(uuid4()), session.owner, profile, timestamp()))
