import base64
import hashlib
import hmac
import json
import secrets
import smtplib
import time
from datetime import timedelta
from email.message import EmailMessage
from urllib.parse import urlencode
import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy import select, update
from .config import settings
from .db import get_db, now
from .models import User, Token, ActionToken, Membership, Workspace, BillingEvent
from .security import identity, membership, audit, digest, hasher, issue, rate_limit

from .models import Subscription
from .subscriptions import apply_event, public_state

router = APIRouter()


@router.get("/api/auth/options")
def auth_options():
    s = settings()
    return {
        "google": bool(s.google_client_id and s.google_client_secret),
        "recovery": bool(s.smtp_host and s.smtp_from),
    }


def origin(request):
    if request.headers.get("origin") not in (None, settings().frontend_origin):
        raise HTTPException(403, "Request origin is not allowed")


def send_mail(email, subject, link):
    s = settings()
    if not s.smtp_host or not s.smtp_from:
        raise HTTPException(503, "Email delivery is not configured")
    message = EmailMessage()
    message["From"] = s.smtp_from
    message["To"] = email
    message["Subject"] = subject
    message.set_content(
        f"{subject}\n\n{link}\n\nIf you did not request this, ignore this message."
    )
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10) as smtp:
            smtp.starttls()
            if s.smtp_user:
                smtp.login(s.smtp_user, s.smtp_password)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException):
        raise HTTPException(503, "Email delivery unavailable")


class EmailInput(BaseModel):
    email: str = Field(min_length=5, max_length=254)

    @field_validator("email")
    @classmethod
    def valid_email(cls, value):
        import re

        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email address")
        return value.lower()


@router.post("/api/auth/recovery")
def recovery(body: EmailInput, request: Request, db=Depends(get_db)):
    origin(request)
    rate_limit(db, "recovery:" + request.client.host, 5)
    if not settings().smtp_host:
        raise HTTPException(503, "Email delivery is not configured")
    email = body.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user:
        raw = secrets.token_urlsafe(32)
        db.add(
            ActionToken(
                digest=digest(raw),
                kind="reset",
                email=email,
                expires_at=now() + timedelta(minutes=20),
            )
        )
        send_mail(
            email,
            "Reset your ModelAxis password",
            settings().frontend_origin + "/account/reset#token=" + raw,
        )
        db.commit()
    return {"message": "If the account exists, a recovery link has been sent"}


class ResetInput(BaseModel):
    token: str = Field(min_length=20, max_length=128)
    password: str = Field(min_length=12, max_length=128)


@router.post("/api/auth/reset")
def reset(body: ResetInput, request: Request, db=Depends(get_db)):
    origin(request)
    rate_limit(db, "reset:" + request.client.host, 10)
    row = db.get(ActionToken, digest(body.token))
    if not row or row.kind != "reset" or row.used or row.expires_at < now():
        raise HTTPException(400, "Recovery link expired or invalid")
    changed = db.execute(
        update(ActionToken)
        .where(ActionToken.digest == row.digest, ActionToken.used == False)
        .values(used=True)
    )
    if changed.rowcount != 1:
        raise HTTPException(400, "Recovery link already used")
    user = db.scalar(select(User).where(User.email == row.email))
    user.password = hasher.hash(body.password)
    db.execute(update(Token).where(Token.user_id == user.id).values(revoked=True))
    db.commit()
    return {"message": "Password changed; all sessions and API keys revoked"}


class InviteInput(EmailInput):
    role: str = Field(default="member", pattern="^(member|admin)$")


@router.post("/api/workspaces/{workspace_id}/invitations", status_code=201)
def invite(
    workspace_id: str, body: InviteInput, who=Depends(identity), db=Depends(get_db)
):
    member = membership(workspace_id, who, db, admin=True)
    if body.role == "admin" and member.role != "owner":
        raise HTTPException(403, "Only owners can invite admins")
    raw = secrets.token_urlsafe(32)
    email = body.email.strip().lower()
    db.add(
        ActionToken(
            digest=digest(raw),
            kind="invite",
            email=email,
            workspace_id=workspace_id,
            role=body.role,
            expires_at=now() + timedelta(days=2),
        )
    )
    send_mail(
        email,
        "Join a ModelAxis workspace",
        settings().frontend_origin + "/account/invitation#token=" + raw,
    )
    audit(db, workspace_id, who, "invitation.sent")
    db.commit()
    return {"sent": True}


class AcceptInput(BaseModel):
    token: str = Field(min_length=20, max_length=128)


