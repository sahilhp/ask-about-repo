import subprocess
import sysconfig
from pathlib import Path


def run_ask_repo(checkout, topic):
    command = Path(sysconfig.get_path("scripts")) / "ask-repo"
    return subprocess.run(
        [command, topic], cwd=checkout, capture_output=True, text=True, check=False
    )


def init_checkout(checkout):
    subprocess.run(["git", "init", "--quiet", checkout], check=True)


def write_record(checkout, filename, text):
    source = checkout / "docs/adr" / filename
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_text(text, encoding="utf-8")


def test_checkout_without_records_shows_a_usable_markdown_example(tmp_path):
    init_checkout(tmp_path)

    result = run_ask_repo(tmp_path, "database")

    assert result.returncode == 1
    assert not result.stdout
    assert "docs/adr/" in result.stderr
    example = result.stderr[result.stderr.index("# Adopt SQLite") :]
    write_record(tmp_path, "0001-adopt-sqlite.md", example)
    answer = run_ask_repo(tmp_path, "database")
    assert answer.returncode == 0, answer.stderr
    assert "Decision: Use SQLite as our primary database." in answer.stdout
    assert "Source: docs/adr/0001-adopt-sqlite.md" in answer.stdout


def test_checkout_with_incompatible_records_shows_setup_guidance(tmp_path):
    init_checkout(tmp_path)
    write_record(tmp_path, "legacy.md", "# Database\n\nWe use SQLite.\n")

    result = run_ask_repo(tmp_path, "database")

    assert result.returncode == 1
    assert not result.stdout
    assert "docs/adr/legacy.md" in result.stderr
    assert "Add a decision record in docs/adr/" in result.stderr
    assert "Topic: database" in result.stderr
    assert "Effective date: 2026-01-10" in result.stderr
    assert "## Decision" in result.stderr


def test_ambiguous_query_lists_matching_decision_topics(tmp_path):
    init_checkout(tmp_path)
    write_record(
        tmp_path,
        "0001-recovery.md",
        "# Recovery\n\nTopic: Database recovery\nEffective date: 2000-01-01\n"
        "\n## Decision\n\nRestore from replicated snapshots.\n",
    )
    write_record(
        tmp_path,
        "0002-backups.md",
        "# Backups\n\nTopic: database backups\nEffective date: 2000-01-01\n"
        "\n## Decision\n\nTake nightly snapshots.\n",
    )
    write_record(
        tmp_path,
        "0003-deploy.md",
        "# Deployments\n\nTopic: deployment\nEffective date: 2000-01-01\n"
        "\n## Decision\n\nUse rolling deployments.\n",
    )

    result = run_ask_repo(tmp_path, " DATA ")

    assert result.returncode == 1
    assert not result.stdout
    assert result.stderr.splitlines() == [
        "Several decision topics match. Pass one of these topics.",
        "- database backups",
        "- Database recovery",
    ]


def test_query_outside_git_explains_where_to_run_the_cli(tmp_path):
    result = run_ask_repo(tmp_path, "database")

    assert result.returncode == 1
    assert not result.stdout
    assert result.stderr == "Run ask-repo from inside a Git checkout.\n"


def test_unknown_decision_topic_in_a_checkout_with_records(tmp_path):
    init_checkout(tmp_path)
    write_record(
        tmp_path,
        "0001-database.md",
        "# Database\n\nTopic: database\nEffective date: 2000-01-01\n"
        "\n## Decision\n\nUse SQLite.\n",
    )

    result = run_ask_repo(tmp_path, "runtime")

    assert result.returncode == 1
    assert not result.stdout
    assert result.stderr == "No matching decision in this repo\n"


def test_record_without_a_reason_still_returns_the_cited_decision(tmp_path):
    init_checkout(tmp_path)
    write_record(
        tmp_path,
        "0001-database.md",
        "# Database\n\nTopic: database\nEffective date: 2000-01-01\n"
        "\n## Decision\n\nUse SQLite.\n",
    )

    result = run_ask_repo(tmp_path, "database")

    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        "Decision: Use SQLite.",
        "Effective date: 2000-01-01",
        "Reason: Reason not recorded",
        "Source: docs/adr/0001-database.md",
    ]


def test_exact_decision_topic_takes_priority_over_partial_matches(tmp_path):
    init_checkout(tmp_path)
    write_record(
        tmp_path,
        "0001-backups.md",
        "# Backups\n\nTopic: database backups\nEffective date: 2000-01-01\n"
        "\n## Decision\n\nTake nightly snapshots.\n",
    )
    write_record(
        tmp_path,
        "0002-database.md",
        "# Database\n\nTopic: database\nEffective date: 2000-01-01\n"
        "\n## Decision\n\nUse SQLite.\n",
    )

    result = run_ask_repo(tmp_path, " DATABASE ")

    assert result.returncode == 0, result.stderr
    assert "Decision: Use SQLite." in result.stdout
    assert "Source: docs/adr/0002-database.md" in result.stdout
