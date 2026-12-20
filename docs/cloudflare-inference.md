# Cloudflare synthetic inference review

## Authenticated account and credential setup

The dashboard showed Workers Free active and no payment method on file. The token setup was reviewed with Workers AI Read for the selected account only. The Edit permission was removed before token creation. Account-wide spend limits displayed Free tier for Workers and Durable Objects. The token was rotated after a browser accessibility response exposed its value, then stored and retrieved through Windows Credential Manager under the host identity.

## Synthetic verification

The Gemma selector returned HTTP 200 with an approved choice. The measured request took 3,211 ms and reported 64 input and 180 output tokens. Published token prices imply approximately 5.49 Neurons. Account-level consumption was not independently measured. Earlier diagnostic requests also occurred, so this estimate covers only the measured request.

An additional synthetic API workflow exercised the live selector with consented context, a reviewed-report fixture, a curated citation, quota fallback, emergency escalation and memory revocation. The workflow completed in 9,907 ms. The report fixture was saved directly in the test vault. These checks establish technical behavior for the constrained selector and provide no clinical validation.

The SQLite migration to version 12 preserves existing provider counters and admits the Cloudflare provider name. The local launcher binds to loopback and requires explicit Free-plan confirmation.

## Android build evidence

[CI run 50688438108](https://github.com/automaservicespk-dev/automa-care/actions/runs/50688438108) passed Python, Flutter analysis, Flutter tests and the debug APK build for commit `128cdbc`. The build enables the synthetic profile interface.

The artifact archive matched SHA-256 `54fdd09a3ffa5870e24e9c8005610f13158d6c1289f6a3a0e3c7a275636d6586`. The extracted APK SHA-256 is `532224007507c5d175d3c76c548c58e519785528fec4955b3131c22335ccf9bf`. Android SDK apksigner verified its v2 signature. Physical device installation remains unverified.

Run `python -m app.windows_credentials` from the backend directory in your own terminal and paste the one-time token into the hidden prompt. The command stores and reads it through Windows Credential Manager. The sandbox process may run under a different Windows identity and cannot access the owner's credential vault.

After storage, run `python -m app.cloudflare_trial --account-id ACCOUNT_ID --confirm-free-no-billing` from the same directory. This sends one synthetic request and prints bounded metrics. The confirmation flag records the operator's verification of the Free plan and absence of billing. The estimate uses published token prices when token counts are returned. Check actual Neuron consumption in the Workers AI dashboard.

To enable the local backend after verification, set `AUTOMA_CARE_MA_PROVIDER=cloudflare-workers-ai`, `AUTOMA_CARE_CLOUDFLARE_FREE_VERIFIED=synthetic-free-v1` and `CLOUDFLARE_ACCOUNT_ID` in its process environment. The credential is read from Windows Credential Manager. The default remains local. Recheck the account before each trial because the application cannot independently enforce a Cloudflare plan change.

## Account verification status

The dashboard opened at the sign-in page. Account plan, billing configuration and current usage remain unverified. No token was created and no inference request was sent.

Cloudflare explicitly lists Gemma 4 26B A4B IT among models available on Workers Free. Qwen 3.8 27B exists in the catalog, but its account-specific Free eligibility has not been verified. Prefer Gemma for the initial trial after reviewing its model license. [Free model eligibility](https://developers.cloudflare.com/changelog/post/2026-07-28-models-require-workers-paid/) · [Qwen model](https://developers.cloudflare.com/workers-ai/models/qwen3.8-27b/)

Cloudflare documents error 3036 / HTTP 429 after the free allocation and error 5035 / HTTP 403 for models requiring Paid. The account must remain Free without paid gateway credits. Geographic processing and access for the intended account require confirmation. [Error codes](https://developers.cloudflare.com/workers-ai/platform/errors/)

GitHub included usage and hard-stop budgets are account-specific. Current billing access is required before triggering a build. [GitHub billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)

Workers Free includes 10,000 Neurons per day. Cloudflare documents failure after exhaustion on Free and metered charges on Paid. Keep the account on Free, avoid prepaid gateways and confirm model eligibility before any trial. [Pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/)

The Cloudflare-hosted Qwen 3.8 27B supports text, vision, reasoning and function calling. The selector uses text only. Model licenses and provider terms govern commercial use. Review the specific model license and service agreement before commercial release. Cloudflare's AI policy requires risk assessment, oversight and testing for consequential healthcare decisions. Care's selector is restricted to approved organizational wording. [Model](https://developers.cloudflare.com/workers-ai/models/qwen3.8-27b/) · [Terms](https://www.cloudflare.com/service-specific-terms-other-terms/)

Cloudflare documents zero retention for Workers AI customer content. Gateway logging, caching and third-party processing have separate policies. The adapter uses the direct Cloudflare endpoint. Regional availability and account eligibility require verification on the intended account. [Data usage](https://developers.cloudflare.com/workers-ai/platform/data-usage/)

REST requires an account ID and scoped API token. The adapter is available for explicitly constructed test candidates. Default application configuration cannot activate it. A founder must authorize the account, model, token scope, Free plan and synthetic-only trial before live use. Never commit tokens. [REST setup](https://developers.cloudflare.com/workers-ai/get-started/rest-api/)

Groq has account-specific rate limits and separate retention controls. Hugging Face offers limited credits and can charge for further usage. Gemini API terms restrict clinical practice and medical advice. None is approved for Care patient data. [Groq limits](https://console.groq.com/docs/rate-limits) · [Hugging Face pricing](https://huggingface.co/docs/inference-providers/en/pricing) · [Gemini terms](https://ai.google.dev/gemini-api/terms)

Mock tests verify protocol, output validation, privacy filtering, fallback and the 80% threshold. Real inference, speed, regional access and clinical suitability remain unverified. Local counters measure successful calls, so Cloudflare Free plan enforcement is essential to zero-spend operation.
