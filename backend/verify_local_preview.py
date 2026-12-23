"""Synthetic-only smoke test for the running loopback preview. Never prints credentials."""
from time import perf_counter

import httpx


def main():
    base = "http://127.0.0.1:8000"
    with httpx.Client(base_url=base, timeout=35, trust_env=False) as client:
        def call(method, path, **kwargs):
            response = client.request(method, path, **kwargs)
            if not response.is_success:
                raise RuntimeError(f"{method} failed with HTTP {response.status_code}")
            return response.json() if response.content else None

        build = call("GET", "/local/preview/build")["sha256"][:16]
        session = call("POST", "/local/preview/session", headers={
            "Origin": base, "X-Care-Preview": "synthetic-only"})["token"]
        client.headers["Authorization"] = "Bearer " + session
        profile = call("GET", "/local/profiles")["profiles"][0]["id"]
        root = f"/local/profiles/{profile}"
        ma = root + "/ma"
        before = call("GET", ma + "/usage")["provider_usage"]
        memory = call("POST", ma + "/memories", json={
            "topic": "visit_prep", "text": "Synthetic: prefers short summaries",
            "synthetic_only": True, "consent": True, "consent_version": "synthetic-memory-v1"})
        def thread(title, topic):
            return call("POST", ma + "/threads", json={"title": title, "topic": topic,
                "synthetic_only": True, "consent": True, "consent_version": "synthetic-thread-v1"})["id"]

        first = thread("synthetic_smoke_visit", "visit_prep")
        second = thread("synthetic_smoke_wellness", "wellness")
        assert call("GET", ma + f"/threads/{first}/context")["memories"]
        assert all(m["id"] != memory["id"] for m in
                   call("GET", ma + f"/threads/{second}/context")["memories"])
        start = perf_counter()
        messages = call("POST", ma + f"/threads/{first}/messages", json={
            "text": "Synthetic: help prepare appointment questions", "synthetic_only": True,
            "use_reviewed_reports": True})["messages"]
        elapsed = round((perf_counter() - start) * 1000)
        assert [m["role"] for m in messages] == ["user", "assistant"]
        assert len(call("GET", ma + f"/threads/{first}/messages")["messages"]) == 2
        after = call("GET", ma + "/usage")["provider_usage"]
        live = after.get("cloudflare-workers-ai", 0) > before.get("cloudflare-workers-ai", 0)
        if live:
            assert messages[1]["provider"] == "cloudflare-workers-ai"
        call("DELETE", ma + "/memories/" + memory["id"])
        history = call("GET", ma + f"/threads/{first}/messages")["messages"]
        assert "removed" in history[1]["text"]
        reports = call("GET", root + "/reports")["reports"]
        call("DELETE", "/local/sessions/current")
        print({"build": build, "conversation": True, "switching": True,
               "memory_revocation": True, "reports": len(reports),
               "cloudflare_used": live, "response_ms": elapsed})


if __name__ == "__main__":
    main()
