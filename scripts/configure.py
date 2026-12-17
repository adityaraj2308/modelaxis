"""Create local configuration without printing secrets or replacing existing files."""

import argparse
import base64
import os
import secrets
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument(
    "--local",
    action="store_true",
    help="Configure native Python + SQLite instead of containers",
)
parser.add_argument(
    "--https", action="store_true", help="Use the local HTTPS Compose overlay"
)
parser.add_argument(
    "--cloud-only", action="store_true", help="Leave the Ollama catalogue empty"
)
args = parser.parse_args()
if args.local and args.https:
    parser.error("--https requires containers")
root = Path(__file__).resolve().parents[1]
target = root / "backend/.env" if args.local else root / ".env"
if target.exists():
    raise SystemExit(f"{target} already exists; review it instead of overwriting it.")
target.write_text(
    "\n".join(
        [
            "DATABASE_URL=sqlite:///./modelaxis.db",
            "REDIS_URL=",
            "RUNTIME_PASSWORD=" + secrets.token_urlsafe(32),
            "POSTGRES_PASSWORD=" + secrets.token_urlsafe(24),
            "GRAFANA_PASSWORD=" + secrets.token_urlsafe(32),
            "ARTIFACT_SIGNING_KEY=" + secrets.token_urlsafe(48),
            "ENCRYPTION_KEY=" + base64.urlsafe_b64encode(os.urandom(32)).decode(),
            "FRONTEND_ORIGIN=https://localhost:20443"
            if args.https
            else "FRONTEND_ORIGIN=http://localhost:3000",
            "COOKIE_SECURE=true" if args.https else "COOKIE_SECURE=false",
            "ENVIRONMENT=production" if args.https else "ENVIRONMENT=development",
            "OLLAMA_URL="
            + ("http://localhost:11434/v1" if args.local else "http://ollama:11434/v1"),
            "OLLAMA_MODELS="
            if args.cloud_only
            else "OLLAMA_MODELS=qwen2.5:0.5b,qwen2.5:3b,gemma3:1b,llama3.2:3b,qwen2.5:1.5b,qwen3:4b-instruct-2507-q4_K_M",
            "OPENAI_MODELS=",
            "RATE_LIMIT=60",
            "",
        ]
    )
)
print(f"Created {target}. Secret values were not printed. Keep this file private.")
