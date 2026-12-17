set -eu
export TEST_DATABASE_URL="${DATABASE_URL%/*}/mxtest"
export ENVIRONMENT=development COOKIE_SECURE=false FRONTEND_ORIGIN=http://localhost:3000
unset TEST_REDIS_URL
python -m pip install -q -c requirements.lock pytest pytest-asyncio
python -m pytest -q
