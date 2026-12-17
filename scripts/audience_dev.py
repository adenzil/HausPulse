"""Run the built app locally over loopback HTTPS with Audience QR enabled."""

import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from app.config import DIST_DIR, load_env


def main() -> None:
    load_env()
    if not (DIST_DIR / "index.html").exists():
        raise SystemExit("Frontend bundle missing. Run `make build` first.")
    port = int(os.getenv("AUDIENCE_DEV_PORT", "8443"))
    operator = f"https://localhost:{port}"
    audience = f"https://127.0.0.1:{port}"
    env = os.environ.copy()
    env.update(
        APP_ORIGIN=operator,
        AUDIENCE_ORIGIN=audience,
        PUBLIC_INTAKE="true",
        MATCH_MODE="rules",
        ALLOW_HOSTED_EMBEDDINGS="false",
    )
    with TemporaryDirectory(prefix="hauspulse-audience-") as work:
        cert, key = Path(work) / "cert.pem", Path(work) / "key.pem"
        subprocess.run(
            [
                "openssl",
                "req",
                "-x509",
                "-nodes",
                "-newkey",
                "rsa:2048",
                "-keyout",
                str(key),
                "-out",
                str(cert),
                "-days",
                "1",
                "-subj",
                "/CN=localhost",
                "-addext",
                "subjectAltName=DNS:localhost,IP:127.0.0.1",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        print(f"Maintenance desk: {operator}/manage")
        print(f"Audience origin:  {audience} (loopback rehearsal only)")
        print("Accept the temporary self-signed certificate warning in your browser.")
        proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app.main:app",
                "--port",
                str(port),
                "--ssl-keyfile",
                str(key),
                "--ssl-certfile",
                str(cert),
                "--no-access-log",
            ],
            env=env,
        )
        try:
            raise SystemExit(proc.wait())
        except KeyboardInterrupt:
            proc.terminate()
            proc.wait(timeout=10)


if __name__ == "__main__":
    main()
