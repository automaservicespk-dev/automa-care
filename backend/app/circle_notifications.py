"""Dual-consent generic daily notices for active Care Circle shares."""
from contextlib import closing
from time import time
from uuid import uuid4

from .profile_vault import Missing, timestamp
from .reminder_store import utc_now


def audit(con, share, actor, action):
    con.execute("INSERT INTO circle_notification_consent VALUES (?, ?, ?, ?, ?)",
                (str(uuid4()), share, actor, action, timestamp()))


def revoke_schedule(con, share, owner, recipient):
    row = con.execute("SELECT recipient_enabled FROM circle_notification_schedules WHERE share_id=?", (share,)).fetchone()
    if row:
        audit(con, share, owner, "revoke")
        if row["recipient_enabled"]:
            audit(con, share, recipient, "revoke")
        con.execute("DELETE FROM circle_notification_schedules WHERE share_id=?", (share,))


class CircleNotifications:
    def __init__(self, vault):
        self.vault = vault

    def session(self, token):
        from .circle_store import CircleStore
        return CircleStore(self.vault)._session(token)

    def settings(self, token, share, profile=None):
        session = self.session(token)
        with closing(self.vault._connect()) as con:
            row = self.active(con, share, session.owner, "owner" if profile is not None else "recipient")
            if profile is not None and row["profile_id"] != profile:
                raise Missing()
            schedule = con.execute("SELECT * FROM circle_notification_schedules WHERE share_id=?", (share,)).fetchone()
            return {"time_utc": schedule["time_utc"], "recipient_enabled": bool(schedule["recipient_enabled"])} if schedule else None

    def settings(self, token, share, profile=None):
        session = self.session(token)
        with closing(self.vault._connect()) as con:
            row = self.active(con, share, session.owner, "owner" if profile is not None else "recipient")
            if profile is not None and row["profile_id"] != profile:
                raise Missing()
            schedule = con.execute("SELECT * FROM circle_notification_schedules WHERE share_id=?", (share,)).fetchone()
            return {"time_utc": schedule["time_utc"], "recipient_enabled": bool(schedule["recipient_enabled"])} if schedule else None

    @staticmethod
    def active(con, share, actor, role):
        column = "owner" if role == "owner" else "recipient"
        row = con.execute(f"SELECT * FROM circle_shares WHERE id=? AND {column}=? AND status='active' AND expires>?",
                          (share, actor, int(time()))).fetchone()
        if not row:
            raise Missing()
        return row

    def owner_enable(self, token, profile, share, time_utc):
        session = self.session(token)
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            row = self.active(con, share, session.owner, "owner")
            if row["profile_id"] != profile:
                raise Missing()
            old = con.execute("SELECT time_utc FROM circle_notification_schedules WHERE share_id=?", (share,)).fetchone()
            if old and old["time_utc"] == time_utc:
                return
            revoke_schedule(con, share, row["owner"], row["recipient"])
            con.execute("INSERT INTO circle_notification_schedules VALUES (?, ?, 0, NULL)", (share, time_utc))
            audit(con, share, session.owner, "grant")

    def owner_disable(self, token, profile, share):
        session = self.session(token)
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            row = self.active(con, share, session.owner, "owner")
            if row["profile_id"] != profile:
                raise Missing()
            revoke_schedule(con, share, row["owner"], row["recipient"])

    def recipient_consent(self, token, share, enabled):
        session = self.session(token)
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            self.active(con, share, session.owner, "recipient")
            row = con.execute("SELECT recipient_enabled FROM circle_notification_schedules WHERE share_id=?", (share,)).fetchone()
            if not row:
                raise Missing()
            if bool(row[0]) != enabled:
                con.execute("UPDATE circle_notification_schedules SET recipient_enabled=?, last_ack_day=NULL WHERE share_id=?",
                            (int(enabled), share))
                audit(con, share, session.owner, "grant" if enabled else "revoke")

    def feed(self, token):
        session = self.session(token)
        now = utc_now()
        day = now.date().isoformat()
        with closing(self.vault._connect()) as con:
            rows = con.execute("""SELECT s.share_id, s.time_utc, s.last_ack_day FROM circle_notification_schedules s
                JOIN circle_shares c ON c.id=s.share_id WHERE c.recipient=? AND c.status='active'
                AND c.expires>? AND s.recipient_enabled=1""", (session.owner, int(time()))).fetchall()
        return [{"id": f"{row['share_id']}:{day}", "text": "A shared synthetic care update is available."}
                for row in rows if now.strftime("%H:%M") >= row["time_utc"] and row["last_ack_day"] != day]

    def acknowledge(self, token, event):
        session = self.vault._session(token)
        now = utc_now()
        day = now.date().isoformat()
        share, _, requested_day = event.partition(":")
        if requested_day != day:
            raise Missing()
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            self.active(con, share, session.owner, "recipient")
            row = con.execute("SELECT * FROM circle_notification_schedules WHERE share_id=?", (share,)).fetchone()
            if not row or not row["recipient_enabled"] or now.strftime("%H:%M") < row["time_utc"]:
                raise Missing()
            con.execute("UPDATE circle_notification_schedules SET last_ack_day=? WHERE share_id=?", (day, share))
