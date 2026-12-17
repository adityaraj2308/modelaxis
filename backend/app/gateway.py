import json
import math
import time
from datetime import timedelta
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, ConfigDict
from . import providers
from .db import get_db, Session, now, uid
from .models import RequestLog, CacheEntry
from .security import identity, membership, rate_limit, digest
from . import intelligence, semantic, ledger
import asyncio
import httpx

router = APIRouter()


class Message(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str = Field(max_length=32000)


class Completion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model: str = Field(max_length=100)
    messages: list[Message] = Field(min_length=1, max_length=100)
    stream: bool = False
    max_tokens: int = Field(default=512, ge=1, le=8192)
    temperature: float = Field(default=0.7, ge=0, le=2)
    fallback_models: list[str] = Field(default_factory=list, max_length=3)
    minimum_quality: float = Field(default=0.7, ge=0, le=1)
    cache: bool = False
    stream_options: dict | None = None
    semantic_cache: bool = False
    preference: Literal["balanced", "quality", "latency", "cost"] | None = None
    privacy: Literal["private", "public"] = "private"
    similarity_threshold: float = Field(default=0.97, ge=0.95, le=1)


def routing_prompt(body):
    users = [m.content for m in body.messages if m.role == "user"]
    if not users or body.messages[-1].role != "user":
        raise ValueError("Automatic routing needs a final user message")
    last = users[-1]
    if len(users) > 1 and len(last.split()) < 6:
        return users[-2][-600:] + "\n" + last
    return last


@router.post("/v1/chat/completions")
async def chat(
    body: Completion, request: Request, who=Depends(identity), db=Depends(get_db)
):
    workspace_id = who.workspace_id or request.headers.get("x-workspace-id")
    if not workspace_id:
        raise HTTPException(400, "Select a workspace using X-Workspace-ID")
    membership(workspace_id, who, db)
    # Separate API keys owned by the same user without storing raw keys.
    principal = who.token_digest[:36] if who.workspace_id else who.user_id
    await asyncio.to_thread(rate_limit, db, "gateway:" + workspace_id)
    if sum(len(m.content) for m in body.messages) > 64000:
        raise HTTPException(413, "Messages exceed the 64,000 character limit")
    idem = request.headers.get("idempotency-key")
    if idem is not None and (
        not idem.strip() or len(request.headers.getlist("idempotency-key")) != 1
    ):
        raise HTTPException(400, "Supply one non-empty Idempotency-Key")
    if idem and len(idem) > 128:
        raise HTTPException(400, "Idempotency-Key is too long")
    request_hash = digest(json.dumps(body.model_dump(), sort_keys=True))
    if idem:
        existing = ledger.lookup(db, workspace_id, principal, idem, request_hash)
        if existing:
            return existing.response
    models = {m.id: m for m in providers.permitted(db)}
    input_bound = sum(len(m.content.encode()) + 32 for m in body.messages) + 64
    chosen = body.model
    explanation = "Explicit model selection"
    exact = None
    guarded = False
    ranked = chosen == "smart"
    smart = ranked or chosen == "local-smart"
    if smart:
        from . import tools_local
        from .models import RoutingPolicy
        from .config import settings

        policy = db.get(RoutingPolicy, workspace_id)
        prefs = policy.preferences if policy else {}
        minimum = max(0.7, body.minimum_quality, prefs.get("minimum_quality", 0.7))
        if (
            body.fallback_models
            or body.semantic_cache
            or body.cache
            or body.temperature
            or body.messages[-1].role != "user"
        ):
            raise HTTPException(
                422,
                "Local Smart requires a final user turn, temperature zero, no cache and no manual fallback",
            )
        exact = tools_local.solve([m.model_dump() for m in body.messages])
        if exact is not None:
            if len(exact.encode()) > body.max_tokens:
                raise HTTPException(
                    422, "Increase the output limit for the exact result"
                )
            chosen = tools_local.EXACT
            models[chosen] = providers.Model(chosen, "modelaxis", "exact")
            explanation = "Deterministic local tool. No model call."
        else:
            extra = len(tools_local.SYSTEM.encode())
            if ranked and not settings().quality_version:
                from .instructions import instruction

                msgs = [m.model_dump() for m in body.messages]
                extra = max(extra, len(instruction(msgs, "").encode()))
            input_bound += extra + 32
            if ranked and settings().quality_version:
                from .policy_store import select_policy

                if minimum > 0.7 or prefs.get("minimum_reliability", 0) > 0:
                    raise HTTPException(
                        422, "The approved policy does not support stricter guarantees."
                    )
                ranking = await select_policy(
                    db, workspace_id, models, body, prefs, input_bound + body.max_tokens
                )
                chosen = ranking["order"][0]
                explanation = json.dumps(ranking)
            elif ranked:
                guarded = True
                from .guarded import choose

                if minimum > 0.7 or prefs.get("minimum_reliability", 0) > 0:
                    raise HTTPException(
                        422, "Smart lacks qualification for stricter requirements"
                    )
                ranking = await choose(
                    db, workspace_id, models, body, prefs, input_bound + body.max_tokens
                )
                chosen = ranking["order"][0]
                explanation = json.dumps(ranking)
            else:
                chosen = tools_local.MODEL
                if not minimum <= settings().local_qualification <= 1:
                    raise HTTPException(
                        422,
                        "Local model has not met the required qualification. Select an explicit model.",
                    )
                if (
                    prefs.get("minimum_reliability", 0) > 0
                    or prefs.get("max_latency_ms", 120000) < 120000
                ):
                    raise HTTPException(
                        422, "Use trained Auto for latency or reliability constraints"
                    )
                if input_bound + body.max_tokens > 2048:
                    raise HTTPException(422, "Request exceeds Local Smart context")
                explanation = "Local instruction model. Historical qualification is not an answer guarantee."
    verified = chosen == "verified"
    if verified:
        from . import consensus

        if (
            body.stream
            or body.cache
            or body.semantic_cache
            or body.fallback_models
            or body.temperature != 0
            or body.minimum_quality != 0.7
            or body.max_tokens > 128
            or len(body.messages) != 1
            or body.messages[0].role != "user"
            or input_bound > 1500
        ):
            raise HTTPException(
                422,
                "Verified requires one short user message, temperature 0, max_tokens <=128, floor 0.7 and no stream, cache or fallbacks",
            )
        if any(
            n not in models
            or not models[n].local
            or models[n].input_micros
            or models[n].output_micros
            for n in consensus.POOL
        ):
            raise HTTPException(
                422, "Verified requires all four unpriced local candidates"
            )
        chosen = consensus.POOL[0]
    adaptive = chosen in ("adaptive", "adaptive-consensus")
    agreement = False
    if adaptive:
        from . import mixed, consensus
        from .models import RoutingPolicy

        prefs = db.get(RoutingPolicy, workspace_id)
        prefs = prefs.preferences if prefs else {}
        floor = max(0.7, body.minimum_quality, prefs.get("minimum_quality", 0.7))
        if (
            body.cache
            or body.semantic_cache
            or body.fallback_models
            or body.temperature != 0
            or input_bound + body.max_tokens > 2048
        ):
            raise HTTPException(
                422,
                "Adaptive requires temperature 0, no cache or manual fallback, and at most 2048 estimated context tokens",
            )
        if (
            prefs.get("minimum_reliability", 0) > 0
            or prefs.get("max_latency_ms", 120000) < 120000
        ):
            raise HTTPException(
                422, "Use trained Auto for latency or reliability constraints"
            )
        available = [
            n
            for n in (mixed.FAST, mixed.STRONG)
            if n in models
            and models[n].local
            and not models[n].input_micros
            and not models[n].output_micros
        ]
        try:
            decision = mixed.plan(
                [m.model_dump() for m in body.messages],
                floor,
                available,
                body.stream,
                prefs.get("policy", "balanced"),
            )
        except ValueError as e:
            raise HTTPException(422, str(e))
        order = decision["order"]
        if (
            not order
            and chosen == "adaptive-consensus"
            and len(available) == 2
            and floor == 0.7
            and not body.stream
        ):
            order = available
            agreement = True
        if not order:
            raise HTTPException(
                422,
                "No eligible adaptive candidate. Use an explicit model or nonstreaming agreement.",
            )
        chosen = order[0]
        explanation = json.dumps(decision)
    if chosen == "auto":
        try:
            chosen, details = await asyncio.to_thread(
                intelligence.route,
                db,
                workspace_id,
                routing_prompt(body),
                body.minimum_quality,
                models,
                input_bound,
                body.max_tokens,
            )
            explanation = json.dumps(details)
        except ValueError as exc:
            raise HTTPException(422, str(exc))
        if body.fallback_models:
            raise HTTPException(
                422, "Auto routing does not allow unvalidated quality fallback models"
            )
    names = (
        list(consensus.POOL)
        if verified
        else list(dict.fromkeys([chosen] + body.fallback_models))
    )
    if ranked and exact is None:
        names = ranking["order"]
    if adaptive:
        names = order
    if any(name not in models for name in names):
        raise HTTPException(404, "Model is not in this deployment's catalogue")
    connections = {
        name: ("local-tool", "")
        if exact is not None
        else providers.connection(models[name], workspace_id, db)
        for name in names
    }
    payload = {
        "messages": [m.model_dump() for m in body.messages],
        "max_tokens": body.max_tokens,
        "temperature": body.temperature,
        "stream": False,
    }
    if smart and exact is None:
        payload["messages"].insert(0, {"role": "system", "content": tools_local.SYSTEM})

    def attempt_payload(name):
        outgoing = {**payload, "model": models[name].name}
        if guarded:
            from .instructions import instruction

            msgs = payload["messages"][1:]
            outgoing["messages"] = [
                {"role": "system", "content": instruction(msgs, name)},
                *msgs,
            ]
        return outgoing

    # Invalidate cached content when endpoints or credentials rotate.
    namespace = digest(json.dumps([chosen, connections[chosen], models[chosen].name]))
    key = digest(
        json.dumps([workspace_id, principal, namespace, payload], sort_keys=True)
    )
    use_cache = (
        not idem
        and body.cache
        and body.temperature == 0
        and not body.stream
        and len(names) == 1
    )
    if use_cache:
        cached = db.get(CacheEntry, key)
        if cached and cached.expires_at > now():
            db.add(
                RequestLog(
                    workspace_id=workspace_id,
                    model=chosen,
                    status="success",
                    cached=True,
                    explanation="Workspace-isolated exact cache hit",
                )
            )
            db.commit()
            return {
                **cached.response,
                "id": "chatcmpl-" + uid(),
                "modelaxis": {"cache_hit": True, "cost_micros": 0},
            }
    # UTF-8 bytes are a deliberately conservative input token upper bound.
    reserve = math.ceil(
        max(
            input_bound * models[n].input_micros
            + body.max_tokens * models[n].output_micros
            for n in names
        )
    )
    semantic_vector = None
    semantic_key = semantic.fingerprint(
        namespace, payload, semantic.settings().embedding_model
    )
    cache_note = "bypass"
    if (
        not idem
        and body.semantic_cache
        and not body.stream
        and body.temperature == 0
        and len(names) == 1
        and semantic.eligible(payload["messages"], body.privacy)
    ):
        try:
            db.commit()  # Return connection before the network wait.
            semantic_vector = await semantic.embed(body.messages[0].content)
            hit = await asyncio.to_thread(
                semantic.find,
                db,
                workspace_id,
                principal,
                semantic_key,
                body.messages[0].content,
                semantic_vector,
                body.similarity_threshold,
            )
            cache_note = "semantic_miss"
            if hit:
                db.add(
                    RequestLog(
                        workspace_id=workspace_id,
                        model=chosen,
                        status="success",
                        cached=True,
                        explanation="semantic_hit: principal, model, configuration and content-anchor match",
                    )
                )
                db.commit()
                return {
                    **hit.response,
                    "id": "chatcmpl-" + uid(),
                    "modelaxis": {
                        "cache_hit": True,
                        "cache_type": "semantic",
                        "cost_micros": 0,
                    },
                }
        except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError):
            cache_note = "embedding_unavailable_bypass"
    idem = idem or uid()
    reservation = await asyncio.to_thread(
        ledger.reserve, db, workspace_id, principal, idem, request_hash, reserve
    )
    if reservation.state == "completed":
        return reservation.response
    started = time.perf_counter()
    request_id = reservation.id
    finalized = False

    def finalize(name, status, usage=None, response=None):
        nonlocal finalized
        if finalized:
            return
        finalized = True
        usage = usage or {}
        # Treat malformed upstream counters as missing. A negative or
        # noninteger count must never reduce the workspace ledger.
        estimated = not isinstance(usage, dict) or not all(
            type(usage.get(k)) is int and 0 <= usage[k] <= 2**31 - 1
            for k in ("prompt_tokens", "completion_tokens")
        )
        if estimated:
            usage = {}
        inp = int(usage.get("prompt_tokens", input_bound if status != "failed" else 0))
        out = int(
            usage.get("completion_tokens", body.max_tokens if status != "failed" else 0)
        )
        cost = math.ceil(
            inp * models[name].input_micros + out * models[name].output_micros
        )
        with Session() as tx:
            if not ledger.settle(
                tx,
                request_id,
                cost,
                response,
                "uncertain" if status == "uncertain" else "completed",
            ):
                tx.rollback()
                return
            tx.add(
                RequestLog(
                    id=request_id,
                    workspace_id=workspace_id,
                    model=name,
                    status=status,
                    input_tokens=inp,
                    output_tokens=out,
                    cost_micros=cost,
                    latency_ms=int((time.perf_counter() - started) * 1000),
                    estimated=estimated,
                    explanation=explanation + " | cache=" + cache_note,
                )
            )
            if use_cache and response and status == "success":
                if tx.get_bind().dialect.name == "postgresql":
                    from sqlalchemy.dialects.postgresql import insert
                else:
                    from sqlalchemy.dialects.sqlite import insert
                # Concurrent cold misses must not roll back a completed charge.
                entry = insert(CacheEntry).values(
                    key=key,
                    workspace_id=workspace_id,
                    response=response,
                    expires_at=now() + timedelta(minutes=10),
                )
                tx.execute(
                    entry.on_conflict_do_update(
                        index_elements=[CacheEntry.key],
                        set_={
                            "response": entry.excluded.response,
                            "expires_at": entry.excluded.expires_at,
                        },
                        where=CacheEntry.expires_at <= now(),
                    )
                )
            if semantic_vector is not None and response and status == "success":
                semantic.save(
                    tx,
                    workspace_id,
                    principal,
                    semantic_key,
                    body.messages[0].content,
                    semantic_vector,
                    response,
                )
            tx.commit()

    if exact is not None:
        usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
        shared = {
            "id": "chatcmpl-" + request_id,
            "created": int(time.time()),
            "model": chosen,
        }
        response = {
            **shared,
            "object": "chat.completion",
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": exact},
                    "finish_reason": "stop",
                }
            ],
            "usage": usage,
            "modelaxis": {
                "request_id": request_id,
                "explanation": explanation,
                "attempts": [],
                "cache_hit": False,
            },
        }
        finalize(chosen, "success", usage, None if body.stream else response)
        if not body.stream:
            return response
        chunk = {
            **shared,
            "object": "chat.completion.chunk",
            "choices": [
                {
                    "index": 0,
                    "delta": {"role": "assistant", "content": exact},
                    "finish_reason": "stop",
                }
            ],
            "usage": usage,
        }
        return StreamingResponse(
            iter(["data: " + json.dumps(chunk) + "\n\n", "data: [DONE]\n\n"]),
            media_type="text/event-stream",
            headers={"X-Request-ID": request_id, "Cache-Control": "no-cache"},
        )
    if verified or (adaptive and not body.stream):
        totals = {"prompt_tokens": 0, "completion_tokens": 0}
        attempts = []
        outputs = {}
        answers = []
        try:
            for name in names:
                attempts.append(name)
                explanation = json.dumps(
                    {
                        "attempts": attempts,
                        "policy": decision if adaptive else "verified",
                    }
                )
                try:
                    result = await providers.complete(
                        *connections[name], {**payload, "model": models[name].name}
                    )
                except providers.ProviderError as exc:
                    if exc.uncertain:
                        finalize(name, "uncertain", totals)
                        raise HTTPException(
                            502, "Local outcome uncertain. Retry suppressed."
                        )
                    continue
                usage = result.get("usage") or {}
                for key in totals:
                    value = usage.get(key) if isinstance(usage, dict) else None
                    if type(value) != int or not 0 <= value <= 2**28:
                        finalize(name, "uncertain")
                        raise HTTPException(502, "Local usage missing")
                    totals[key] += value
                try:
                    answer = result["choices"][0]["message"]["content"]
                    if (
                        not isinstance(answer, str)
                        or result["choices"][0].get("finish_reason") != "stop"
                    ):
                        continue
                except (KeyError, IndexError, TypeError):
                    continue
                outputs[name] = result
                answers.append((name, answer))
                if adaptive:
                    if not mixed.valid(
                        body.messages[-1].content, answer, decision["contract"]
                    ):
                        answers.pop()
                        continue
                    if agreement:
                        selected, reason = consensus.decide("", answers)
                    else:
                        selected = name
                        reason = {
                            "text": "Predicted quality met floor",
                            "json": "Parsed structured output, contents unverified",
                            "arithmetic": "Exact arithmetic check",
                        }[decision["contract"]]
                else:
                    selected, reason = consensus.decide(
                        body.messages[0].content, answers
                    )
                if selected:
                    explanation = json.dumps(
                        {
                            "attempts": attempts,
                            "reason": reason,
                            "decision": decision if adaptive else None,
                        }
                    )
                    response = {
                        **outputs[selected],
                        "model": selected,
                        "usage": {**totals, "total_tokens": sum(totals.values())},
                        "modelaxis": {
                            "request_id": request_id,
                            "attempts": attempts,
                            "decision": decision if adaptive else None,
                            "explanation": reason,
                            "cache_hit": False,
                        },
                    }
                    finalize(selected, "success", totals, response)
                    return response
            finalize(chosen, "abstained", totals)
            raise HTTPException(
                422,
                "No validated answer. Candidates failed the requested checks.",
            )
        finally:
            if not finalized:
                finalize(chosen, "cancelled", totals)

    def explain_attempt(name):
        nonlocal explanation
        if ranked and exact is None and name != chosen:
            explanation = json.dumps(
                {
                    **ranking,
                    "selected": name,
                    "fallback_from": chosen,
                    "rationale": "Earlier provider failed before output. Used eligible fallback.",
                }
            )

    if not body.stream:
        try:
            for name in names:
                explain_attempt(name)
                try:
                    response = await providers.complete(
                        *connections[name], attempt_payload(name)
                    )
                    response["model"] = name
                    response = {
                        **response,
                        "modelaxis": {
                            "request_id": request_id,
                            "explanation": explanation,
                            "cache_hit": False,
                        },
                    }
                    finalize(name, "success", response.get("usage"), response)
                    return response
                except providers.ProviderError as exc:
                    if exc.uncertain:
                        finalize(name, "uncertain")
                        raise HTTPException(
                            502,
                            "Provider outcome uncertain; conservative spend recorded and retry suppressed",
                        )
                    continue
            finalize(names[-1], "failed")
            raise HTTPException(
                502, "All selected providers failed; check provider availability"
            )
        finally:
            if not finalized:
                finalize(chosen, "cancelled")

    async def events():
        active = chosen
        usage = None
        emitted = False
        try:
            for name in names:
                active = name
                explain_attempt(name)
                try:
                    done = False
                    async for raw in providers.stream(
                        *connections[name], attempt_payload(name)
                    ):
                        if raw == "[DONE]":
                            done = True
                            break
                        chunk = json.loads(raw)
                        if done or not isinstance(chunk, dict) or chunk.get("error"):
                            raise providers.ProviderError(
                                "Provider stream error", uncertain=True
                            )
                        chunk.pop("modelaxis", None)
                        chunk["model"] = name
                        if ranked and not emitted:
                            chunk["modelaxis"] = {
                                "explanation": explanation,
                                "request_id": request_id,
                            }
                        if chunk.get("usage"):
                            usage = chunk["usage"]
                        emitted = True
                        yield "data: " + json.dumps(chunk) + "\n\n"
                    if not done:
                        raise providers.ProviderError(
                            "Provider stream ended early", uncertain=True
                        )
                    finalize(name, "success", usage)
                    yield "data: [DONE]\n\n"
                    return
                except (providers.ProviderError, ValueError) as exc:
                    if not emitted and (isinstance(exc, ValueError) or exc.uncertain):
                        finalize(active, "uncertain")
                        yield 'data: {"error":{"message":"Upstream outcome unknown. Automatic fallback suppressed.","type":"provider_error"}}\n\n'
                        return
                    if emitted:
                        break  # Never splice a second model into an existing answer.
            finalize(active, "partial" if emitted else "failed", usage)
            yield 'data: {"error":{"message":"Provider stream interrupted","type":"provider_error"}}\n\n'
        finally:
            if not finalized:
                finalize(active, "cancelled", usage)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "X-Request-ID": request_id,
        },
    )
