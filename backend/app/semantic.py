"""Conservative, opt-in semantic reuse. Embeddings alone never authorize a hit."""

import hashlib
import json
import re
from datetime import timedelta
import httpx
import numpy as np
from sqlalchemy import select
from .config import settings
from .db import now
from .models import SemanticEntry


def eligible(messages, privacy):
    if privacy != "public" or len(messages) != 1 or messages[0]["role"] != "user":
        return False
    text = messages[0]["content"]
    if not re.search(
        r"\b(?!what\b|is\b|the\b|a\b|an\b|are\b|of\b)[a-z]{3,}", text, re.I
    ):
        return False
    # Anchor tokenization is ASCII-only. Never silently discard identifiers,
    # operators or words in other scripts when authorizing reuse.
    if (
        not re.fullmatch(r"[A-Za-z ,.?]{15,1000}", text)
        or len(anchors(text)) < 2
        or not re.search("[a-zA-Z]", text)
    ):
        return False
    if re.search(
        r"\d|[{}<>@`=]|\b(my|mine|our|your|email|token|key|credential|credentials|patient|private|address|phone|login|account|password|secret|today|current|latest|not|never|without|except|no)\b",
        text,
        re.I,
    ):
        return False
    # Named entities and quoted literals require exact identity; bypass rather than guess.
    if re.search(r"\b[A-Z][a-z]+\b", text[1:]) or '"' in text or "'" in text:
        return False
    return True


def fingerprint(model, payload, embedding_model):
    return hashlib.sha256(
        json.dumps(
            [
                model,
                {k: v for k, v in payload.items() if k != "messages"},
                embedding_model,
            ],
            sort_keys=True,
        ).encode()
    ).hexdigest()


async def embed(text):
    url = settings().ollama_url.removesuffix("/v1") + "/api/embed"
    from .providers import _TLS

    async with httpx.AsyncClient(timeout=15, trust_env=False, verify=_TLS) as client:
        response = await client.post(
            url,
            json={
                "model": settings().embedding_model,
                "input": text,
                "truncate": False,
            },
        )
        response.raise_for_status()
        vector = np.asarray(response.json()["embeddings"][0], dtype=float)
    if (
        vector.shape != (384,)
        or not np.isfinite(vector).all()
        or np.linalg.norm(vector) == 0
    ):
        raise ValueError("Invalid embedding dimensions")
    return (vector / np.linalg.norm(vector)).tolist()


def anchors(text):
    # Preserve prepositions, negation, punctuation and internal case.
    # Only an optional polite prefix and first-word capitalization may vary.
    text = re.sub(r"^please\s+", "", text.strip(), flags=re.I)
    words = text.split()
    if words and words[0].lower() in {"explain", "describe", "what", "how", "define"}:
        words[0] = words[0].lower()
    return tuple(words)


def find(db, workspace, principal, key, prompt, vector, threshold=0.97):
    statement = select(SemanticEntry).where(
        SemanticEntry.workspace_id == workspace,
        SemanticEntry.principal == principal,
        SemanticEntry.fingerprint == key,
        SemanticEntry.expires_at > now(),
    )
    if db.bind.dialect.name == "postgresql":
        statement = statement.order_by(
            SemanticEntry.embedding.cosine_distance(vector)
        ).limit(8)
    else:
        statement = statement.limit(500)
    query = anchors(prompt)
    best = None
    for entry in db.scalars(statement):
        candidate = anchors(entry.prompt)
        # Require the same content-bearing concepts, not just a cosine-near sentence.
        if query != candidate:
            continue
        similarity = float(
            np.dot(vector, entry.embedding) / (np.linalg.norm(entry.embedding) or 1)
        )
        if similarity >= threshold and (best is None or similarity > best[0]):
            best = (similarity, entry)
    return best[1] if best else None


def save(db, workspace, principal, key, prompt, vector, response):
    db.add(
        SemanticEntry(
            workspace_id=workspace,
            principal=principal,
            fingerprint=key,
            prompt=prompt,
            embedding=vector,
            response=response,
            expires_at=now() + timedelta(minutes=10),
        )
    )
