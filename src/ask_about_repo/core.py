from datetime import date
from pathlib import Path

from .records import DecisionRecord, find_checkout, load_records


class LookupFailure(ValueError):
    pass


def lookup(topic: str, cwd: Path) -> DecisionRecord:
    records = load_records(find_checkout(cwd))
    matches = [
        record
        for record in records
        if record.topic.casefold() == topic.strip().casefold()
    ]
    if not matches:
        raise LookupFailure("No matching decision in this repo")

    today = date.today()
    applicable = [record for record in matches if record.effective_date <= today]
    if not applicable:
        raise LookupFailure("No recorded decision for this date")
    if len(applicable) > 1:
        sources = ", ".join(record.source.as_posix() for record in applicable)
        raise LookupFailure(f"Conflicting decision records in {sources}.")
    return applicable[0]
