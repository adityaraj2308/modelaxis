"use client";
import { useState, useEffect, useRef } from "react";
import { api, money } from "@/lib/api";
import "./operator.css";
type Resource = {
  kind: string;
  id: string;
  label: string;
  blocked: boolean;
  admin?: boolean;
  provider?: string;
  pricing?: number[];
  capabilities?: string[];
  members?: number;
  spent?: number;
  budget?: number;
};
type RecordRow = Record<string, string | number>;
type Snapshot = {
  totals: Record<string, number>;
  users: Resource[];
  workspaces: Resource[];
  models: Resource[];
  providers: Resource[];
  health: RecordRow[];
  subscriptions: RecordRow[];
  billing: RecordRow[];
  qualification: RecordRow[];
  policies: RecordRow[];
  usage: RecordRow[];
  jobs: RecordRow[];
  events: RecordRow[];
};
const sections = [
  "Users",
  "Workspaces",
  "Providers",
  "Models",
  "Usage",
  "Health",
  "Policies",
  "Qualification",
  "Subscriptions",
  "Billing",
  "Jobs",
  "Events",
] as const;
type Section = (typeof sections)[number];
export default function Operator() {
  const [data, setData] = useState<Snapshot>(),
    [section, setSection] = useState<Section>("Users"),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [pending, setPending] = useState<{ item: Resource; action: string }>(),
    [query, setQuery] = useState(""),
    [notice, setNotice] = useState("");
  const modal = useRef<HTMLDialogElement>(null);
  const [page,setPage]=useState(1);
  async function refresh(q: string, next=1) {
    setBusy(true);
    setError("");
    try {
      setData(
        await api<Snapshot>("/api/admin/operations?page="+next+"&q=" + encodeURIComponent(q)),
      );
      setPage(next);
    } catch (e) {
      setData(undefined);
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => {
    void refresh("");
  }, []);
  function ask(item: Resource, action: string) {
    setPending({ item, action });
    setError("");
    modal.current?.showModal();
  }
  const key = section.toLowerCase() as Exclude<keyof Snapshot, "totals">;
  const rows = data?.[key] || [];
  return (
    <main className="op">
      <header>
        <a href="/workspace">
          ModelAxis <strong> / Operator</strong>
        </a>
        <button disabled={busy} onClick={() => refresh(query)}>
          Refresh
        </button>
      </header>
      <h1>Platform operations</h1>
      {error && <p role="alert">{error}</p>}
      {!data && error === "Authenticator code required" && (
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            const form = e.currentTarget;
            const code = new FormData(form).get("code");
            form.reset();
            setBusy(true);
            try {
              await api("/api/admin/unlock", {
                method: "POST",
                body: JSON.stringify({ code }),
              });
              setNotice("");
              await refresh("");
            } catch (e) {
              setNotice((e as Error).message);
            } finally {
              setBusy(false);
            }
          }}
        >
          <label>
            Authenticator code
            <input
              required
              name="code"
              autoComplete="one-time-code"
              maxLength={6}
              pattern="[0-9]{6}"
              inputMode="numeric"
            />
          </label>
          <button disabled={busy}>Unlock console</button>
        </form>
      )}
      {notice && <p role="status">{notice}</p>}
      {data && (
        <>
          <div className="totals">
            {Object.entries(data.totals).map(([k, v]) => (
              <article key={k}>
                <small>{k}</small>
                <h2>{v.toLocaleString()}</h2>
              </article>
            ))}
          </div>
          <nav aria-label="Operations">
            {sections.map((s) => (
              <button
                disabled={busy}
                aria-pressed={section === s}
                onClick={() => {
                  setSection(s);
                  if(page!==1) void refresh(query,1);
                  setNotice("");
                }}
                key={s}
              >
                {s}
              </button>
            ))}
          </nav>
          <section>
            <h2>{section}</h2>
            {(section === "Users" || section === "Workspaces") && (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  refresh(query);
                }}
              >
                <input
                  aria-label="Search accounts and workspaces"
                  placeholder="Search email or workspace"
                  maxLength={100}
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                />
                <button disabled={busy}>Search</button>
                <button type="button" disabled={busy||page===1} onClick={()=>refresh(query,page-1)}>Previous</button>
                <small>Page {page}</small>
                <button type="button" disabled={busy||!(data as unknown as Record<string,boolean>)["more_"+section.toLowerCase()]} onClick={()=>refresh(query,page+1)}>Next</button>
              </form>
            )}
            {section==="Models" && <details>
              <summary>Register provider model</summary>
              <p>New entries are suspended. Verify provider terms, text and streaming support and pricing before restoring access. Use a new version for price changes.</p>
              <form onSubmit={async e=>{
                e.preventDefault();
                const form=e.currentTarget;
                const fields=new FormData(form);
                const payload=Object.fromEntries(fields);
                form.reset();
                setBusy(true);
                setError("");
                try{
                  await api("/api/admin/registry",{method:"POST",body:JSON.stringify(payload)});
                  setNotice("Model registered in suspended state.");
                  await refresh("");
                }catch(err){setError((err as Error).message)}finally{setBusy(false)}
              }}>
                <label>Provider<select name="provider">{["openai","groq","gemini","deepseek","anthropic"].map(p=><option key={p}>{p}</option>)}</select></label>
                <label>Provider model ID<input name="name" maxLength={80} required/></label>
                <label>Input µUSD per token<input type="number" min="0" step="any" name="input_micros" required/></label>
                <label>Output µUSD per token<input type="number" min="0" step="any" name="output_micros" required/></label>
                <label>Confirm provider/model<input name="confirm" required/></label>
                <label>Current password<input type="password" name="password" autoComplete="current-password" required/></label>
                <button disabled={busy}>Register suspended model</button>
              </form>
            </details>}
            {section === "Billing" && (
              <small>
                Last 100 recorded events · amounts in currency minor units
              </small>
            )}
            {section === "Subscriptions" && (
              <small>
                Up to 100 subscriptions · ending indicates cancellation at
                period end
              </small>
            )}
            {section === "Qualification" && <p>Activation requires an approved signed policy. Registering or restoring a model never qualifies it for Smart.</p>}
            {section === "Policies" && (
              <small>
                First 100 workspace policies · manage activation in the
                authorized workspace
              </small>
            )}
            {section === "Events" && <small>Latest 100 operator actions</small>}
            {section === "Jobs" && <small>Latest 50 training versions</small>}
            {section === "Usage" && (
              <small>
                All recorded gateway requests grouped by final model and status
              </small>
            )}
            {!rows.length && <p>No matching records.</p>}
            {rows.map((row, i) => {
              if ("kind" in row && "blocked" in row) {
                const item = row as Resource;
                return (
                  <div className="oprow" key={item.id}>
                    <div>
                      <b>{item.label}</b>
                      <p>
                        {item.admin
                          ? "Platform administrator"
                          : item.provider || item.kind}{" "}
                        {item.pricing && <span> · {item.pricing.join(" / ")} µUSD per input / output token · {item.capabilities?.join(", ")}</span>}
                          {item.members !== undefined &&
                          " · " +
                            item.members +
                            " members · " +
                            money(item.spent!) +
                            " of " +
                            money(item.budget!)}
                      </p>
                    </div>
                    <small>{item.blocked ? "Suspended" : "Enabled"}</small>
                    {!item.admin && (
                      <div>
                        {item.kind === "user" && (
                          <button onClick={() => ask(item, "revoke")}>
                            Revoke sessions & keys
                          </button>
                        )}{" "}
                        <button
                          onClick={() =>
                            ask(item, item.blocked ? "restore" : "suspend")
                          }
                        >
                          {item.blocked ? "Restore" : "Suspend"}
                        </button>
                      </div>
                    )}
                  </div>
                );
              }
              return (
                <div className="oprow" key={i}>
                  {Object.entries(row).map(([k, v]) => (
                    <div key={k}>
                      <small>{k.replaceAll("_", " ")}</small>
                      <p>{String(v)}</p>
                    </div>
                  ))}
                </div>
              );
            })}
          </section>
        </>
      )}
      <dialog ref={modal} onClose={() => setPending(undefined)}>
        {pending && (
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              const form = e.currentTarget;
              const password = new FormData(form).get("password");
              form.reset();
              setBusy(true);
              try {
                await api("/api/admin/controls", {
                  method: "POST",
                  body: JSON.stringify({
                    kind: pending.item.kind,
                    target: pending.item.id,
                    action: pending.action,
                    password,
                  }),
                });
                setNotice("Change recorded in Events.");
                modal.current?.close();
                await refresh(query);
              } catch (e) {
                setError((e as Error).message);
                modal.current?.close();
              } finally {
                setBusy(false);
              }
            }}
          >
            <h2>Confirm {pending.action}</h2>
            <p>{pending.item.label}</p>
            {pending.item.kind === "user" && (
              <p>Revoked sessions and API keys cannot be restored.</p>
            )}
            <label>
              Administrator password
              <input
                name="password"
                type="password"
                autoComplete="current-password"
                required
              />
            </label>
            <button disabled={busy}>Confirm change</button>
            <button
              type="button"
              disabled={busy}
              onClick={() => modal.current?.close()}
            >
              Cancel
            </button>
          </form>
        )}
      </dialog>
    </main>
  );
}
