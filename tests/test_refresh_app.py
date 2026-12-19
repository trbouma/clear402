import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.fixture
def run_refresh(tmp_path):
    repo = tmp_path / "checkout"
    repo.mkdir()
    script = repo / "refresh-app.sh"
    shutil.copy(Path(__file__).parents[1] / script.name, script)
    log = tmp_path / "calls"
    for command in ("docker", "git"):
        binary = tmp_path / command
        binary.write_text("""#!/bin/sh
echo "$*" >> "$LOG"
case "$*" in
  diff*) exit "$DIRTY" ;;
  'ps -aq'*) echo abc123 ;;
  'inspect -f '*working_dir*) exit 1 ;;
  'inspect -f '*config_files*) echo "$PWD/$FILES" ;;
  'inspect -f '*) echo clear402 ;;
  'inspect abc123') echo "$OLD" ;;
  *'config --format json') echo "$NEW" ;;
  *' up '*) exit "$FAILED" ;;
esac
""")
        binary.chmod(0o755)

    def run(
        *args,
        mode="paid-stub",
        files="docker-compose.yaml",
        dirty=False,
        failed=False,
        change=None,
    ):
        preview = mode == "preview"
        bind = "beelink" in files
        env = {"CLEAR402_PREVIEW": "1"} if preview else {"CLEAR402_MODE": mode}
        source = "/mnt/lexar/clear402" if bind else "clear402_receipts"
        kind = "bind" if bind else "volume"
        old = [
            {
                "Config": {"Env": [f"{k}={v}" for k, v in env.items()]},
                "Mounts": []
                if preview
                else [{"Type": kind, "Destination": "/app/data", "Source": source}],
            }
        ]
        if change == "mode":
            env["CLEAR402_MODE"] = "ollama"
        if change == "storage":
            source = "different"
        new = {
            "volumes": {"receipts": {"name": source}},
            "services": {
                "clear402": {
                    "environment": env,
                    "volumes": []
                    if preview
                    else [
                        {
                            "type": kind,
                            "source": source if bind else "receipts",
                            "target": "/app/data",
                        }
                    ],
                }
            },
        }
        result = subprocess.run(
            [script, *args],
            check=False,
            cwd=tmp_path,
            capture_output=True,
            text=True,
            env=dict(
                os.environ,
                PATH=f"{tmp_path}:{os.environ['PATH']}",
                LOG=str(log),
                OLD=json.dumps(old),
                NEW=json.dumps(new),
                FILES=files.replace(",", f",{repo}/"),
                DIRTY=str(int(dirty)),
                FAILED=str(int(failed)),
            ),
        )
        return result, log.read_text() if log.exists() else ""

    return run


@pytest.mark.parametrize(
    "mode,files",
    [
        ("preview", "compose.preview.yaml"),
        ("paid-stub", "docker-compose.yaml"),
        ("ollama", "docker-compose.yaml,compose.beelink.yaml"),
    ],
)
def test_refresh_preserves_deployment(run_refresh, mode, files):
    result, log = run_refresh("--timeout", "45", mode=mode, files=files)
    assert result.returncode == 0, result.stderr
    assert mode in result.stdout
    assert "pull --ff-only" in log and "build clear402" in log
    assert "-f " + files.replace(",", " -f ") + " up --detach --no-deps" in log
    assert "--wait --wait-timeout 45 clear402" in log


@pytest.mark.parametrize(
    "options", [{"dirty": True}, {"change": "storage"}, {"change": "mode"}]
)
def test_refresh_refuses_unsafe_changes(run_refresh, options):
    result, log = run_refresh(**options)
    assert result.returncode != 0 and " up " not in log
    if options.get("dirty"):
        assert "pull" not in log


def test_refresh_failed_health(run_refresh):
    result, log = run_refresh(failed=True)
    assert result.returncode != 0 and "ps --all clear402" in log
    assert "is healthy" not in result.stdout


def test_refresh_timeout_validation(run_refresh):
    result, log = run_refresh("--timeout", "0")
    assert result.returncode == 2 and not log
