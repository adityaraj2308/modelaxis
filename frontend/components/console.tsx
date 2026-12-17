"use client";
import Link from "next/link";
import { AdvancedConsole } from "./advanced-console";
import { MarkdownResponse } from "./markdown-response";
import { ProviderConnections } from "./provider-connections";
import { useState, useEffect, useCallback, useRef } from "react";
import { useRouter } from "next/navigation";
import {
  Activity,
  KeyRound,
  Copy,
  Check,
  FlaskConical,
  History,
  RefreshCw,
} from "lucide-react";
import { Button } from "./ui/button";
import { api, money, Model, Workspace, readSSE } from "@/lib/api";
type Row = Record<string, any>;
const titles: Record<string, [string, string]> = {
  routing: [
    "Adaptive routing",
    "Versioned models, explicit constraints, and decisions you can inspect.",
  ],
  analytics: [
    "Usage analytics",
    "Latency, cache effectiveness, and accounting health from actual requests.",
  ],
  subscription: [
    "Subscription",
    "Manage test-mode billing and verified events.",
  ],
  admin: [
    "Platform administration",
    "Operational controls for authorized platform administrators.",
  ],
  overview: [
    "Workspace overview",
    "A clear view of your inference. Every number comes from your requests.",
  ],
  playground: [
    "Put models side by side.",
    "One prompt, different perspectives. Stream and compare real responses.",
  ],
  activity: [
    "Request activity",
    "Inspect model selection, token usage, latency, and cost. Prompt content is not logged.",
  ],
  keys: [
    "API keys",
    "Create workspace-bound credentials for your applications.",
  ],
  history: [
    "Saved conversations",
    "Conversations saved by your workspace. Saving is always explicit.",
  ],
  studio: [
    "Intelligence Studio",
    "Test routing decisions against your own evaluation observations.",
  ],
  billing: [
    "Budgets & usage",
    "Control inference spend with a lifetime workspace budget.",
  ],
  team: ["Your team", "Manage the people who share this workspace."],
  settings: [
    "Providers & settings",
    "Connect your inference providers and manage workspaces.",
  ],
  audit: ["Audit trail", "A record of sensitive workspace changes."],
};
export function Console({ page }: { page: string }) {
  const router = useRouter();
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]),
    [ws, setWs] = useState(""),
    [email, setEmail] = useState(""),
    [loading, setLoading] = useState(true),
    [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [data, setData] = useState<Row>({}),
    [busy, setBusy] = useState(false),
    [freshKey, setFreshKey] = useState(""),
    [offset, setOffset] = useState(0);
  const current = workspaces.find((w) => w.id === ws);
  const admin = current?.role === "owner" || current?.role === "admin";
  useEffect(() => {
    Promise.all([
      api<Workspace[]>("/api/workspaces"),
      api<{ email: string }>("/api/me"),
    ])
      .then(([w, u]) => {
        setWorkspaces(w);
        setEmail(u.email);
        const saved = localStorage.getItem("modelaxis-workspace");
        setWs(w.find((x) => x.id === saved)?.id || w[0]?.id || "");
      })
      .catch(() => router.replace("/auth"));
  }, [router]);
  const reload = useCallback(async () => {
    if (!ws) return;
    setLoading(true);
    setError("");
    try {
      const base = `/api/workspaces/${ws}`;
      const endpoints: Record<string, string[]> = {
        overview: ["overview", "logs"],
        activity: [`logs?offset=${offset}`],
        keys: ["keys"],
        history: ["conversations"],
        studio: ["datasets", "experiments"],
        billing: ["overview"],
        team: ["team"],
        settings: ["providers"],
        audit: ["audit"],
        playground: [],
      };
      const items = await Promise.all(
        (endpoints[page] || []).map(async (key) => [
          key.split("?")[0],
          await api(base + "/" + key),
        ]),
      );
      setData(Object.fromEntries(items));
      const w = await api<Workspace[]>("/api/workspaces");
      setWorkspaces(w);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, [ws, page, offset]);
  useEffect(() => {
    setFreshKey("");
    setNotice("");
    reload();
  }, [reload]);
  useEffect(() => {
    if (
      page === "studio" &&
      data.experiments?.some((x: Row) =>
        ["queued", "running"].includes(x.status),
      )
    ) {
      const timer = setTimeout(reload, 2500);
      return () => clearTimeout(timer);
    }
  }, [page, data, reload]);
  async function mutate(
    path: string,
    method: string,
    body?: unknown,
    message = "Saved",
  ) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const value = await api<Row>(`/api/workspaces/${ws}/${path}`, {
        method,
        body: body === undefined ? undefined : JSON.stringify(body),
      });
      await reload();
      setNotice(message);
      return value;
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  function switchWorkspace(id: string) {
    setWs(id);
    setOffset(0);
    localStorage.setItem("modelaxis-workspace", id);
  }
  if (!ws)
    return (
      <div aria-label="Loading workspace">
        <div className="skeleton short" />
        <div className="skeleton" />
      </div>
    );
  const [title, description] = titles[page];
  return (
    <>
      <div className="workspace-bar">
        <select
          aria-label="Current workspace"
          value={ws}
          onChange={(e) => switchWorkspace(e.target.value)}
        >
          {workspaces.map((w) => (
            <option key={w.id} value={w.id}>
              {w.name}
            </option>
          ))}
        </select>
        <span>
          {email} · {current?.role}
        </span>
        <Button
          variant="ghost"
          onClick={async () => {
            try {
              await api("/api/auth/logout", { method: "POST" });
              router.push("/auth");
            } catch (e) {
              setError((e as Error).message);
            }
          }}
        >
          Sign out
        </Button>
      </div>
      <div className="page-header">
        <div className="eyebrow">
          {page === "studio"
            ? "MEASURE. COMPARE. UNDERSTAND."
            : "MODELAXIS CONSOLE"}
        </div>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      {error && (
        <div className="error" role="alert">
          {error}{" "}
          <button className="link" onClick={reload}>
            Retry
          </button>
        </div>
      )}
      {notice && (
        <div className="success" role="status">
          {notice}
        </div>
      )}
      {["routing", "analytics", "subscription", "admin"].includes(page) ? (
        <AdvancedConsole key={ws + page} page={page} workspace={ws} />
      ) : page === "playground" ? (
        <Playground
          key={ws}
          workspace={ws}
          onSaved={() => setNotice("Conversation saved to workspace history.")}
        />
      ) : loading ? (
        <>
          <div className="skeleton short" />
          <div className="skeleton" />
        </>
      ) : (
        <>
          {page === "overview" && (
            <>
              <div className="stats">
                {[
                  [
                    "Requests",
                    data.overview?.requests ?? 0,
                    "All recorded requests",
                  ],
                  [
                    "Provider cost",
                    money(data.overview?.cost_micros ?? 0),
                    "Configured rates · USD",
                  ],
                  ["Tokens", data.overview?.tokens ?? 0, "Input + output"],
                  [
                    "Average latency",
                    data.overview?.requests
                      ? `${data.overview.average_latency_ms} ms`
                      : "—",
                    "Including cached requests",
                  ],
                ].map(([name, value, note]) => (
                  <div className="stat" key={name}>
                    <span>{name}</span>
                    <strong>{value}</strong>
                    <small>{note}</small>
                  </div>
                ))}
              </div>
              {!data.overview?.requests ? (
                <div className="split">
                  <div className="panel">
                    <h2>Your first request starts here.</h2>
                    {[
                      [
                        "Connect a provider",
                        "Use Ollama locally, or add a cloud key.",
                        "/workspace/settings",
                      ],
                      [
                        "Create an API key",
                        "Give your application workspace-scoped access.",
                        "/workspace/keys",
                      ],
                      [
                        "Try the playground",
                        "Compare models with a real prompt.",
                        "/workspace/playground",
                      ],
                    ].map(([n, d, u]) => (
                      <div className="step" key={n}>
                        <div>
                          <strong>{n}</strong>
                          <p>{d}</p>
                        </div>
                        <Link className="link small" href={u}>
                          Open
                        </Link>
                      </div>
                    ))}
                  </div>
                  <div className="empty" style={{ marginTop: 0 }}>
                    <Activity size={30} />
                    <h3>A clean slate.</h3>
                    <p>
                      Run your first prompt to start tracking requests, tokens,
                      and cost.
                    </p>
                    <Button asChild variant="outline">
                      <Link href="/docs">Read the quickstart</Link>
                    </Button>
                  </div>
                </div>
              ) : (
                <>
                  <div className="panel">
                    <h2>Model distribution</h2>
                    {data.overview.distribution.map((r: Row) => (
                      <div className="chart-row" key={r.model}>
                        <span>{r.model}</span>
                        <div className="progress-bar">
                          <span
                            style={{
                              width: `${(r.requests / data.overview.requests) * 100}%`,
                            }}
                          />
                        </div>
                        <span>{r.requests}</span>
                      </div>
                    ))}
                  </div>
                  <div className="step">
                    <h2>Recent requests</h2>
                    <Link className="link small" href="/workspace/activity">
                      View all activity
                    </Link>
                  </div>
                  <LogTable rows={(data.logs || []).slice(0, 6)} />
                </>
              )}
            </>
          )}
          {page === "activity" && (
            <>
              {data.logs?.length ? (
                <LogTable rows={data.logs} />
              ) : (
                <Empty
                  icon="activity"
                  title="No requests on this page"
                  text="Run a prompt in the playground or call the API to create request activity."
                />
              )}
              <div className="page-actions">
                <Button
                  variant="outline"
                  disabled={offset === 0}
                  onClick={() => setOffset(Math.max(0, offset - 50))}
                >
                  Previous
                </Button>
                <Button
                  variant="outline"
                  disabled={(data.logs?.length || 0) < 50}
                  onClick={() => setOffset(offset + 50)}
                >
                  Next
                </Button>
                <Button variant="ghost" onClick={reload}>
                  <RefreshCw size={14} />
                  Refresh
                </Button>
              </div>
            </>
          )}
          {page === "keys" && admin && (
            <>
              <form
                className="inline-form panel"
                onSubmit={async (e) => {
                  e.preventDefault();
                  const f = e.currentTarget;
                  const result = await mutate(
                    "keys",
                    "POST",
                    { name: new FormData(f).get("name") },
                    "Key created. Copy it now; it will not be shown again.",
                  );
                  if (result) {
                    setFreshKey(result.key);
                    f.reset();
                  }
                }}
              >
                <label>
                  Key name
                  <input
                    name="name"
                    placeholder="Production application"
                    maxLength={80}
                    required
                  />
                </label>
                <Button disabled={busy}>Create key</Button>
              </form>
              {freshKey && (
                <div className="panel">
                  <h2>Your new API key</h2>
                  <div className="key-reveal">
                    <code>{freshKey}</code>
                    <Button
                      variant="outline"
                      onClick={async () => {
                        try {
                          await navigator.clipboard.writeText(freshKey);
                          setNotice("Key copied.");
                        } catch {
                          setError(
                            "Clipboard unavailable. Select and copy the key manually.",
                          );
                        }
                      }}
                    >
                      <Copy size={14} />
                      Copy
                    </Button>
                  </div>
                  <p className="small muted">
                    Store it securely. This value is only shown once.
                  </p>
                </div>
              )}
              {data.keys?.length ? (
                <div
                  className="table-wrap"
                  tabIndex={0}
                  role="region"
                  aria-label="Scrollable data table"
                >
                  <table>
                    <thead>
                      <tr>
                        <th>Name</th>
                        <th>Prefix</th>
                        <th>State</th>
                        <th>Expires</th>
                        <th>Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.keys.map((r: Row) => (
                        <tr key={r.id}>
                          <td>{r.name}</td>
                          <td>
                            <code>{r.prefix}…</code>
                          </td>
                          <td>{r.revoked ? "Revoked" : "Active"}</td>
                          <td>
                            {new Date(r.expires_at + "Z").toLocaleDateString()}
                          </td>
                          <td>
                            <Button
                              variant="outline"
                              disabled={r.revoked || busy}
                              onClick={() =>
                                mutate(
                                  "keys/" + r.id,
                                  "DELETE",
                                  undefined,
                                  "Key revoked.",
                                )
                              }
                            >
                              Revoke
                            </Button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <Empty
                  icon="key"
                  title="An endpoint is waiting for you."
                  text="Create your first key to connect an application to this workspace."
                />
              )}
            </>
          )}
          {page === "billing" && (
            <>
              <div className="stats">
                <div className="stat">
                  <span>Tracked provider spend</span>
                  <strong>{money(current?.spent_micros || 0)}</strong>
                  <small>At configured model rates</small>
                </div>
                <div className="stat">
                  <span>Lifetime budget</span>
                  <strong>{money(current?.budget_micros || 0)}</strong>
                  <small>Not a purchased credit balance</small>
                </div>
                <div className="stat">
                  <span>In-flight reservation</span>
                  <strong>{money(current?.reserved_micros || 0)}</strong>
                  <small>Conservative token bounds</small>
                </div>
                <div className="stat">
                  <span>Requests</span>
                  <strong>{data.overview?.requests || 0}</strong>
                  <small>Workspace total</small>
                </div>
              </div>
              <div className="panel">
                <h2>Workspace budget</h2>
                <div
                  className="progress-bar"
                  role="progressbar"
                  aria-label="Budget used"
                  aria-valuenow={Math.min(
                    100,
                    Math.round(
                      ((current?.spent_micros || 0) /
                        Math.max(1, current?.budget_micros || 1)) *
                        100,
                    ),
                  )}
                  aria-valuemin={0}
                  aria-valuemax={100}
                >
                  <span
                    style={{
                      width: `${Math.min(100, ((current?.spent_micros || 0) / Math.max(1, current?.budget_micros || 1)) * 100)}%`,
                    }}
                  />
                </div>
                {admin && (
                  <form
                    className="inline-form"
                    onSubmit={(e) => {
                      e.preventDefault();
                      mutate(
                        "budget",
                        "PATCH",
                        {
                          budget_micros: Math.round(
                            Number(
                              new FormData(e.currentTarget).get("budget"),
                            ) * 1e6,
                          ),
                        },
                        "Budget updated.",
                      );
                    }}
                  >
                    <label>
                      Lifetime cap (USD)
                      <input
                        key={current?.budget_micros}
                        type="number"
                        min="0"
                        max="1000000"
                        step="0.01"
                        name="budget"
                        defaultValue={(current?.budget_micros || 0) / 1e6}
                        required
                      />
                    </label>
                    <Button disabled={busy}>Save budget</Button>
                  </form>
                )}
              </div>
              <div className="notice">
                ModelAxis does not charge your card. BYOK providers bill you
                directly. Missing provider usage is conservatively estimated and
                marked in activity. Expired reservations are reconciled
                conservatively by the scheduled worker; uncertain charges remain
                visible in analytics.
              </div>
            </>
          )}
          {page === "settings" && admin && (
            <ProviderConnections workspace={ws} />
          )}
          {page === "settings" && admin && (
            <>
              <div className="split">
                <div className="panel">
                  <h2>Local inference</h2>
                  <p className="muted small">
                    Ollama is configured by the deployment operator. Start the
                    service and pull a model that appears in the catalogue.
                  </p>
                  <pre>
                    <code>ollama pull qwen2.5:0.5b</code>
                  </pre>
                  <div className="notice">
                    Cloud catalogue entries and model prices are configured
                    through MODEL_CATALOGUE_JSON on the API server.
                  </div>
                  <Link className="link small" href="/models">
                    View configured models
                  </Link>
                </div>
              </div>
              <form
                className="panel inline-form"
                onSubmit={async (e) => {
                  e.preventDefault();
                  setError("");
                  try {
                    const w = await api<Workspace>("/api/workspaces", {
                      method: "POST",
                      body: JSON.stringify({
                        name: new FormData(e.currentTarget).get("name"),
                      }),
                    });
                    setWorkspaces(await api("/api/workspaces"));
                    switchWorkspace(w.id);
                    setNotice("Workspace created.");
                  } catch (e) {
                    setError((e as Error).message);
                  }
                }}
              >
                <label>
                  Create another workspace
                  <input
                    name="name"
                    maxLength={80}
                    required
                    placeholder="Research team"
                  />
                </label>
                <Button>Create workspace</Button>
              </form>
            </>
          )}
          {page === "team" && (
            <>
              {admin && (
                <form
                  className="panel inline-form"
                  onSubmit={(e) => {
                    e.preventDefault();
                    const form = new FormData(e.currentTarget);
                    mutate(
                      "invitations",
                      "POST",
                      Object.fromEntries(form),
                      "Invitation email sent.",
                    );
                  }}
                >
                  <label>
                    Invite by email
                    <input
                      type="email"
                      name="email"
                      required
                      placeholder="colleague@company.com"
                    />
                  </label>
                  <label>
                    Role
                    <select name="role">
                      <option value="member">Member</option>
                      {current?.role === "owner" && (
                        <option value="admin">Admin</option>
                      )}
                    </select>
                  </label>
                  <Button disabled={busy}>Send invitation</Button>
                  <p className="small muted">
                    Requires configured email delivery. Invitations expire after
                    two days.
                  </p>
                </form>
              )}

              {admin && (
                <form
                  className="panel inline-form"
                  onSubmit={(e) => {
                    e.preventDefault();
                    const f = new FormData(e.currentTarget);
                    mutate(
                      "team",
                      "POST",
                      Object.fromEntries(f),
                      "Member added.",
                    );
                  }}
                >
                  <label>
                    Registered email address
                    <input
                      type="email"
                      name="email"
                      required
                      placeholder="colleague@company.com"
                    />
                  </label>
                  <label>
                    Role
                    <select name="role">
                      <option value="member">Member</option>
                      {current?.role === "owner" && (
                        <option value="admin">Admin</option>
                      )}
                    </select>
                  </label>
                  <Button disabled={busy}>Add member</Button>
                </form>
              )}
              <div
                className="table-wrap"
                tabIndex={0}
                role="region"
                aria-label="Scrollable data table"
              >
                <table>
                  <thead>
                    <tr>
                      <th>Person</th>
                      <th>Role</th>
                      <th>Access</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.team?.map((r: Row) => (
                      <tr key={r.id}>
                        <td>{r.email}</td>
                        <td>
                          {current?.role === "owner" && r.role !== "owner" ? (
                            <select
                              aria-label={`Role for ${r.email}`}
                              value={r.role}
                              disabled={busy}
                              onChange={(e) =>
                                mutate(
                                  "team/" + r.id,
                                  "PATCH",
                                  { role: e.target.value },
                                  "Member role updated.",
                                )
                              }
                            >
                              <option value="member">Member</option>
                              <option value="admin">Admin</option>
                            </select>
                          ) : (
                            <span className="badge">{r.role}</span>
                          )}
                        </td>
                        <td>
                          {admin &&
                          r.role !== "owner" &&
                          (r.role !== "admin" || current?.role === "owner") ? (
                            <Button
                              variant="outline"
                              disabled={busy}
                              onClick={() =>
                                mutate(
                                  "team/" + r.id,
                                  "DELETE",
                                  undefined,
                                  "Member access removed.",
                                )
                              }
                            >
                              Remove
                            </Button>
                          ) : (
                            "Workspace access"
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="notice">
                Members can use inference, view logs, and save conversations.
                Admins manage keys, credentials, budgets, and datasets. Only
                owners can grant or remove admin access.
              </div>
            </>
          )}
          {page === "audit" &&
            admin &&
            (data.audit?.length ? (
              <div
                className="table-wrap"
                tabIndex={0}
                role="region"
                aria-label="Scrollable data table"
              >
                <table>
                  <thead>
                    <tr>
                      <th>Action</th>
                      <th>Actor</th>
                      <th>Time</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.audit.map((r: Row) => (
                      <tr key={r.id}>
                        <td>
                          <code>{r.action}</code>
                        </td>
                        <td>
                          <code>{r.actor.slice(0, 8)}</code>
                        </td>
                        <td>{new Date(r.created_at + "Z").toLocaleString()}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <Empty
                icon="activity"
                title="No changes recorded yet"
                text="Key creation, provider changes, team access, datasets, and budget updates will appear here."
              />
            ))}
          {page === "history" &&
            (data.conversations?.length ? (
              data.conversations.map((r: Row) => (
                <details className="panel" key={r.id}>
                  <summary>
                    {r.title}{" "}
                    <span className="small muted">
                      · {new Date(r.created_at + "Z").toLocaleDateString()}
                    </span>
                  </summary>
                  {r.messages.map((m: Row, i: number) => (
                    <div key={i} style={{ marginTop: 20 }}>
                      <span className="badge">
                        {m.role} {m.model || ""}
                      </span>
                      <p
                        style={{
                          whiteSpace: "pre-wrap",
                          overflowWrap: "anywhere",
                          marginTop: 10,
                        }}
                      >
                        {m.content}
                      </p>
                    </div>
                  ))}
                  <Button
                    variant="outline"
                    onClick={() =>
                      mutate(
                        "conversations/" + r.id,
                        "DELETE",
                        undefined,
                        "Conversation deleted.",
                      )
                    }
                  >
                    Delete conversation
                  </Button>
                </details>
              ))
            ) : (
              <Empty
                icon="history"
                title="Keep the conversations that matter."
                text="After comparing models, choose Save conversation in the playground."
              />
            ))}
          {page === "studio" && (
            <>
              <div className="notice">
                Import measured prompt/model observations. Training uses a
                prompt-grouped held-out split, so identical prompts cannot
                appear in both train and test. Scores remain only as trustworthy
                as your scoring rubric and dataset.
              </div>
              {admin && (
                <form
                  className="panel"
                  onSubmit={async (e) => {
                    e.preventDefault();
                    const f = e.currentTarget;
                    try {
                      const file = new FormData(f).get("file") as File;
                      if (file.size > 2000000)
                        throw new Error("Choose a JSON file under 2 MB.");
                      const parsed = JSON.parse(await file.text());
                      const rows = Array.isArray(parsed)
                        ? parsed
                        : parsed?.rows;
                      if (
                        !Array.isArray(rows) ||
                        !rows.length ||
                        rows.length > 5000
                      )
                        throw new Error(
                          "Provide 1 to 5,000 observations as an array or a dataset with a rows array.",
                        );
                      await mutate(
                        "datasets",
                        "POST",
                        { name: new FormData(f).get("name"), rows },
                        "Dataset imported.",
                      );
                    } catch (e) {
                      setError((e as Error).message);
                    }
                  }}
                >
                  <h2>Import observations</h2>
                  <div className="inline-form">
                    <label>
                      Dataset name
                      <input
                        name="name"
                        required
                        maxLength={80}
                        placeholder="Support quality · December"
                      />
                    </label>
                    <label>
                      JSON observations
                      <input
                        type="file"
                        name="file"
                        required
                        accept="application/json,.json"
                      />
                    </label>
                    <Button disabled={busy}>Import dataset</Button>
                  </div>
                  <p
                    className="small muted"
                    style={{ marginTop: 16, marginBottom: 0 }}
                  >
                    Import a JSON array or a dataset containing rows. Include
                    prompt, model, quality (0–1), cost_micros, latency_ms.{" "}
                    <Link className="link" href="/docs#evaluation">
                      View schema
                    </Link>
                  </p>
                </form>
              )}
              {data.datasets?.length ? (
                <div className="panel">
                  <h2>Evaluation datasets</h2>
                  {data.datasets.map((r: Row) => (
                    <div className="step" key={r.id}>
                      <div>
                        <strong>{r.name}</strong>
                        <p>{r.rows} observations</p>
                      </div>
                      {admin && (
                        <Button
                          variant="outline"
                          disabled={busy}
                          onClick={() =>
                            mutate(
                              `datasets/${r.id}/experiments`,
                              "POST",
                              undefined,
                              "Evaluation queued.",
                            )
                          }
                        >
                          Run experiment
                        </Button>
                      )}
                    </div>
                  ))}
                </div>
              ) : (
                <Empty
                  icon="studio"
                  title="Bring your own evidence."
                  text="No quality scores or routing improvements have been measured yet. Import a dataset to compare adaptive routing against five baselines."
                />
              )}
              {data.experiments?.map((r: Row) => (
                <div className="panel" key={r.id}>
                  <h2>
                    Routing experiment <span className="badge">{r.status}</span>
                  </h2>
                  {r.result?.error && <p className="error">{r.result.error}</p>}
                  {r.result?.strategies && (
                    <>
                      <p className="small muted">
                        {r.result.train_rows} training rows ·{" "}
                        {r.result.test_rows} held-out rows · seed{" "}
                        {r.result.seed}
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
                              <th>Strategy</th>
                              <th>Quality</th>
                              <th>Cost</th>
                              <th>Latency</th>
                              <th>Samples / abstained</th>
                            </tr>
                          </thead>
                          <tbody>
                            {Object.entries(r.result.strategies).map(
                              ([s, v]) => {
                                const x = v as Row;
                                return (
                                  <tr key={s}>
                                    <td>{s}</td>
                                    <td>{x.quality?.toFixed(3) ?? "—"}</td>
                                    <td>
                                      {x.cost_micros == null
                                        ? "—"
                                        : money(x.cost_micros)}
                                    </td>
                                    <td>
                                      {x.latency_ms == null
                                        ? "—"
                                        : Math.round(x.latency_ms) + " ms"}
                                    </td>
                                    <td>
                                      {x.samples} / {x.abstained}
                                    </td>
                                  </tr>
                                );
                              },
                            )}
                          </tbody>
                        </table>
                      </div>
                      <p className="small muted" style={{ marginTop: 15 }}>
                        {r.result.provenance}
                      </p>
                    </>
                  )}
                </div>
              ))}
            </>
          )}
          {!admin && ["keys", "settings", "audit"].includes(page) && (
            <div className="notice">
              Your role does not allow management of this section. Ask a
              workspace owner or admin.
            </div>
          )}
        </>
      )}
    </>
  );
}
function Empty({
  icon,
  title,
  text,
}: {
  icon: string;
  title: string;
  text: string;
}) {
  const Icon =
    icon === "key"
      ? KeyRound
      : icon === "studio"
        ? FlaskConical
        : icon === "history"
          ? History
          : Activity;
  return (
    <div className="empty">
      <Icon size={30} />
      <h2>{title}</h2>
      <p>{text}</p>
    </div>
  );
}
function LogTable({ rows }: { rows: Row[] }) {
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
            <th>Model / request</th>
            <th>State</th>
            <th>Tokens</th>
            <th>Cost</th>
            <th>Latency</th>
            <th>Time</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>
              <td>
                <div>{r.model}</div>
                <details>
                  <summary className="small muted">
                    {r.id.slice(0, 8)} · routing detail
                  </summary>
                  <p
                    className="small"
                    style={{ maxWidth: 320, overflowWrap: "anywhere" }}
                  >
                    {r.explanation}
                  </p>
                </details>
              </td>
              <td>
                <span className="badge">{r.cached ? "cached" : r.status}</span>
              </td>
              <td>
                {r.input_tokens + r.output_tokens}
                {r.estimated ? " (est.)" : ""}
              </td>
              <td>{money(r.cost_micros)}</td>
              <td>{r.latency_ms} ms</td>
              <td>{new Date(r.created_at + "Z").toLocaleTimeString()}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
function routingReason(raw: string) {
  try {
    const d = JSON.parse(raw);
    if (typeof d?.rationale !== "string" || !d.selected) return raw;
    const counts = d.evidence?.[d.selected];
    return [
      d.rationale,
      d.task === "binary" ? "Short classification" : "General language",
      d.private ? "Local only" : "",
      Array.isArray(counts) ? counts[0] + "/" + counts[1] + " qualification cases passed" : "",
      d.fallback_from ? "Switched from " + d.fallback_from : "",
    ].filter(Boolean).join(" • ");
  } catch {
    return raw;
  }
}

function Playground({
  workspace,
  onSaved,
}: {
  workspace: string;
  onSaved: () => void;
}) {
  const [models, setModels] = useState<Model[]>([]),
    [selected, setSelected] = useState(["", ""]),
    [preference,setPreference]=useState("balanced"),
    [prompt, setPrompt] = useState(""),
    [thread, setThread] = useState<{ role: string; content: string }[]>([]),
    [temperature, setTemperature] = useState(0),
    [limit, setLimit] = useState(256),
    [elapsed, setElapsed] = useState([0, 0]),
    [catalogueReady, setCatalogueReady] = useState(false),
    [reasons, setReasons] = useState(["", ""]),
    [resolved, setResolved] = useState(["", ""]),
    [responses, setResponses] = useState(["", ""]),
    [errors, setErrors] = useState(["", ""]),
    [busy, setBusy] = useState(false),
    [saving, setSaving] = useState(false),
    [complete, setComplete] = useState(false),
    [error, setError] = useState("");
  const controllers = useRef<AbortController[]>([]);
  const lastPrompt = useRef("");
  useEffect(() => {
    api<Model[]>("/api/models")
      .then((m) => {
        setModels(m);
        setSelected([m[0]?.id || "", ""]);
        setCatalogueReady(true);
      })
      .catch((e) => setError(e.message));
    return () => controllers.current.forEach((c) => c.abort());
  }, []);
  async function send() {
    if (!prompt.trim() || !selected[0]) return;
    setElapsed([0, 0]);
    setBusy(true);
    setComplete(false);
    setReasons(["", ""]);
    setResolved(["", ""]);
    setResponses(["", ""]);
    setErrors(["", ""]);
    setError("");
    lastPrompt.current = prompt;
    controllers.current = [];
    await Promise.all(
      selected.map(async (model, index) => {
        if (!model) return;
        const controller = new AbortController();
        controllers.current.push(controller);
        const start = performance.now();
        try {
          const response = await fetch("/backend/v1/chat/completions", {
            method: "POST",
            credentials: "include",
            signal: controller.signal,
            headers: {
              "Content-Type": "application/json",
              "X-Workspace-ID": workspace,
            },
            body: JSON.stringify({
              model,
              messages: [...thread, { role: "user", content: prompt }],
              ...(model==="smart"?{preference}:{}),
              stream: !["verified", "adaptive-consensus"].includes(model),
              temperature:
                model === "verified" ||
                model === "smart" || model === "local-smart" ||
                model.startsWith("adaptive")
                  ? 0
                  : temperature,
              max_tokens: model === "verified" ? Math.min(limit, 128) : limit,
            }),
          });
          if (model === "verified" || model === "adaptive-consensus") {
            const result = await response.json();
            if (!response.ok)
              throw new Error(
                typeof result.detail === "string"
                  ? result.detail
                  : "Verification failed",
              );
            setResolved((prev) =>
              prev.map((v, i) => (i === index ? result.model : v)),
            );
            setResponses((prev) =>
              prev.map((v, i) =>
                i === index ? result.choices[0].message.content : v,
              ),
            );
            setReasons((prev) =>
              prev.map((v, i) =>
                i === index ? result.modelaxis.explanation : v,
              ),
            );
          } else
            await readSSE(
              response,
              (text) =>
                setResponses((prev) =>
                  prev.map((r, i) => (i === index ? r + text : r)),
                ),
              (name) =>
                setResolved((prev) =>
                  prev.map((r, i) => (i === index ? name : r)),
                ),
              (reason) =>
                setReasons((prev) => prev.map((r, i) => i === index ? reason : r)),
            );
          setElapsed((prev) =>
            prev.map((v, i) =>
              i === index
                ? Math.max(1, Math.round(performance.now() - start))
                : v,
            ),
          );
        } catch (e) {
          setErrors((prev) =>
            prev.map((r, i) =>
              i === index
                ? (e as Error).name === "AbortError"
                  ? "Stopped by you."
                  : (e as Error).message
                : r,
            ),
          );
        }
      }),
    );
    setBusy(false);
    setComplete(true);
  }
  async function save() {
    setSaving(true);
    setError("");
    try {
      await api(`/api/workspaces/${workspace}/conversations`, {
        method: "POST",
        body: JSON.stringify({
          title: lastPrompt.current.slice(0, 100),
          messages: [
            ...thread,
            { role: "user", content: lastPrompt.current },
            ...responses
              .map((content, i) => ({
                role: "assistant",
                model: resolved[i] || selected[i],
                content,
              }))
              .filter((x, i) => x.content && !errors[i]),
          ],
        }),
      });
      onSaved();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSaving(false);
    }
  }
  return (
    <>
      {error && (
        <div className="error" role="alert">
          {error}
        </div>
      )}
      <div className="compare-controls">
        {[0, 1].map((i) => (
          <label key={i}>
            {i === 0 ? "Primary model" : "Compare with (optional)"}
            <select
              disabled={busy || !catalogueReady}
              aria-label={i === 0 ? "Primary model" : "Comparison model"}
              value={selected[i]}
              onChange={(e) => {
                const value = e.target.value;
                setResolved(["", ""]);
                setResponses(["", ""]);
                setErrors(["", ""]);
                setElapsed([0, 0]);
                setReasons(["", ""]);
                setSelected((prev) =>
                  prev.map((v, n) => (n === i ? value : v)),
                );
                setComplete(false);
              }}
            >
              {i === 1 && <option value="">Single model</option>}
              <option value="smart">Smart · automatic selection</option>
              <optgroup label="Manual selection">
              {models.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name} · {m.provider}
                </option>
              ))}
              </optgroup>
              <optgroup label="Studio experiments">
              {["ollama/qwen2.5:1.5b", "ollama/qwen2.5:3b"].every((n) =>
                models.some((m) => m.id === n),
              ) && (
                <>
                  <option value="adaptive-consensus">Adaptive · checked</option>
                  <option value="adaptive">Adaptive · streaming</option>
                </>
              )}
              <option value="local-smart">
                Local Smart · tools + qualified model
              </option>
              <option value="auto">Auto · evaluation-driven</option>
              {["qwen2.5:3b", "gemma3:1b", "llama3.2:3b", "qwen2.5:1.5b"].every(
                (id) => models.some((m) => m.id === "ollama/" + id),
              ) && <option value="verified">Verified · local consensus</option>}
              </optgroup>
            </select>
          </label>
        ))}
      </div>
      <div className="split">
        <label>
          Temperature
          <select
            disabled={busy}
            value={temperature}
            onChange={(e) => setTemperature(Number(e.target.value))}
          >
            {[0, 0.2, 0.5, 0.7, 1].map((v) => (
              <option key={v}>{v}</option>
            ))}
          </select>
        </label>
        <label>
          Output token limit
          <select
            disabled={busy}
            value={limit}
            onChange={(e) => setLimit(Number(e.target.value))}
          >
            {[32, 128, 256, 512, 1024, 2048].map((v) => (
              <option key={v}>{v}</option>
            ))}
          </select>
        </label>
      </div>
      {selected.includes("smart") && <div style={{marginBlock:16}}>
        <label>Routing preference
        <select disabled={busy} value={preference} onChange={e=>setPreference(e.target.value)}>
          <option value="balanced">Balanced</option><option value="quality">Quality first</option><option value="latency">Speed first</option><option value="cost">Cost first</option>
        </select></label>
        <p>Smart uses local tools or a configured routing policy. Smart checks model versions, workspace limits and measured quality. Preferences break ties when eligible alternatives exist. Temperature is fixed at zero.</p>
      </div>}
      {selected.some((m) => m.startsWith("adaptive")) && (
        <p role="note">
          Adaptive uses temperature zero. Checked mode can consult two local
          models. Streaming requires an eligible text model before the first
          token. Estimates are experimental.
        </p>
      )}
      {thread.length > 0 && (
        <details>
          <summary>{thread.length / 2} earlier {thread.length === 2 ? "turn" : "turns"} · session context</summary>
          {thread.map((t, i) => (
            <p key={i}>
              <b>{t.role}</b> {t.content}
            </p>
          ))}
        </details>
      )}
      {thread.length > 0 && (
        <Button
          variant="outline"
          style={{ margin: "12px 10px 12px 0" }}
          disabled={busy}
          onClick={() => {
            setThread([]);
            setPrompt("");
            setComplete(false);
            setResponses(["", ""]);
            setElapsed([0, 0]);
            setResolved(["", ""]);
            setErrors(["", ""]);
          }}
        >
          New thread
        </Button>
      )}
      {complete &&
        !busy &&
        !selected[1] &&
        selected[0] !== "verified" &&
        !errors[0] &&
        responses[0] &&
        thread.length < 96 && (
          <Button
            style={{ marginBlock: 12 }}
            onClick={() => {
              setThread([
                ...thread,
                { role: "user", content: lastPrompt.current },
                { role: "assistant", content: responses[0] },
              ]);
              setPrompt("");
              setComplete(false);
              setResponses(["", ""]);
              setResolved(["", ""]);
              setElapsed([0, 0]);
            }}
          >
            Ask a follow-up
          </Button>
        )}
      {selected.includes("local-smart") && (
        <p role="note" style={{ fontSize: 14, lineHeight: 1.6 }}>
          Local Smart resolves exact calculations, unit conversions and case
          changes locally. Other requests require a qualified Qwen3 4B.
          Temperature is zero.
        </p>
      )}
      {selected.includes("verified") && (
        <p role="note">
          Verified runs up to four local models before displaying a short
          answer. Temperature 0, at most 128 tokens. Agreement can still be
          wrong.
        </p>
      )}
      <div
        className="response-grid"
        style={!selected[1] ? { gridTemplateColumns: "1fr" } : undefined}
      >
        {selected.map(
          (model, i) =>
            model && (
              <section className="response-panel" key={i}>
                <header>
                  <span>
                    {(model === "verified" || model === "adaptive-consensus") &&
                    resolved[i]
                      ? resolved[i] + " · " + routingReason(reasons[i])
                      : (model === "auto" ||
                            model === "adaptive" ||
                            model === "local-smart" || model==="smart") &&
                          resolved[i]
                        ? (model === "smart" ? "Smart" : model === "local-smart"
                            ? "Local Smart"
                            : model === "auto"
                              ? "Auto"
                              : "Adaptive") +
                          " → " +
                          resolved[i]
                        : model}
                  </span>
                  <span className="muted">
                    {busy
                      ? model === "verified" || model === "adaptive-consensus"
                        ? "Checking…"
                        : "Streaming…"
                      : responses[i]
                        ? "Response received"
                        : "Ready"}
                  </span>
                  {elapsed[i] > 0 && (
                    <small>{elapsed[i].toLocaleString()} ms total</small>
                  )}
                </header>
                {model === "smart" && reasons[i] && (
                  <p className="muted" aria-label="Routing explanation">{routingReason(reasons[i])}</p>
                )}
                {errors[i] && (
                  <div role="alert" style={{ color: "var(--error)" }}>
                    {errors[i]}
                  </div>
                )}
                <div className={responses[i] ? "" : "placeholder"}>
                  {responses[i] ? (
                    <MarkdownResponse text={responses[i]} />
                  ) : busy ? (
                    "Waiting for the provider…"
                  ) : (
                    "A useful comparison starts with a good question. Your response will appear here."
                  )}
                </div>
              </section>
            ),
        )}
      </div>
      <form
        className="composer"
        onSubmit={(e) => {
          e.preventDefault();
          send();
        }}
      >
        <textarea
          aria-label="Prompt"
          placeholder="What would you like to explore?"
          maxLength={32000}
          value={prompt}
          disabled={busy}
          onChange={(e) => {
            setPrompt(e.target.value);
            setComplete(false);
          }}
          onKeyDown={(e) => {
            if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
              e.preventDefault();
              if (!busy) send();
            }
          }}
        />
        <div>
          <span>
            Ctrl / ⌘ + Enter to send · Responses are not saved automatically
          </span>
          <div style={{ display: "flex", gap: 8 }}>
            {complete && !errors.some(Boolean) && responses.some(Boolean) && (
              <Button
                type="button"
                variant="outline"
                disabled={saving}
                onClick={save}
              >
                {saving ? "Saving…" : "Save conversation"}
              </Button>
            )}
            {busy ? (
              <Button
                type="button"
                variant="outline"
                onClick={() => controllers.current.forEach((c) => c.abort())}
              >
                Stop
              </Button>
            ) : (
              <Button disabled={!prompt.trim() || !selected[0]} type="submit">
                Run prompt
              </Button>
            )}
          </div>
        </div>
      </form>
      <p className="small muted" style={{ marginTop: 15 }}>
        Prompts go to the selected provider. Saved conversations are visible to
        your workspace. Local models must be running in Ollama.
      </p>
    </>
  );
}
