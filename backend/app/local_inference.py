"""Optional llama.cpp loopback selector. Model output can only select approved wording."""
import http.client
import json

from .provider_router import ProviderUnavailable

GUIDANCE = {
    "questions": "Write down one question to discuss with your care team.",
    "organize": "Organize your synthetic notes before discussing them with your care team.",
    "review": "Bring your reviewed synthetic report to a qualified clinician for explanation.",
    "medicines": "Prepare your saved medicine list to review with a pharmacist.",
}
TOPIC_CHOICES = {
    "general": ("questions", "organize"),
    "wellness": ("questions", "organize"),
    "visit_prep": ("questions", "organize"),
    "medication_questions": ("questions", "medicines"),
}


def allowed_choices(context):
    choices = list(TOPIC_CHOICES.get(context.get("topic"), ("questions",)))
    if "medicines" in choices and not context.get("medicine_list"):
        choices.remove("medicines")
    if context.get("reviewed_report") and context.get("topic") in ("visit_prep", "general"):
        choices.append("review")
    return choices


class LocalLlamaProvider:
    name = "local-llama"

    def __init__(self, port, *, backup=False):
        self.name = "local-llama-backup" if backup else "local-llama"
        if not isinstance(port, int) or not 1024 <= port <= 65535:
            raise ValueError("Local inference port must be between 1024 and 65535")
        self.port = port

    def respond(self, text):
        raise ProviderUnavailable("Structured context required")

    def respond_with_context(self, context):
        # No raw messages, labels, report values, credentials or URLs leave the process.
        choices = allowed_choices(context)
        topic = context.get("topic")
        facts = {"topic": topic if topic in TOPIC_CHOICES else "general", "medicine_list": bool(context.get("medicine_list")),
                 "reviewed_report": bool(context.get("reviewed_report")),
                 "prior_turns": min(max(int(context.get("prior_turns", 0)), 0), 50),
                 "source_count": min(max(int(context.get("source_count", 0)), 0), 2)}
        payload = {"messages": [
            {"role": "system", "content": "Choose one nonclinical organizational guidance identifier. Return only JSON."},
            {"role": "user", "content": json.dumps({"facts": facts, "allowed": choices})}],
            "temperature": 0, "max_tokens": 48, "stream": False,
            "response_format": {"type": "json_schema", "json_schema": {"name": "guidance", "strict": True,
                "schema": {"type": "object", "properties": {"choice": {"type": "string", "enum": choices}},
                           "required": ["choice"], "additionalProperties": False}}}}
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            connection.request("POST", "/v1/chat/completions", json.dumps(payload),
                               {"Content-Type": "application/json"})
            response = connection.getresponse()
            if response.status != 200:
                raise ValueError("Local inference failed")
            raw = response.read(16385)
            if len(raw) > 16384:
                raise ValueError("Response too large")
            content = json.loads(raw)["choices"][0]["message"]["content"]
            selected = json.loads(content)
            if set(selected) != {"choice"} or selected["choice"] not in choices:
                raise ValueError("Invalid choice")
            return ("I can help organize synthetic questions. I cannot diagnose, prescribe or change treatment. "
                    + GUIDANCE[selected["choice"]])
        except (OSError, http.client.HTTPException, ValueError, KeyError, IndexError, TypeError):
            raise ProviderUnavailable("Local inference unavailable") from None
        finally:
            connection.close()
