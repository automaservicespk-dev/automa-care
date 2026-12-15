"""Local, synthetic, self-reported reminders. No clinical or delivery actions."""
from contextlib import closing
from datetime import datetime, timezone
import json
import secrets
from uuid import uuid4

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .profile_vault import Conflict, Missing, subkey, timestamp


def utc_now():
    return datetime.now(timezone.utc)


class ReminderStore:
    def __init__(self, vault):
        self.vault = vault

    @staticmethod
    def _aad(owner, profile, reminder, part):
        return f"automa-care-reminder-v1:{owner}:{profile}:{reminder}:{part}".encode()

    def _encrypt(self, session, profile, reminder, part, value):
        nonce = secrets.token_bytes(12)
        cipher = AESGCM(subkey(session.key, b"reminders")).encrypt(
            nonce, json.dumps(value, separators=(",", ":")).encode(),
            self._aad(session.owner, profile, reminder, part))
        return nonce, cipher

    def _decrypt(self, session, profile, reminder, part, row):
        return json.loads(AESGCM(subkey(session.key, b"reminders")).decrypt(
            row["nonce"], row["ciphertext"],
            self._aad(session.owner, profile, reminder, part)))

    @staticmethod
    def _profile(con, session, profile):
        if not con.execute("SELECT 1 FROM profiles WHERE id=? AND owner=?",
                           (profile, session.owner)).fetchone():
            raise Missing()

    @staticmethod
    def _reminder(con, profile, reminder):
        row = con.execute("SELECT * FROM reminders WHERE id=? AND profile_id=?",
                          (reminder, profile)).fetchone()
        if row is None:
            raise Missing()
        return row

    @staticmethod
    def _consent(con, session, profile, reminder, action):
        con.execute("INSERT INTO reminder_consent VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (str(uuid4()), session.owner, profile, reminder, action,
                     "synthetic-reminder-v1", timestamp()))

    def create(self, token, profile, label, time_utc):
        session = self.vault._session(token)
        reminder = str(uuid4())
        nonce, cipher = self._encrypt(session, profile, reminder, "schedule",
                                      {"label": label, "time_utc": time_utc})
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            self._profile(con, session, profile)
            if con.execute("SELECT count(*) FROM reminders WHERE profile_id=?", (profile,)).fetchone()[0] >= 30:
                raise Conflict("Reminder limit reached")
            con.execute("INSERT INTO reminders VALUES (?, ?, ?, ?)", (reminder, profile, nonce, cipher))
            self._consent(con, session, profile, reminder, "grant")
        return {"id": reminder}

    def _view(self, con, session, profile, row, now):
        reminder = row["id"]
        schedule = self._decrypt(session, profile, reminder, "schedule", row)
        day = now.date().isoformat()
        mark = con.execute("SELECT * FROM reminder_marks WHERE reminder_id=? AND day=?",
                           (reminder, day)).fetchone()
        status = (self._decrypt(session, profile, reminder, day, mark)["status"] if mark
                  else "due" if now.strftime("%H:%M") >= schedule["time_utc"] else "upcoming")
        return {"id": reminder, **schedule, "status": status}

    def list(self, token, profile):
        session = self.vault._session(token)
        now = utc_now()
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN")
            self._profile(con, session, profile)
            rows = con.execute("SELECT * FROM reminders WHERE profile_id=? ORDER BY id", (profile,)).fetchall()
            items = [self._view(con, session, profile, row, now) for row in rows]
        items.sort(key=lambda item: (item["time_utc"], item["id"]))
        counts = {status: sum(item["status"] == status for item in items)
                  for status in ("upcoming", "due", "done", "skipped")}
        return {"day_utc": now.date().isoformat(), "reminders": items, "summary": counts}

    def mark(self, token, profile, reminder, status):
        session = self.vault._session(token)
        now = utc_now()
        day = now.date().isoformat()
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            self._profile(con, session, profile)
            row = self._reminder(con, profile, reminder)
            if self._view(con, session, profile, row, now)["status"] == "upcoming":
                raise Conflict("Reminder is not due")
            nonce, cipher = self._encrypt(session, profile, reminder, day, {"status": status})
            con.execute("INSERT OR REPLACE INTO reminder_marks VALUES (?, ?, ?, ?)",
                        (reminder, day, nonce, cipher))

    def delete(self, token, profile, reminder):
        session = self.vault._session(token)
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            self._profile(con, session, profile)
            self._reminder(con, profile, reminder)
            self._consent(con, session, profile, reminder, "revoke")
            con.execute("DELETE FROM reminders WHERE id=?", (reminder,))
