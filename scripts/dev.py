"""Keep Vite and the API in a single local development session."""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

pid_file = Path(".local/dev.pid")


def _pid_command(pid: int) -> str | None:
    result = subprocess.run(
        ["ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True
    )
    if result.returncode != 0:
        return None
    return result.stdout.strip()


def stop():
    if not pid_file.exists():
        return
    try:
        pid = int(pid_file.read_text().strip())
    except ValueError:
        pid_file.unlink(missing_ok=True)
        return
    command = _pid_command(pid)
    if command is None:
        pid_file.unlink(missing_ok=True)
    elif command.endswith("scripts/dev.py"):
        os.kill(pid, signal.SIGTERM)
    else:
        raise SystemExit("PID changed. Check .local/dev.pid.")


def shutdown(*args):
    raise SystemExit(0)


def _acquire_pid_file():
    pid_file.parent.mkdir(mode=0o700, exist_ok=True)
    if pid_file.exists():
        try:
            existing = int(pid_file.read_text().strip())
        except ValueError:
            pid_file.unlink(missing_ok=True)
        else:
            command = _pid_command(existing)
            if command is None:
                pid_file.unlink(missing_ok=True)
            else:
                raise SystemExit(
                    f"Development services already running (PID {existing}). Run `make stop` first."
                )
    with pid_file.open("x") as handle:
        handle.write(str(os.getpid()))


def run():
    signal.signal(signal.SIGTERM, shutdown)
    _acquire_pid_file()
    children = []
    try:
        for command in [
            [sys.executable, "-m", "uvicorn", "app.main:app", "--no-access-log"],
            ["npm", "--prefix", "apps/web", "run", "dev"],
        ]:
            children.append(subprocess.Popen(command, start_new_session=True))
        while all(child.poll() is None for child in children):
            time.sleep(0.4)
        raise SystemExit("A development service stopped")
    except KeyboardInterrupt:
        pass
    finally:
        for child in children:
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGTERM)
        for child in children:
            child.wait()
        pid_file.unlink(missing_ok=True)


if __name__ == "__main__":
    if "--stop" in sys.argv:
        stop()
    else:
        run()
