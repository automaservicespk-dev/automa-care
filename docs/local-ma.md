# Local synthetic MA

MA is a local development prototype for organizing synthetic notes and questions. It uses fixed responses and makes no model calls. Clinical decisions, diagnosis, prescribing, treatment changes, monitoring and external routing remain disabled.

## Workflow

Enable the local profile server and debug mobile screen as described in [local profiles](local-profiles.md). Open a profile and select **Open MA conversations**. Create a conversation with its own topic and explicit storage consent. Messages belong to that conversation. Add a separate memory only after granting its own consent. The screen shows memories for the selected topic and profile. Messages never become long-term memories automatically.

The API is under `/local/profiles/{profile}/ma`. It supports listing and creating `threads`, listing and posting `threads/{thread}/messages`, reading `threads/{thread}/context`, and deleting a thread. It supports listing, creating and deleting `memories`, plus reading `consent` audit metadata. Use the same bearer session as the profile API. Create requests require the matching consent version and `synthetic_only: true`. Text must begin with `Synthetic: ` and be at most 500 characters. This prefix is a development guard and cannot establish that data is synthetic.

## Privacy and safety

The database migration adds encrypted titles, topics, messages and memory. Authenticated encryption binds content to the account and profile, and binds messages to their thread, role and sequence. Consent events, identifiers, roles and timestamps remain visible as metadata. Deleting a thread removes its messages. Revoking a profile removes its conversations and memories. Consent audit metadata remains. Filesystem snapshots and backups may retain deleted data. The local profile security limits also apply here.

Responses use the [local template provider and daily limits](local-providers.md). A small English keyword check adds emergency escalation wording for some phrases. It can miss emergencies or flag unrelated text. Every response includes a general emergency notice. There is no validated triage, clinical model, safety assessment or automatic medical interpretation. Do not use this prototype for real patients.

Limits are 50 conversations and 50 memory notes per profile, and 100 messages per conversation. Data remains until explicitly deleted or the profile is revoked. Production retention, identity, privacy review, clinical evaluation and independent security review remain required.

## References

- [OWASP sensitive information disclosure](https://genai.owasp.org/llm2026/llm022026-sensitive-information-disclosure/)
- [OWASP prompt injection prevention](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html)
- [Python SQLite documentation](https://docs.python.org/3/library/sqlite3.html)
- [NHS urgent and emergency care guidance](https://www.nhs.uk/nhs-services/urgent-and-emergency-care-services/when-to-use-111/)

The prototype keeps authorization in application code and gives the assistant no tools or external provider. The emergency wording is a precaution, with local services applicable to the user's location.
