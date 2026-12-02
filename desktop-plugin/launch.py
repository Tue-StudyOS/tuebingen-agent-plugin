"""Install explicitly, then start the same local runtime from either plugin host."""

from __future__ import annotations

import hashlib
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def runtime_path() -> Path:
    lock = hashlib.sha256((ROOT / "uv.lock").read_bytes()).hexdigest()[:20]
    return Path.home() / ".local" / "share" / "tuebingen-study-desktop" / lock


def prepare(target: Path) -> None:
    uv = shutil.which("uv")
    if uv is None:
        raise SystemExit(
            "Install uv from https://docs.astral.sh/uv/, then rerun --prepare."
        )
    target.mkdir(mode=stat.S_IRWXU, parents=True, exist_ok=True)
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in {"UNI_USERNAME", "UNI_PASSWORD", "TUE_ENABLE_PRIVATE_READS"}
    }
    env["UV_PROJECT_ENVIRONMENT"] = str(target / "venv")
    subprocess.run(  # noqa: S603 - resolved uv path and fixed arguments
        [uv, "sync", "--locked", "--project", str(ROOT), "--python", "3.13"],
        env=env,
        check=True,
        stdout=sys.stderr,
    )
    (target / "ready").touch(mode=stat.S_IRUSR | stat.S_IWUSR)


def main() -> None:
    if sys.platform not in {"darwin", "linux"}:
        raise SystemExit("This developer preview requires macOS or Linux.")
    target = runtime_path()
    if sys.argv[1:] == ["--prepare"]:
        prepare(target)
        return
    if sys.argv[1:]:
        raise SystemExit("Usage: python3 launch.py [--prepare]")
    executable = target / "venv" / "bin" / "python"
    if not executable.is_file() or not (target / "ready").is_file():
        raise SystemExit(
            "Local dependencies are not prepared. In your source checkout, "
            "run: python3 desktop-plugin/launch.py --prepare"
        )
    # Avoid accidental dependence on the host's working directory or PYTHONPATH.
    env = {key: value for key, value in os.environ.items() if not key.startswith("PYTHON")}
    os.execve(executable, (str(executable), "-sE", str(ROOT / "run.py")), env)  # noqa: S606


if __name__ == "__main__":
    main()
