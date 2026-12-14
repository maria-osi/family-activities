import os
import subprocess
import sys
from pathlib import Path


def test_module_fails_closed_without_configuration(tmp_path: Path) -> None:
    environment = {key: os.environ[key] for key in ("SYSTEMROOT",) if key in os.environ}
    result = subprocess.run(
        [sys.executable, "-I", "-X", "utf8", "-m", "family_culture_bot"],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        encoding="utf-8",
        check=False,
        timeout=30,
    )

    assert result.returncode == 2
    assert "TELEGRAM_BOT_TOKEN" in result.stderr
    assert "LLM_KEY_MASTER_KEY" in result.stderr
    assert result.stdout == ""
