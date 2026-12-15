# Subscription architecture

The server resolves account entitlements from a trusted plan source. The
default source always returns Free. Clients cannot set a plan, initiate
checkout or grant features. Protected feature routes check server-side
entitlements on every request alongside existing ownership and consent
checks. Unknown plans and features are denied. A source failure returns an
unavailable response.

Free includes the existing synthetic profile, assistant, knowledge, report,
Circle, reminder and Health Map capabilities. The catalog contains proposed
Premium export and Family household dashboard benefits. Both remain
unavailable until separately approved and implemented. Existing Circle
consent and safety functions remain available on Free.

The existing USD amounts are illustrative. No payment provider, subscription
purchase, billing webhook or paid service is connected. A future billing
adapter needs independent authorization, verified payment events, expiration,
reconciliation and privacy review before activation.

The design follows the [OWASP authorization guidance](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).
Tests cover denied unknown features and plans, client escalation attempts,
source failure, session expiry and read-only mobile display.
