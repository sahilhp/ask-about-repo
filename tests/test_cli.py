import shutil
import subprocess
import sysconfig
from pathlib import Path

DEMO_RECORD = Path("docs/adr/0001-use-sqlite.md")


def test_installed_cli_cites_sqlite_from_a_checkout_subdirectory(tmp_path):
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    subprocess.run(["git", "init", "--quiet", checkout], check=True)
    record = checkout / DEMO_RECORD
    record.parent.mkdir(parents=True)
    project = Path(__file__).resolve().parents[1]
    shutil.copyfile(project / DEMO_RECORD, record)
    subprocess.run(["git", "-C", checkout, "add", "."], check=True)

    command = Path(sysconfig.get_path("scripts")) / "ask-repo"
    result = subprocess.run(
        [command, "database"],
        cwd=record.parent,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        "Decision: Use SQLite as our primary database.",
        "Effective date: 2026-01-10",
        "Reason: Keep local development self-contained without a separate database server.",
        "Source: docs/adr/0001-use-sqlite.md",
    ]
    assert (
        subprocess.check_output(["git", "-C", checkout, "diff", "--exit-code"]) == b""
    )
    assert (
        subprocess.check_output(["git", "-C", checkout, "ls-files", "--others"]) == b""
    )
