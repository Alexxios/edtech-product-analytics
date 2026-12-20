"""Create local credentials once, then start the case in Docker Compose."""

import os
import secrets
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    env = ROOT / ".env"
    if not env.exists():
        keys = [
            "POSTGRES_PASSWORD",
            "METADATA_PASSWORD",
            "READER_PASSWORD",
            "SUPERSET_SECRET_KEY",
            "LOCAL_ADMIN_PASSWORD",
        ]
        with os.fdopen(os.open(env, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as stream:
            for key in keys:
                print(f"{key}={secrets.token_urlsafe(36)}", file=stream)
    subprocess.run(["docker", "compose", "up", "--build", "-d", "--wait"], cwd=ROOT, check=True)
    address = subprocess.check_output(
        ["docker", "compose", "port", "web", "8088"], cwd=ROOT, text=True
    ).strip()
    print(f"Дашборд: http://{address}/superset/dashboard/edtech-trial/")


if __name__ == "__main__":
    main()
