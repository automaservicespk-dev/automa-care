"""Explicit, read-only synthetic profile snapshots for a named caregiver."""
from contextlib import closing
import base64
import hashlib
import hmac
import json
import secrets
from time import time
from uuid import uuid4

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .profile_vault import Conflict, Missing, ProfileVault, timestamp


class CircleDenied(Exception):
    pass


class CircleStore:
    def __init__(self, vault: ProfileVault):
        self.vault = vault

    @staticmethod
    def _aad(share, profile, owner, recipient):
        return f"automa-circle-v1:{share}:{profile}:{owner}:{recipient}".encode()

    @staticmethod
    def _event(con, target, share, kind):
        con.execute("INSERT INTO circle_events VALUES (?, ?, ?, ?, ?)",
                    (str(uuid4()), target, share, kind, timestamp()))

    @staticmethod
    def _audit(con, owner, recipient, profile, share, action):
        con.execute("INSERT INTO circle_audit VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (str(uuid4()), owner, recipient, profile, share, action, "synthetic-circle-v1", timestamp()))

    @staticmethod
    def _key(code):
        if not isinstance(code, str) or len(code) != 43:
            raise CircleDenied()
        try:
            key = base64.b64decode(code + "=", altchars=b"-_", validate=True)
        except (ValueError, TypeError):
            raise CircleDenied() from None
        if len(key) != 32:
            raise CircleDenied()
        return key

    @staticmethod
    def _summary(row):
        return {key: row[key] for key in ("id", "status", "created_at", "expires")}

    def _session(self, token):
        session = self.vault._session(token)
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            expired = con.execute("""SELECT id, owner, recipient, profile_id FROM circle_shares
                                     WHERE status IN ('pending','active') AND expires<=?""",
                                  (int(time()),)).fetchall()
            for row in expired:
                from .circle_notifications import revoke_schedule
                revoke_schedule(con, row["id"], row["owner"], row["recipient"])
                con.execute("""UPDATE circle_shares SET status='expired', nonce=NULL,
                               ciphertext=NULL, key_hash=NULL WHERE id=?""", (row["id"],))
                self._audit(con, row["owner"], row["recipient"], row["profile_id"], row["id"], "expired")
                self._event(con, row["owner"], row["id"], "expired")
                self._event(con, row["recipient"], row["id"], "expired")
        return session

    def invite(self, token, profile, recipient_handle):
        session = self._session(token)
        share, code, nonce = str(uuid4()), secrets.token_urlsafe(32), secrets.token_bytes(12)
        key = self._key(code)
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            row = con.execute("SELECT * FROM profiles WHERE id=? AND owner=?", (profile, session.owner)).fetchone()
            if not row:
                raise Missing()
            recipient = con.execute("SELECT id FROM accounts WHERE handle=?", (recipient_handle,)).fetchone()
            if not recipient or recipient["id"] == session.owner:
                raise Missing()
            recipient = recipient["id"]
            now = int(time())
            existing = con.execute("""SELECT 1 FROM circle_shares WHERE profile_id=? AND recipient=?
                                      AND status IN ('pending','active') AND expires>?""",
                                   (profile, recipient, now)).fetchone()
            count = con.execute("""SELECT count(*) FROM circle_shares WHERE profile_id=?
                                   AND status IN ('pending','active') AND expires>?""", (profile, now)).fetchone()[0]
            total = con.execute("SELECT count(*) FROM circle_shares WHERE profile_id=?", (profile,)).fetchone()[0]
            if existing or count >= 10 or total >= 100:
                raise Conflict()
            clear = AESGCM(session.key).decrypt(row["nonce"], row["ciphertext"], self.vault._aad(session.owner, profile))
            data = json.loads(clear)
            snapshot = {k: data[k] for k in ("label", "age_band")}
            ciphertext = AESGCM(key).encrypt(nonce, json.dumps(snapshot).encode(),
                                              self._aad(share, profile, session.owner, recipient))
            created, expires = timestamp(), now + 86400
            con.execute("INSERT INTO circle_shares VALUES (?, ?, ?, ?, 'pending', ?, ?, ?, ?, ?)",
                        (share, profile, session.owner, recipient, nonce, ciphertext,
                         hashlib.sha256(key).digest(), created, expires))
            self._audit(con, session.owner, recipient, profile, share, "invited")
            self._event(con, recipient, share, "invited")
        return {"id": share, "status": "pending", "expires": expires, "share_code": code}

    def inbox(self, token):
        session = self._session(token)
        with closing(self.vault._connect()) as con:
            rows = con.execute("""SELECT s.id, s.status, s.created_at, s.expires, a.handle AS owner_handle
                                  FROM circle_shares s JOIN accounts a ON a.id=s.owner
                                  WHERE s.recipient=? ORDER BY s.created_at DESC LIMIT 100""", (session.owner,)).fetchall()
        return [{**self._summary(row), "owner_handle": row["owner_handle"], "scope": "profile-summary"}
                for row in rows]

    def owned(self, token, profile):
        session = self._session(token)
        with closing(self.vault._connect()) as con:
            if not con.execute("SELECT 1 FROM profiles WHERE id=? AND owner=?", (profile, session.owner)).fetchone():
                raise Missing()
            rows = con.execute("""SELECT s.id, s.status, s.created_at, s.expires, a.handle AS recipient_handle
                                  FROM circle_shares s JOIN accounts a ON a.id=s.recipient
                                  WHERE s.profile_id=? AND s.owner=? ORDER BY s.created_at DESC LIMIT 100""",
                               (profile, session.owner)).fetchall()
        return [{**self._summary(row), "recipient_handle": row["recipient_handle"], "scope": "profile-summary"}
                for row in rows]

    def _recipient_row(self, con, session, share, status):
        row = con.execute("SELECT * FROM circle_shares WHERE id=? AND recipient=? AND status=?",
                          (share, session.owner, status)).fetchone()
        if not row or row["expires"] <= int(time()):
            raise Missing()
        return row

    def _decrypt(self, row, code):
        key = self._key(code)
        if not hmac.compare_digest(hashlib.sha256(key).digest(), row["key_hash"]):
            raise CircleDenied()
        try:
            clear = AESGCM(key).decrypt(row["nonce"], row["ciphertext"], self._aad(
                row["id"], row["profile_id"], row["owner"], row["recipient"]))
        except InvalidTag:
            raise CircleDenied() from None
        return json.loads(clear)

    def accept(self, token, share, code):
        session = self._session(token)
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            row = self._recipient_row(con, session, share, "pending")
            self._decrypt(row, code)
            con.execute("UPDATE circle_shares SET status='active', expires=? WHERE id=?",
                        (int(time()) + 7 * 86400, share))
            self._audit(con, row["owner"], row["recipient"], row["profile_id"], share, "accepted")
            self._event(con, row["owner"], share, "accepted")

    def read(self, token, share, code):
        session = self._session(token)
        with closing(self.vault._connect()) as con:
            row = self._recipient_row(con, session, share, "active")
            return self._decrypt(row, code)

    def close(self, token, share, *, owner_profile=None):
        session = self._session(token)
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            if owner_profile is not None:
                row = con.execute("SELECT * FROM circle_shares WHERE id=? AND profile_id=? AND owner=?",
                                  (share, owner_profile, session.owner)).fetchone()
                action, target = "revoked", row["recipient"] if row else None
            else:
                row = con.execute("SELECT * FROM circle_shares WHERE id=? AND recipient=?",
                                  (share, session.owner)).fetchone()
                action = "revoked" if row and row["status"] == "active" else "declined"
                target = row["owner"] if row else None
            if not row or row["status"] not in ("pending", "active"):
                raise Missing()
            from .circle_notifications import revoke_schedule
            revoke_schedule(con, share, row["owner"], row["recipient"])
            con.execute("""UPDATE circle_shares SET status=?, nonce=NULL, ciphertext=NULL, key_hash=NULL
                           WHERE id=?""", (action, share))
            self._audit(con, row["owner"], row["recipient"], row["profile_id"], share, action)
            self._event(con, target, share, action)

    def audit(self, token):
        session = self._session(token)
        with closing(self.vault._connect()) as con:
            rows = con.execute("""SELECT profile_id, share_id, action, version, recorded_at FROM circle_audit
                                  WHERE owner=? ORDER BY recorded_at DESC, id LIMIT 100""",
                               (session.owner,)).fetchall()
        return [dict(row) for row in rows]

    def notifications(self, token):
        session = self._session(token)
        with closing(self.vault._connect()) as con:
            rows = con.execute("""SELECT share_id, kind, recorded_at FROM circle_events
                                  WHERE target=? ORDER BY recorded_at DESC, id LIMIT 100""", (session.owner,)).fetchall()
        return [dict(row) for row in rows]
