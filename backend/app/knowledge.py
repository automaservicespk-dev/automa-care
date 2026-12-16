"""Local, source-linked original educational summaries. No patient data or network."""
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import re
import sqlite3
from threading import Lock
from weakref import finalize
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Source:
    name: str
    hosts: tuple[str, ...]
    terms_url: str
    rights: str
    terms_checked: str


# Rights are scoped to original summaries and links. No source text is copied.
SOURCES = {
    "medlineplus": Source("MedlinePlus, National Library of Medicine",
        ("medlineplus.gov", "www.medlineplus.gov"),
        "https://medlineplus.gov/about/using/usingcontent/", "original-summary-and-link", "2026-12-16"),
    "nhs": Source("NHS", ("www.nhs.uk",),
        "https://www.nhs.uk/our-policies/terms-and-conditions/", "link-only-original-summary", "2026-12-16"),
    "uhb": Source("University Hospitals Birmingham", ("www.uhb.nhs.uk",),
        "https://www.uhb.nhs.uk/", "link-only-original-summary", "2026-12-16"),
}
TOPICS = frozenset({"visit_prep", "medication_questions", "general", "wellness"})


@dataclass(frozen=True)
class Reference:
    id: str
    topic: str
    title: str
    keywords: str
    summary: str
    url: str
    source_id: str
    revision: str = "1"
    original_summary: bool = True


REFERENCES = (
    Reference("visit-prep", "visit_prep", "Preparing questions for a visit",
              "appointment visit doctor questions interpreter communication",
              "A written list can help organize questions for a healthcare appointment. "
              "Ask the care team to explain anything that is unclear.",
              "https://www.nhs.uk/nhs-services/gps/what-to-ask-your-doctor/", "nhs"),
    Reference("medicine-list", "medication_questions", "Preparing a medicine list",
              "medicine medication medicines list pharmacist questions appointment",
              "A medicine list can help a healthcare professional understand what someone uses. "
              "Questions about a medicine or its use can be discussed with a pharmacist or clinician.",
              "https://www.uhb.nhs.uk/patients/outpatients/before-your-appointment/", "uhb"),
    Reference("lab-results", "general", "Understanding laboratory result labels",
              "lab laboratory test results reference range report",
              "A reference range is one part of a laboratory report. Ranges can vary, and a result "
              "needs interpretation by a qualified healthcare professional in context.",
              "https://www.medlineplus.gov/lab-tests/how-to-understand-your-lab-results/", "medlineplus"),
    Reference("test-questions", "general", "Discussing a medical test",
              "medical test results questions preparation laboratory",
              "A healthcare professional can explain why a test was requested and how its results "
              "will be shared. Ask when and how to follow up.",
              "https://medlineplus.gov/lab-tests/", "medlineplus"),
    Reference("wellness-notes", "wellness", "Preparing wellness notes",
              "wellness notes sleep activity questions clinician",
              "A short note about questions or changes you want to discuss can help you prepare "
              "for a visit. A clinician can advise what information is useful.",
              "https://medlineplus.gov/", "medlineplus"),
)

STOP = frozenset(("synthetic", "the", "and", "for", "with", "what", "how", "can", "about",
                  "this", "that", "please", "some", "have", "want", "need", "are", "was"))


