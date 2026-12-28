import shutil
import subprocess
import sysconfig
from pathlib import Path

import pytest

SQLITE = "0001-use-sqlite.md"
POSTGRESQL = "0002-use-postgresql.md"


@pytest.fixture
def checkout(tmp_path):
    subprocess.run(["git", "init", "--quiet", tmp_path], check=True)
    adr_dir = tmp_path / "docs" / "adr"
    adr_dir.mkdir(parents=True)
    project = Path(__file__).resolve().parents[1]
    shutil.copyfile(project / "docs" / "adr" / SQLITE, adr_dir / SQLITE)
    return tmp_path


def ask_database(checkout, *options):
    command = Path(sysconfig.get_path("scripts")) / "ask-repo"
    return subprocess.run(
        [command, "database", *options],
        cwd=checkout,
        capture_output=True,
        text=True,
        check=False,
    )


def test_replacement_applies_on_its_effective_date(checkout):
    project = Path(__file__).resolve().parents[1]
    shutil.copyfile(
        project / "docs" / "adr" / POSTGRESQL,
        checkout / "docs" / "adr" / POSTGRESQL,
    )

    march_14 = ask_database(checkout, "--as-of", "2026-03-14")
    assert march_14.returncode == 0, march_14.stderr
    assert march_14.stdout.splitlines() == [
        "Decision: Use SQLite as our primary database.",
        "Effective date: 2026-01-10",
        "Reason: Keep local development self-contained without a separate database server.",
        "Source: docs/adr/0001-use-sqlite.md",
    ]

    march_15 = ask_database(checkout, "--as-of", "2026-03-15")
    assert march_15.returncode == 0, march_15.stderr
    assert march_15.stdout.splitlines() == [
        "Decision: Use PostgreSQL as our primary database.",
        "Effective date: 2026-03-15",
        "Reason: Support concurrent background workers.",
        "Source: docs/adr/0002-use-postgresql.md",
    ]


@pytest.mark.parametrize("query_date", ["2026-02-30", "20260314", "2026-3-14", ""])
def test_invalid_query_date_explains_expected_format(checkout, query_date):
    result = ask_database(checkout, "--as-of", query_date)

    assert result.returncode == 2
    assert "--as-of" in result.stderr
    assert "YYYY-MM-DD" in result.stderr
    assert result.stdout == ""


def test_query_before_first_effective_date_reports_missing_history(checkout):
    result = ask_database(checkout, "--as-of", "2026-01-09")

    assert result.returncode == 1
    assert "No recorded decision for this date" in result.stderr
    assert result.stdout == ""


@pytest.mark.parametrize("effective_date", ["", "Effective date: 2026-02-30\n"])
def test_unknown_effective_date_prevents_resolving_matching_topic(
    checkout, effective_date
):
    (checkout / "docs" / "adr" / POSTGRESQL).write_text(
        f"# Adopt PostgreSQL\n\nTopic: database\n{effective_date}"
        f"Supersedes: {SQLITE}\n\n## Decision\n\nUse PostgreSQL.\n",
        encoding="utf-8",
    )

    result = ask_database(checkout, "--as-of", "2026-03-15")

    assert result.returncode == 1
    assert result.stdout == ""
    assert f"docs/adr/{POSTGRESQL}" in result.stderr
    assert "Effective date" in result.stderr
    assert "YYYY-MM-DD" in result.stderr


@pytest.mark.parametrize(
    "supersedes",
    ["", "Supersedes: missing.md\n", "Supersedes: unrelated.md\n", "Supersedes:\n"],
)
def test_replacement_reference_is_required_to_resolve_new_decision(
    checkout, supersedes
):
    (checkout / "docs" / "adr" / "unrelated.md").write_text(
        "# Choose Redis\n\nTopic: cache\nEffective date: 2026-01-10\n"
        "\n## Decision\n\nUse Redis.\n",
        encoding="utf-8",
    )
    (checkout / "docs" / "adr" / POSTGRESQL).write_text(
        "# Adopt PostgreSQL\n\nTopic: database\nEffective date: 2026-03-15\n"
        f"{supersedes}\n## Decision\n\nUse PostgreSQL.\n",
        encoding="utf-8",
    )

    earlier = ask_database(checkout, "--as-of", "2026-03-14")
    assert earlier.returncode == 0, earlier.stderr
    assert f"Source: docs/adr/{SQLITE}" in earlier.stdout

    replacement_day = ask_database(checkout, "--as-of", "2026-03-15")
    assert replacement_day.returncode == 1
    assert replacement_day.stdout == ""
    assert f"docs/adr/{POSTGRESQL}" in replacement_day.stderr
    assert f"docs/adr/{SQLITE}" in replacement_day.stderr
    assert "Supersedes" in replacement_day.stderr


def test_initial_decision_with_broken_reference_is_unresolved(checkout):
    (checkout / "docs" / "adr" / SQLITE).write_text(
        "# Adopt SQLite\n\nTopic: database\nEffective date: 2026-01-10\n"
        "Supersedes: missing.md\n\n## Decision\n\nUse SQLite.\n",
        encoding="utf-8",
    )

    result = ask_database(checkout, "--as-of", "2026-01-10")

    assert result.returncode == 1
    assert result.stdout == ""
    assert f"docs/adr/{SQLITE}" in result.stderr
    assert "Supersedes" in result.stderr
    assert "missing.md" in result.stderr


def test_competing_decisions_identify_files_and_conflicting_effective_date(checkout):
    (checkout / "docs" / "adr" / POSTGRESQL).write_text(
        "# Adopt PostgreSQL\n\nTopic: database\nEffective date: 2026-01-10\n"
        "\n## Decision\n\nUse PostgreSQL.\n",
        encoding="utf-8",
    )

    result = ask_database(checkout, "--as-of", "2026-01-10")

    assert result.returncode == 1
    assert result.stdout == ""
    assert f"docs/adr/{SQLITE}" in result.stderr
    assert f"docs/adr/{POSTGRESQL}" in result.stderr
    assert "Conflicting decision records for 2026-01-10" in result.stderr
    assert "Correct the Effective dates" in result.stderr


def test_invalid_record_with_future_effective_date_allows_earlier_lookup(checkout):
    (checkout / "docs" / "adr" / POSTGRESQL).write_text(
        "# Adopt PostgreSQL\n\nTopic: database\nEffective date: 2026-03-15\n"
        f"Supersedes: {SQLITE}\n",
        encoding="utf-8",
    )

    earlier = ask_database(checkout, "--as-of", "2026-03-14")
    assert earlier.returncode == 0, earlier.stderr
    assert f"Source: docs/adr/{SQLITE}" in earlier.stdout

    replacement_day = ask_database(checkout, "--as-of", "2026-03-15")
    assert replacement_day.returncode == 1
    assert replacement_day.stdout == ""
    assert f"docs/adr/{POSTGRESQL}" in replacement_day.stderr
    assert "Add a Decision section" in replacement_day.stderr


def test_malformed_date_for_a_different_topic_leaves_lookup_available(checkout):
    (checkout / "docs" / "adr" / "cache.md").write_text(
        "# Choose Redis\n\nTopic: cache\nEffective date: unknown\n"
        "\n## Decision\n\nUse Redis.\n",
        encoding="utf-8",
    )

    result = ask_database(checkout, "--as-of", "2026-03-15")

    assert result.returncode == 0, result.stderr
    assert f"Source: docs/adr/{SQLITE}" in result.stdout
