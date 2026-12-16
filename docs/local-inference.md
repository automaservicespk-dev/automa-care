# Local inference and provider review

The default remains deterministic local guidance. An optional llama.cpp server can select from a small set of approved, nonclinical guidance phrases. The application checks the returned identifier and renders its own wording. This is a constrained inference integration, not an autonomous medical adviser or unrestricted chat model.

## Configuration

Use a trusted, separately installed llama.cpp server bound to loopback. Review the runtime and individual model license before use. No installer, model download, API key or billing integration is included.

Set `AUTOMA_CARE_MA_PROVIDER=local-llama` and `AUTOMA_CARE_LLAMA_PORT` to the server's local port before starting the local profile API. Optionally set `AUTOMA_CARE_LLAMA_BACKUP_PORT` to a distinct loopback server port. The backup uses `AUTOMA_CARE_MA_LLAMA_BACKUP_LIMIT` for its daily limit and must use a different port. Each endpoint must be an explicitly trusted local process. Clear these variables to return to the default.

`AUTOMA_CARE_MA_LLAMA_LIMIT` and `AUTOMA_CARE_MA_LLAMA_BACKUP_LIMIT` bound successful calls per profile per UTC day. Existing global and template limits still apply. At 80% of a provider's configured limit, routing moves to the next configured local provider. Network errors, invalid outputs and non-200 responses trigger fallback. Exhaustion returns the existing limit response. The router never contacts hosted services or enables billing. Counts measure successful calls, not server token or hardware usage.

Only topic, presence flags, prior turn count and source count are sent to the loopback endpoint. Raw messages, health labels, report values and credentials are excluded. A user must opt in on each message to use the presence of reviewed reports. The API records that use in the encrypted message. Emergency keyword matches skip inference and report access. Keyword detection is incomplete and requires independent safety evaluation.

The adapter has a five-second socket timeout and bounded response size. The local database write transaction remains open during inference, so a slow server can delay other writes. This prototype needs concurrency and latency review before broader use.

## Research and constraints

Research checked 16 December 2026. Terms and quotas can change.

- [Gemini pricing](https://aistudio.google.com/docs/pricing), [terms](https://aistudio.google.com/docs/terms), [limits](https://ai.google.dev/gemini-api/docs/rate-limits). Free quotas vary. Unpaid content can be reviewed and used for product improvement. Terms prohibit clinical practice and medical advice. No integration is enabled.
- [Groq limits](https://console.groq.com/docs/rate-limits), [data controls](https://console.groq.com/docs/your-data). Free limits vary by model and account. Reliability and abuse logging can retain data for up to 30 days unless controls are changed. Commercial use also depends on applicable service and model terms. Account-specific permission and quota were not verified. No integration is enabled.
- [Hugging Face pricing](https://huggingface.co/docs/inference-providers/en/pricing), [license guidance](https://huggingface.co/docs/hub/repositories-licenses). Free credits are small and subject to change. Hosted inference can be pay-as-you-go. No hosted route is enabled.
- [Qwen2.5 1.5B Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) lists Apache-2.0. Review its license and model suitability before downloading. [llama.cpp](https://github.com/ggml-org/llama.cpp) is MIT licensed and supports a [local chat endpoint](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md).

The inspected laptop had about 7.4 GiB visible RAM, less than 0.5 GiB free and Intel Iris Xe graphics. No local model runtime or model cache was found in the checked locations. No model was downloaded or run. Model memory, throughput and quality remain unverified.

## Verification

Automated tests use a loopback HTTP test server to check the protocol, invalid output rejection, privacy filtering, consent, isolation, quota switching and fallback. This is transport and policy verification. A real model evaluation remains necessary on suitable hardware before enabling the adapter for users.
