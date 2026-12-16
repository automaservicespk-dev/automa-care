"""Validate and index a local JSON collection of original educational summaries."""
import argparse
from dataclasses import fields
import json
import os
from pathlib import Path

from .knowledge import KnowledgeIndex, Reference, REFERENCES, TOPICS, validate_reference

MAX_FILE_BYTES = 256 * 1024
REQUIRED = {f.name for f in fields(Reference)}


def load_references(path: Path):
    if not path.is_absolute() or path.anchor.startswith("\\\\") or path.is_symlink() or not path.is_file():
        raise ValueError("Knowledge input must be an absolute regular file")
    with path.open("rb") as stream:
        raw = stream.read(MAX_FILE_BYTES + 1)
    if len(raw) > MAX_FILE_BYTES:
        raise ValueError("Knowledge input is too large")
    try:
        rows = json.loads(raw)
    except (UnicodeError, json.JSONDecodeError):
        raise ValueError("Invalid knowledge JSON") from None
    if not isinstance(rows, list) or not 1 <= len(rows) <= 500:
        raise ValueError("Expected 1 to 500 reference objects")
    result = []
    for row in rows:
        if not isinstance(row, dict) or set(row) != REQUIRED:
            raise ValueError("Reference fields must be explicit and complete")
        try:
            ref = Reference(**row)
            validate_reference(ref)
        except (TypeError, ValueError, AttributeError):
            raise ValueError("Invalid knowledge reference") from None
        result.append(ref)
    if len({r.id for r in result}) != len(result):
        raise ValueError("Duplicate reference identifier")
    return tuple(result)


def configured_index():
    path = os.environ.get("AUTOMA_CARE_KNOWLEDGE_FILE")
    return KnowledgeIndex(REFERENCES + load_references(Path(path))) if path else KnowledgeIndex()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--query", default="")
    parser.add_argument("--topic", choices=sorted(TOPICS), default="general")
    args = parser.parse_args()
    try:
        refs = load_references(args.file.absolute())
        index = KnowledgeIndex(refs)
        print(json.dumps({"indexed": len(refs), "results": index.search(args.query, args.topic)}, indent=2))
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
