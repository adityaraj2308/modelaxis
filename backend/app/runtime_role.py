"""After Alembic, provision the non-owner runtime role. Run only as migrator."""

import os
import re
import psycopg
from psycopg import sql


def main():
    secret = os.environ["RUNTIME_PASSWORD"]
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,96}", secret):
        raise RuntimeError("Set a dedicated URL-safe runtime password")
    url = os.environ["DATABASE_URL"].replace(
        "postgresql+psycopg://", "postgresql://", 1
    )
    with psycopg.connect(url) as db:
        db.execute("SELECT pg_advisory_xact_lock(940276)")
        role = db.execute(
            "SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls FROM pg_roles WHERE rolname='mx_runtime'"
        ).fetchone()
        if role is None:
            db.execute(
                sql.SQL("CREATE ROLE mx_runtime LOGIN PASSWORD {}").format(
                    sql.Literal(secret)
                )
            )
        elif any(role):
            raise RuntimeError("Unexpected privileged runtime role")
        db.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        db.execute("GRANT USAGE ON SCHEMA public TO mx_runtime")
        db.execute(
            "GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA public TO mx_runtime"
        )
        db.execute("GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA public TO mx_runtime")
        db.execute("REVOKE INSERT,UPDATE,DELETE ON alembic_version FROM mx_runtime")
        db.execute("REVOKE UPDATE,DELETE ON operator_events FROM mx_runtime")
        db.execute("REVOKE UPDATE,DELETE ON registry_entries FROM mx_runtime")
    with psycopg.connect(
        host="database", dbname="modelaxis", user="mx_runtime", password=secret
    ) as db:
        assert db.execute("SELECT current_user").fetchone()[0] == "mx_runtime"
        print("Runtime role login verified")


if __name__ == "__main__":
    main()
