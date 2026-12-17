"""Time-based one-time operator verification. Six digits and 30-second periods."""

import base64, hmac, struct, time
from sqlalchemy import update
from fastapi import HTTPException
from .models import OperatorFactor, OperatorEvent, User
from .security import cipher, rate_limit


def decode(seed):
    raw = base64.b32decode(seed.strip().upper())
    if len(raw) != 20:
        raise ValueError("Expected a 160-bit Base32 seed")
    return raw


def generate(secret, step):
    signature = hmac.digest(secret, struct.pack(">Q", step), "sha1")
    offset = signature[-1] & 15
    value = struct.unpack_from(">I", signature, offset)[0] & 0x7FFFFFFF
    return str(value % 1000000).zfill(6)


def unlock(db, who, code):
    rate_limit(db, "operator-mfa:" + who.user_id, 5)
    factor = db.get(OperatorFactor, who.user_id)
    if not db.get(User, who.user_id).is_admin or not factor:
        raise HTTPException(403, "Operator factor unavailable")
    secret = cipher().decrypt(factor.encrypted.encode())
    tick = int(time.time()) // 30
    step = next(
        (
            n
            for n in (tick, tick - 1, tick + 1)
            if hmac.compare_digest(code, generate(secret, n))
        ),
        None,
    )
    if step is not None:
        result = db.execute(
            update(OperatorFactor)
            .where(
                OperatorFactor.user_id == who.user_id,
                OperatorFactor.encrypted == factor.encrypted,
                OperatorFactor.last_step < step,
            )
            .values(last_step=step, session_digest=who.token_digest)
        )
        if result.rowcount == 1:
            db.add(
                OperatorEvent(
                    actor=who.user_id,
                    kind="user",
                    target=who.user_id,
                    action="factor-verified",
                )
            )
            db.commit()
            return {"verified": True}
    db.add(
        OperatorEvent(
            actor=who.user_id, kind="user", target=who.user_id, action="factor-denied"
        )
    )
    db.commit()
    raise HTTPException(403, "Invalid or already used code")
