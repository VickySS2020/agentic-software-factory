from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _get_python() -> str:
    candidates = [
        ROOT / ".venv" / "Scripts" / "python.exe",
        ROOT / ".venv" / "bin" / "python",
    ]
    for cand in candidates:
        if cand.exists():
            return str(cand)
    return sys.executable


PYTHON = _get_python()
COMMANDS = [
    [PYTHON, "-m", "pytest", "-q"],
    [PYTHON, "-m", "ruff", "check", "campusflow", "tests", "factory_app", "scripts"],
]


def main() -> int:
    failed = False
    for command in COMMANDS:
        print(f"\n$ {' '.join(command)}")
        result = subprocess.run(command, cwd=ROOT, check=False)
        failed = failed or result.returncode != 0
    print("\nVERIFY_REPO:", "FAIL" if failed else "PASS")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
