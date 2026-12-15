"""Runs playbooks against the local machine with the collection from this checkout.

Ansible finds a collection by its folder: ``<path>/ansible_collections/<namespace>/<name>``. The
fixture builds that folder in a temporary directory, as a link to the repository, so the tests
use the roles exactly as they are in the working tree, not an installed copy.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PLAYBOOKS = Path(__file__).resolve().parent / "playbooks"


@dataclass(frozen=True)
class PlaybookRun:
    """The result of one ansible-playbook run."""

    returncode: int
    output: str

    def recap(self) -> dict[str, int]:
        """The counters of the PLAY RECAP line for the only host, such as ``changed``."""
        match = re.search(r"^localhost\s+:\s+(.+)$", self.output, re.MULTILINE)
        if match is None:
            raise AssertionError(f"no PLAY RECAP line in the output:\n{self.output}")
        return {key: int(value) for key, value in re.findall(r"(\w+)=(\d+)", match.group(1))}


@pytest.fixture(scope="session")
def collections_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("collections")
    namespace = root / "ansible_collections" / "zxxdev"
    namespace.mkdir(parents=True)
    (namespace / "baseline").symlink_to(REPO, target_is_directory=True)
    return root


@pytest.fixture
def run_playbook(collections_path: Path, tmp_path: Path):
    """Runs a playbook from tests/unit/playbooks with the given extra variables."""

    # Nothing from the user's own configuration, and no files outside tmp_path.
    config = tmp_path / "ansible.cfg"
    config.write_text("[defaults]\n", encoding="utf-8")

    # This checkout first, then the pinned collections the roles use (community.general), which
    # scripts/check.sh puts on the path.
    search_path = os.pathsep.join(
        path for path in (str(collections_path), os.environ.get("ANSIBLE_COLLECTIONS_PATH", "")) if path
    )

    def run(name: str, extra_vars: dict[str, object] | None = None) -> PlaybookRun:
        env = {
            **os.environ,
            "ANSIBLE_COLLECTIONS_PATH": search_path,
            "ANSIBLE_CONFIG": str(config),
            "ANSIBLE_LOCAL_TEMP": str(tmp_path / "local"),
            "ANSIBLE_REMOTE_TEMP": str(tmp_path / "remote"),
            "ANSIBLE_NOCOLOR": "1",
            "ANSIBLE_DEPRECATION_WARNINGS": "0",
            "ANSIBLE_PYTHON_INTERPRETER": "auto_silent",
        }
        # --check: the tests try the checks that stop a role before it changes anything. In a dry
        # run, a check that failed to stop it still could not change the machine running them.
        command = [
            "ansible-playbook",
            "--check",
            "--inventory",
            "localhost,",
            "--connection",
            "local",
            str(PLAYBOOKS / name),
        ]
        if extra_vars:
            command += ["--extra-vars", json.dumps(extra_vars)]
        completed = subprocess.run(
            command, env=env, capture_output=True, text=True, timeout=120, check=False
        )
        return PlaybookRun(completed.returncode, completed.stdout + completed.stderr)

    return run
