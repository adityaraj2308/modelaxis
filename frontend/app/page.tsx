import Link from "next/link";
import { Button } from "@/components/ui/button";
import {
  ArrowUpRight,
  Braces,
  SlidersHorizontal,
  ScanLine,
  Check,
  Terminal,
} from "lucide-react";
export default function Home() {
  return (
    <div className="home">
      <section className="hero">
        <div className="hero-copy">
          <div className="eyebrow">
            <span className="tiny-square" /> THE MODEL INFRASTRUCTURE LAYER
          </div>
          <h1>
            Every model.
            <br />
            <span>One axis.</span>
          </h1>
          <p className="hero-description">
            Local or cloud. One considered interface.
            <br />
            Connect your models, compare their answers, and put every inference
            decision in focus.
          </p>
          <div className="hero-actions">
            <Button asChild>
              <Link href="/auth">Start building</Link>
            </Button>
            <Button asChild variant="outline">
              <Link href="/models">Explore models</Link>
            </Button>
          </div>
          <div className="hero-note">
            <Check size={15} /> OpenAI-compatible API <span>·</span> Bring your
            own keys
          </div>
        </div>
        <div
          className="axis-visual"
          aria-label="One gateway connecting local and cloud model providers"
        >
          <div className="visual-top">
            <span>REQUEST TO RESPONSE</span>
            <span className="mono">/v1/chat/completions</span>
          </div>
          <div className="diagram">
            <div className="diagram-source">
              <Braces size={22} />
              <span>Your application</span>
            </div>
            <div className="axis-line" />
            <div className="axis-core">
              <svg
                width="42"
                height="42"
                viewBox="0 0 40 40"
                aria-hidden="true"
              >
                <path
                  d="M5 29 20 4l15 25H5Zm7-12 8 19 8-19H12Z"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                />
              </svg>
              <strong>ModelAxis</strong>
              <small>Route with intent</small>
            </div>
            <div className="axis-branches">
              <div>
                <span className="provider-icon">L</span>
                <strong>Local inference</strong>
                <small>Ollama · your hardware</small>
              </div>
              <div>
                <span className="provider-icon">C</span>
                <strong>Cloud inference</strong>
                <small>OpenAI · your credentials</small>
              </div>
            </div>
          </div>
          <div className="visual-bottom">
            <span>
              <ScanLine size={15} /> Workspace-scoped access
            </span>
            <span>
              <SlidersHorizontal size={15} /> Budget-aware routing
            </span>
          </div>
        </div>
      </section>
      <section className="principle-strip">
        <span>
          ONE ENDPOINT.
          <br />
          <strong>More intentional inference.</strong>
        </span>
        <p>
          Choose a model directly, or route against your own evaluation data.
          See what happened, what it cost, and why.
        </p>
        <Link href="/docs">
          Read the API guide <ArrowUpRight size={18} />
        </Link>
      </section>
      <section className="home-section">
        <div className="section-heading">
          <div>
            <div className="eyebrow">A CLEARER CONTROL PLANE</div>
            <h2>
              From first request to
              <br />
              informed decisions.
            </h2>
          </div>
          <p>
            Start small. Keep the controls that matter.
            <br />
            No opaque scores. No manufactured benchmarks.
          </p>
        </div>
        <div className="feature-grid">
          <article>
            <Braces />
            <h3>A familiar API.</h3>
            <p>
              Use a single Chat Completions endpoint across configured local and
              cloud models, with streaming and explicit fallback controls.
            </p>
            <Link href="/docs">Connect your application</Link>
          </article>
          <article>
            <SlidersHorizontal />
            <h3>Your constraints, applied.</h3>
            <p>
              Workspace budgets, revocable API keys, provider credentials, and a
              request ledger keep inference accountable.
            </p>
            <Link href="/workspace">Open your workspace</Link>
          </article>
          <article>
            <ScanLine />
            <h3>Evidence before claims.</h3>
            <p>
              Compare routing strategies on held-out evaluation observations.
              Inspect quality, cost, latency, and abstentions together.
            </p>
            <Link href="/workspace/studio">Explore Intelligence Studio</Link>
          </article>
        </div>
      </section>
      <section className="code-section">
        <div>
          <div className="eyebrow">CHANGE THE ENDPOINT. KEEP BUILDING.</div>
          <h2>
            A shorter path
            <br />
            to your next model.
          </h2>
          <p>
            Use your existing OpenAI client.
            <br />
            Create a workspace key and make your first request.
          </p>
          <Button asChild variant="outline">
            <Link href="/docs">View quickstart</Link>
          </Button>
        </div>
        <div className="code-window">
          <div>
            <Terminal size={16} />
            <span>quickstart.py</span>
            <span>PYTHON</span>
          </div>
          <pre>
            <code>{`import os\nfrom openai import OpenAI\n\nclient = OpenAI(\n    base_url="http://localhost:8000/v1",\n    api_key=os.environ["MODELAXIS_API_KEY"],\n)\n\nresponse = client.chat.completions.create(\n    model="ollama/qwen2.5:0.5b",\n    messages=[{\n        "role": "user",\n        "content": "Explain a good tradeoff."\n    }],\n)`}</code>
          </pre>
        </div>
      </section>
    </div>
  );
}
