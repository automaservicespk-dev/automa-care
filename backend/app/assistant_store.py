"""Encrypted, profile-scoped synthetic conversations and explicit memory."""
from contextlib import closing
from datetime import datetime, timezone
import json
import logging
import secrets
from uuid import uuid4

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .knowledge_ingest import configured_index
from .ma_context import contextual_response, CONTEXT_VERSION
from .providers import LocalTemplateProvider, ProviderSettings, possible_emergency
from .provider_router import ProviderCapacity
from .profile_vault import Conflict, Missing, ProfileVault, subkey, timestamp


MAX_THREAD_MESSAGES = 100


class QuotaExceeded(Exception):
    pass


def utc_day():
    return datetime.now(timezone.utc).date().isoformat()


class AssistantStore:
    def __init__(self, vault: ProfileVault):
        self.vault = vault
        self.settings = ProviderSettings.from_environment()
        self.knowledge = configured_index()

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

    def reply(self, token, profile, thread, text, use_reviewed_reports=False):
        result = []
        emergency = possible_emergency(text)
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            session = self._scope(con, token, profile)
            thread_row = self._thread(con, profile, thread)
            count = con.execute("SELECT count(*) FROM ma_messages WHERE thread_id=?", (thread,)).fetchone()[0]
            if count >= MAX_THREAD_MESSAGES:
                if emergency:
                    # Preserve escalation without exceeding retention limits.
                    return [{"id": str(uuid4()), "role": "assistant", "persisted": False,
                             "text": LocalTemplateProvider().respond(text)}]
                raise Conflict("Message limit reached")
            topic = self._open(session, profile, "thread", thread_row)["topic"]
            memories = [] if emergency else self._context_rows(con, session, profile, topic)
            candidates = [] if emergency else self.knowledge.answer_matches(text, topic)
            summary = self.knowledge.grounded_summary(text, topic, candidates) if candidates else None
            # Persist citations only for summaries actually included in the answer.
            references = [summary] if summary else []
            report_available = bool(not emergency and use_reviewed_reports and con.execute(
                "SELECT 1 FROM reports WHERE profile_id=? LIMIT 1", (profile,)).fetchone())
            structured = next((m for m in memories if m.get("kind") == "health_context"), {})
            if emergency:
                provider = "local-emergency"
                response = LocalTemplateProvider().respond(text)
            else:
                day = utc_day()
                usage = con.execute("SELECT calls FROM ma_daily_usage WHERE profile_id=? AND day=?",
                                    (profile, day)).fetchone()
                if usage and usage[0] >= self.settings.daily_limit:
                    raise QuotaExceeded()
                con.execute("""INSERT INTO ma_daily_usage VALUES (?, ?, 1)
                               ON CONFLICT(profile_id, day) DO UPDATE SET calls=calls+1""", (profile, day))
                rows = con.execute("SELECT provider, calls FROM ma_provider_usage WHERE profile_id=? AND day=?",
                                   (profile, day)).fetchall()
                context = {"topic": topic, "medicine_list": bool(structured.get("medications")),
                           "reviewed_report": report_available, "prior_turns": count // 2,
                           "source_count": len(references)}
                try:
                    provider, response = self.settings.router().respond(
                        text, {r["provider"]: r["calls"] for r in rows}, context=context)
                except ProviderCapacity:
                    raise QuotaExceeded() from None
                con.execute("""INSERT INTO ma_provider_usage VALUES (?, ?, ?, 1)
                               ON CONFLICT(profile_id, day, provider) DO UPDATE SET calls=calls+1""",
                            (profile, day, provider))
                logging.getLogger("care.preview").info(json.dumps({
                    "event": "ai_usage", "provider": provider, "calls": 1}))
                response = contextual_response(response, topic, memories)
                if report_available:
                    response += " You can ask a qualified clinician to explain your reviewed report."
                if summary:
                    response += " " + summary["summary"] + " Source: " + summary["title"] + "."
            for offset, (role, content) in enumerate((("user", text), ("assistant", response))):
                item = str(uuid4())
                kind = self._message_kind(thread, count + offset, role)
                payload = {"text": content}
                if role == "assistant":
                    payload["provider"] = provider
                if role == "assistant" and references:
                    payload["references"] = references
                if role == "assistant" and memories:
                    payload["context_ids"] = [m["id"] for m in memories]
                if role == "assistant" and report_available:
                    payload["reviewed_report_context"] = True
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
            providers = con.execute("SELECT provider, calls FROM ma_provider_usage WHERE profile_id=? AND day=?",
                                    (profile, day)).fetchall()
        return {"day": day, "used": row[0] if row else 0, "limit": self.settings.daily_limit,
                "provider": self.settings.llama.name if self.settings.llama else self.settings.provider.name, "provider_usage": {r["provider"]: r["calls"] for r in providers},
                "provider_limits": {"local-template": self.settings.template_limit, "local-brief": self.settings.brief_limit, "local-llama": self.settings.llama_limit, "local-llama-backup": self.settings.backup_limit}}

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

    def _context_rows(self, con, session, profile, topic):
        rows = con.execute("SELECT * FROM ma_memories WHERE profile_id=? ORDER BY created_at, id",
                           (profile,)).fetchall()
        items = [{"id": row["id"], **self._open(session, profile, "memory", row),
                  "created_at": row["created_at"]} for row in rows]
        return [m for m in items if m.get("kind") == "health_context" or m["topic"] == topic]

    def context(self, token, profile, thread):
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN")
            session = self._scope(con, token, profile)
            topic = self._open(session, profile, "thread", self._thread(con, profile, thread))["topic"]
            return self._context_rows(con, session, profile, topic)

    def delete_memory(self, token, profile, item):
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            session = self._scope(con, token, profile)
            row = con.execute("SELECT * FROM ma_memories WHERE id=? AND profile_id=?", (item, profile)).fetchone()
            version = CONTEXT_VERSION if row and self._open(session, profile, "memory", row).get("kind") == "health_context" else "synthetic-memory-v1"
            deleted = con.execute("DELETE FROM ma_memories WHERE id=? AND profile_id=?", (item, profile))
            if deleted.rowcount != 1:
                raise Missing("Memory not found")
            # Remove derived responses that used the revoked context as well.
            rows = con.execute("""SELECT m.* FROM ma_messages m JOIN ma_threads t ON t.id=m.thread_id
                                  WHERE t.profile_id=? AND m.role='assistant'""", (profile,)).fetchall()
            for message in rows:
                kind = self._message_kind(message["thread_id"], message["sequence"], message["role"])
                payload = self._open(session, profile, kind, message)
                if item not in payload.get("context_ids", []):
                    continue
                replacement = {"text": "This response was removed because its saved context was revoked."}
                nonce, ciphertext = self._seal(session, profile, kind, message["id"], replacement)
                con.execute("UPDATE ma_messages SET nonce=?, ciphertext=? WHERE id=?",
                            (nonce, ciphertext, message["id"]))
            self._event(con, session.owner, profile, item, "memory", "revoke", version)

    def events(self, token, profile):
        with closing(self.vault._connect()) as con:
            session = self._scope(con, token, profile)
            rows = con.execute("""SELECT item_id, kind, action, version, recorded_at FROM ma_consent_events
                                  WHERE owner=? AND profile_id=? ORDER BY recorded_at, id""",
                               (session.owner, profile)).fetchall()
            return [dict(row) for row in rows]
