"""Verify all migrations on an operator-created, empty modelaxis_clean database."""

import os
import subprocess
import argparse

parser = argparse.ArgumentParser()
parser.add_argument('--database', default='modelaxis_clean')
args = parser.parse_args()
if not args.database.startswith('modelaxis_clean') or not args.database.replace('_','').isalnum():
    raise SystemExit('Use a dedicated modelaxis_clean database')
url = os.environ["DATABASE_URL"].rsplit("/", 1)[0] + '/' + args.database
os.environ["DATABASE_URL"] = url
subprocess.run(["alembic", "upgrade", "head"], check=True)
subprocess.run(["alembic", "check"], check=True)
print("PostgreSQL migrations applied; metadata and migrations agree.")
