# Contributing

Use Python 3.11 and Node 24. Install the constrained backend test extras and run python -m pytest from backend. Use disposable databases only. Test fixtures replace tables and may flush a configured test Redis. Run npm ci, npm run typecheck, npm test and npm run build in frontend. Add a regression test for changes to admission, authorization and settlement. Keep frozen experiments immutable, report negative results, remove local credentials and describe migration rollback in review.
