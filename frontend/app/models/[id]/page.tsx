"use client";
import { use, useState, useEffect } from "react";
import Link from "next/link";
import { api, Model } from "@/lib/api";
import { Button } from "@/components/ui/button";
export default function Detail({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const [model, setModel] = useState<Model>(),
    [error, setError] = useState("");
  useEffect(() => {
    api<Model[]>("/api/models")
      .then((ms) => {
        const m = ms.find((x) => x.id === decodeURIComponent(id));
        if (!m) throw Error("Model not found");
        setModel(m);
      })
      .catch((e) => setError(e.message));
  }, [id]);
  return (
    <div className="page">
      <Link className="small muted" href="/models">
        Models / {model?.provider || "Details"}
      </Link>
      {error ? (
        <div className="error">{error}</div>
      ) : !model ? (
        <div className="skeleton" />
      ) : (
        <>
          <div className="page-header" style={{ marginTop: 32 }}>
            <span className="badge">
              {model.local ? "Local inference" : "Cloud inference · BYOK"}
            </span>
            <h1 style={{ marginTop: 20 }}>{model.name}</h1>
            <p>
              Access through the ModelAxis Chat Completions endpoint, with
              workspace budgets and request accounting.
            </p>
            <Button asChild>
              <Link href="/workspace/playground">Open playground</Link>
            </Button>
          </div>
          <div className="split">
            <div className="panel">
              <h2>Connection details</h2>
              <p className="small muted">Model identifier</p>
              <code>{model.id}</code>
              <div className="status-row">
                <span>Input / million tokens</span>
                <strong>${model.input_micros}</strong>
              </div>
              <div className="status-row">
                <span>Output / million tokens</span>
                <strong>${model.output_micros}</strong>
              </div>
              <p className="small muted" style={{ marginTop: 18 }}>
                Context length and measured quality are not reported until
                verified for this deployment.
              </p>
            </div>
            <div className="panel">
              <h2>Before your first request</h2>
              <p className="muted">
                {model.local
                  ? "Start Ollama and pull this model on the inference host. The gateway connects to the operator-configured Ollama endpoint."
                  : "Add your OpenAI key in workspace settings. Provider charges are paid directly through that account."}
              </p>
              <pre>
                <code>
                  {model.local
                    ? `ollama pull ${model.name}`
                    : "Settings → Providers → OpenAI"}
                </code>
              </pre>
              <Link className="link small" href="/docs">
                Read the connection guide
              </Link>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
