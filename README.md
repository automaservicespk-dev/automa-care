# Automa Care

Private local development foundation for a Flutter mobile app and FastAPI service. Healthcare records are kept separate from Automa HQ. This repository is not deployed and does not provide clinical advice. Use synthetic data only.

## Components

- `mobile/` — Flutter Android app shell.
- `backend/` — FastAPI service, safe-by-default model routing and clinical safety gate.
- `docs/` — setup, architecture and laptop readiness notes.
- `.github/workflows/ci.yml` — Python and Flutter CI checks.

## Start here

Read [local development](docs/local-development.md) and [architecture](docs/architecture.md). Read the [roadmap](docs/roadmap.md) for implemented features and limits. Follow the local development guide for reproducible checks and the opt-in synthetic demo.

## Safety boundary

The prototype has no real patient monitoring, diagnosis, medication advice or prescribing. Do not upload patient reports. External AI providers are disabled by default and may only be used with synthetic data after an explicit local opt-in. Never commit API keys or `.env` files.

Subscription display values are configuration-free product placeholders: Free $0, Premium $18/month, Family $25/month. No payment provider is connected.
