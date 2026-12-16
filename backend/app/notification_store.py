"""Consent-gated, foreground-pollable synthetic notification feed."""
from contextlib import closing
from uuid import uuid4

from .profile_vault import Missing, timestamp
from .reminder_store import ReminderStore, utc_now


class NotificationStore:
    def __init__(self, vault):
        self.vault = vault
        self.reminders = ReminderStore(vault)

    @staticmethod
    def audit(con, session, profile, action):
        con.execute("INSERT INTO notification_consent VALUES (?, ?, ?, ?, ?)",
                    (str(uuid4()), session.owner, profile, action, timestamp()))

    def preferences(self, token, profile):
        session = self.vault._session(token)
        with closing(self.vault._connect()) as con:
            self.reminders._profile(con, session, profile)
            row = con.execute("SELECT * FROM notification_preferences WHERE profile_id=?", (profile,)).fetchone()
            return self.reminders._decrypt(session, profile, profile, "notifications", row) if row else None

    def enable(self, token, profile, summary_time):
        session = self.vault._session(token)
        nonce, cipher = self.reminders._encrypt(session, profile, profile, "notifications",
                                                 {"summary_time_utc": summary_time})
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            self.reminders._profile(con, session, profile)
            exists = con.execute("SELECT 1 FROM notification_preferences WHERE profile_id=?", (profile,)).fetchone()
            con.execute("INSERT OR REPLACE INTO notification_preferences VALUES (?, ?, ?)", (profile, nonce, cipher))
            if not exists:
                self.audit(con, session, profile, "grant")

    def disable(self, token, profile):
        session = self.vault._session(token)
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            self.reminders._profile(con, session, profile)
            if con.execute("DELETE FROM notification_preferences WHERE profile_id=?", (profile,)).rowcount:
                self.audit(con, session, profile, "revoke")
            con.execute("DELETE FROM notification_receipts WHERE profile_id=?", (profile,))

    def _events(self, con, session, profile, now):
        self.reminders._profile(con, session, profile)
        pref = con.execute("SELECT * FROM notification_preferences WHERE profile_id=?", (profile,)).fetchone()
        if not pref:
            return []
        settings = self.reminders._decrypt(session, profile, profile, "notifications", pref)
        day = now.date().isoformat()
        rows = con.execute("SELECT * FROM reminders WHERE profile_id=?", (profile,)).fetchall()
        items = [self.reminders._view(con, session, profile, row, now) for row in rows]
        events = [{"id": f"reminder:{item['id']}:{day}", "kind": "reminder",
                   "text": "A synthetic reminder is due."} for item in items if item["status"] == "due"]
        if now.strftime("%H:%M") >= settings["summary_time_utc"]:
            events.append({"id": f"summary:{day}", "kind": "summary",
                           "text": "Your synthetic daily summary is available."})
        acknowledged = {r[0] for r in con.execute(
            "SELECT event_id FROM notification_receipts WHERE profile_id=?", (profile,))}
        return [event for event in events if event["id"] not in acknowledged]

    def events(self, token, profile):
        session = self.vault._session(token)
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN")
            return self._events(con, session, profile, utc_now())

    def acknowledge(self, token, profile, event_id):
        session = self.vault._session(token)
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            events = self._events(con, session, profile, utc_now())
            if not any(event["id"] == event_id for event in events):
                raise Missing()
            con.execute("INSERT INTO notification_receipts VALUES (?, ?)", (profile, event_id))
            # Receipts are only needed for the current UTC day.
            con.execute("DELETE FROM notification_receipts WHERE profile_id=? AND event_id NOT LIKE ?",
                        (profile, "%" + utc_now().date().isoformat()))
