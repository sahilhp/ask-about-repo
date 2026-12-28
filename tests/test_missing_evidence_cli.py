import subprocess

import pytest


def init_checkout(checkout):
    subprocess.run(["git", "init", "--quiet", checkout], check=True)


def write_record(checkout, filename, text):
    source = checkout / "docs/adr" / filename
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_text(text, encoding="utf-8")


def test_checkout_without_records_shows_a_usable_markdown_example(tmp_path, ask_repo):
    init_checkout(tmp_path)

    result = ask_repo(tmp_path, "database")

    assert result.returncode == 1
    assert not result.stdout
    assert "docs/adr/" in result.stderr
    example = result.stderr[result.stderr.index("# Adopt SQLite") :]
    write_record(tmp_path, "0001-adopt-sqlite.md", example)
    answer = ask_repo(tmp_path, "database", "--as-of", "2026-01-10")
    assert answer.returncode == 0, answer.stderr
    assert "Decision: Use SQLite as our primary database." in answer.stdout
    assert "Source: docs/adr/0001-adopt-sqlite.md" in answer.stdout


def test_checkout_with_incompatible_records_shows_setup_guidance(tmp_path, ask_repo):
    init_checkout(tmp_path)
    write_record(tmp_path, "legacy.md", "# Database\n\nWe use SQLite.\n")

    result = ask_repo(tmp_path, "database")

    assert result.returncode == 1
    assert not result.stdout
    assert "docs/adr/legacy.md" in result.stderr
    assert "Add a decision record in docs/adr/" in result.stderr
    assert "Topic: database" in result.stderr
    assert "Effective date: 2026-01-10" in result.stderr
    assert "## Decision" in result.stderr


def test_ambiguous_query_lists_matching_decision_topics(tmp_path, ask_repo):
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

    result = ask_repo(tmp_path, " DATA ")

    assert result.returncode == 1
    assert not result.stdout
    assert result.stderr.splitlines() == [
        "Several decision topics match. Pass one of these topics.",
        "- database backups",
        "- Database recovery",
    ]


def test_query_outside_git_explains_where_to_run_the_cli(tmp_path, ask_repo):
    result = ask_repo(tmp_path, "database")

    assert result.returncode == 1
    assert not result.stdout
    assert result.stderr == "Run ask-repo from inside a Git checkout.\n"


def test_unknown_decision_topic_in_a_checkout_with_records(tmp_path, ask_repo):
    init_checkout(tmp_path)
    write_record(
        tmp_path,
        "0001-database.md",
        "# Database\n\nTopic: database\nEffective date: 2000-01-01\n"
        "\n## Decision\n\nUse SQLite.\n",
    )

    result = ask_repo(tmp_path, "runtime")

    assert result.returncode == 1
    assert not result.stdout
    assert result.stderr == "No matching decision in this repo\n"


def test_record_without_a_recorded_reason_still_returns_the_cited_decision(
    tmp_path, ask_repo
):
    init_checkout(tmp_path)
    write_record(
        tmp_path,
        "0001-database.md",
        "# Database\n\nTopic: database\nEffective date: 2000-01-01\n"
        "\n## Decision\n\nUse SQLite.\n",
    )

    result = ask_repo(tmp_path, "database")

    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        "Decision: Use SQLite.",
        "Effective date: 2000-01-01",
        "Reason: Reason not recorded",
        "Source: docs/adr/0001-database.md",
    ]


def test_exact_decision_topic_takes_priority_over_partial_matches(tmp_path, ask_repo):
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

    result = ask_repo(tmp_path, " DATABASE ")

    assert result.returncode == 0, result.stderr
    assert "Decision: Use SQLite." in result.stdout
    assert "Source: docs/adr/0002-database.md" in result.stdout


@pytest.mark.parametrize("fence", ["````markdown", "~~~markdown", "  ```markdown"])
def test_fenced_adr_examples_leave_the_recorded_decision_and_reason_intact(
    tmp_path, ask_repo, fence
):
    init_checkout(tmp_path)
    closing_fence = fence.removesuffix("markdown")
    write_record(
        tmp_path,
        "database.md",
        "# Database\n\nTopic: database\nEffective date: 2000-01-01\n\n"
        f"{fence}\nTopic: example\nEffective date: 9999-01-01\n{closing_fence}\n\n"
        "## Decision\n\nUse SQLite.\n\n## Reason\n\nKeep local setup simple.\n\n"
        f"{fence}\n## Decision\n\nExample decision.\n{closing_fence}\n",
    )

    result = ask_repo(tmp_path, "database")

    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith(
        "Decision: Use SQLite.\nEffective date: 2000-01-01\n"
        "Reason: Keep local setup simple."
    )
    assert result.stdout.endswith("Source: docs/adr/database.md\n")


@pytest.mark.parametrize(
    ("extra_metadata", "extra_section", "correction"),
    [
        ("Topic: recovery\n", "", "Only one Topic"),
        ("Effective date: 2000-01-02\n", "", "Only one Effective date"),
        ("Supersedes: first.md\nSupersedes: second.md\n", "", "Only one Supersedes"),
        ("", "\n## Decision\n\nUse MySQL.\n", "Only one Decision section"),
        ("", "\n## Reason\n\nA competing reason.\n", "Only one Reason section"),
    ],
)
def test_competing_record_fields_identify_the_record_to_correct(
    tmp_path, ask_repo, extra_metadata, extra_section, correction
):
    init_checkout(tmp_path)
    write_record(
        tmp_path,
        "previous.md",
        "# Database\n\nTopic: database\nEffective date: 1999-01-01\n\n"
        "## Decision\n\nUse PostgreSQL.\n",
    )
    write_record(
        tmp_path,
        "database.md",
        "# Database\n\nTopic: database\nEffective date: 2000-01-01\n"
        f"{extra_metadata}\n## Decision\n\nUse SQLite.\n\n"
        f"## Reason\n\nKeep local setup simple.\n{extra_section}",
    )

    result = ask_repo(tmp_path, "database")

    assert result.returncode == 1
    assert not result.stdout
    assert "docs/adr/database.md" in result.stderr
    assert correction in result.stderr
