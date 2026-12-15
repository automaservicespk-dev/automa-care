# Local synthetic Care Circle

Care Circle shares a read-only snapshot of a synthetic profile label and age band with one named local account. It excludes conversations, memory, reports and clinical actions. Sharing is disabled until the owner grants consent and the recipient explicitly accepts.

## Workflow

1. Sign into the debug profile screen and open **Manage Care Circle** for a profile. Enter the recipient's existing synthetic account handle and grant consent.
2. The app displays a random share code once. Transfer it privately to the named recipient through an appropriate channel. The app sends no external messages.
3. The recipient opens **Care Circle inbox**, checks the owner handle and scope, enters the code and grants consent. Viewing the summary requires the code again.
4. Either account can end the share. The owner can revoke it from the profile. Profile deletion also removes the share.

Invitations expire after 24 hours. Accepted shares expire after seven days. The summary is a snapshot and does not follow profile edits. Previously viewed information cannot be recalled from a recipient.

## Protection and limitations

The snapshot is encrypted with a random 256-bit share key. Only its hash is stored. The code is returned to the owner once and is never saved by the application. Server authorization binds each share to the named recipient and checks consent, status and expiry. The key is provided in a request body, never in a URL. Run the local server with access logging disabled as described in [local profiles](local-profiles.md).

Expired encrypted snapshots are cleared on the next Circle request. Consent and notification metadata remains. In-app notifications contain event types and identifiers only. There is no push delivery, contact verification, production identity, recovery or clinical access. The code must be transferred manually and a compromised device or running server can expose it. The local prototype requires independent security and privacy review before any real data or sharing.

## References

- [OWASP authorization guidance](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [Cryptography authenticated encryption](https://cryptography.io/en/stable/hazmat/primitives/aead/)

The owner can read the latest consent audit metadata through `GET /local/circle/audit`. The audit retains account, profile and share identifiers, action, version and time after profile deletion. It excludes codes and snapshot content.
