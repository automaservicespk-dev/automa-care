# Architecture and safety

Flutter is the Android client; FastAPI is the service boundary. The ephemeral demo uses bounded process memory. An opt-in [local profile store](local-profiles.md) uses SQLite with encrypted synthetic payloads and process-local sessions. Production storage needs a separately reviewed design, access controls, retention rules and migrations. Do not reuse Automa HQ databases or credentials.

The [local MA prototype](local-ma.md) supports separate synthetic conversations and explicitly consented memory with fixed responses. It has no clinical reasoning or model integration. The [local knowledge index](local-knowledge.md) supplies source-linked educational references. The [synthetic OCR preview](local-ocr.md) extracts bounded PNG text locally when configured. [Care Circle](local-circle.md) supports synthetic snapshots and in-app events. The [local reminders](local-reminders.md) and [Health Map](local-health-map.md) use synthetic manual entries. [Subscription entitlements](local-plans.md) default to Free. The Automa Health Engine, generative retrieval augmented generation (RAG), push delivery, device integrations, external booking, directory, transport and subscription checkout remain future modules. Uploaded reports and patient data are out of scope until privacy, retention, consent, access and clinical validation are reviewed.

## Model routing

Use a provider interface with local Ollama as the preferred inference route. Hugging Face is for approved local open-weight runtimes or explicitly enabled endpoints. Groq and Kimi are optional remote adapters; do not enable billing. External routes are disabled by default, and healthcare data must never be sent to them. For synthetic-only experiments, quota telemetry should switch away from a provider at 80% usage, provided an alternative is suitable and free under its terms. Missing quota data means do not assume quota is available.

The host reports 7.4 GiB visible RAM with 0.4 GiB free at inspection, and GPU details could not be verified. Do not download a model yet. After closing heavy apps, test a single 1B–3B quantized model only if memory headroom is adequate; 7B-class models are not a fit for this observed free-memory state. Avoid loading two models at once.

## Clinical gate

All clinical recommendations remain disabled. The app shell and API state that they are not medical advice. Any future high-risk symptom flow must direct the user to appropriate human/emergency care instead of generating an autonomous diagnosis or medication instruction. Device monitoring, prescribing and real patient data remain disabled.

## Interface decision

Spline is not included: the first release needs accessible, fast, low-battery forms and timelines. A small vector illustration can be evaluated later if user testing demonstrates a clear benefit; do not add a 3D runtime or paid subscription now.
