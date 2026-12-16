"""Consent-scoped, self-reported synthetic context. Never infer clinical facts."""
from contextlib import closing
from uuid import uuid4

from .profile_vault import Conflict, timestamp

CONTEXT_VERSION = "synthetic-health-context-v1"


class HealthContextStore:
    def __init__(self, assistant):
        self.assistant = assistant
        self.vault = assistant.vault

    def create(self, token, profile, data):
        item, created = str(uuid4()), timestamp()
        payload = {"kind": "health_context", "topic": "general",
                   "text": "Synthetic: structured health context", **data}
        with closing(self.vault._connect()) as con, con:
            con.execute("BEGIN IMMEDIATE")
            session = self.assistant._scope(con, token, profile)
            rows = con.execute("SELECT * FROM ma_memories WHERE profile_id=?", (profile,)).fetchall()
            if len(rows) >= 50 or any(self.assistant._open(session, profile, "memory", row).get("kind")
                                      == "health_context" for row in rows):
                raise Conflict("One structured context per profile")
            nonce, cipher = self.assistant._seal(session, profile, "memory", item, payload)
            con.execute("INSERT INTO ma_memories VALUES (?, ?, ?, ?, ?)", (item, profile, nonce, cipher, created))
            self.assistant._event(con, session.owner, profile, item, "memory", "grant", CONTEXT_VERSION)
        return {"id": item, **payload, "created_at": created}

    def get(self, token, profile):
        return next((item for item in self.assistant.memories(token, profile)
                     if item.get("kind") == "health_context"), None)


def contextual_response(base, topic, memories):
    """Use only allowlisted preferences. Free text and health fields never become instructions."""
    result = base
    guidance = {
        "visit_prep": "For a visit, you can prepare a short list of questions for the care team.",
        "medication_questions": "A pharmacist or clinician can answer questions about medicines.",
        "wellness": "You can record questions or observations to discuss with your care team.",
        "general": "You can organize questions to discuss with a qualified clinician.",
    }
    if topic in guidance:
        result += " " + guidance[topic]
    structured = next((m for m in memories if m.get("kind") == "health_context"), None)
    # Mention only the existence of relevant self-reported lists. Never infer
    # diagnoses, interactions or treatment from their contents.
    if structured and topic == "medication_questions" and structured.get("medications"):
        result += " Your saved context includes a medicine list. Consider reviewing it with your pharmacist."
    if structured and topic == "visit_prep":
        if structured.get("conditions"):
            result += " You can review your saved condition notes with your care team."
        if structured.get("allergies"):
            result += " You can bring your saved allergy notes to the visit."
    if structured and structured.get("communication_style") == "step_by_step":
        result += " Start by writing down one question, then add any others."
    if structured and "interpreter" in structured.get("support_needs", []):
        result += " You can ask the care team about interpreter availability."
    if structured and "accessible_format" in structured.get("support_needs", []):
        result += " You can request information in an accessible format."
    return result
