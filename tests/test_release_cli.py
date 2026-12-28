import subprocess
import sysconfig
from pathlib import Path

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


def test_installed_cli_keeps_dated_decisions_in_the_active_checkout(tmp_path):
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

    command = Path(sysconfig.get_path("scripts")) / "ask-repo"

    def ask(checkout, topic, date):
        return subprocess.run(
            [command, topic, "--as-of", date],
            cwd=checkout,
            capture_output=True,
            text=True,
            check=False,
        )

    mysql_history = dict.fromkeys(DEMO_HISTORY, MYSQL_ANSWER)
    for checkout, history in [
        (demo, DEMO_HISTORY),
        (mysql, mysql_history),
        (demo, DEMO_HISTORY),
    ]:
        for date, expected in history.items():
            answer = ask(checkout, "database", date)
            assert answer.returncode == 0, answer.stderr
            assert answer.stderr == ""
            assert answer.stdout.splitlines() == expected, (checkout, date)

    answer = ask(mysql, "task queue", "2026-03-15")
    assert answer.returncode == 0, answer.stderr
    assert answer.stderr == ""
    assert answer.stdout.splitlines() == [
        "Decision: Use Celery for background jobs.",
        "Effective date: 2026-01-20",
        "Reason: Reason not recorded",
        "Source: docs/adr/0002-use-celery.md",
    ]

    missing = ask(demo, "task queue", "2026-03-15")
    assert missing.returncode == 1
    assert missing.stdout == ""
    assert missing.stderr == "No matching decision in this repo\n"
