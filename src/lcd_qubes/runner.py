
from __future__ import annotations

import shlex
import subprocess

def run_text(cmd: str, timeout: float = 3.0) -> str:
    """Run a command and return stdout text if rc==0, else empty string.

    - Never raises for non-zero returns.
    - Bounded by timeout.
    - Uses shlex.split for safety.
    """
    try:
        p = subprocess.run(
            shlex.split(cmd),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return ""
    return p.stdout if p.returncode == 0 else ""
