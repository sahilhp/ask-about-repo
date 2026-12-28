import subprocess
from datetime import date, timedelta
from pathlib import Path

import pytest

DEMO_HISTORY = {
    "2026-03-14": [
        "Decision: Use SQLite as our primary database.",
        "Effective date: 2026-01-10",
        "Reason: Keep local development self-contained without a separate database server.",
        "Source: docs/adr/0001-use-sqlite.md",
    ],
    "2026-03-15": [
        "Decision: Use PostgreSQL as our primary database.",
        "Effective date: 2026-03-15",
        "Reason: Support concurrent background workers.",
        "Source: docs/adr/0002-use-postgresql.md",
    ],
}
MYSQL_ANSWER = [
    "Decision: Use MySQL as our primary database.",
    "Effective date: 2026-01-20",
    "Reason: Use the database supported by our hosting provider.",
    "Source: docs/adr/0001-use-mysql.md",
]


def test_installed_cli_keeps_dated_decisions_in_the_active_checkout(tmp_path, ask_repo):
    demo = Path(__file__).resolve().parents[1]
    mysql = tmp_path / "mysql-checkout"
    mysql.mkdir()
    subprocess.run(["git", "init", "--quiet", mysql], check=True)
    records = mysql / "docs" / "adr"
    records.mkdir(parents=True)
    (records / "0001-use-mysql.md").write_text(
        "# Demo ADR: Adopt MySQL\n\n"
        "Topic: database\n"
        "Effective date: 2026-01-20\n\n"
        "## Decision\n\nUse MySQL as our primary database.\n\n"
        "## Reason\n\nUse the database supported by our hosting provider.\n",
        encoding="utf-8",
    )
    (records / "0002-use-celery.md").write_text(
        "# Demo ADR: Choose Celery\n\n"
        "Topic: task queue\n"
        "Effective date: 2026-01-20\n\n"
        "## Decision\n\nUse Celery for background jobs.\n",
        encoding="utf-8",
    )

    mysql_history = dict.fromkeys(DEMO_HISTORY, MYSQL_ANSWER)
    for checkout, history in [
        (demo, DEMO_HISTORY),
        (mysql, mysql_history),
        (demo, DEMO_HISTORY),
    ]:
        for query_date, expected in history.items():
            answer = ask_repo(checkout, "database", "--as-of", query_date)
            assert answer.returncode == 0, answer.stderr
            assert answer.stderr == ""
            assert answer.stdout.splitlines() == expected, (checkout, query_date)

    answer = ask_repo(mysql, "task queue", "--as-of", "2026-03-15")
    assert answer.returncode == 0, answer.stderr
    assert answer.stderr == ""
    assert answer.stdout.splitlines() == [
        "Decision: Use Celery for background jobs.",
        "Effective date: 2026-01-20",
        "Reason: Reason not recorded",
        "Source: docs/adr/0002-use-celery.md",
    ]

    missing = ask_repo(demo, "task queue", "--as-of", "2026-03-15")
    assert missing.returncode == 1
    assert missing.stdout == ""
    assert missing.stderr == "No matching decision in this repo\n"


@pytest.mark.parametrize(
    "boundary",
    ["nested-directory", "submodule", "symlink-target", "external-directory"],
)
def test_records_stay_in_the_active_checkout_at_nested_boundaries(
    tmp_path, ask_repo, boundary
):
    outer = tmp_path / "outer"
    subprocess.run(["git", "init", "--quiet", outer], check=True)
    adr = outer / "docs" / "adr"
    if boundary != "submodule":
        adr.mkdir(parents=True)

    if boundary == "nested-directory":
        subprocess.run(["git", "init", "--quiet", adr], check=True)
        records = adr
    elif boundary == "submodule":
        submodule = tmp_path / "submodule"
        subprocess.run(["git", "init", "--quiet", submodule], check=True)
        records = submodule / "adr"
        records.mkdir()
    elif boundary == "symlink-target":
        records = outer / "nested"
        subprocess.run(["git", "init", "--quiet", records], check=True)
        (adr / "foreign.md").symlink_to(records / "foreign.md")
    else:
        records = tmp_path / "external"
        records.mkdir()
        adr.rmdir()
        adr.symlink_to(records, target_is_directory=True)

    (records / "foreign.md").write_text(
        "# Foreign decision\n\nTopic: database\nEffective date: 2000-01-01\n"
        "\n## Decision\n\nUse the foreign database.\n",
        encoding="utf-8",
    )
    if boundary == "submodule":
        subprocess.run(["git", "-C", submodule, "add", "adr"], check=True)
        subprocess.run(
            [
                "git",
                "-C",
                submodule,
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.com",
                "commit",
                "--quiet",
                "-m",
                "Add submodule decision",
            ],
            check=True,
        )
        subprocess.run(
            [
                "git",
                "-C",
                outer,
                "-c",
                "protocol.file.allow=always",
                "submodule",
                "add",
                "--quiet",
                submodule,
                "docs",
            ],
            check=True,
        )

    answer = ask_repo(outer, "database", "--as-of", "2026-03-15")

    assert answer.returncode == 1
    assert answer.stdout == ""
    assert "Add a decision record in docs/adr/" in answer.stderr
    assert "foreign.md" not in answer.stderr


def test_undated_query_uses_today(tmp_path, ask_repo):
    subprocess.run(["git", "init", "--quiet", tmp_path], check=True)
    records = tmp_path / "docs" / "adr"
    records.mkdir(parents=True)
    today = date.today()
    yesterday = today - timedelta(days=1)
    tomorrow = today + timedelta(days=1)
    (records / "sqlite.md").write_text(
        f"# Adopt SQLite\n\nTopic: database\nEffective date: {yesterday}\n\n"
        "## Decision\n\nUse SQLite.\n",
        encoding="utf-8",
    )
    (records / "postgresql.md").write_text(
        f"# Adopt PostgreSQL\n\nTopic: database\nEffective date: {today}\n"
        "Supersedes: sqlite.md\n\n## Decision\n\nUse PostgreSQL.\n",
        encoding="utf-8",
    )
    (records / "mysql.md").write_text(
        f"# Adopt MySQL\n\nTopic: database\nEffective date: {tomorrow}\n"
        "Supersedes: postgresql.md\n\n## Decision\n\nUse MySQL.\n",
        encoding="utf-8",
    )

    answer = ask_repo(tmp_path, "database")

    assert answer.returncode == 0, answer.stderr
    assert answer.stdout.splitlines() == [
        "Decision: Use PostgreSQL.",
        f"Effective date: {today}",
        "Reason: Reason not recorded",
        "Source: docs/adr/postgresql.md",
    ]
