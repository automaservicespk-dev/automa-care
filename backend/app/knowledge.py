"""Small, curated, local educational index. No patient data is indexed."""
from contextlib import closing
from dataclasses import asdict, dataclass
import re
import sqlite3


@dataclass(frozen=True)
class Reference:
    id: str
    topic: str
    title: str
    keywords: str
    summary: str
    url: str


# Original development summaries require clinical and editorial review before release.
REFERENCES = (
    Reference("visit-prep", "visit_prep", "Preparing questions for a visit",
              "appointment visit doctor questions interpreter communication",
              "A written list can help organize questions for a healthcare appointment. "
              "Ask the care team to explain anything that is unclear.",
              "https://www.nhs.uk/nhs-services/gps/what-to-ask-your-doctor/"),
    Reference("medicine-list", "medication_questions", "Preparing a medicine list",
              "medicine medication medicines list pharmacist questions appointment",
              "A medicine list can help a healthcare professional understand what someone uses. "
              "Questions about a medicine or its use can be discussed with a pharmacist or clinician.",
              "https://www.uhb.nhs.uk/patients/outpatients/before-your-appointment/"),
    Reference("lab-results", "general", "Understanding laboratory result labels",
              "lab laboratory test results reference range report",
              "A reference range is one part of a laboratory report. Ranges can vary, and a result "
              "needs interpretation by a qualified healthcare professional in context.",
              "https://www.medlineplus.gov/lab-tests/how-to-understand-your-lab-results/"),
)

STOP = frozenset(("synthetic", "the", "and", "for", "with", "what", "how", "can", "about",
                  "this", "that", "please", "some", "have", "want", "need", "are", "was"))


class KnowledgeIndex:
    def __init__(self):
        # Fail at startup if this Python's SQLite lacks the required module.
        with closing(sqlite3.connect(":memory:")) as con:
            try:
                con.execute("CREATE VIRTUAL TABLE check_fts USING fts5(body)")
            except sqlite3.OperationalError as exc:
                raise RuntimeError("Local knowledge retrieval requires SQLite FTS5") from exc

    def search(self, text: str, topic: str) -> list[dict]:
        # Build a bounded literal query. Never pass user text as FTS syntax.
        words = list(dict.fromkeys(w for w in re.findall(r"[a-z0-9]+", text.lower())
                                   if len(w) >= 3 and w not in STOP))[:12]
        if not words:
            return []
        query = " OR ".join('"' + word + '"' for word in words)
        with closing(sqlite3.connect(":memory:")) as con:
            con.row_factory = sqlite3.Row
            con.execute("CREATE VIRTUAL TABLE refs USING fts5(id UNINDEXED, topic UNINDEXED, title, keywords, summary)")
            con.executemany("INSERT INTO refs VALUES (?, ?, ?, ?, ?)",
                            [(r.id, r.topic, r.title, r.keywords, r.summary) for r in REFERENCES])
            rows = con.execute("""SELECT id FROM refs WHERE refs MATCH ? AND topic=?
                                  ORDER BY bm25(refs), id LIMIT 2""", (query, topic)).fetchall()
        by_id = {r.id: r for r in REFERENCES}
        return [{k: v for k, v in asdict(by_id[row["id"]]).items() if k not in ("keywords", "topic")}
                for row in rows]
