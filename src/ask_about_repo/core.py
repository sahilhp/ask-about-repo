from datetime import date
from pathlib import Path

from .evidence import LookupFailure, select_topic, setup_guidance
from .history import resolve_history
from .records import DecisionRecord, InvalidRecord, find_checkout, load_records


def lookup(topic: str, cwd: Path, as_of: date | None = None) -> DecisionRecord:
    records = load_records(find_checkout(cwd))
    invalid = [record for record in records if isinstance(record, InvalidRecord)]
    if len(invalid) == len(records):
        diagnostics = [f"{record.source}: {record.message}" for record in invalid]
        raise LookupFailure("\n".join([*diagnostics, setup_guidance()]))

    selected = select_topic(topic, (record.topic for record in records if record.topic))
    matches = [
        record
        for record in records
        if record.topic and record.topic.casefold() == selected
    ]
    return resolve_history(matches, as_of or date.today())
