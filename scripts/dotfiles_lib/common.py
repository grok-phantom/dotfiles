"""Subprocess lifecycle and host checks (Python 3.9+)."""
import os
from pathlib import Path
import platform
import signal
import subprocess


class Stop(RuntimeError):
    pass


def interrupt(signum, frame):
    raise KeyboardInterrupt


def run(args, *, env=None, input=None, timeout=None, stage=None, interactive=False):
    stage = stage or Path(args[0]).name
    if interactive:
        code = subprocess.run([str(a) for a in args], env=env, timeout=timeout).returncode
        if code:
            raise Stop(f"{stage} failed (exit {code})")
        return b''
    with subprocess.Popen([str(a) for a in args], stdin=subprocess.PIPE if input is not None else subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, start_new_session=True) as process:
        previous_term_handler = signal.signal(signal.SIGTERM, interrupt)
        try:
            stdout, stderr = process.communicate(input, timeout=timeout)
        except BaseException as error:
            # Detached subprocesses must not continue installing/applying after cancellation.
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.communicate()
            if isinstance(error, subprocess.TimeoutExpired):
                raise Stop(f'{stage} timed out')
            raise
        finally:
            signal.signal(signal.SIGTERM, previous_term_handler)
    if process.returncode:
        detail = (stderr or stdout).decode('utf-8', errors='replace').strip()
        if len(detail) > 2000:
            detail = detail[:2000] + '...'
        raise Stop(f"{stage} failed (exit {process.returncode})" + (f": {detail}" if detail else ""))
    return stdout


def host():
    value = (platform.system(), platform.machine())
    if value[0] not in ('Darwin', 'Linux') or value[1] not in ('arm64', 'aarch64', 'x86_64'):
        raise Stop('Unsupported OS/architecture; supported: macOS/Linux on arm64 or x86_64')
    if value == ('Darwin', 'aarch64'):
        raise Stop('Unsupported macOS architecture')
    return list(value)
