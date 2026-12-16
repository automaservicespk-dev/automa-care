"""Optional self-reported daily wellness notes. No clinical scoring."""
from contextlib import closing
from uuid import uuid4

from .profile_vault import Missing, timestamp
from .reminder_store import ReminderStore, utc_now


class WellnessStore:
    def __init__(self, vault):
        self.vault = vault
        self.crypto = ReminderStore(vault)

    @staticmethod
    def audit(con, owner, profile, day, action):
        con.execute("INSERT INTO wellness_consent VALUES (?, ?, ?, ?, ?, ?)",
                    (str(uuid4()), owner, profile, day, action, timestamp()))

    def save(self, token, profile, values):
        session = self.vault._session(token)
        day = utc_now().date().isoformat()
        nonce, cipher = self.crypto._encrypt(session, profile, day, "wellness", values)
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            self.crypto._profile(con, session, profile)
            exists = con.execute("SELECT 1 FROM wellness_checkins WHERE profile_id=? AND day=?", (profile, day)).fetchone()
            con.execute("INSERT OR REPLACE INTO wellness_checkins VALUES (?, ?, ?, ?)", (profile, day, nonce, cipher))
            if not exists:
                self.audit(con, session.owner, profile, day, "grant")
        return {"day_utc": day, **values}

    def list(self, token, profile, before="9999-99-99"):
        session = self.vault._session(token)
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN")
            self.crypto._profile(con, session, profile)
            rows = con.execute("SELECT * FROM wellness_checkins WHERE profile_id=? AND day<? ORDER BY day DESC LIMIT 30",
                               (profile, before)).fetchall()
            return [{"day_utc": r["day"], **self.crypto._decrypt(session, profile, r["day"], "wellness", r)}
                    for r in rows]

    def delete(self, token, profile, day):
        session = self.vault._session(token)
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            self.crypto._profile(con, session, profile)
            if con.execute("DELETE FROM wellness_checkins WHERE profile_id=? AND day=?", (profile, day)).rowcount != 1:
                raise Missing()
            self.audit(con, session.owner, profile, day, "revoke")
