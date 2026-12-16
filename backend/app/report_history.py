"""Consented, encrypted history for explicitly reviewed synthetic OCR results."""
from contextlib import closing
import json
import re
import secrets
from threading import Lock
from time import monotonic
from uuid import uuid4

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from .profile_vault import Conflict, Missing, subkey, timestamp

LABEL = re.compile(r"\b(Test|Result|Units|Reference range)\s*:\s*", re.I)
KEYS = {"test": "test", "result": "result", "units": "units", "reference range": "reference_range"}
VERSION = "synthetic-report-history-v1"


def extract_fields(text):
    matches = list(LABEL.finditer(text[:4000]))
    result = {}
    for i, match in enumerate(matches):
        key = KEYS[match.group(1).lower()]
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text[:4000])
        value = text[match.end():end].split("\n", 1)[0].strip()[:80]
        if key not in result:
            result[key] = value
    return {key: result.get(key, "") for key in KEYS.values()}


def report_summary(fields):
    # Describe the transcription only. Never infer significance from a value.
    from .knowledge import REFERENCES, evidence
    reference = next(ref for ref in REFERENCES if ref.id == "lab-results")
    return {"text": "The reviewed report contains a test label and a printed result. "
                    "Units describe the measurement scale. A reference range, when present, "
                    "is a comparison interval. Ask a qualified clinician to explain the result in context.",
            "sources": [evidence(reference)]}


class ReviewTickets:
    """Short-lived, one-use, process-local proof of a scan for this owner/profile."""
    def __init__(self):
        self._lock = Lock()
        self._items = {}

    def issue(self, owner, profile):
        with self._lock:
            now = monotonic()
            self._items = {k: v for k, v in self._items.items() if v[2] > now}
            if len(self._items) >= 128:
                raise Conflict("Too many pending reviews")
            ticket = secrets.token_urlsafe(32)
            self._items[ticket] = (owner, profile, now + 600)
            return ticket

    def save(self, ticket, owner, profile, operation):
        with self._lock:
            item = self._items.get(ticket)
            if not item or item[:2] != (owner, profile) or item[2] <= monotonic():
                raise Missing("Review expired or unavailable")
            result = operation()
            del self._items[ticket]
            return result


class ReportHistory:
    def __init__(self, vault):
        self.vault = vault

    @staticmethod
    def _profile(con, session, profile):
        if not con.execute("SELECT 1 FROM profiles WHERE id=? AND owner=?", (profile, session.owner)).fetchone():
            raise Missing("Profile not found")

    @staticmethod
    def _aad(session, profile, report):
        return f"automa-care-report-v1:{session.owner}:{profile}:{report}".encode()

    @staticmethod
    def consent(con, session, profile, report, action):
        con.execute("INSERT INTO report_consent VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (str(uuid4()), session.owner, profile, report, action, VERSION, timestamp()))

    def save(self, token, profile, fields):
        session = self.vault._session(token)
        report, nonce, created = str(uuid4()), secrets.token_bytes(12), timestamp()
        cipher = AESGCM(subkey(session.key, b"report-history")).encrypt(
            nonce, json.dumps(fields).encode(), self._aad(session, profile, report))
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            self._profile(con, session, profile)
            if con.execute("SELECT count(*) FROM reports WHERE profile_id=?", (profile,)).fetchone()[0] >= 100:
                raise Conflict("Report limit reached")
            con.execute("INSERT INTO reports VALUES (?, ?, ?, ?, ?)", (report, profile, nonce, cipher, created))
            self.consent(con, session, profile, report, "grant")
        return {"id": report, "fields": fields, "created_at": created, "summary": report_summary(fields)}

    def list(self, token, profile):
        session = self.vault._session(token)
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN")
            self._profile(con, session, profile)
            rows = con.execute("SELECT * FROM reports WHERE profile_id=? ORDER BY created_at DESC, id", (profile,)).fetchall()
            result = []
            for row in rows:
                fields = json.loads(AESGCM(subkey(session.key, b"report-history")).decrypt(
                    row["nonce"], row["ciphertext"], self._aad(session, profile, row["id"])))
                result.append({"id": row["id"], "created_at": row["created_at"],
                               "fields": fields, "summary": report_summary(fields)})
            return result

    def delete(self, token, profile, report):
        session = self.vault._session(token)
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            self._profile(con, session, profile)
            if con.execute("DELETE FROM reports WHERE id=? AND profile_id=?", (report, profile)).rowcount != 1:
                raise Missing("Report not found")
            self.consent(con, session, profile, report, "revoke")
