"""Subprocess helpers and host checks (Python 3.9+)."""
from pathlib import Path
import platform
import subprocess


class Stop(RuntimeError):
    pass


def run(args, *, env=None, timeout=None, stage=None):
    stage = stage or Path(args[0]).name
    try:
        code = subprocess.run([str(a) for a in args], env=env, timeout=timeout).returncode
    except subprocess.TimeoutExpired:
        raise Stop(f"{stage} timed out")
    if code:
        raise Stop(f"{stage} failed (exit {code})")


def capture(args, *, env=None, timeout=None, stage=None):
    stage = stage or Path(args[0]).name
    try:
        result = subprocess.run([str(a) for a in args], stdin=subprocess.DEVNULL,
                                capture_output=True, env=env, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise Stop(f"{stage} timed out")
    if result.returncode:
        detail = (result.stderr or result.stdout).decode('utf-8', errors='replace').strip()
        if len(detail) > 2000:
            detail = detail[:2000] + '...'
        raise Stop(f"{stage} failed (exit {result.returncode})" + (f": {detail}" if detail else ""))
    return result.stdout


def host():
    value = (platform.system(), platform.machine())
    if value[0] not in ('Darwin', 'Linux') or value[1] not in ('arm64', 'aarch64', 'x86_64'):
        raise Stop('Unsupported OS/architecture; supported: macOS/Linux on arm64 or x86_64')
    if value == ('Darwin', 'aarch64'):
        raise Stop('Unsupported macOS architecture')
    return list(value)
