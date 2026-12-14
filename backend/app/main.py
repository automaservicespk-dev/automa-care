from fastapi import FastAPI
from .model_router import QUOTA_SWITCH_THRESHOLD
from .safety import clinical_state

app = FastAPI(title="Automa Care API", version="0.1.0", docs_url="/docs")

@app.get("/health")
def health():
    return {"status": "ok", "environment": "local-development"}

@app.get("/safety")
def safety():
    return {"clinical": clinical_state().__dict__, "notice": "Not medical advice. Clinical actions are disabled."}

@app.get("/plans")
def plans():
    return {"currency": "USD", "plans": [{"id": "free", "monthly_price": 0}, {"id": "premium", "monthly_price": 18}, {"id": "family", "monthly_price": 25}], "checkout_enabled": False}

@app.get("/routing-policy")
def routing_policy():
    return {"external_providers_enabled": False, "quota_switch_threshold": QUOTA_SWITCH_THRESHOLD, "health_data_external_routing": False}
