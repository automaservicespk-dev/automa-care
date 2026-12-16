# Care roadmap and evidence

## Current scope

Care is separate from HQ. This is a development prototype, not a clinical service. The source requirements are in [architecture](architecture.md). No real patient data, clinical recommendations, prescribing, monitoring, paid inference or public deployment is authorized.

| Area | Status | Evidence / limit |
| --- | --- | --- |
| API health, safety and plan display | Implemented | API routes and tests; checkout is disabled |
| Provider architecture | Local prototype | [Optional local inference and 80% routing](local-inference.md) tested with HTTP test servers. Real model inference and hosted adapters remain unverified or disabled. |
| Synthetic workspace | Prototype | Opt-in local API, isolated expiring sessions and fixed event types; memory only |
| Mobile timeline | Prototype | Debug-only loopback client and widget tests; requires local server and device testing |
| Profiles and consent | Local prototype | Encrypted synthetic profiles, account sessions, consent and isolation tested locally. Debug mobile workflow and Dart HTTP lifecycle tested. Production identity and device verification remain missing. |
| Knowledge retrieval | Local prototype | [Source registry, validated local ingestion and gated bundled summaries](local-knowledge.md) tested. No generative clinical model. |
| OCR | Local prototype | [Synthetic scanning, reviewed fields and encrypted history](local-ocr.md) tested on API. Real reports and camera capture disabled. |
| Care Circle and notifications | Local prototype | [Consented encrypted snapshots](local-circle.md) and [dual-consent scheduled in-app notices](scheduled-notices.md) tested. No push delivery. |
| Reminders and daily summaries | Local prototype | [Synthetic reminders](local-reminders.md), [foreground notices and encrypted wellness check-ins](scheduled-notices.md) tested. No background delivery. |
| Health Map and appointments | Local prototype | [Synthetic appointment notes and timeline](local-health-map.md). No external booking or device integration. |
| Directory and transport | Local prototype | [Offline synthetic facility search](facility-search.md) tested; real directory and transport integrations remain missing. |
| Subscriptions | Local architecture | [Server-side entitlements](local-plans.md), Free by default. Proposed benefits and checkout disabled. |
| MA and Health Engine | Local prototype | Encrypted conversations, topic notes, consented structured cross-topic context, mobile controls and fixed contextual safety responses tested. Health Engine and clinical reasoning remain disabled. |
| Production data and security | Missing | Requires independent access, retention, encryption, backup and clinical review |

## Dependency order

1. Validate the synthetic workspace on a physical Android device and expand automated integration coverage.
2. Review the [local profile design](local-profiles.md) and define production identity, retention and threat models before sharing or real data.
3. Review the [local MA prototype](local-ma.md), its isolation and deletion tests. Define a separate safety review before any model integration.
4. Review the local knowledge catalog and evaluate synthetic document processing in isolation. Add explicit consent and security checks first.
5. Review [local Care Circle](local-circle.md) and its permission tests. Add nonclinical directory and scheduling seams.
6. Keep clinical, monitoring and payment functionality disabled until separate authorization and validation.

## Next verified milestones

1. Run Flutter widget tests and Android builds on an approved build host. The installed Windows Flutter launcher invokes PowerShell with execution-policy bypass, so local verification deliberately refuses it. Standalone Dart analysis passes. Physical-device testing remains outstanding.
2. Expand representative retrieval evaluation and arrange independent clinical and rights review before admitting new summaries into MA answers.
3. Evaluate hardware headroom before considering local model inference. Hosted adapters and paid requests remain disabled. Current adapters are deterministic.
4. Define production identity, retention, backup and independent security review before any real data. Push delivery, external booking and device integrations remain unimplemented.

The native OCR HTTP regression covers the synthetic scan-to-review lifecycle. Backend test counts depend on whether the optional native executable is configured. Mobile widget tests are written and analyzed, with execution pending an approved Flutter host.

## Local inference milestone

The optional local adapter selects approved guidance using a constrained JSON response. It supports a second local endpoint and falls back to deterministic guidance. Tests cover privacy filtering, consent, profile isolation, emergency bypass, threshold switching, failure and database migration. A real model has not been run because available memory was low and no installed runtime was found. See [local inference](local-inference.md) and [Android testing](android-testing.md).

Next priorities are actual model evaluation on suitable hardware, reliable scheduled notifications, location discovery and device integration design. Clinical reasoning and external health-data routing remain disabled.

## Notification and wellness verification

The local API computes due notices by UTC day and records acknowledgements. Owner and caregiver schedules require separate consent. The mobile screen polls while open. Wellness check-ins are self-reported categories with encrypted history and deletion. Backend tests cover permission boundaries, revocation and schedule behavior. Device delivery and Flutter widget execution remain pending an approved build host.

## Facility discovery verification

Health Map supports authenticated offline searches of fictional facilities with transient coordinates. Tests cover distance, filtering, consent and isolation. Real directory data and device location remain disabled. See [facility search](facility-search.md).

## Facility discovery verification

Health Map supports authenticated offline searches of fictional facilities with transient coordinates. Tests cover distance, filtering, consent and isolation. Real directory data and device location remain disabled. See [facility search](facility-search.md).

## Public directory and Android notices

[Public directory](integration-research.md) adds manual city searches of a small source-linked Punjab facility list. Results do not establish current availability. [Android notices](android-notices.md) add opt-in one-time generic local alarms. Kotlin compilation succeeded offline with Flutter compilation excluded. Device delivery remains unverified. See the [product audit](product-audit.md) for feature classifications and outstanding work.

## Safety and inference review

Emergency escalation remains available without saving when a thread is full. A [local evaluation harness and build review](inference-and-build-review.md) document the remaining hardware, billing and device dependencies.

## 17 December safety milestone

Evidence integrity and citation alignment are covered by backend regression tests. All 79 local tests passed with native OCR and Dart HTTP enabled. The next external dependency is physical Android testing. Local inference requires sufficient memory and a trusted runtime. Health Connect integration remains disabled pending separate permission, privacy and clinical review. Android's [permission guidance](https://developer.android.com/health-and-fitness/health-connect/get-started) requires checking access before each read and handling revocation. No real device data is authorized.
