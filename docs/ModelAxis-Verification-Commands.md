# Private lab verification

Use PowerShell 7.4+, a short path and Quick Start. Never attach disposable scripts to real users or an existing database. Extract inner ZIPs into sibling folders. Check SHA256SUMS.txt inside each ZIP and the outer ModelAxis-SHA256SUMS.txt against the corresponding files. Use a fresh scratch copy for commands that write observations.

## Verify without inference

From modelaxis first run python routing_lab/verify_decisions.py for the two new panels and registry. For the historical semantic study only, run python routing_lab/check_release.py. It verifies the three input manifests, copies research inputs to temporary storage, discards the previous summary there, recomputes from raw outputs, checks refusal and compares a refit. The only ignored summary field is machine-dependent ranking time. Inspect the printed Exact refit flag. Use python routing_lab/regret.py to view the paired errors. The latter check concerns only the rejected historical semantic policy.

## Real local services

Follow Quick Start for model pulls and HTTPS. Only run one full stack on a constrained machine. Check model versions, memory and available workspace rate limits. Create ../proof and ../results first if missing. Use the functions defined in Quick Start.

~~~powershell
python scripts/probe.py
python benchmarks/replay_race.py
python benchmarks/sustain.py
# Faults interrupt this lab. Run only after all inference has stopped.
& ./scripts/lab-recovery.ps1 -SyntheticLab
Invoke-ModelAxisCompose restart database
Start-Sleep 12
python scripts/probe.py
& ./scripts/restore-check.ps1 -Project mxdef16
~~~

If a drill is interrupted, restore the same project with Invoke-ModelAxisCompose up -d --wait and check readiness. For Docker API 500 verify docker --context desktop-linux version and project status, stop competing test loads and wait for engine recovery. Do not reset the engine. Confirm ambiguous provider outcomes against the ledger before retrying. The restore script verifies selected counts in separate temporary infrastructure. Remote restoration is not covered.

## Simulated load

Use a separate fresh project and unused port 20119. Run from modelaxis using disposable credentials generated for a synthetic lab only. This fixture uses a memory-backed database and two API processes. Do not use it to host data. The original run used the local lab env file via --env-file, with a separate project and database.

~~~powershell
function Invoke-SimLab {
  docker --context desktop-linux compose --env-file .env -p mxsynt16 -f benchmarks/isolated.yaml @args
  if ($LASTEXITCODE) { throw "Simulation failed" }
}
try {
  Invoke-SimLab up -d --build --wait --wait-timeout 180
  python benchmarks/load.py --url http://127.0.0.1:20119 --requests 80 --output ../simulation
} finally {
  Invoke-SimLab stop
}
~~~

For cloud-only verification use the Linux guide on another clean extraction. Copy the public root using cloud cp edge:/data/caddy/pki/authorities/local/root.crt ../cloud.crt before running python scripts/cloud_probe.py. No credential is needed for the refusal test.
