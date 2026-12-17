import hashlib
import secrets
import time
from dataclasses import dataclass
from datetime import timedelta
from argon2 import PasswordHasher
from cryptography.fernet import Fernet
from fastapi import Depends, HTTPException, Request
from .config import settings
from .db import get_db, now
from .models import User, OperatorBlock, Token, Membership, Audit, RateBucket

hasher = PasswordHasher()


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def issue(db, user_id, workspace_id=None, name="Session"):
    raw = ("ma_" if workspace_id else "ms_") + secrets.token_urlsafe(32)
    ttl = timedelta(days=90 if workspace_id else 7)
    if not workspace_id and db.get(User, user_id).is_admin:
        ttl = timedelta(minutes=30)
    token = Token(
        digest=digest(raw),
        user_id=user_id,
        workspace_id=workspace_id,
        name=name,
        prefix=raw[:10],
        expires_at=now() + ttl,
    )
    db.add(token)
    db.flush()
    return raw, token


def cipher():
    if not settings().encryption_key:
        raise HTTPException(
            503, "Set ENCRYPTION_KEY before storing provider credentials"
        )
    return Fernet(settings().encryption_key.encode())


@dataclass
class Identity:
    user_id: str
    workspace_id: str | None
    token_digest: str


def identity(request: Request, db=Depends(get_db)):
    if len(request.headers.getlist("authorization")) > 1:
        raise HTTPException(400, "Ambiguous authorization")
    header = request.headers.get("authorization", "")
    if header and not header.startswith("Bearer "):
        raise HTTPException(401, "Unsupported authorization scheme")
    raw = (
        header[7:]
        if header.startswith("Bearer ")
        else request.cookies.get("modelaxis_session", "")
    )
    token = db.get(Token, digest(raw))
    if not token or token.revoked or token.expires_at <= now():
        raise HTTPException(401, "Sign in or provide a valid API key")
    if db.get(OperatorBlock, ("user", token.user_id)):
        raise HTTPException(403, "Account suspended")
    if token.workspace_id and request.url.path.startswith("/api/"):
        raise HTTPException(
            403,
            "API keys are inference-only; use a browser session for workspace management",
        )
    if not header and request.method not in ("GET", "HEAD", "OPTIONS"):
        if request.headers.get("origin") != settings().frontend_origin:
            raise HTTPException(403, "Request origin is not allowed")
    return Identity(token.user_id, token.workspace_id, token.digest)


def membership(workspace_id, who, db, admin=False):
    if db.get(OperatorBlock, ("workspace", workspace_id)):
        raise HTTPException(403, "Workspace suspended")
    if who.workspace_id and who.workspace_id != workspace_id:
        raise HTTPException(403, "API key belongs to another workspace")
    member = db.get(Membership, (who.user_id, workspace_id))
    if not member or (admin and member.role not in ("owner", "admin")):
        raise HTTPException(403, "Insufficient workspace permissions")
    return member


def audit(db, workspace_id, who, action):
    db.add(Audit(workspace_id=workspace_id, actor=who.user_id, action=action))


from functools import lru_cache


@lru_cache(maxsize=4)
def redis_client(url):
    from redis import Redis
    from redis.retry import Retry
    from redis.backoff import NoBackoff

    # Share the thread-safe pool. Never replay an ambiguous INCR.
    return Redis.from_url(
        url,
        socket_timeout=2,
        socket_connect_timeout=2,
        max_connections=64,
        retry=Retry(NoBackoff(), 0),
    )


def rate_limit(db, key, limit=None):
    limit = limit or settings().rate_limit
    bucket = f"{key}:{int(time.time() // 60)}"
    if settings().redis_url:
        from redis import RedisError

        try:
            client = redis_client(settings().redis_url)
            count = client.eval(
                "local n=redis.call('INCR',KEYS[1]); if n==1 then redis.call('EXPIRE',KEYS[1],120) end; return n",
                1,
                bucket,
            )
        except RedisError:
            raise HTTPException(503, "Rate limiter unavailable")
    else:
        if db.get_bind().dialect.name == "postgresql":
            from sqlalchemy.dialects.postgresql import insert
        else:
            from sqlalchemy.dialects.sqlite import insert

        stmt = (
            insert(RateBucket)
            .values(key=bucket, count=1)
            .on_conflict_do_update(
                index_elements=["key"], set_={"count": RateBucket.count + 1}
            )
            .returning(RateBucket.count)
        )
        count = db.execute(stmt).scalar_one()
        db.commit()
    if count > limit:
        raise HTTPException(429, "Rate limit exceeded", headers={"Retry-After": "60"})
