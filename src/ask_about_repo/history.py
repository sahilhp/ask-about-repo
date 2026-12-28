from datetime import date
from itertools import groupby, pairwise

from .records import DecisionRecord, InvalidRecord


class LookupFailure(ValueError):
    pass


def resolve_history(
    records: list[DecisionRecord | InvalidRecord], query_date: date
) -> DecisionRecord:
    invalid = [
        record
        for record in records
        if isinstance(record, InvalidRecord)
        and (record.effective_date is None or record.effective_date <= query_date)
    ]
    if invalid:
        raise LookupFailure(
            "\n".join(f"{record.source}: {record.message}" for record in invalid)
        )

    applicable = sorted(
        (
            record
            for record in records
            if isinstance(record, DecisionRecord)
            and record.effective_date <= query_date
        ),
        key=lambda record: record.effective_date,
    )
    if not applicable:
        raise LookupFailure("No recorded decision for this date")

    for effective_date, records_on_date in groupby(
        applicable, key=lambda record: record.effective_date
    ):
        same_day = list(records_on_date)
        if len(same_day) > 1:
            sources = ", ".join(record.source.as_posix() for record in same_day)
            raise LookupFailure(
                f"Conflicting decision records for {effective_date} in {sources}. "
                "Correct the Effective dates or consolidate the competing records."
            )

    first = applicable[0]
    if first.supersedes is not None:
        raise LookupFailure(
            f"{first.source} has an unresolved Supersedes reference "
            f"({first.supersedes or 'empty'}). Supply the earlier record for the "
            "same topic and name its file, or omit Supersedes for the first decision."
        )

    for previous, record in pairwise(applicable):
        if record.supersedes != previous.source.name:
            raise LookupFailure(
                f"Conflicting decision records in {previous.source} and {record.source}. "
                f"{record.source} has Supersedes set to "
                f"{record.supersedes or 'no file'}. Use {previous.source.name} "
                "for a replacement, or consolidate the competing records."
            )

    return applicable[-1]
