"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { BarChart3, Check, Server } from "lucide-react";
import { Button } from "./ui/button";
import { api } from "@/lib/api";
export function PublicInfo({ page }: { page: string }) {
  const [status, setStatus] = useState<Record<string, string>>(),
    [error, setError] = useState("");
  useEffect(() => {
    if (page === "status")
      api<Record<string, string>>("/api/status")
        .then(setStatus)
        .catch((e) => setError(e.message));
  }, [page]);
  if (page === "docs")
    return (
      <div className="page">
        <div className="page-header">
          <div className="eyebrow">DEVELOPER DOCUMENTATION</div>
          <h1>One endpoint. A familiar workflow.</h1>
          <p>Connect a provider, create a key, and send your first request.</p>
        </div>
        <div className="docs">
          <aside>
            {[
              ["Quickstart", "quickstart"],
              ["Streaming", "streaming"],
              ["Routing & failover", "routing"],
              ["Budgets & privacy", "privacy"],
              ["Evaluation data", "evaluation"],
            ].map(([n, id]) => (
              <a key={id} href={"#" + id}>
                {n}
              </a>
            ))}
            <a
              href="http://localhost:8000/docs"
              target="_blank"
              rel="noreferrer"
            >
              Local OpenAPI reference
            </a>
          </aside>
          <article>
            <h2 id="quickstart">Make your first request</h2>
            <p>
              Start the API and web app using the repository README. Pull a
              configured model with Ollama, then create a workspace API key in
              the console.
            </p>
            <pre>{`pip install openai\nollama pull qwen2.5:0.5b`}</pre>
            <pre>{`import os\nfrom openai import OpenAI\n\nclient = OpenAI(\n    base_url="http://localhost:8000/v1",\n    api_key=os.environ["MODELAXIS_API_KEY"],\n)\nresponse = client.chat.completions.create(\n    model="ollama/qwen2.5:0.5b",\n    messages=[{"role": "user", "content": "What is a good API?"}],\n)\nprint(response.choices[0].message.content)`}</pre>
            <h2 id="streaming">Stream a response</h2>
            <p>
              Set <code>stream=True</code>. Standard Chat Completions SSE chunks
              are forwarded. A provider failure after the first chunk is
              surfaced as an error; a second answer is never silently inserted.
            </p>
            <pre>{`stream = client.chat.completions.create(\n    model="ollama/qwen2.5:0.5b",\n    messages=[{"role": "user", "content": "Explain SSE."}],\n    stream=True,\n)\nfor chunk in stream:\n    if chunk.choices:\n        print(chunk.choices[0].delta.content or "", end="")`}</pre>
            <h2 id="routing">Routing & failover</h2>
            <p>
              Use an explicit catalogue model ID, or <code>auto</code> after
              importing observations, training a version, and activating it in
              Adaptive routing. Requests use signed, previously trained
              coefficients to balance predicted cost, latency and reliability
              under your quality constraint. Predictions are not guarantees.
            </p>
            <p>
              Explicit requests can supply{" "}
              <code>
                extra_body=
                {JSON.stringify({
                  fallback_models: ["ollama/another-installed-model"],
                })}
              </code>
              . Automatic routing abstains when no predicted model meets the
              quality floor.
            </p>
            <h2 id="privacy">Budgets & privacy</h2>
            <p>
              API keys are bound to one workspace. Provider secrets are
              encrypted at rest. Request logs exclude prompt and response text.
              Saving a playground conversation is an explicit action and makes
              that conversation visible to workspace members.
            </p>
            <p>
              Budgets are lifetime workspace caps in USD micro-units. Local
              inference has zero provider API cost but still consumes hardware
              resources. BYOK usage is charged by the provider; ModelAxis
              estimates and tracks it, and does not collect payments.
            </p>
            <h2 id="evaluation">Import evaluation observations</h2>
            <p>
              Upload a JSON array with unique prompt/model pairs. Quality must
              be a measured score between zero and one, based on a rubric you
              control. Include at least ten distinct prompts for train/test
              evaluation.
            </p>
            <pre>{`[{\n  "prompt": "Your evaluation prompt",\n  "model": "ollama/qwen2.5:0.5b",\n  "quality": 0.8,\n  "cost_micros": 0,\n  "latency_ms": 1250\n}]\n// Schema illustration only, not benchmark data.`}</pre>
          </article>
        </div>
      </div>
    );
  if (page === "pricing")
    return (
      <div className="page">
        <div className="page-header">
          <div className="eyebrow">TRANSPARENT BY DESIGN</div>
          <h1>Your infrastructure. Your provider bill.</h1>
          <p>
            This release is self-hosted. There is no paid ModelAxis subscription
            or credit purchase flow.
          </p>
        </div>
        <div className="split">
          <div className="panel">
            <span className="badge lime">SELF-HOSTED</span>
            <h2 style={{ marginTop: 24, fontSize: 36 }}>
              $0{" "}
              <span className="muted small">platform fee in this release</span>
            </h2>
            <p className="muted">
              Run the gateway on your own infrastructure. Hosting, hardware, and
              third-party provider charges are separate.
            </p>
            {[
              "Workspace access and API keys",
              "Local and BYOK cloud inference",
              "Usage accounting and budget controls",
              "Evaluation-driven routing experiments",
            ].map((x) => (
              <p key={x} className="small">
                <Check
                  size={15}
                  style={{ display: "inline", marginRight: 10 }}
                />
                {x}
              </p>
            ))}
            <Button asChild>
              <Link href="/auth">Create a workspace</Link>
            </Button>
          </div>
          <div className="panel">
            <h2>How costs work</h2>
            <div className="step">
              <div>
                <strong>Local models</strong>
                <p>No provider API charge. Your compute costs still apply.</p>
              </div>
            </div>
            <div className="step">
              <div>
                <strong>Bring your own key</strong>
                <p>Cloud providers bill your account directly.</p>
              </div>
            </div>
            <div className="step">
              <div>
                <strong>Workspace budget</strong>
                <p>A gateway guardrail based on configured model rates.</p>
              </div>
            </div>
            <div className="notice">
              Commercial plans, Stripe checkout, and purchased credits are not
              available in this release.
            </div>
          </div>
        </div>
      </div>
    );
  if (page === "rankings")
    return (
      <div className="page">
        <div className="page-header">
          <div className="eyebrow">EVIDENCE, NOT HYPE</div>
          <h1>Rankings need a foundation.</h1>
          <p>
            Useful rankings start with a dataset, a scoring rubric, and a
            reproducible run.
          </p>
        </div>
        <div className="empty">
          <BarChart3 size={32} />
          <h2>No public benchmarks published</h2>
          <p>
            No cross-workspace request data or synthetic scores are displayed
            here. Compare your own observations privately in Intelligence
            Studio.
          </p>
          <Button asChild>
            <Link href="/workspace/studio">Open Intelligence Studio</Link>
          </Button>
        </div>
      </div>
    );
  return (
    <div className="page" style={{ maxWidth: 850 }}>
      <div className="page-header">
        <div className="eyebrow">SYSTEM STATUS</div>
        <h1>A direct look at the essentials.</h1>
        <p>
          Live API and database checks for this deployment. Provider inference
          is not probed by this endpoint.
        </p>
      </div>
      {error ? (
        <div className="error" role="alert">
          API unavailable: {error}
        </div>
      ) : !status ? (
        <div className="skeleton" />
      ) : (
        <div className="panel">
          {[
            ["Gateway API", status.api],
            ["Database", status.database],
            ["Provider inference", status.inference],
          ].map(([n, s]) => (
            <div className="status-row" key={n}>
              <span>{n}</span>
              <span className={s === "operational" ? "badge lime" : "badge"}>
                {s}
              </span>
            </div>
          ))}
        </div>
      )}
      <Button variant="outline" onClick={() => location.reload()}>
        Refresh status
      </Button>
    </div>
  );
}
