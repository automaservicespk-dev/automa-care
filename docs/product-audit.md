# Product verification audit

## Cloudflare synthetic verification

The opt-in Gemma selector completed a genuine synthetic request and a local MA API workflow. The selector receives allowlisted flags and returns an identifier that the application validates. The workflow verified citations, report presence, context revocation, emergency bypass and quota fallback. See [Cloudflare inference](cloudflare-inference.md) for measured latency and estimated usage. Clinical validation and physical Android testing remain outstanding.

## Memory revocation update

Deleting a saved memory now also removes assistant responses derived from it across the profile's conversations, within the same database transaction. User messages remain available. The regression test checks the resulting message history. This change has local automated coverage only.

## Hosted inference review

Cloudflare Workers AI offers a free daily allocation with errors after exhaustion on the Free plan. Paid plans can incur charges. A founder would need to confirm the account remains on Free, select a permitted model and review service terms and privacy before a synthetic-only trial. [Pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/)

Hugging Face routing offers limited credits and can incur charges with purchased credits. Provider privacy varies. [Pricing](https://huggingface.co/docs/inference-providers/en/pricing) · [Security](https://huggingface.co/docs/inference-providers/security)

This audit concerns the local synthetic development branch. Automated API tests do not establish clinical safety or physical-device readiness.

| Capability | Classification | Evidence and limits |
| --- | --- | --- |
| Local accounts, sessions, profiles | Implemented but unverified | Backend security and isolation tests pass. Production identity and physical-device verification remain outstanding. |
| Consent and deletion | Implemented but unverified | Local encrypted storage and denial-path tests exist. Independent security review and production retention are outstanding. |
| MA conversations and memory | Synthetic or simulated | Persistent local conversations and consented memory are tested. Responses use gated educational content. Emergency escalation at the thread limit is transient and tested. Actual model inference has not been demonstrated. |
| Provider routing | Partially implemented | Local adapter and threshold/failure tests use a test server. No hosted provider is enabled. |
| Medical knowledge | Synthetic or simulated | Curated local references, FTS retrieval and source citations are tested. Clinical review is required for broader use. |
| Report scanning | Implemented but unverified | Native Tesseract synthetic HTTP lifecycle tested when configured. Physical camera capture and clinical validation remain outstanding. |
| Care Circle | Synthetic or simulated | Local consented sharing and scheduled in-app notices tested. No external notifications. |
| Reminders and wellness | Synthetic or simulated | Local records and foreground polling tested. Opt-in one-time Android alarms and cancellation bridge compiled offline; delivery and revocation on a device remain unverified. No reboot rescheduling. |
| Health Map | Partially implemented | Appointment notes and manual city search of a small public directory work locally. Availability, booking, routing and GPS are unverified or absent. |
| Device integrations | Not implemented | Real monitoring requires separate safety, privacy and authorization review. |
| Subscriptions | Partially implemented | Server-side free-first entitlement checks exist. Checkout and billing are disabled. |
| Mobile interface | Implemented but unverified | Dart analysis runs locally. Flutter analysis, 17 automated tests and the debug APK build passed in CI. Physical execution remains unverified. |
| Clinical recommendations and prescribing | Blocked by authorization or clinical requirements | Disabled. Independent clinical and regulatory review required. |
| Production operation | Blocked by authorization or clinical requirements | Production security, identity, retention, deployment and clinical review remain outstanding. |

No feature is classified fully functional and verified for production or physical Android use. Local automated evidence is recorded in the feature documents and roadmap.

## Latest review

The Android bridge compiles with offline Gradle and Flutter compilation excluded. Physical delivery and cancellation remain unverified. A local inference evaluation command is prepared and tested with mocks. It has not run against a model. See [inference and build review](inference-and-build-review.md) for current hardware, provider and CI restrictions.

The complete Flutter CI job and Python job passed in [run 49848894388](https://github.com/automaservicespk-dev/automa-care/actions/runs/49848894388) at `4c6dc06`. See [review evidence](review-evidence.md) for artifact hashes and limitations. No physical device was connected.

## 17 December review

Grounding rejects altered evidence and stores citations only when their summaries appear in the response. Regression tests cover altered URLs, summaries, revisions, hashes, cross-topic evidence and weak matches. The local backend suite passed 79 tests with native OCR and Dart HTTP integration enabled. An earlier CI build encountered a transient NDK download EOF. The subsequent [run 49910455409](https://github.com/automaservicespk-dev/automa-care/actions/runs/49910455409) passed both jobs for `9e48e6a`, including Flutter tests and APK build.

No physical Android device was attached. Actual notification delivery, cancellation, accessibility and complete device workflows remain unverified. Local model inference remains untested.

The downloaded APK SHA-256 is `a74cdc5767e251fecd4f01722e50b4a311a7c46947b30765807248b8a96914f1`. The artifact ZIP matched GitHub digest `57d306b840967a8e2181515f1b51341fb4ee76758f337622834f4c0f8cf03443`. This verifies the artifact transfer. Physical installation remains pending.

## Local browser preview verification

The Flutter web preview now connects to the loopback FastAPI server. Creating a conversation opens its composer and confirms creation. Responses identify their provider. Windows Credential Manager protects the synthetic preview account password across restarts. The preview serves versioned JavaScript with no-store caching and logs route templates, status, latency and provider counts without request bodies or credentials.

The backend suite passed 85 tests with 3 skipped and the Flutter suite passed 17 tests. The local smoke test verified conversation history, topic-scoped memory, revocation and report access. Cloudflare succeeded on the final synthetic test, with a prior attempt falling back locally. The hosted adapter selects from approved guidance identifiers and does not send free-text health information. Browser interaction was not independently automated in this run. Clinical and physical-device validation remain outstanding.
