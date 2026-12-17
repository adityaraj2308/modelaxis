# Operational controls for revision 0007

Use the exact project name and files from Quick Start. In the Linux snippets below use the mx function from the Linux guide. PostgreSQL runtime connections use mx_runtime. The migrator alone needs the owner. The password must be URL-safe. Rotating RUNTIME_PASSWORD in .env alone deliberately does not reset a database role. Drain traffic, use the protected owner psql session and its interactive password prompt for mx_runtime, update private configuration, recreate clients and reverify login. The role can read/write business tables. Tenant isolation is enforced in application code. Restrict direct DB access. Do not run untrusted extensions.

Do not change the encryption key without re-encrypting provider credentials and operator factors. Protect signing and recovery keys separately. Audit key creation, suspension, model registration and revocation. Newly registered model versions are suspended by default. Prices are micro US dollars per token. Verify values and provider features out-of-band before restoring a model. No managed credit feature is certified. Retain immutable deployment metadata with backups.

scripts/restore-check.ps1 exercises a dedicated temporary PostgreSQL container without networking and removes only its own temporary dump copy on the host. Run in PowerShell 7.4+ with synthetic data. A fresh infrastructure restore must provision the role and grants via the migration job before serving. Keep backups and separate key escrow encrypted. Remote replication, off-host restore and recovery objectives are unverified.

# Security and operations runbook

## Trust boundaries

The browser, bearer client, tenant credentials, upstream services, worker broker and operator CLI are separate trust boundaries. Treat user content, model output and imported datasets as untrusted. Use server-side tenant and role checks, scope model calls to the configured allowlist, protect encryption and signing keys separately, and keep Redis and PostgreSQL off public interfaces. Prevent arbitrary egress including private metadata addresses. Do not assume an embedding match permits a cache hit. Never expose the backup, .secrets, environment, cookies, generated API keys or database connection string.

## Operator access and incident handling

1. Use a separate administrator identity, an independently verified email and an access proxy with MFA. Grant and revoke from a restricted backend shell. The operator UI cannot promote a member. Confirm the role change invalidates old sessions.
2. Inspect /operator and Events. Search for the exact workspace or account. Verify the confirmation target. Suspension limits new access. Previously admitted jobs and in-flight requests may finish. For immediate containment drain workers and remove affected upstream credentials at their source.
3. For a suspected stolen account, revoke sessions and keys, suspend the identity, preserve logs and investigate affected workspaces. Revoke compromised provider credentials with the provider before issuing replacements. Check cached responses, request metadata and billing exports. Communicate verified impact through the approved incident channel.
4. For key compromise isolate the service. Re-encrypt provider secrets with a reviewed migration before replacing the encryption key. Rotate signing keys separately and retrain or resign trusted artifacts. Restore only known-good versions. Do not suppress signature failures or load arbitrary Python objects.
5. For uncertain spend inspect reservations before any retry. Compare provider records with the request ID, status and amount. Do not refund or release holds on inference alone. Reconciliation may charge a conservative bound. Keep the manual decision and actor in an external incident record.
6. On a cache issue disable reuse at clients, restrict access and quarantine impacted rows using a reviewed tenant-scoped maintenance transaction. Verify the private bypass and other-tenant miss before allowing reuse again.

## Monitoring and diagnosis

Check /health/live and /health/ready, signed-in operator Health, worker completion logs and Prometheus targets. The API metrics endpoint needs a bearer token. Avoid putting it in shell history or URLs. A zero queue is compatible with both idle and disconnected workers. Submit a training canary and check its version, completion and audit trail. Check that exactly one scheduler is issuing maintenance. Examine changes in 5xx, 429, queue age, pending and uncertain reservations, latency and provider errors. Escalate persistent readiness failures or any unexplained double charge. Establish thresholds per environment. No production alert delivery was verified.

If Verified takes tens of seconds, inspect ollama ps and model-load time. The lab had one model slot. Prefer explicit selection for latency-sensitive workloads. On evidence drift disable the experimental mode operationally by restricting a candidate, noting that this also affects explicit requests. Retain previous artifacts and the raw dataset for investigation.

## Backup, restore and upgrade

Back up before schema changes and on a schedule that matches your recovery objective. Linux commands below assume the default database service. Use an encrypted filesystem and a protected off-host copy. Preserve keys separately. Never check dumps into Git.

~~~bash
umask 077
stamp=$(date -u +%Y%m%dT%H%M%SZ)
mx exec -T database pg_dump -U modelaxis -Fc modelaxis > "modelaxis-$stamp.dump"
sha256sum "modelaxis-$stamp.dump" > "modelaxis-$stamp.sha256"
sha256sum -c "modelaxis-$stamp.sha256"
mx exec -T database createdb -U modelaxis "restore_$stamp"
mx exec -T database pg_restore --exit-on-error -U modelaxis -d "restore_$stamp" < "modelaxis-$stamp.dump"
mx exec -T database psql -U modelaxis -d "restore_$stamp" -c 'SELECT * FROM alembic_version'
~~~

Perform restores in an isolated cluster for real incidents. Validate user, workspace, artifact, audit and log counts plus cost totals against the source snapshot. Verify key decryptability and signed previews on an isolated application pointed at the restored database. This archive contains counts from a local restore, no private dump. Recovery time and data-loss objectives have not been established.

Before upgrade drain admissions, let in-flight work settle, back up and record the current image digests. Restore into staging and apply alembic upgrade head. Check migrations and run permission, inference, queue and rollback canaries. Resume writes gradually. If compatibility fails stop writers, preserve post-migration data, switch to the previous compatible database snapshot and image set and reconcile intervening requests. Do not blindly downgrade destructive migrations or replay provider calls.
