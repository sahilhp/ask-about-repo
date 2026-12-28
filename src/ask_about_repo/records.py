import os
import subprocess
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from re import fullmatch

from pydantic import BaseModel, Field, ValidationError, field_validator

ADR_DIRECTORY = Path("docs/adr")


class CheckoutError(ValueError):
    pass


@dataclass(frozen=True)
class InvalidRecord:
    source: Path
    message: str
    topic: str | None = None
    effective_date: date | None = None


class DecisionRecord(BaseModel):
    topic: str = Field(min_length=1)
    effective_date: date
    decision: str = Field(min_length=1)
    reason: str | None = None
    source: Path
    supersedes: str | None = None

    @field_validator("effective_date", mode="before")
    @classmethod
    def validate_effective_date(cls, value: str) -> date:
        return parse_iso_date(value)


def parse_iso_date(value: str) -> date:
    if not fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Use YYYY-MM-DD")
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


def load_records(checkout: Path) -> list[DecisionRecord | InvalidRecord]:
    records = []
    for path in sorted((checkout / ADR_DIRECTORY).glob("*.md")):
        if not path.is_file() or not path.resolve().is_relative_to(checkout):
            continue
        source = path.relative_to(checkout)
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            records.append(
                InvalidRecord(source, "Make the file readable as UTF-8 Markdown.")
            )
        else:
            records.append(parse_record(text, source))
    return records


def parse_record(text: str, source: Path) -> DecisionRecord | InvalidRecord:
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
    topic = metadata.get("topic", "")
    effective_date = metadata.get("effective date", "")
    try:
        return DecisionRecord(
            topic=topic,
            effective_date=effective_date,
            decision="\n".join(sections.get("decision", [])).strip(),
            reason="\n".join(sections.get("reason", [])).strip() or None,
            source=source,
            supersedes=metadata.get("supersedes"),
        )
    except ValidationError as exc:
        corrections = {
            "topic": "Add a Topic.",
            "effective_date": "Set Effective date to a valid date in YYYY-MM-DD format.",
            "decision": "Add a Decision section with decision text.",
        }
        errors = [error["loc"][0] for error in exc.errors()]
        messages = " ".join(corrections[field] for field in errors)
        known_date = (
            None if "effective_date" in errors else parse_iso_date(effective_date)
        )
        return InvalidRecord(source, messages, topic or None, known_date)
