# Cloudflare synthetic inference review

Workers Free includes 10,000 Neurons per day. Cloudflare documents failure after exhaustion on Free and metered charges on Paid. Keep the account on Free, avoid prepaid gateways and confirm model eligibility before any trial. [Pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/)

The Cloudflare-hosted Qwen 3.8 27B supports text, vision, reasoning and function calling. The selector uses text only. Model licenses and provider terms govern commercial use. Review the specific model license and service agreement before commercial release. Cloudflare's AI policy requires risk assessment, oversight and testing for consequential healthcare decisions. Care's selector is restricted to approved organizational wording. [Model](https://developers.cloudflare.com/workers-ai/models/qwen3.8-27b/) · [Terms](https://www.cloudflare.com/service-specific-terms-other-terms/)

Cloudflare documents zero retention for Workers AI customer content. Gateway logging, caching and third-party processing have separate policies. The adapter uses the direct Cloudflare endpoint. Regional availability and account eligibility require verification on the intended account. [Data usage](https://developers.cloudflare.com/workers-ai/platform/data-usage/)

REST requires an account ID and scoped API token. The adapter is available for explicitly constructed test candidates. Default application configuration cannot activate it. A founder must authorize the account, model, token scope, Free plan and synthetic-only trial before live use. Never commit tokens. [REST setup](https://developers.cloudflare.com/workers-ai/get-started/rest-api/)

Groq has account-specific rate limits and separate retention controls. Hugging Face offers limited credits and can charge for further usage. Gemini API terms restrict clinical practice and medical advice. None is approved for Care patient data. [Groq limits](https://console.groq.com/docs/rate-limits) · [Hugging Face pricing](https://huggingface.co/docs/inference-providers/en/pricing) · [Gemini terms](https://ai.google.dev/gemini-api/terms)

Mock tests verify protocol, output validation, privacy filtering, fallback and the 80% threshold. Real inference, speed, regional access and clinical suitability remain unverified. Local counters measure successful calls, so Cloudflare Free plan enforcement is essential to zero-spend operation.
