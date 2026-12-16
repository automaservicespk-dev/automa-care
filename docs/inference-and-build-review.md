# Inference and build review

Research checked 16 December 2026. Provider terms and quotas can change.

## Recommendation

No inference option is currently verified on this laptop. It has 7.4 GiB visible RAM and approximately 0.36 GiB available during this review. Do not download or start a model in this state. The preferred zero-service-cost experiment is a trusted local llama.cpp server with a quantized [Qwen2.5 0.5B](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct) model, Apache 2.0. The 1.5B variant may give better instruction following at greater memory and latency cost. Neither has been benchmarked here. Quantization, context and runtime add memory beyond model weights. Local execution uses electricity and hardware resources.

The small model is suitable for evaluating the existing constrained selection of approved wording. It has no established clinical accuracy. The adapter sends only topic, flags and counts to loopback, and rejects unapproved outputs. It cannot generate unrestricted medical answers. [llama.cpp](https://github.com/ggml-org/llama.cpp) is MIT licensed.

| Option | Trade-offs |
| --- | --- |
| Local Qwen 0.5B / 1.5B | No API quota or token fees. Private with a trusted loopback runtime. Small models have limited reasoning. Speed and memory must be measured. |
| Gemini | Hosted models offer greater capacity, but the [free tier](https://ai.google.dev/gemini-api/docs/pricing) can use content for product improvement. [Terms](https://aistudio.google.com/docs/terms) prohibit medical advice and clinical practice and impose age and regional restrictions. Disabled. |
| Groq | Hosted, low-latency inference is advertised. [Limits](https://console.groq.com/docs/rate-limits) vary by model and account. [Data controls](https://console.groq.com/docs/your-data) describe possible retention for up to 30 days. Commercial service and model terms both need review. No verified account quota or zero-spend control. Disabled. |
| Hugging Face | Model licenses vary. [Pricing](https://huggingface.co/docs/inference-providers/en/pricing) describes limited credits and paid usage. Provider routing can incur charges. Disabled. |

## Local evaluation

After hardware has sufficient headroom and an owner approves any necessary model download, run a trusted server bound to 127.0.0.1. From the backend directory run `python -m app.evaluate_local_model --port PORT --confirm-trusted-local`. This uses three fixed synthetic flag combinations and reports validity and elapsed time. It does not establish clinical accuracy or model identity. Verify the runtime and model checksum independently. See [local inference](local-inference.md) for application configuration. No credentials are needed for this local path.

Hosted trials would require an owner-created provider key, explicit terms and privacy approval for the particular synthetic-only use, and verified account-level prevention of paid usage. No key is present in the checked environment. The application has no hosted adapter or billing activation path. Do not place keys in source or logs.

## Build controls

[GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions) currently lists $12 monthly included compute for GitHub Free and 500 MB shared artifact storage. Usage and plan are account-specific and compute is shared across eligible products. Standard Linux is listed at $0.006 per minute after allowance. Larger runners and storage can incur charges.

The signed-in billing overview showed GitHub Free, $0.13 of $12 included compute used and 0 GB of 0.5 GB Actions storage used at review time. Account-wide Actions and Packages budgets each showed $0 and Usage blocked. No billing settings were changed. The existing workflow uses standard Ubuntu runners and retains its debug artifact for seven days. These hard stops protect against metered overages. Usage and budgets can change, so recheck before future runs. See [GitHub budget controls](https://docs.github.com/en/billing/how-tos/set-up-budgets).

The installed Windows Flutter launcher invokes PowerShell with execution-policy bypass. Do not run it under the existing security restrictions. Offline Gradle compilation of native Kotlin with Flutter compilation excluded is possible and was tested. It does not produce a complete APK. The existing GitHub Actions workflow passed full Flutter tests and produced a debug APK in [run 49848894388](https://github.com/automaservicespk-dev/automa-care/actions/runs/49848894388).

## Quantization review, 17 December 2026

The [official Qwen GGUF collection](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) lists Q2_K at 415 MB, Q3_K_M at 432 MB, Q4_K_M at 491 MB, Q5_K_M at 522 MB and Q8_0 at 676 MB. These are download sizes, not peak RAM. Q4_K_M is the preferred first candidate for a quality/size trial. Context cache, runtime and OS memory add overhead. Recent checks found 0.27 to 0.46 GiB available of 7.4 GiB. The 17 December check reported 93% memory load. No llama-server was installed. No model was downloaded or run. Speed and peak memory are unknown. Recheck headroom before any trial. Stop if the system begins paging heavily.
