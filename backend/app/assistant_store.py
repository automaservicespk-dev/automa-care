"""Encrypted, profile-scoped synthetic conversations and explicit memory."""
from contextlib import closing
from datetime import datetime, timezone
import json
import secrets
from uuid import uuid4

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .knowledge import KnowledgeIndex
from .providers import ProviderSettings, possible_emergency
from .profile_vault import Conflict, Missing, ProfileVault, subkey, timestamp


class QuotaExceeded(Exception):
    pass


def utc_day():
    return datetime.now(timezone.utc).date().isoformat()


class AssistantStore:
    def __init__(self, vault: ProfileVault):
        self.vault = vault
        self.settings = ProviderSettings.from_environment()
        self.knowledge = KnowledgeIndex()

    def _scope(self, con, token, profile):
        session = self.vault._session(token)
        if not con.execute("SELECT 1 FROM profiles WHERE id=? AND owner=?",
                           (profile, session.owner)).fetchone():
            raise Missing("Profile not found")
        return session

    @staticmethod
    def _aad(owner, profile, kind, item):
        return f"automa-care-ma-v1:{owner}:{profile}:{kind}:{item}".encode()

    def _seal(self, session, profile, kind, item, payload):
        nonce = secrets.token_bytes(12)
        cipher = AESGCM(subkey(session.key, b"ma-content"))
        return nonce, cipher.encrypt(nonce, json.dumps(payload).encode(),
                                     self._aad(session.owner, profile, kind, item))

    def _open(self, session, profile, kind, row):
        cipher = AESGCM(subkey(session.key, b"ma-content"))
        clear = cipher.decrypt(row["nonce"], row["ciphertext"],
                               self._aad(session.owner, profile, kind, row["id"]))
        return json.loads(clear)

    @staticmethod
    def _event(con, owner, profile, item, kind, action, version):
        con.execute("INSERT INTO ma_consent_events VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (str(uuid4()), owner, profile, item, kind, action, version, timestamp()))

    def create_thread(self, token, profile, title, topic):
        item, created = str(uuid4()), timestamp()
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            session = self._scope(con, token, profile)
            count = con.execute("SELECT count(*) FROM ma_threads WHERE profile_id=?", (profile,)).fetchone()[0]
            if count >= 50:
                raise Conflict("Conversation limit reached")
            nonce, ciphertext = self._seal(session, profile, "thread", item, {"title": title, "topic": topic})
            con.execute("INSERT INTO ma_threads VALUES (?, ?, ?, ?, ?)",
                        (item, profile, nonce, ciphertext, created))
            self._event(con, session.owner, profile, item, "thread", "grant", "synthetic-thread-v1")
        return {"id": item, "title": title, "topic": topic, "created_at": created}

    def list_threads(self, token, profile):
        with closing(self.vault._connect()) as con:
            session = self._scope(con, token, profile)
            rows = con.execute("SELECT * FROM ma_threads WHERE profile_id=? ORDER BY created_at, id",
                               (profile,)).fetchall()
            return [{"id": row["id"], **self._open(session, profile, "thread", row),
                     "created_at": row["created_at"]} for row in rows]

    def _thread(self, con, profile, thread):
        row = con.execute("SELECT * FROM ma_threads WHERE id=? AND profile_id=?", (thread, profile)).fetchone()
        if not row:
            raise Missing("Conversation not found")
        return row

    def messages(self, token, profile, thread):
        with closing(self.vault._connect()) as con:
            session = self._scope(con, token, profile)
            self._thread(con, profile, thread)
            rows = con.execute("SELECT * FROM ma_messages WHERE thread_id=? ORDER BY sequence",
                               (thread,)).fetchall()
            return [{"id": row["id"], "role": row["role"],
                     **self._open(session, profile, self._message_kind(
                         row["thread_id"], row["sequence"], row["role"]), row)} for row in rows]

    @staticmethod
    def _message_kind(thread, sequence, role):
        return f"message:{thread}:{sequence}:{role}"

    def reply(self, token, profile, thread, text):
        result = []
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            session = self._scope(con, token, profile)
            thread_row = self._thread(con, profile, thread)
            count = con.execute("SELECT count(*) FROM ma_messages WHERE thread_id=?", (thread,)).fetchone()[0]
            if count >= 100:
                raise Conflict("Message limit reached")
            day = utc_day()
            usage = con.execute("SELECT calls FROM ma_daily_usage WHERE profile_id=? AND day=?",
                                (profile, day)).fetchone()
            if usage and usage[0] >= self.settings.daily_limit:
                raise QuotaExceeded()
            con.execute("""INSERT INTO ma_daily_usage VALUES (?, ?, 1)
                           ON CONFLICT(profile_id, day) DO UPDATE SET calls=calls+1""", (profile, day))
            response = self.settings.provider.respond(text)
            topic = self._open(session, profile, "thread", thread_row)["topic"]
            references = [] if possible_emergency(text) else self.knowledge.search(text, topic)
            for offset, (role, content) in enumerate((("user", text), ("assistant", response))):
                item = str(uuid4())
                kind = self._message_kind(thread, count + offset, role)
                payload = {"text": content}
                if role == "assistant" and references:
                    payload["references"] = references
                nonce, ciphertext = self._seal(session, profile, kind, item, payload)
                con.execute("INSERT INTO ma_messages VALUES (?, ?, ?, ?, ?, ?)",
                            (item, thread, count + offset, role, nonce, ciphertext))
                result.append({"id": item, "role": role, **payload})
        return result

    def usage(self, token, profile):
        day = utc_day()
        with closing(self.vault._connect()) as con:
            self._scope(con, token, profile)
            row = con.execute("SELECT calls FROM ma_daily_usage WHERE profile_id=? AND day=?",
                              (profile, day)).fetchone()
        return {"day": day, "used": row[0] if row else 0, "limit": self.settings.daily_limit,
                "provider": self.settings.provider.name}

    def delete_thread(self, token, profile, thread):
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            session = self._scope(con, token, profile)
            self._thread(con, profile, thread)
            con.execute("DELETE FROM ma_threads WHERE id=?", (thread,))
            self._event(con, session.owner, profile, thread, "thread", "revoke", "synthetic-thread-v1")

    def add_memory(self, token, profile, topic, text):
        item, created = str(uuid4()), timestamp()
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            session = self._scope(con, token, profile)
            count = con.execute("SELECT count(*) FROM ma_memories WHERE profile_id=?", (profile,)).fetchone()[0]
            if count >= 50:
                raise Conflict("Memory limit reached")
            nonce, ciphertext = self._seal(session, profile, "memory", item, {"topic": topic, "text": text})
            con.execute("INSERT INTO ma_memories VALUES (?, ?, ?, ?, ?)",
                        (item, profile, nonce, ciphertext, created))
            self._event(con, session.owner, profile, item, "memory", "grant", "synthetic-memory-v1")
        return {"id": item, "topic": topic, "text": text, "created_at": created}

    def memories(self, token, profile, topic=None):
        with closing(self.vault._connect()) as con:
            session = self._scope(con, token, profile)
            rows = con.execute("SELECT * FROM ma_memories WHERE profile_id=? ORDER BY created_at, id",
                               (profile,)).fetchall()
            result = [{"id": row["id"], **self._open(session, profile, "memory", row),
                       "created_at": row["created_at"]} for row in rows]
            return [item for item in result if topic is None or item["topic"] == topic]

    def context(self, token, profile, thread):
        with closing(self.vault._connect()) as con:
            session = self._scope(con, token, profile)
            topic = self._open(session, profile, "thread", self._thread(con, profile, thread))["topic"]
        return self.memories(token, profile, topic)

    def delete_memory(self, token, profile, item):
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            session = self._scope(con, token, profile)
            deleted = con.execute("DELETE FROM ma_memories WHERE id=? AND profile_id=?", (item, profile))
            if deleted.rowcount != 1:
                raise Missing("Memory not found")
            self._event(con, session.owner, profile, item, "memory", "revoke", "synthetic-memory-v1")

    def events(self, token, profile):
        with closing(self.vault._connect()) as con:
            session = self._scope(con, token, profile)
            rows = con.execute("""SELECT item_id, kind, action, version, recorded_at FROM ma_consent_events
                                  WHERE owner=? AND profile_id=? ORDER BY recorded_at, id""",
                               (session.owner, profile)).fetchall()
            return [dict(row) for row in rows]
