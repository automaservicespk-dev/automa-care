# Synthetic MA context and local routing

MA stores one optional, explicitly consented structured context per profile.
It contains synthetic labels for self-reported conditions, medications and
allergies, plus communication and accessibility preferences. Create it with
`POST /local/profiles/{profile}/ma/health-context`. Read it with GET on the
same path and revoke it with DELETE on its ID under `/ma/memories`. Replace it
by revoking and creating a new context.

The context is encrypted with the existing profile-scoped MA key. Allowlisted communication preferences and the presence of topic-relevant saved lists influence fixed response wording. Clinical labels and free-text memories are never inserted into responses. Saved notes remain visible in the selected topic's context.
Structured context applies across topics of the same profile. Consent removal
prevents future use. Existing conversation text remains until its thread is
deleted. Profile revocation deletes the content and records consent revocations.

Two local deterministic adapters are available. The router switches away
from an adapter when its successful daily calls reach 80% of its configured
limit, or when it explicitly reports unavailability. The global daily limit
also applies. Counts and messages are committed atomically. Exhaustion returns
429. The fixed emergency response bypasses provider quotas and skips retrieval.
The keyword check can miss emergencies and is not a clinical triage system.

Configure `AUTOMA_CARE_MA_DAILY_LIMIT`, `AUTOMA_CARE_MA_TEMPLATE_LIMIT` and
`AUTOMA_CARE_MA_BRIEF_LIMIT` between 1 and 1000. Provider limits default to
the global limit. The usage endpoint reports counts by adapter. No network
provider, credentials, model download or billable request is enabled.

## Provider review

The [Gemini pricing page](https://aistudio.google.com/docs/pricing) lists a
limited free tier. Its [terms](https://aistudio.google.com/docs/terms) describe
data use and restrictions, including age requirements. It is unsuitable for
health context in this prototype. The [Groq rate limits](https://console.groq.com/docs/rate-limits)
vary by model and account. Its [data policy](https://console.groq.com/docs/your-data)
describes retention exceptions and organization controls. No account quota or
free commercial availability was verified for this project.

The [Qwen 2.5 1.5B Instruct model card](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct)
lists Apache-2.0. The [Ollama API](https://github.com/ollama/ollama/blob/main/docs/api.md)
could support a local adapter after hardware, model and safety evaluation.
Neither was installed or activated. Local inference still consumes hardware
resources and needs separate clinical and security validation.

## Mobile controls

Open the health-context action in the debug MA workspace to review, create or revoke the synthetic context. The assistant can suggest reviewing saved medicine, condition or allergy lists with the care team when the conversation topic matches. It does not interpret the entries or infer treatment. The lists are local and encrypted. Mobile widget execution requires an approved Flutter build environment.

The optional [local inference adapter](local-inference.md) extends routing to
trusted loopback model servers. Default routing remains deterministic.
