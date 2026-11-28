"""nodes/firmware/build.sh must refuse to flash the same (node_id, key_id) twice.

Flashing a second board with the same node_secrets.h, or reflashing after an
erase_flash, restarts the node's counter under the same key, which reuses nonces.
"""
import os
import subprocess
from pathlib import Path

import pytest

BUILD = Path(__file__).resolve().parents[2] / "firmware" / "build.sh"


@pytest.fixture
def env(tmp_path):
    secrets = tmp_path / "secrets"
    secrets.mkdir()
    (secrets / "node_secrets.h").write_text(
        "#pragma once\n#define NODE_ID 3\n#define NODE_KEY_ID 2\nstatic const unsigned char NODE_KEY[32] = {0};\n"
    )
    cli = tmp_path / "fake-arduino-cli"
    log = tmp_path / "cli.log"
    cli.write_text(f'#!/bin/sh\necho "$@" >> {log}\nexit "${{FAKE_CLI_EXIT:-0}}"\n')
    cli.chmod(0o755)
    e = dict(os.environ, CASSINI_SECRETS_DIR=str(secrets), ARDUINO_CLI=str(cli), ARDUINO_CLI_CONFIG="/dev/null")
    return e, secrets, log


def run(env, *args, **extra):
    return subprocess.run([str(BUILD), *args], env=dict(env, **extra), capture_output=True, text=True)


def test_compile_only_never_records(env):
    e, secrets, _ = env
    assert run(e).returncode == 0
    assert run(e).returncode == 0
    assert not (secrets / "flashed.txt").exists()


def test_second_flash_of_same_key_refused(env):
    e, secrets, log = env
    first = run(e, "/dev/ttyFAKE")
    assert first.returncode == 0, first.stdout + first.stderr
    assert "node=3 key=2" in (secrets / "flashed.txt").read_text()
    second = run(e, "/dev/ttyFAKE")
    assert second.returncode != 0
    assert "new --key-id" in second.stdout + second.stderr
    assert log.read_text().count("--upload") == 1  # the second run never reached the uploader


def test_failed_upload_not_recorded(env):
    e, secrets, _ = env
    assert run(e, "/dev/ttyFAKE", FAKE_CLI_EXIT="1").returncode != 0
    assert not (secrets / "flashed.txt").exists()
    assert run(e, "/dev/ttyFAKE").returncode == 0


def test_override_for_same_board_with_intact_nvs(env):
    e, _, log = env
    assert run(e, "/dev/ttyFAKE").returncode == 0
    r = run(e, "/dev/ttyFAKE", ALLOW_SAME_KEY="1")
    assert r.returncode == 0 and "WARNING" in r.stdout + r.stderr
    assert log.read_text().count("--upload") == 2