@router.post("/api/invitations/accept")
def accept(body: AcceptInput, who=Depends(identity), db=Depends(get_db)):
    row = db.get(ActionToken, digest(body.token))
    user = db.get(User, who.user_id)
    if (
        not row
        or row.kind != "invite"
        or row.used
        or row.expires_at < now()
        or row.email != user.email
    ):
        raise HTTPException(400, "Invitation is invalid for this account")
    changed = db.execute(
        update(ActionToken)
        .where(ActionToken.digest == row.digest, ActionToken.used == False)
        .values(used=True)
    )
    if changed.rowcount != 1:
        raise HTTPException(409, "Invitation already accepted")
    if not db.get(Membership, (who.user_id, row.workspace_id)):
        db.add(
            Membership(
                user_id=who.user_id, workspace_id=row.workspace_id, role=row.role
            )
        )
    audit(db, row.workspace_id, who, "invitation.accepted")
    db.commit()
    return {"workspace_id": row.workspace_id}


@router.get("/api/auth/google")
def google_start(db=Depends(get_db)):
    s = settings()
    if not s.google_client_id or not s.google_client_secret:
        raise HTTPException(503, "Google OAuth is not configured")
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    db.add(
        ActionToken(
            digest=digest(state),
            kind="oauth",
            email=verifier,
            expires_at=now() + timedelta(minutes=10),
        )
    )
    db.commit()
    params = {
        "client_id": s.google_client_id,
        "redirect_uri": s.google_redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "nonce": state,
        "code_challenge": base64.urlsafe_b64encode(
            hashlib.sha256(verifier.encode()).digest()
        )
        .decode()
        .rstrip("="),
        "code_challenge_method": "S256",
    }
    response = RedirectResponse(
        "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params)
    )
    response.set_cookie(
        "modelaxis_oauth",
        state,
        httponly=True,
        secure=s.cookie_secure,
        samesite="lax",
        max_age=600,
    )
    return response


@router.get("/api/auth/google/callback")
async def google_callback(request: Request, code: str, state: str, db=Depends(get_db)):
    s = settings()
    row = db.get(ActionToken, digest(state))
    if (
        not row
        or row.kind != "oauth"
        or row.used
        or row.expires_at < now()
        or not hmac.compare_digest(request.cookies.get("modelaxis_oauth", ""), state)
    ):
        raise HTTPException(400, "Invalid OAuth state")
    if (
        db.execute(
            update(ActionToken)
            .where(ActionToken.digest == row.digest, ActionToken.used == False)
            .values(used=True)
        ).rowcount
        != 1
    ):
        raise HTTPException(400, "OAuth state already used")
    db.commit()
    async with httpx.AsyncClient(timeout=10, trust_env=False) as client:
        token = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": s.google_client_id,
                "client_secret": s.google_client_secret,
                "redirect_uri": s.google_redirect_uri,
                "grant_type": "authorization_code",
                "code_verifier": row.email,
            },
        )
        if not token.is_success:
            raise HTTPException(400, "Google token exchange failed")
        verified = await client.get(
            "https://oauth2.googleapis.com/tokeninfo",
            params={"id_token": token.json().get("id_token", "")},
        )
        claims = verified.json()
    if (
        not verified.is_success
        or claims.get("aud") != s.google_client_id
        or claims.get("iss")
        not in ("accounts.google.com", "https://accounts.google.com")
        or claims.get("nonce") != state
        or str(claims.get("email_verified")).lower() != "true"
        or int(claims.get("exp", 0)) < time.time()
    ):
        raise HTTPException(400, "Invalid Google identity")
    email = claims["email"].lower()
    user = db.scalar(select(User).where(User.email == email))
    if not user:
        user = User(email=email, password=hasher.hash(secrets.token_urlsafe(48)))
        w = Workspace(name="My workspace")
        db.add_all([user, w])
        db.flush()
        db.add(Membership(user_id=user.id, workspace_id=w.id, role="owner"))
    raw, _ = issue(db, user.id)
    db.commit()
    response = RedirectResponse(s.frontend_origin + "/workspace")
    response.set_cookie(
        "modelaxis_session",
        raw,
        httponly=True,
        secure=s.cookie_secure,
        samesite="lax",
        max_age=604800,
    )
    response.delete_cookie("modelaxis_oauth")
    return response


@router.get("/api/workspaces/{workspace_id}/billing")
def billing(workspace_id: str, who=Depends(identity), db=Depends(get_db)):
    membership(workspace_id, who, db, admin=True)
    return {
        "mode": "test",
        "subscription": public_state(db.get(Subscription, workspace_id)),
        "configured": settings().stripe_secret_key.startswith("sk_test_")
        and bool(settings().stripe_price_id),
        "events": list(
            db.scalars(
                select(BillingEvent)
                .where(BillingEvent.workspace_id == workspace_id)
                .order_by(BillingEvent.created_at.desc())
                .limit(50)
            )
        ),
    }


