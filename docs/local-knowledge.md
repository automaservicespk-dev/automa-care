# Local knowledge retrieval

The synthetic MA prototype searches a small, version-controlled collection of educational summaries. SQLite FTS5 builds a temporary in-memory index. No additional service, model or package is required. Python must include FTS5. The opt-in MA API checks this at startup.

## Sources and scope

The initial collection contains original development summaries of appointment preparation, medicine lists and laboratory report labels. The source links are displayed with matching messages.

- [NHS questions for a healthcare professional](https://www.nhs.uk/nhs-services/gps/what-to-ask-your-doctor/)
- [University Hospitals Birmingham appointment preparation](https://www.uhb.nhs.uk/patients/outpatients/before-your-appointment/)
- [MedlinePlus laboratory results](https://www.medlineplus.gov/lab-tests/how-to-understand-your-lab-results/)

These sources were checked during development on 15 December 2026. The summaries need independent clinical and editorial review before any release. Source material remains subject to its publisher's terms. The project does not reproduce full articles or grant a license to their contents.

## Retrieval behavior

The conversation topic limits eligible references. Bounded literal search terms are passed to FTS5 with SQL parameters. User messages are never added to the index. Matching references are stored with the encrypted assistant message so the displayed citation remains traceable. Emergency keyword matches skip retrieval and show the escalation response.

The prototype provides source-linked educational material alongside fixed responses. It has no generative clinical model, report interpretation, diagnosis, prescribing or treatment changes. Keyword matching can miss relevant material or return irrelevant material. There is no live source refresh, document upload, clinical approval or validated medical search quality. The catalog must be reviewed when sources change.

## Technical references

- [SQLite FTS5](https://www.sqlite.org/fts5.html)
- [Python SQLite interface](https://docs.python.org/3/library/sqlite3.html)
