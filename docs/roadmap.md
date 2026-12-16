# Care roadmap and evidence

## Current scope

Care is separate from HQ. This is a development prototype, not a clinical service. The source requirements are in [architecture](architecture.md). No real patient data, clinical recommendations, prescribing, monitoring, paid inference or public deployment is authorized.

| Area | Status | Evidence / limit |
| --- | --- | --- |
| API health, safety and plan display | Implemented | API routes and tests; checkout is disabled |
| Provider architecture | Local prototype | [Two local adapters and persistent 80% routing](local-context-routing.md) tested. No model inference or external adapters. |
| Synthetic workspace | Prototype | Opt-in local API, isolated expiring sessions and fixed event types; memory only |
| Mobile timeline | Prototype | Debug-only loopback client and widget tests; requires local server and device testing |
| Profiles and consent | Local prototype | Encrypted synthetic profiles, account sessions, consent and isolation tested locally. Debug mobile workflow and Dart HTTP lifecycle tested. Production identity and device verification remain missing. |
| Knowledge retrieval | Local prototype | [Source registry, validated local ingestion and traceable FTS5 retrieval](local-knowledge.md) tested. No generative clinical model. |
| OCR | Local prototype | [Synthetic scanning, reviewed fields and encrypted history](local-ocr.md) tested on API. Real reports and camera capture disabled. |
| Care Circle and notifications | Local prototype | [Consented encrypted snapshots](local-circle.md) and in-app events tested. No push delivery or real data. |
| Reminders and daily summaries | Local prototype | [Manual synthetic reminders](local-reminders.md) and self-reported daily counts tested. No background delivery. |
| Health Map and appointments | Local prototype | [Synthetic appointment notes and timeline](local-health-map.md). No external booking or device integration. |
| Directory and transport | Missing | No service integrations |
| Subscriptions | Local architecture | [Server-side entitlements](local-plans.md), Free by default. Proposed benefits and checkout disabled. |
| MA and Health Engine | Local prototype | Encrypted conversations, topic notes, consented structured cross-topic context and fixed contextual safety responses tested. Health Engine and clinical reasoning remain disabled. |
| Production data and security | Missing | Requires independent access, retention, encryption, backup and clinical review |

## Dependency order

1. Validate the synthetic workspace on a physical Android device and expand automated integration coverage.
2. Review the [local profile design](local-profiles.md) and define production identity, retention and threat models before sharing or real data.
3. Review the [local MA prototype](local-ma.md), its isolation and deletion tests. Define a separate safety review before any model integration.
4. Review the local knowledge catalog and evaluate synthetic document processing in isolation. Add explicit consent and security checks first.
5. Review [local Care Circle](local-circle.md) and its permission tests. Add nonclinical directory and scheduling seams.
6. Keep clinical, monitoring and payment functionality disabled until separate authorization and validation.
