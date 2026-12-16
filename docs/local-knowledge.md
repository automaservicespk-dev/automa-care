# Local knowledge retrieval

The synthetic MA prototype indexes a curated collection of original educational summaries in SQLite FTS5. No external service or model is required. Python must include FTS5. The opt-in MA API checks this at startup.

## Source registry and rights

The registry in `backend/app/knowledge.py` restricts links to exact HTTPS publisher hosts and records attribution, terms and review date. The initial collection links to NHS, University Hospitals Birmingham and MedlinePlus. MedlinePlus distinguishes public-domain and separately licensed material. NHS and UHB material is linked using original summaries only. No full articles are copied. Publisher terms and individual source rights need review before reuse. A source link and author attestation do not establish clinical accuracy or licensing clearance.

- [MedlinePlus reuse guidance](https://medlineplus.gov/about/using/usingcontent/)
- [NHS terms](https://www.nhs.uk/our-policies/terms-and-conditions/)
- [UHB](https://www.uhb.nhs.uk/)

## Local ingestion

Run `python -m app.knowledge_ingest <absolute-json-file> --query "appointment questions" --topic visit_prep` from the backend directory. Set `AUTOMA_CARE_KNOWLEDGE_FILE` to an absolute local JSON file to include reviewed entries at startup. The file must be a JSON array of up to 500 references within 256 KiB. Combined entries must remain within the index limit of 500. Each object requires `id`, `topic`, `title`, `keywords`, `summary`, `url`, `source_id`, `revision` and `original_summary` set to true. Use registered source identifiers and topics defined in the module. Duplicate identifiers, unregistered hosts, unsupported fields and oversized inputs fail validation. Review content and rights manually before adding it. No network fetching occurs.

## Retrieval and limits

Topic-filtered, bounded literal search terms are ranked using FTS5 BM25. Matching references are stored with encrypted assistant messages, including a hash of the indexed reference, revision and attribution. Emergency keyword matches skip retrieval. Retrieval uses fixed educational summaries and cannot diagnose, prescribe or change treatment. Search can miss relevant material or return irrelevant material. Clinical review and broader evaluation remain necessary.

FTS5 was selected for its small local footprint and lack of additional model dependencies. Vector retrieval is deferred until a representative evaluation demonstrates a benefit worth its storage, hardware and maintenance costs. There is no live source refresh or generative clinical model.

## Technical references

- [SQLite FTS5](https://sqlite.org/fts5.html)
- [Python SQLite interface](https://docs.python.org/3/library/sqlite3.html)

## Answer grounding

MA may include an unchanged bundled educational summary with its source title when at least two distinct, non-generic title or keyword terms match within the conversation topic. The matching citation is included with the message. Emergency responses skip this step. This conservative lexical gate is not clinical validation and can omit useful material.

Locally ingested entries can be inspected with the ingestion CLI. They are excluded from MA answers until a reviewed change explicitly adds them to the bundled collection. An author attestation alone does not approve clinical content.

Before grounding an answer, the application checks that the supplied evidence exactly matches the bundled reference, including its URL, revision, summary and hash. Altered evidence is rejected. This integrity check does not establish clinical accuracy. The regression test covers altered fields and cross-topic use.

Only the reference for a summary actually included in the answer is saved as a citation. Weak search candidates are excluded from message history and provider context.
