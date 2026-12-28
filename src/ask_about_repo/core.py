from datetime import date
from pathlib import Path

from .evidence import LookupFailure, select_topic, setup_guidance
from .records import DecisionRecord, RecordError, find_checkout, load_records


def lookup(topic: str, cwd: Path) -> DecisionRecord:
    checkout = find_checkout(cwd)
    try:
        records = load_records(checkout)
    except RecordError as exc:
        raise LookupFailure(f"{exc}\n\n{setup_guidance()}") from exc
    if not records:
        raise LookupFailure(f"No decision records found.\n\n{setup_guidance()}")
    selected_topic = select_topic(topic, (record.topic for record in records))
    matches = [
        record for record in records if record.topic.casefold() == selected_topic
    ]

    today = date.today()
    applicable = [record for record in matches if record.effective_date <= today]
    if not applicable:
        raise LookupFailure("No recorded decision for this date")
    if len(applicable) > 1:
        sources = ", ".join(record.source.as_posix() for record in applicable)
        raise LookupFailure(f"Conflicting decision records in {sources}.")
    return applicable[0]
