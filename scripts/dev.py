"""Keep Vite and the API in a single local development session."""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

pid_file = Path(".local/dev.pid")


def stop():
    if not pid_file.exists():
        return
    pid = int(pid_file.read_text())
    command = subprocess.run(
        ["ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True
    )
    if command.stdout.strip().endswith("scripts/dev.py"):
        os.kill(pid, signal.SIGTERM)
    elif command.returncode:
        pid_file.unlink(missing_ok=True)
    else:
        raise SystemExit("PID changed. Check .local/dev.pid.")


def shutdown(*args):
    raise SystemExit(0)


def run():
    signal.signal(signal.SIGTERM, shutdown)
    with pid_file.open("x") as f:
        f.write(str(os.getpid()))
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