@router.post("/api/workspaces/{workspace_id}/billing/checkout")
async def checkout(workspace_id: str, who=Depends(identity), db=Depends(get_db)):
    membership(workspace_id, who, db, admin=True)
    s = settings()
    if not s.stripe_secret_key.startswith("sk_test_") or not s.stripe_price_id:
        raise HTTPException(503, "Stripe test-mode configuration is required")
    existing = db.get(Subscription, workspace_id)
    if existing and existing.status in ("active", "trialing", "pending_confirmation"):
        raise HTTPException(
            409, "Use the customer portal to manage the existing subscription"
        )
    async with httpx.AsyncClient(timeout=15, trust_env=False) as client:
        response = await client.post(
            "https://api.stripe.com/v1/checkout/sessions",
            auth=(s.stripe_secret_key, ""),
            data={
                "mode": "subscription",
                "line_items[0][price]": s.stripe_price_id,
                "line_items[0][quantity]": "1",
                "client_reference_id": workspace_id,
                "metadata[workspace_id]": workspace_id,
                "subscription_data[metadata][workspace_id]": workspace_id,
                "success_url": s.frontend_origin
                + "/workspace/subscription?checkout=complete",
                "cancel_url": s.frontend_origin
                + "/workspace/subscription?checkout=cancelled",
            },
        )
    if not response.is_success or response.json().get("livemode") is not False:
        raise HTTPException(502, "Test checkout creation failed")
    audit(db, workspace_id, who, "billing.test_checkout.created")
    db.commit()
    return {"url": response.json()["url"]}


@router.post("/api/billing/webhook")
async def webhook(request: Request, db=Depends(get_db)):
    secret = settings().stripe_webhook_secret
    if not secret:
        raise HTTPException(503, "Webhook is not configured")
    raw = await request.body()
    pairs = [
        p.split("=", 1)
        for p in request.headers.get("stripe-signature", "").split(",")
        if "=" in p
    ]
    fields = {k: v for k, v in pairs}
    try:
        timestamp = int(fields.get("t", "0"))
    except ValueError:
        raise HTTPException(400, "Invalid signature")
    expected = hmac.new(
        secret.encode(), str(timestamp).encode() + b"." + raw, hashlib.sha256
    ).hexdigest()
    if abs(time.time() - timestamp) > 300 or not any(
        k == "v1" and hmac.compare_digest(v, expected) for k, v in pairs
    ):
        raise HTTPException(400, "Invalid signature")
    try:
        event = json.loads(raw)
        if not isinstance(event, dict) or not all(
            k in event for k in ("id", "type", "data")
        ):
            raise ValueError()
        obj = event["data"]["object"]
        if not isinstance(obj, dict):
            raise ValueError()
    except (ValueError, KeyError, TypeError):
        raise HTTPException(400, "Malformed webhook event")
    if event.get("livemode") is not False:
        raise HTTPException(400, "Live financial events are not accepted")
    if db.get(BillingEvent, event["id"]):
        return {"received": True, "duplicate": True}
    obj = event["data"]["object"]
    workspace = obj.get("metadata", {}).get("workspace_id") or obj.get(
        "client_reference_id"
    )
    if not workspace and obj.get("customer"):
        subscription = db.scalar(
            select(Subscription).where(Subscription.customer_id == obj["customer"])
        )
        workspace = subscription.workspace_id if subscription else None
    if workspace and db.get(Workspace, workspace):
        apply_event(db, workspace, event)
        db.add(
            BillingEvent(
                id=event["id"],
                workspace_id=workspace,
                event_type=event["type"],
                amount=obj.get("amount_total", obj.get("amount_paid", 0)),
                currency=obj.get("currency", "usd"),
            )
        )
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if db.get(BillingEvent, event["id"]):
                return {"received": True, "duplicate": True}
            raise
    return {"received": True}


@router.post("/api/workspaces/{workspace_id}/billing/portal")
async def portal(workspace_id: str, who=Depends(identity), db=Depends(get_db)):
    membership(workspace_id, who, db, admin=True)
    s = settings()
    if not s.stripe_secret_key.startswith("sk_test_"):
        raise HTTPException(503, "Stripe test-mode configuration is required")
    row = db.get(Subscription, workspace_id)
    if not row or not row.customer_id:
        raise HTTPException(
            409, "No verified Stripe customer exists for this workspace"
        )
    async with httpx.AsyncClient(timeout=15, trust_env=False) as client:
        response = await client.post(
            "https://api.stripe.com/v1/billing_portal/sessions",
            auth=(s.stripe_secret_key, ""),
            data={
                "customer": row.customer_id,
                "return_url": s.frontend_origin + "/workspace/subscription",
            },
        )
    if not response.is_success or response.json().get("livemode") is not False:
        raise HTTPException(502, "Test customer portal unavailable")
    url = response.json().get("url", "")
    from urllib.parse import urlsplit

    if (
        urlsplit(url).scheme != "https"
        or urlsplit(url).hostname != "billing.stripe.com"
    ):
        raise HTTPException(502, "Invalid customer portal response")
    audit(db, workspace_id, who, "billing.test_portal.opened")
    db.commit()
    return {"url": url}
