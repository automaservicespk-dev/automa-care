"""Owner-scoped, encrypted synthetic appointment notes."""
from contextlib import closing
import json
import secrets
from uuid import uuid4

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .profile_vault import Conflict, Missing, subkey, timestamp
from .reminder_store import ReminderStore


class AppointmentStore:
    def __init__(self, vault):
        self.vault = vault

    @staticmethod
    def _aad(session, profile, appointment):
        return f"automa-care-appointment-v1:{session.owner}:{profile}:{appointment}".encode()

    def _encrypt(self, session, profile, appointment, data):
        nonce = secrets.token_bytes(12)
        cipher = AESGCM(subkey(session.key, b"appointments")).encrypt(
            nonce, json.dumps(data, separators=(",", ":")).encode(), self._aad(session, profile, appointment))
        return nonce, cipher

    def _decrypt(self, session, profile, row):
        return json.loads(AESGCM(subkey(session.key, b"appointments")).decrypt(
            row["nonce"], row["ciphertext"], self._aad(session, profile, row["id"])))

    @staticmethod
    def _consent(con, session, profile, appointment, action):
        con.execute("INSERT INTO appointment_consent VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (str(uuid4()), session.owner, profile, appointment, action,
                     "synthetic-appointment-v1", timestamp()))

    @staticmethod
    def _row(con, profile, appointment):
        row = con.execute("SELECT * FROM appointments WHERE id=? AND profile_id=?",
                          (appointment, profile)).fetchone()
        if row is None:
            raise Missing()
        return row

    def create(self, token, profile, label, day, time_utc):
        session = self.vault._session(token)
        appointment = str(uuid4())
        data = {"label": label, "day": day, "time_utc": time_utc, "status": "planned"}
        nonce, cipher = self._encrypt(session, profile, appointment, data)
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            ReminderStore._profile(con, session, profile)
            if con.execute("SELECT count(*) FROM appointments WHERE profile_id=?", (profile,)).fetchone()[0] >= 100:
                raise Conflict()
            con.execute("INSERT INTO appointments VALUES (?, ?, ?, ?)", (appointment, profile, nonce, cipher))
            self._consent(con, session, profile, appointment, "grant")
        return {"id": appointment}

    def list(self, token, profile):
        session = self.vault._session(token)
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN")
            ReminderStore._profile(con, session, profile)
            rows = con.execute("SELECT * FROM appointments WHERE profile_id=?", (profile,)).fetchall()
            items = [{"id": row["id"], **self._decrypt(session, profile, row)} for row in rows]
        return sorted(items, key=lambda item: (item["day"], item["time_utc"], item["id"]))

    def cancel(self, token, profile, appointment):
        session = self.vault._session(token)
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            ReminderStore._profile(con, session, profile)
            data = self._decrypt(session, profile, self._row(con, profile, appointment))
            data["status"] = "cancelled"
            nonce, cipher = self._encrypt(session, profile, appointment, data)
            con.execute("UPDATE appointments SET nonce=?, ciphertext=? WHERE id=?", (nonce, cipher, appointment))

    def delete(self, token, profile, appointment):
        session = self.vault._session(token)
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            ReminderStore._profile(con, session, profile)
            self._row(con, profile, appointment)
            self._consent(con, session, profile, appointment, "revoke")
            con.execute("DELETE FROM appointments WHERE id=?", (appointment,))
