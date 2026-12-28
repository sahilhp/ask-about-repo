from datetime import date
from pathlib import Path

from .history import LookupFailure, resolve_history
from .records import DecisionRecord, find_checkout, load_records


def lookup(topic: str, cwd: Path, as_of: date | None = None) -> DecisionRecord:
    records = load_records(find_checkout(cwd))
    matches = [
        record
        for record in records
        if record.topic and record.topic.casefold() == topic.strip().casefold()
    ]
    if not matches:
        raise LookupFailure("No matching decision in this repo")
    return resolve_history(matches, as_of or date.today())
