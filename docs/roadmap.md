# Care roadmap and evidence

## Current scope

Care is separate from HQ. This is a development prototype, not a clinical service. The source requirements are in [architecture](architecture.md). No real patient data, clinical recommendations, prescribing, monitoring, paid inference or public deployment is authorized.

| Area | Status | Evidence / limit |
| --- | --- | --- |
| API health, safety and plan display | Implemented | API routes and tests; checkout is disabled |
| Model selection policy | Partial | Unit tests cover local preference and free quota gates; no live provider adapters |
| Synthetic workspace | Prototype | Opt-in local API, isolated expiring sessions and fixed event types; memory only |
| Mobile timeline | Prototype | Debug-only loopback client and widget tests; requires local server and device testing |
| Profiles and conversations | Missing | No persistent profiles, identity, conversation threads or consent management |
| OCR and retrieval | Missing | No uploads, document processing or RAG |
| Care Circle and notifications | Missing | No sharing, authorization or delivery |
| Directory, appointments, transport | Missing | Timeline labels are examples, not bookings |
| Subscriptions | Placeholder | Display prices only; no checkout |
| MA and Health Engine | Missing | Clinical actions remain disabled |
| Production data and security | Missing | Requires independent access, retention, encryption, backup and clinical review |

## Dependency order

1. Validate the synthetic workspace on a physical Android device and expand automated integration coverage.
2. Specify identity, consent, revocation, retention and threat models before any persistent profile or sharing work.
3. Implement reviewed profile and thread boundaries with migration, access and deletion tests.
4. Evaluate synthetic document processing and retrieval in isolation; add explicit consent and security checks first.
5. Add nonclinical directory and scheduling seams, then reviewed sharing and notification features.
6. Keep clinical, monitoring and payment functionality disabled until separate authorization and validation.
