"""Run dbt with the checkout's local database settings."""
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent


def build(schema="staging"):
    settings = dotenv_values(ROOT / ".env", interpolate=False)
    password = settings.get("RETAIL_POSTGRES_PASSWORD")
    if not password:
        raise ValueError("Set RETAIL_POSTGRES_PASSWORD in .env")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("DBT_", "PG"))}
    env.update(
        DBT_ENV_SECRET_RETAIL_PASSWORD=password,
        DBT_SEND_ANONYMOUS_USAGE_STATS="false",
        RETAIL_POSTGRES_PORT=settings.get("RETAIL_POSTGRES_PORT") or "55432",
        RETAIL_DBT_SCHEMA=schema,
    )
    dbt = Path(sys.executable).with_name("dbt.exe" if os.name == "nt" else "dbt")
    with TemporaryDirectory() as directory:
        profile = Path(directory) / "profiles.yml"
        profile.write_bytes((ROOT / "profiles.yml.example").read_bytes())
        return subprocess.run(
            [str(dbt), "build", "--profiles-dir", directory],
            cwd=ROOT, env=env, check=False,
        ).returncode


if __name__ == "__main__":
    sys.exit(build())
