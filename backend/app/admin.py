"""Operator-only CLI. Public registration never grants platform administration."""

import argparse
from sqlalchemy import select
from .db import Session
from .models import User, OperatorBlock, OperatorEvent, Token
from sqlalchemy import update

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("email")
    parser.add_argument("--revoke", action="store_true")
    parser.add_argument(
        "--enroll",
        action="store_true",
        help="Read a 32-character Base32 authenticator secret from private stdin",
    )
    args = parser.parse_args()
    if args.enroll and args.revoke:
        parser.error("Choose one operation")
    with Session() as db:
        user = db.scalar(select(User).where(User.email == args.email.strip().lower()))
        if not user:
            raise SystemExit(
                "Register the account first, then grant access through this operator CLI."
            )
        from .models import OperatorFactor
        from .config import settings
        from .security import cipher
        from .factor import decode
        import getpass, sys

        factor = db.get(OperatorFactor, user.id)
        if args.revoke and factor:
            db.delete(factor)
        elif args.enroll:
            raw = (
                getpass.getpass("Authenticator secret: ")
                if sys.stdin.isatty()
                else sys.stdin.readline()
            )
            try:
                secret = decode(raw)
            except ValueError:
                raise SystemExit("Use 32 Base32 characters") from None
            factor = factor or OperatorFactor(user_id=user.id)
            factor.encrypted = cipher().encrypt(secret).decode()
            factor.last_step = -1
            factor.session_digest = ""
            db.add(factor)
        elif not args.revoke and not factor and settings().environment == "production":
            raise SystemExit("Production requires --enroll for first grant")
        if not args.revoke and db.get(OperatorBlock, ("user", user.id)):
            raise SystemExit("Restore the account before granting access")
        db.add(
            OperatorEvent(
                actor="operator-cli",
                action="revoke-role" if args.revoke else "grant-role",
                kind="user",
                target=user.id,
            )
        )
        db.execute(update(Token).where(Token.user_id == user.id).values(revoked=True))
        user.is_admin = not args.revoke
        db.commit()
        print("Platform administrator access updated.")
