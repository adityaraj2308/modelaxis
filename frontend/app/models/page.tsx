"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { Box, Search } from "lucide-react";
import { api, Model } from "@/lib/api";
export default function Models() {
  const [models, setModels] = useState<Model[]>([]),
    [error, setError] = useState(""),
    [loading, setLoading] = useState(true),
    [query, setQuery] = useState(""),
    [filter, setFilter] = useState("all"),
    [sort, setSort] = useState("name");
  useEffect(() => {
    api<Model[]>("/api/models")
      .then(setModels)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);
  const shown = models
    .filter(
      (m) =>
        `${m.name} ${m.provider}`.toLowerCase().includes(query.toLowerCase()) &&
        (filter === "all" || m.provider === filter),
    )
    .sort((a, b) =>
      sort === "cost"
        ? a.input_micros - b.input_micros
        : a.name.localeCompare(b.name),
    );
  return (
    <div className="page">
      <div className="page-header">
        <div className="eyebrow">THE MODEL CATALOGUE</div>
        <h1>Find your next model.</h1>
        <p>
          Explore the models configured for this deployment. Local inference and
          cloud APIs, through one consistent interface.
        </p>
      </div>
      <div className="toolbar">
        <input
          aria-label="Search models"
          placeholder="Search models or providers…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <select
          aria-label="Filter provider"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
        >
          <option value="all">All providers</option>
          <option value="ollama">Ollama · local</option>
          <option value="openai">OpenAI · cloud</option>
        </select>
        <select
          aria-label="Sort models"
          value={sort}
          onChange={(e) => setSort(e.target.value)}
        >
          <option value="name">Name A–Z</option>
          <option value="cost">Input price</option>
        </select>
      </div>
      <p className="small muted">
        {loading
          ? "Loading catalogue…"
          : `${shown.length} configured model${shown.length === 1 ? "" : "s"}`}{" "}
        · Availability depends on the connected provider
      </p>
      {error && (
        <div role="alert" className="error">
          {error} <button onClick={() => location.reload()}>Retry</button>
        </div>
      )}
      {loading ? (
        <div className="skeleton" />
      ) : (
        <div className="model-grid">
          {shown.map((m) => (
            <Link
              href={`/models/${encodeURIComponent(m.id)}`}
              className="model-card"
              key={m.id}
            >
              <div className="model-card-top">
                <span className="model-monogram">{m.local ? "L" : "C"}</span>
                <span className="badge">
                  {m.local ? "Local inference" : "Bring your own key"}
                </span>
              </div>
              <h2>{m.name}</h2>
              <p>
                {m.provider} <span aria-hidden="true">/</span> Chat completions
                · Streaming
              </p>
              <div className="model-card-bottom">
                <span className="muted">
                  Input <strong>${m.input_micros} / 1M</strong>
                </span>
                <span className="muted">
                  Output <strong>${m.output_micros} / 1M</strong>
                </span>
              </div>
            </Link>
          ))}
        </div>
      )}
      {!loading && !error && !shown.length && (
        <div className="empty">
          <Search />
          <h2>No matching models</h2>
          <p>Try another search or select a different provider.</p>
        </div>
      )}
      <div className="notice">
        Catalogue entries are deployment configuration, not a live availability
        claim. Local models must be pulled into Ollama. Cloud prices are set by
        the deployment operator; verify them with your provider.
      </div>
    </div>
  );
}
