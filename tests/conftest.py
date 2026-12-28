import subprocess
import sysconfig
from pathlib import Path

import pytest


@pytest.fixture
def ask_repo():
    command = Path(sysconfig.get_path("scripts")) / "ask-repo"

    def ask(checkout, topic, *options):
        return subprocess.run(
            [command, topic, *options],
            cwd=checkout,
            capture_output=True,
            text=True,
            check=False,
        )

    return ask
