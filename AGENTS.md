# Automa Care development rules

- Research technical problems with live web search. Prefer official documentation and verified open-source projects; record useful links.
- Diagnose errors, correct the cause and retest. Review existing and generated code before changing it.
- Maintain unit, integration, regression, security and end-to-end coverage as features grow. Cite actual test evidence before calling a feature complete; distinguish builds, simulated tests and device tests.
- Keep architecture, setup, limitations and decisions documented in plain English for the founder.
- Preserve existing files, branches and uncommitted work. Use version control; never force-push or overwrite others' work.
- Prefer free and open-source tools. Do not buy APIs, subscriptions or dependencies without explicit authorization.
- Use synthetic patient data only. Keep Care separate from Automa HQ and Railway. Do not enable clinical advice, prescribing, real monitoring, external health-data routing or real patient uploads without a separately authorized safety and privacy review.
- Keep secrets out of source and logs. Enforce consent, access boundaries and retention before introducing persistence or sharing. Test failures and denial paths.
