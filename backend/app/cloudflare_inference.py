"""Cloudflare Workers AI selector. Construction requires an approved transport.

The default application configuration never creates this hosted adapter.
Only allowlisted flags and identifiers are transmitted.
"""
import http.client
import json
import logging
import re

from .local_inference import GUIDANCE, TOPIC_CHOICES, allowed_choices
from .provider_router import ProviderUnavailable


def cloudflare_https(path, headers, body):
    """Fixed-host transport for separately authorized synthetic trials."""
    connection = http.client.HTTPSConnection("api.cloudflare.com", timeout=20)
    try:
        connection.request("POST", path, body, headers)
        response = connection.getresponse()
        return response.status, response.read(16385)
    finally:
        connection.close()


class CloudflareSelector:
    name = "cloudflare-workers-ai"

    def __init__(self, account_id, token, model, *, transport):
        if not re.fullmatch(r"[0-9a-fA-F]{32}", account_id):
            raise ValueError("Invalid Cloudflare account ID")
        if not token or any(c in token for c in "\r\n"):
            raise ValueError("Invalid Cloudflare token")
        if model not in {"@cf/qwen/qwen3.8-27b", "@cf/google/gemma-4-26b-a4b-it"}:
            raise ValueError("Model requires review")
        self.account_id = account_id
        self.token = token
        self.model = model
        self.transport = transport

    def respond(self, text):
        raise ProviderUnavailable("Structured context required")

    def respond_with_context(self, context):
        choices = allowed_choices(context)
        topic = context.get("topic")
        facts = {"topic": topic if topic in TOPIC_CHOICES else "general",
                 "medicine_list": bool(context.get("medicine_list")),
                 "reviewed_report": bool(context.get("reviewed_report"))}
        payload = {"model": self.model, "messages": [
            {"role": "system", "content": "Select one allowed identifier. Return JSON with a choice field."},
            {"role": "user", "content": json.dumps({"facts": facts, "allowed": choices})}],
            "temperature": 0, "max_tokens": 256, "stream": False, "store": False,
            "response_format": {"type": "json_schema", "json_schema": {
                "type": "object", "properties": {"choice": {"type": "string", "enum": choices}},
                "required": ["choice"], "additionalProperties": False}}}
        path = f"/client/v4/accounts/{self.account_id}/ai/v1/chat/completions"
        try:
            status, raw = self.transport(path, {"Authorization": "Bearer " + self.token,
                                               "Content-Type": "application/json"}, json.dumps(payload))
            if status != 200:
                logging.getLogger("care.preview").info(json.dumps({
                    "event": "provider_failure", "provider": self.name, "http_status": status}))
            if status != 200 or len(raw) > 16384:
                raise ValueError("Invalid response")
            content = json.loads(raw)["choices"][0]["message"]["content"]
            selection = json.loads(content)
            if not isinstance(selection, dict) or set(selection) != {"choice"} or selection["choice"] not in choices:
                raise ValueError("Invalid selection")
            return ("I can help organize synthetic questions. I cannot diagnose, prescribe or change treatment. "
                    + GUIDANCE[selection["choice"]])
        except (OSError, http.client.HTTPException, ValueError, KeyError, IndexError, TypeError):
            raise ProviderUnavailable("Cloudflare inference unavailable") from None