def validate_reference(ref):
    if (not isinstance(ref, Reference) or not isinstance(ref.id, str)
            or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", ref.id)):
        raise ValueError("Invalid reference identifier")
    if (not isinstance(ref.topic, str) or not isinstance(ref.source_id, str)
            or ref.topic not in TOPICS or ref.source_id not in SOURCES or ref.original_summary is not True):
        raise ValueError("Unapproved topic, source or content rights")
    if not isinstance(ref.url, str):
        raise ValueError("Invalid source URL")
    source = SOURCES[ref.source_id]
    url = urlsplit(ref.url)
    if (url.scheme != "https" or url.netloc not in source.hosts or not url.path.startswith("/")
            or url.query or url.fragment):
        raise ValueError("Source URL must match the registered HTTPS host")
    for value, maximum in ((ref.title, 120), (ref.keywords, 300), (ref.summary, 600), (ref.revision, 32)):
        if not isinstance(value, str) or not value.strip() or len(value) > maximum or any(ord(c) < 32 for c in value):
            raise ValueError("Invalid reference field")


def evidence(ref):
    data = asdict(ref)
    digest = sha256(json.dumps(data, sort_keys=True, ensure_ascii=True).encode()).hexdigest()
    source = SOURCES[ref.source_id]
    return {"id": ref.id, "title": ref.title, "summary": ref.summary, "url": ref.url,
            "source_id": ref.source_id, "attribution": source.name, "revision": ref.revision,
            "evidence_sha256": digest, "rights": source.rights,
            "terms_url": source.terms_url, "terms_checked": source.terms_checked}


class KnowledgeIndex:
    """Build an immutable, bounded FTS5 index from reviewed local summaries."""
    def __init__(self, references=REFERENCES):
        refs = tuple(references)
        if not refs or len(refs) > 500:
            raise ValueError("Knowledge index requires 1 to 500 references")
        for ref in refs:
            validate_reference(ref)
        self._references = {ref.id: ref for ref in refs}
        if len(self._references) != len(refs):
            raise ValueError("Duplicate reference identifier")
        self._lock = Lock()
        self._con = sqlite3.connect(":memory:", check_same_thread=False)
        try:
            self._con.execute("CREATE VIRTUAL TABLE refs USING fts5(id UNINDEXED, topic UNINDEXED, title, keywords, summary)")
            self._con.executemany("INSERT INTO refs VALUES (?, ?, ?, ?, ?)",
                                  [(r.id, r.topic, r.title, r.keywords, r.summary) for r in refs])
            self._con.commit()
        except sqlite3.OperationalError as exc:
            self._con.close()
            raise RuntimeError("Local knowledge retrieval requires SQLite FTS5") from exc

        # SQLite connections require explicit closure, including short-lived test indexes.
        self._cleanup = finalize(self, self._con.close)

    def close(self):
        """Release the in-memory index. Safe to call more than once."""
        with self._lock:
            self._cleanup()

    def answer_matches(self, text, topic):
        """Only bundled, reviewed-in-code summaries may be displayed in MA answers."""
        return [match for match in self.search(text, topic)
                if self._references.get(match["id"]) in REFERENCES]

    def grounded_summary(self, text: str, topic: str, matches: list[dict]) -> dict | None:
        """Return an unchanged curated summary only with multiple matching keywords."""
        if topic not in TOPICS or not matches:
            return None
        words = set(re.findall(r"[a-z0-9]+", text[:500].lower())) - STOP
        generic = {"questions", "medical", "health", "clinician", "doctor", "synthetic", "notes"}
        words = {word for word in words if len(word) >= 3} - generic
        for match in matches:
            ref = self._references.get(match.get("id"))
            if not ref or ref not in REFERENCES or ref.topic != topic:
                continue
            # Accept only the exact evidence produced by this index. A caller may
            # otherwise pair a valid ID with a different URL or revision.
            if match != evidence(ref):
                continue
            keywords = set(re.findall(r"[a-z0-9]+", (ref.title + " " + ref.keywords).lower())) - STOP - generic
            if len(words & keywords) >= 2:
                return evidence(ref)
        return None

    def search(self, text: str, topic: str) -> list[dict]:
        if topic not in TOPICS:
            return []
        words = list(dict.fromkeys(w for w in re.findall(r"[a-z0-9]+", text[:500].lower())
                                   if len(w) >= 3 and w not in STOP))[:12]
        if not words:
            return []
        query = " OR ".join('"' + word + '"' for word in words)
        with self._lock:
            rows = self._con.execute("""SELECT id FROM refs WHERE refs MATCH ? AND topic=?
                                       ORDER BY bm25(refs), id LIMIT 2""", (query, topic)).fetchall()
        return [evidence(self._references[row[0]]) for row in rows]
