from .records import ADR_DIRECTORY, DecisionRecord, InvalidRecord


class LookupFailure(ValueError):
    pass


def setup_guidance() -> str:
    return f"""Add a decision record in {ADR_DIRECTORY.as_posix()}/ using this Markdown format:

# Adopt SQLite

Topic: database
Effective date: 2026-01-10

## Decision

Use SQLite as our primary database.

## Reason

Keep local development self-contained without a separate database server."""


def select_records(
    topic: str, records: list[DecisionRecord | InvalidRecord]
) -> list[DecisionRecord | InvalidRecord]:
    query = topic.strip().casefold()
    labels: dict[str, str] = {}
    by_topic: dict[str, list[DecisionRecord | InvalidRecord]] = {}
    for record in records:
        topics = record.topics if isinstance(record, InvalidRecord) else (record.topic,)
        names_by_key = {name.casefold(): name for name in topics}
        for key, name in names_by_key.items():
            labels.setdefault(key, name)
            by_topic.setdefault(key, []).append(record)

    if query not in by_topic:
        matches = sorted(name for name in by_topic if query and query in name)
        if not matches:
            raise LookupFailure("No matching decision in this repo")
        if len(matches) > 1:
            choices = "\n".join(f"- {labels[match]}" for match in matches)
            raise LookupFailure(
                f"Several decision topics match. Pass one of these topics.\n{choices}"
            )
        query = matches[0]

    selected = by_topic[query]
    predecessors = {
        record.supersedes for record in selected if isinstance(record, DecisionRecord)
    }
    return selected + [
        record
        for record in records
        if isinstance(record, InvalidRecord)
        and not record.topics
        and record.source.name in predecessors
    ]
