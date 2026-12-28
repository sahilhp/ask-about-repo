import os
import subprocess
from datetime import date
from pathlib import Path
from re import fullmatch

from pydantic import BaseModel, Field, ValidationError, field_validator

ADR_DIRECTORY = Path("docs/adr")


class CheckoutError(ValueError):
    pass


class RecordError(ValueError):
    pass


class DecisionRecord(BaseModel):
    topic: str = Field(min_length=1)
    effective_date: date
    decision: str = Field(min_length=1)
    reason: str | None = None
    source: Path

    @field_validator("effective_date", mode="before")
    @classmethod
    def validate_effective_date(cls, value: str) -> date:
        if not fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            raise ValueError("Use YYYY-MM-DD for Effective date")
        return date.fromisoformat(value)


def find_checkout(cwd: Path) -> Path:
    env = os.environ.copy()
    for name in (
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_COMMON_DIR",
        "GIT_IMPLICIT_WORK_TREE",
    ):
        env.pop(name, None)
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError as exc:
        raise CheckoutError("Git is required to find the checkout.") from exc
    if result.returncode:
        raise CheckoutError("Run ask-repo from inside a Git checkout.")
    return Path(result.stdout.rstrip("\n"))


def load_records(checkout: Path) -> list[DecisionRecord]:
    records = []
    for path in sorted((checkout / ADR_DIRECTORY).glob("*.md")):
        if not path.is_file() or not path.resolve().is_relative_to(checkout):
            continue
        source = path.relative_to(checkout)
        try:
            records.append(parse_record(path.read_text(encoding="utf-8"), source))
        except (OSError, UnicodeError, ValidationError) as exc:
            raise RecordError(
                f"Unable to read a compatible decision record in {source}."
            ) from exc
    return records


def parse_record(text: str, source: Path) -> DecisionRecord:
    metadata = {}
    sections: dict[str, list[str]] = {}
    heading = ""
    for line in text.splitlines():
        if line.startswith("## "):
            heading = line[3:].strip().casefold()
            sections[heading] = []
        elif heading:
            sections[heading].append(line)
        else:
            label, separator, value = line.partition(":")
            if separator:
                metadata[label.strip().casefold()] = value.strip()
    return DecisionRecord(
        topic=metadata.get("topic", ""),
        effective_date=metadata.get("effective date", ""),
        decision="\n".join(sections.get("decision", [])).strip(),
        reason="\n".join(sections.get("reason", [])).strip() or None,
        source=source,
    )
