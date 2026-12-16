# Integration decisions

## Inference

No provider credentials were present in the checked environment. No hosted requests were made. The local hardware had limited free memory in the previous verification and no installed model runtime was found. Real inference remains unverified.

- [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing) describes limited free access and content use for product improvement. [Terms](https://ai.google.dev/gemini-api/terms) include age and regional restrictions. Free access is unsuitable for sensitive health context.
- [Groq limits](https://console.groq.com/docs/rate-limits) vary by model and account. [Data controls](https://console.groq.com/docs/your-data) describe possible temporary retention for reliability and abuse. Model licenses and service terms need separate review. A key and verified free-only account controls would be required before an authorized synthetic-only trial.
- [Hugging Face pricing](https://huggingface.co/docs/inference-providers/en/pricing) describes credits and paid usage. Availability and model licenses vary. Do not enable purchases or automatic paid routing.
- [Qwen 2.5 1.5B](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) lists Apache 2.0 licensing. A quantized model still needs memory for weights, context and runtime. Benchmark on suitable hardware before downloading or enabling it.

## Public directory

The offline directory contains a small selection of publicly listed facility names and cities from the [Punjab Zakat and Ushr Department](https://zakat.punjab.gov.pk/provincial-level-hospitals). It records the source and review date. The source listing does not establish current opening hours, services or availability. Check provenance and reuse terms before expanding coverage.

[OpenStreetMap](https://www.openstreetmap.org/copyright) requires attribution and has database licensing obligations. [MapLibre](https://maplibre.org/maplibre-gl-js/docs/) renders maps and requires a separate tile source. The [Nominatim policy](https://operations.osmfoundation.org/policies/nominatim/) limits public service use and prohibits systematic searches for all points of interest. Public tiles and geocoding are not used by this application. Manual city selection stays local.

## Android delivery and builds

[Android alarms](https://developer.android.com/develop/background-work/services/alarms) and [notification permissions](https://developer.android.com/develop/ui/views/notifications/notification-permission) require careful handling of platform restrictions and user choices. Current notices are foreground-only. Native delivery, cancellation on device and revocation after process death need implementation and device testing. [GitHub workflow skipping](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/skip-workflow-runs) can prevent paid CI usage during backup. Private Actions quota and billing have not been verified.
