import os
import subprocess
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from re import fullmatch

from markdown_it import MarkdownIt
from pydantic import BaseModel, Field, ValidationError, field_validator

ADR_DIRECTORY = Path("docs/adr")
DATE_INPUT_GUIDANCE = "Use a valid calendar date in YYYY-MM-DD format."
METADATA_FIELDS = ("Topic", "Effective date", "Supersedes")
RECORD_SECTIONS = ("Decision", "Reason")
MARKDOWN = MarkdownIt("commonmark")


class CheckoutError(ValueError):
    pass


@dataclass(frozen=True)
class InvalidRecord:
    source: Path
    message: str
    topics: tuple[str, ...] = ()
    effective_date: date | None = None

    @property
    def diagnostic(self) -> str:
        return f"{self.source}: {self.message}"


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
    return Path(result.stdout.rstrip("\n")).resolve()


def checkout_directory(directory: Path, checkout: Path) -> Path | None:
    try:
        resolved = directory.resolve(strict=True)
        if (
            resolved.is_relative_to(checkout)
            and resolved.is_dir()
            and find_checkout(resolved) == checkout
        ):
            return resolved
    except (CheckoutError, OSError, RuntimeError):
        pass
    return None


def load_records(checkout: Path) -> list[DecisionRecord | InvalidRecord]:
    docs_directory = checkout_directory(checkout / ADR_DIRECTORY.parent, checkout)
    if docs_directory is None:
        return []
    resolved_directory = checkout_directory(
        docs_directory / ADR_DIRECTORY.name, checkout
    )
    if resolved_directory is None:
        return []

    records = []
    for path in sorted(resolved_directory.glob("*.md")):
        try:
            resolved_path = path.resolve(strict=True)
        except (OSError, RuntimeError):
            continue
        if (
            resolved_path.parent != resolved_directory
            and checkout_directory(resolved_path.parent, checkout) is None
        ) or not resolved_path.is_file():
            continue
        source = ADR_DIRECTORY / path.name
        try:
            text = resolved_path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            records.append(
                InvalidRecord(source, "Make the file readable as UTF-8 Markdown.")
            )
        else:
            records.append(parse_record(text, source))
    return records


def record_fields(text: str) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    metadata: dict[str, list[str]] = {name: [] for name in METADATA_FIELDS}
    sections: dict[str, list[str]] = {name: [] for name in RECORD_SECTIONS}
    labels = {name.casefold(): name for name in METADATA_FIELDS}
    headings = {name.casefold(): name for name in RECORD_SECTIONS}
    lines = text.splitlines()
    section_start = 0
    section = None
    in_preamble = True
    tokens = MARKDOWN.parse(text)
    for index, token in enumerate(tokens):
        if token.level != 0 or token.map is None:
            continue
        start, end = token.map
        if token.type == "heading_open" and token.tag == "h2":
            if section is not None:
                sections[section].append("\n".join(lines[section_start:start]).strip())
            section = headings.get(tokens[index + 1].content.casefold())
            section_start = end
            in_preamble = False
        elif in_preamble and token.type == "paragraph_open":
            for line in lines[start:end]:
                label, separator, value = line.partition(":")
                field = labels.get(label.strip().casefold())
                if separator and field is not None:
                    metadata[field].append(value.strip())
    if section is not None:
        sections[section].append("\n".join(lines[section_start:]).strip())
    return metadata, sections


def parse_record(text: str, source: Path) -> DecisionRecord | InvalidRecord:
    metadata, sections = record_fields(text)
    topics = tuple(value for value in metadata["Topic"] if value)
    effective_dates = metadata["Effective date"]
    known_date = None
    if len(effective_dates) == 1:
        try:
            known_date = parse_iso_date(effective_dates[0])
        except ValueError:
            pass

    duplicates = [
        f"Only one {name} field is allowed."
        for name in METADATA_FIELDS
        if len(metadata[name]) > 1
    ] + [
        f"Only one {name} section is allowed."
        for name in RECORD_SECTIONS
        if len(sections[name]) > 1
    ]
    if duplicates:
        return InvalidRecord(source, " ".join(duplicates), topics, known_date)

    try:
        return DecisionRecord(
            topic=next(iter(topics), ""),
            effective_date=next(iter(effective_dates), ""),
            decision=next(iter(sections["Decision"]), ""),
            reason=next(iter(sections["Reason"]), None) or None,
            source=source,
            supersedes=next(iter(metadata["Supersedes"]), None),
        )
    except ValidationError as exc:
        corrections = {
            "topic": "Add a Topic.",
            "effective_date": "Set Effective date to a valid date in YYYY-MM-DD format.",
            "decision": "Add a Decision section with decision text.",
        }
        messages = " ".join(corrections[error["loc"][0]] for error in exc.errors())
        return InvalidRecord(source, messages, topics, known_date)
