"""Simultaneous admission with separate database sessions."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import pytest
from fastapi import HTTPException
from app import ledger
from app.db import Session
from app.models import Workspace


@pytest.mark.parametrize("shared,admitted,rejected", [(False, 3, 402), (True, 1, 409)])
def test_concurrent_admission(workspace, shared, admitted, rejected):
    with Session() as db:
        db.get(Workspace, workspace).budget_micros = 30
        db.commit()
    gate = Barrier(8, timeout=15)

    def attempt(i):
        with Session() as db:
            gate.wait()
            try:
                return ledger.reserve(
                    db, workspace, "caller", "same" if shared else str(i), "digest", 10
                ).id
            except HTTPException as exc:
                assert exc.status_code == rejected
                return None

    with ThreadPoolExecutor(max_workers=8) as pool:
        ids = list(filter(None, pool.map(attempt, range(8))))
    assert len(ids) == len(set(ids)) == admitted
    with Session() as db:
        assert db.get(Workspace, workspace).reserved_micros == 10 * admitted
        for identifier in ids:
            assert ledger.settle(db, identifier, 7)
            assert not ledger.settle(db, identifier, 7)
        db.commit()
    with Session() as db:
        row = db.get(Workspace, workspace)
        assert (row.reserved_micros, row.spent_micros) == (0, 7 * admitted)
