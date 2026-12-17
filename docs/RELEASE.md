# ModelAxis release

Every model. One axis.

The current experiment is under benchmarks/final. Historical folders and numbered reports are retained to reproduce earlier studies. For the complete evaluation, extract ModelAxis-Benchmark-Evidence.zip beside this source so that ../proof/results.json exists. Use Python 3.11 and Node 22 or 24.

~~~powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -c backend/requirements.lock -e "./backend[test]" psutil
python benchmarks/score_final.py
python scripts/configure.py
docker compose --profile local-models up -d --build
docker compose exec ollama ollama pull qwen2.5:0.5b
docker compose exec ollama ollama pull all-minilm
~~~

Open http://localhost:3000 and register a local workspace. Start with an explicit model. Configure all four matching model IDs in OLLAMA_MODELS and pull them before using proof/dataset.json in Intelligence Studio. Training and activation require a worker. Inspect candidates before enabling Auto. See the accompanying release guide for native verification, experiment isolation and the Docker access limitation.
