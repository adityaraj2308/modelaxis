"use client";
import { useState, useEffect } from "react";
import { api } from "@/lib/api";
import { Button } from "./ui/button";
export function ProviderConnections({ workspace }: { workspace: string }) {
  const [types, setTypes] = useState<string[]>([]),
    [provider, setProvider] = useState("gemini"),
    [result, setResult] = useState(""),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  useEffect(() => {
    api<string[]>("/api/provider-types")
      .then(setTypes)
      .catch((e) => setError(e.message));
  }, []);
  async function submit(method: string, key?: string) {
    setBusy(true);
    setError("");
    try {
      await api(`/api/workspaces/${workspace}/credentials/${provider}`, {
        method,
        body: key ? JSON.stringify({ key }) : undefined,
      });
      setResult(
        method === "DELETE"
          ? "Credential removed and cache invalidated."
          : "Credential encrypted and saved.",
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="panel">
      <h2>Provider connections</h2>
      <p className="muted small">
        Add your own credentials. Model listings and prices are configured by
        the operator; a saved key does not imply model availability.
      </p>
      {error && (
        <div className="error" role="alert">
          {error}
        </div>
      )}
      {result && (
        <div className="notice" role="status">
          {result}
        </div>
      )}
      <form
        className="inline-form"
        onSubmit={(e) => {
          e.preventDefault();
          const form = e.currentTarget;
          submit("POST", String(new FormData(form).get("key"))).then(() =>
            form.reset(),
          );
        }}
      >
        <label>
          Provider
          <select
            value={provider}
            onChange={(e) => setProvider(e.target.value)}
          >
            {types.map((p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </select>
        </label>
        {provider !== "ollama" && (
          <label>
            API key
            <input
              name="key"
              type="password"
              minLength={10}
              autoComplete="off"
              required
            />
          </label>
        )}
        <Button disabled={busy || provider === "ollama"}>
          Save credential
        </Button>
      </form>
      <div className="page-actions">
        <Button
          variant="outline"
          disabled={busy}
          onClick={async () => {
            setBusy(true);
            setError("");
            try {
              const r = await api<Record<string, unknown>>(
                `/api/workspaces/${workspace}/providers/${provider}/probe`,
                { method: "POST" },
              );
              setResult(
                `${r.available ? "Reachable" : "Unavailable"} · ${r.scope}`,
              );
            } catch (e) {
              setError((e as Error).message);
            } finally {
              setBusy(false);
            }
          }}
        >
          Check connection
        </Button>
        <Button
          variant="ghost"
          disabled={busy || provider === "ollama"}
          onClick={() => submit("DELETE")}
        >
          Remove credential
        </Button>
      </div>
    </section>
  );
}
