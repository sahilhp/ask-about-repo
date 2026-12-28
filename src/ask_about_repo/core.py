from datetime import date
from pathlib import Path

from .evidence import LookupFailure, select_records, setup_guidance
from .history import resolve_history
from .records import DecisionRecord, InvalidRecord, find_checkout, load_records


def lookup(topic: str, cwd: Path, as_of: date | None = None) -> DecisionRecord:
    records = load_records(find_checkout(cwd))
    invalid = [record for record in records if isinstance(record, InvalidRecord)]
    if len(invalid) == len(records):
        diagnostics = [record.diagnostic for record in invalid]
        raise LookupFailure("\n".join([*diagnostics, setup_guidance()]))

    matches = select_records(topic, records)
    return resolve_history(matches, as_of or date.today())
