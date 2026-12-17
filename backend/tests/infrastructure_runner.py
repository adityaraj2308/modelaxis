"""Disposable-container test runner; refuses to target the application database."""

import os
import subprocess
from sqlalchemy import create_engine, text

url = os.environ["DATABASE_URL"].rsplit("/", 1)[0] + "/modelaxis_test"
assert url.endswith("/modelaxis_test")
os.environ["TEST_DATABASE_URL"] = url
os.environ["TEST_REDIS_URL"] = "redis://redis:6379/3"
with create_engine(url).begin() as connection:
    connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
raise SystemExit(
    subprocess.call(
        [
            "pytest",
            "-q",
            "--cov=app",
            "--cov-report=term-missing",
            "--cov-report=json:/evidence/postgres-coverage.json",
        ]
    )
)
