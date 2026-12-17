"""Isolated browser-test server. The fixture is never mounted by app.main."""

import os
import sys
import tempfile
import json
import asyncio
from pathlib import Path

os.environ["DATABASE_URL"] = (
    "sqlite:///"
    + (Path(tempfile.mkdtemp(prefix="modelaxis-e2e-")) / "test.db").as_posix()
)
os.environ["OLLAMA_MODELS"] = "fixture-a,fixture-b"
os.environ["OLLAMA_URL"] = "http://127.0.0.1:8401/fixture/v1"
os.environ["OPENAI_MODELS"] = ""
os.environ["FRONTEND_ORIGIN"] = "http://localhost:3401"
os.environ["REDIS_URL"] = ""
os.environ["RATE_LIMIT"] = "500"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.main import app
from app.db import engine, Base
from fastapi import Request
from fastapi.responses import StreamingResponse
import uvicorn

Base.metadata.create_all(engine)


@app.post("/fixture/v1/chat/completions")
async def fixture(request: Request):
    body = await request.json()

    async def events():
        for content in ["Browser test fixture. ", "This is not a real model response."]:
            yield (
                "data: "
                + json.dumps(
                    {
                        "id": "chatcmpl-fixture",
                        "object": "chat.completion.chunk",
                        "created": 1,
                        "model": body["model"],
                        "choices": [
                            {
                                "index": 0,
                                "delta": {"content": content},
                                "finish_reason": None,
                            }
                        ],
                    }
                )
                + "\n\n"
            )
            await asyncio.sleep(0.03)
        yield 'data: {"choices":[],"usage":{"prompt_tokens":8,"completion_tokens":12,"total_tokens":20}}\n\n'
        yield "data: [DONE]\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8401)
