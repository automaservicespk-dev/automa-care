# Local provider and usage limits

The MA prototype uses the built-in `local-template` provider. It produces fixed safety messages and performs no inference, network calls or billing. No model or additional package is installed.

## Configuration

Set these environment variables before starting the local profile server.

```powershell
$env:AUTOMA_CARE_MA_PROVIDER = 'local-template'
$env:AUTOMA_CARE_MA_DAILY_LIMIT = '100'
```

The provider defaults to `local-template` and the daily limit defaults to 100. The limit must be an integer from 1 to 1000. Unknown providers and invalid limits stop the opt-in profile API from starting. Clear the variables when finished.

The limit counts successful response pairs per profile per UTC day. The count and messages are written in one SQLite transaction, so simultaneous requests cannot exceed the limit. Counts persist across restarts and are deleted with the profile. A denied request returns HTTP 429 without storing the message. The authenticated `GET /local/profiles/{profile}/ma/usage` endpoint reports the current day, provider, count and limit.

## Future providers

The response contract is a Python protocol. New adapters require separate review of data routing, model licensing, hardware, bounded inputs and outputs, timeouts, concurrency and costs. No remote adapter or automatic fallback is enabled. Ollama is deferred until hardware headroom and model licensing are verified. Its local API does not require authentication by default, so any future adapter needs a reviewed local access boundary.

The existing routing policy is a planning foundation. It cannot activate a provider. Clinical model output remains disabled until independent safety and privacy review.

## References

- [Python protocol documentation](https://typing.python.org/en/latest/reference/protocols.html)
- [OWASP unbounded consumption guidance](https://genai.owasp.org/llm2026/llm062026-unbounded-consumption/)
- [Ollama authentication documentation](https://github.com/ollama/ollama/blob/main/docs/api/authentication.mdx)
