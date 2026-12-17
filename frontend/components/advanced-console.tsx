"use client";
import { useState, useEffect, useCallback } from "react";
import { api, money } from "@/lib/api";
import { Button } from "./ui/button";
type Data = Record<string, any>;
export function AdvancedConsole({
  page,
  workspace,
}: {
  page: string;
  workspace: string;
}) {
  const [data, setData] = useState<Data>({}),
    [datasets, setDatasets] = useState<Data[]>([]),
    [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [busy, setBusy] = useState(false),
    [loading, setLoading] = useState(true),
    [explanation, setExplanation] = useState<Data | null>(null);
  const base = `/api/workspaces/${workspace}`;
  const load = useCallback(async () => {
    setError("");
    try {
      const value = await api<Data>(
        page === "admin"
          ? "/api/admin"
          : `${base}/${page === "routing" ? "routing" : page === "analytics" ? "analytics" : "billing"}`,
      );
      setData(value);
      if (page === "routing") setDatasets(await api(`${base}/datasets`));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, [base, page]);
  useEffect(() => {
    load();
  }, [load]);
  useEffect(() => {
    if (
      data.versions?.some((v: Data) =>
        ["queued", "training"].includes(v.status),
      )
    ) {
      const timer = setTimeout(load, 2000);
      return () => clearTimeout(timer);
    }
  }, [data, load]);
  async function action(path: string, body?: unknown, method = "POST") {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await api<Data>(path, {
        method,
        body: body === undefined ? undefined : JSON.stringify(body),
      });
      if (!path.endsWith("/preview")) await load();
      setNotice(path.endsWith("/preview") ? "" : "Change saved.");
      return result;
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  if (loading) return <div className="skeleton" />;
  return (
    <>
      {error && (
        <div className="error" role="alert">
          {error}
        </div>
      )}
      {notice && (
        <div className="success" role="status">
          {notice}
        </div>
      )}
      {page === "routing" && (
        <>
          <div className="routing-banner">
            <div>
              <span className="eyebrow">VERSIONED INFERENCE</span>
              <h2>
                {data.active_version
                  ? "A trained router is active."
                  : "Choose evidence before automation."}
              </h2>
              <p>
                Quality bounds describe task means, not guaranteed individual
                answers. Training happens in the background. Requests use signed
                coefficients from your activated version.
              </p>
            </div>
            <span className="badge">
              {data.active_version
                ? data.active_version.slice(0, 8)
                : "Cold start · explicit models only"}
            </span>
          </div>
          <div className="split">
            <form
              className="panel"
              onSubmit={(e) => {
                e.preventDefault();
                const f = new FormData(e.currentTarget);
                action(
                  base + "/routing",
                  {
                    ...data.preferences,
                    policy: f.get("policy"),
                    minimum_quality: Number(f.get("quality")),
                    local_only: f.get("local") === "on",
                    cost_weight: Number(f.get("cost")),
                    latency_weight: Number(f.get("latency")),
                    max_latency_ms: Number(f.get("max_latency")),
                  },
                  "PATCH",
                );
              }}
            >
              <h2>Routing preferences</h2>
              <label>
                Selection policy
                <select
                  name="policy"
                  defaultValue={data.preferences?.policy ?? "balanced"}
                >
                  <option value="balanced">Balanced weights</option>
                  <option value="quality">Highest quality bound</option>
                  <option value="latency">Lowest predicted latency</option>
                  <option value="cost">Lowest predicted cost</option>
                </select>
              </label>
              <p>
                Only eligible models compete. If none meet your constraints,
                Auto declines the request.
              </p>
              <label>
                Minimum quality score
                <input
                  type="number"
                  name="quality"
                  min="0"
                  max="1"
                  step=".05"
                  defaultValue={data.preferences?.minimum_quality ?? 0.7}
                />
              </label>
              <div className="split">
                <label>
                  Cost weight
                  <input
                    type="number"
                    name="cost"
                    min="0"
                    max="1"
                    step=".1"
                    defaultValue={data.preferences?.cost_weight ?? 0.5}
                  />
                </label>
                <label>
                  Latency weight
                  <input
                    type="number"
                    name="latency"
                    min="0"
                    max="1"
                    step=".1"
                    defaultValue={data.preferences?.latency_weight ?? 0.3}
                  />
                </label>
              </div>
              <label>
                Maximum predicted latency (ms)
                <input
                  type="number"
                  name="max_latency"
                  min="1"
                  defaultValue={data.preferences?.max_latency_ms ?? 120000}
                />
              </label>
              <label className="check-label">
                <input
                  type="checkbox"
                  name="local"
                  defaultChecked={data.preferences?.local_only}
                />{" "}
                Keep routing on local models only
              </label>
              <Button disabled={busy}>Save preferences</Button>
            </form>
            <div>
              <form
                className="panel"
                onSubmit={(e) => {
                  e.preventDefault();
                  const id = new FormData(e.currentTarget).get("dataset");
                  action(`${base}/datasets/${id}/train`);
                }}
              >
                <h2>Train a new version</h2>
                <p className="muted small">
                  Use explicit training, validation, calibration and test
                  partitions for calibrated quality estimates. Legacy datasets
                  retain the original grouped split. No test-set fitting.
                </p>
                <label>
                  Dataset
                  <select name="dataset" required>
                    <option value="">Select observations</option>
                    {datasets.map((d) => (
                      <option value={d.id} key={d.id}>
                        {d.name} · {d.rows} rows
                      </option>
                    ))}
                  </select>
                </label>
                <Button disabled={busy || !datasets.length}>
                  Start background training
                </Button>
              </form>
              <form
                className="panel"
                onSubmit={async (e) => {
                  e.preventDefault();
                  setExplanation(null);
                  const result = await action(base + "/routing/preview", {
                    explain_abstention: true,
                    prompt: new FormData(e.currentTarget).get("prompt"),
                  });
                  if (result) setExplanation(result);
                }}
              >
                <h2>Inspect a decision</h2>
                <label>
                  Prompt
                  <textarea
                    name="prompt"
                    required
                    placeholder="Preview routing without sending a provider request"
                  />
                </label>
                <Button
                  variant="outline"
                  disabled={busy || !data.active_version}
                >
                  Explain selection
                </Button>
              </form>
            </div>
          </div>
          {explanation && (
            <div className="panel">
              <h2 aria-live="polite">
                {explanation.model
                  ? `Selected: ${explanation.model}`
                  : "No eligible model"}
              </h2>
              <p>
                Quality floor {explanation.explanation.quality_floor.toFixed(2)}{" "}
                · Preview only
              </p>
              {!explanation.model && (
                <p>
                  No provider request was sent. Review the reasons below and add
                  independent evaluations for this task.
                </p>
              )}
              <p className="small muted">
                Task:{" "}
                {explanation.explanation.candidates[0]?.task_family ??
                  explanation.explanation.category}{" "}
                · Complexity: {explanation.explanation.complexity.toFixed(2)} ·
                Version {explanation.explanation.artifact_version.slice(0, 8)}
              </p>
              <div
                className="table-wrap"
                tabIndex={0}
                role="region"
                aria-label="Scrollable data table"
              >
                <table>
                  <thead>
                    <tr>
                      <th>Candidate</th>
                      <th>Task evidence</th>
                      <th>Quality / lower bound</th>
                      <th>Cost</th>
                      <th>Latency</th>
                      <th>Reliability</th>
                    </tr>
                  </thead>
                  <tbody>
                    {explanation.explanation.candidates.map((c: Data) => (
                      <tr key={c.model}>
                        <td>
                          {c.model}
                          {c.reasons
                            ?.filter(
                              (reason: string) =>
                                reason !== "Quality bound below floor",
                            )
                            .map((reason: string) => (
                              <div key={reason} className="small">
                                {reason}
                              </div>
                            ))}
                        </td>
                        <td>
                          {c.task_family
                            ? `${c.task_family} · ${c.independent_families} families`
                            : "Legacy estimate"}
                        </td>
                        <td>
                          {c.quality.toFixed(3)} / {c.quality_lower.toFixed(3)}
                          <div>
                            {c.quality_lower >=
                            explanation.explanation.quality_floor
                              ? "Meets quality floor"
                              : "Below quality floor"}
                          </div>
                        </td>
                        <td>{money(c.cost_micros)}</td>
                        <td>{Math.round(c.latency_ms)} ms</td>
                        <td>{(c.reliability * 100).toFixed(1)}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="small muted" style={{ marginTop: 14 }}>
                {explanation.explanation.warning}
              </p>
            </div>
          )}
          <h2 className="subheading">Model registry</h2>
          {!data.versions?.length ? (
            <div className="empty">
              <h3>No trained versions yet</h3>
              <p>
                Import measured observations in Intelligence Studio, then start
                a training job here.
              </p>
            </div>
          ) : (
            data.versions.map((v: Data) => (
              <div className="panel" key={v.id}>
                <div className="step">
                  <div>
                    <strong>Version {v.id.slice(0, 8)}</strong>
                    <p>
                      {v.status} ·{" "}
                      {new Date(v.created_at + "Z").toLocaleString()}
                    </p>
                  </div>
                  <Button
                    disabled={
                      busy ||
                      v.status !== "ready" ||
                      data.active_version === v.id
                    }
                    variant="outline"
                    onClick={() => action(`${base}/routing/${v.id}/activate`)}
                  >
                    {data.active_version === v.id
                      ? "Active"
                      : "Activate / roll back"}
                  </Button>
                </div>
                {v.metadata?.error && (
                  <p className="error">{v.metadata.error}</p>
                )}
                {v.metadata?.test && (
                  <>
                    <p className="small muted">
                      {v.metadata.split.train} train ·{" "}
                      {v.metadata.split.validation} validation ·{" "}
                      {v.metadata.split.calibration != null &&
                        `${v.metadata.split.calibration} calibration · `}
                      {v.metadata.split.test} test rows ·{" "}
                      {v.metadata.training_ms} ms training
                    </p>
                    <BenchmarkTable rows={v.metadata.test} />
                  </>
                )}
              </div>
            ))
          )}
        </>
      )}
      {page === "analytics" && (
        <>
          <div className="stats">
            {[
              ["Requests", data.sample_size],
              [
                "P50 latency",
                data.latency?.p50 == null ? "—" : `${data.latency.p50} ms`,
              ],
              [
                "P95 latency",
                data.latency?.p95 == null ? "—" : `${data.latency.p95} ms`,
              ],
              ["Cache hits", data.cache_hits],
            ].map(([n, v]) => (
              <div className="stat" key={n}>
                <span>{n}</span>
                <strong>{v}</strong>
              </div>
            ))}
          </div>
          {data.budget_alert && (
            <div className="notice">
              Budget alert: at least 80% of the workspace cap is used or
              reserved.
            </div>
          )}
          <div className="panel">
            <h2>Daily request activity</h2>
            {!data.daily?.length ? (
              <p className="muted">No request activity yet.</p>
            ) : (
              data.daily.map((d: Data) => (
                <div className="chart-row" key={d.day}>
                  <span>{d.day}</span>
                  <div className="progress-bar">
                    <span
                      style={{
                        width: `${(d.requests / Math.max(...data.daily.map((x: Data) => x.requests))) * 100}%`,
                      }}
                    />
                  </div>
                  <strong>{d.requests}</strong>
                </div>
              ))
            )}
            <p className="small muted">
              {data.window}. Bars show recorded request counts.
            </p>
          </div>
          <div className="split">
            <div className="panel">
              <h2>Semantic cache</h2>
              <p>
                {data.semantic_hits} hits · {data.semantic_misses} eligible
                misses
              </p>
              <p className="small muted">
                Opt-in public prompts only. Cache lookup enforces principal,
                workspace, model, settings and content anchors.
              </p>
              <Button
                variant="outline"
                disabled={busy}
                onClick={() => action(base + "/cache", undefined, "DELETE")}
              >
                Invalidate workspace cache
              </Button>
            </div>
            <div className="panel">
              <h2>Accounting health</h2>
              <p>{data.uncertain_requests} uncertain requests</p>
              <p className="small muted">
                Expired reservations are conservatively charged at their
                reserved amount. Investigate provider invoices before adjusting
                a budget.
              </p>
            </div>
          </div>
        </>
      )}
      {page === "subscription" && (
        <div className="panel">
          <span className="badge lime">TEST MODE ONLY</span>
          <h2 style={{ marginTop: 20 }}>Subscription & billing history</h2>
          <p className="muted small">
            {data.configured
              ? "Stripe test checkout is configured. No real financial transactions are permitted."
              : "Stripe test credentials and a test price must be configured by the operator."}
          </p>
          <Button
            disabled={!data.configured || busy}
            onClick={async () => {
              const r = await action(base + "/billing/checkout");
              if (r?.url) window.location.assign(r.url);
            }}
          >
            Open test checkout
          </Button>
          <p className="small muted" style={{ marginTop: 18 }}>
            Subscription state: {data.subscription?.status ?? "not_subscribed"}
            {data.subscription?.cancel_at_period_end
              ? " · cancels at period end"
              : ""}
          </p>
          <Button
            variant="outline"
            disabled={
              !data.configured || !data.subscription?.portal_available || busy
            }
            onClick={async () => {
              const r = await action(base + "/billing/portal");
              if (r?.url) window.location.assign(r.url);
            }}
          >
            Manage test subscription
          </Button>

          {data.events?.length ? (
            <div
              className="table-wrap"
              tabIndex={0}
              role="region"
              aria-label="Scrollable data table"
              style={{ marginTop: 24 }}
            >
              <table>
                <thead>
                  <tr>
                    <th>Event</th>
                    <th>Amount</th>
                    <th>Time</th>
                  </tr>
                </thead>
                <tbody>
                  {data.events.map((e: Data) => (
                    <tr key={e.id}>
                      <td>{e.event_type}</td>
                      <td>
                        {e.amount / 100} {e.currency.toUpperCase()}
                      </td>
                      <td>{new Date(e.created_at + "Z").toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="muted small" style={{ marginTop: 24 }}>
              No verified Stripe test events received.
            </p>
          )}
        </div>
      )}
      {page === "admin" && error && (
        <a href="/operator">Open secure operator console</a>
      )}
      {page === "admin" && !error && (
        <>
          <div className="stats">
            {[
              ["Users (first 100)", data.users?.length],
              ["Workspaces (first 100)", data.workspaces?.length],
              ["Pending requests", data.pending_reservations],
              ["Training jobs", data.training_jobs],
            ].map(([n, v]) => (
              <div className="stat" key={n}>
                <span>{n}</span>
                <strong>{v}</strong>
              </div>
            ))}
          </div>
          <div className="panel">
            <h2>Platform operations</h2>
            <a href="/operator">Open operator console</a>
            <p className="small muted">
              Administration is granted through the operator CLI. Public signup
              cannot grant this role.
            </p>
            <Button
              disabled={busy}
              onClick={() => action("/api/admin/reconcile")}
            >
              Reconcile expired reservations
            </Button>
          </div>
          <div className="split">
            <div className="panel">
              <h2>Workspaces</h2>
              {data.workspaces?.map((w: Data) => (
                <div className="step" key={w.id}>
                  <strong>{w.name}</strong>
                  <span className="small muted">
                    {money(w.spent_micros)} / {money(w.budget_micros)}
                  </span>
                </div>
              ))}
            </div>
            <div className="panel">
              <h2>Users</h2>
              {data.users?.map((u: Data) => (
                <div className="step" key={u.id}>
                  <span className="small">{u.email}</span>
                </div>
              ))}
            </div>
          </div>
        </>
      )}
    </>
  );
}
function BenchmarkTable({ rows }: { rows: Data }) {
  return (
    <div
      className="table-wrap"
      tabIndex={0}
      role="region"
      aria-label="Scrollable data table"
    >
      <table>
        <thead>
          <tr>
            <th>Strategy</th>
            <th>Quality</th>
            <th>Coverage</th>
            <th>P95 latency</th>
            <th>Decision</th>
          </tr>
        </thead>
        <tbody>
          {Object.entries(rows).map(([name, r]) => (
            <tr key={name}>
              <td>{name}</td>
              <td>{r.quality?.toFixed(3) ?? "Abstained"}</td>
              <td>{Math.round(r.coverage * 100)}%</td>
              <td>
                {r.latency_percentiles?.p95 == null
                  ? "—"
                  : `${Math.round(r.latency_percentiles.p95)} ms`}
              </td>
              <td>{r.decision_ms.toFixed(2)} ms</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
