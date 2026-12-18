import React, { useEffect, useState } from "react";
import { Activity, BookOpen, RefreshCw, Search } from "lucide-react";
import { astrologyApi, integrationsApi } from "../api/endpoints";
import { ApiError } from "../api/client";
import { ErrorBanner, StatusBadge } from "../components/StatusBadge";

export function SystemHealthPage() {
  const [providers, setProviders] = useState<Array<Record<string, any>>>([]);
  const [usage, setUsage] = useState<Record<string, any> | null>(null);
  const [modules, setModules] = useState<Array<Record<string, any>>>([]);
  const [sources, setSources] = useState<Array<Record<string, any>>>([]);
  const [kbQuery, setKbQuery] = useState("");
  const [kbResults, setKbResults] = useState<Array<Record<string, any>>>([]);
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  async function loadAll() {
    setLoading(true);
    setErr(null);
    try {
      const [p, u, m, k] = await Promise.all([
        integrationsApi.providers(),
        integrationsApi.usage(25),
        astrologyApi.modules(),
        integrationsApi.knowledgeSources(),
      ]);
      setProviders(p.providers || []);
      setUsage(u);
      setModules(m || []);
      setSources(k.documents || k.sources || []);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to load system telemetry");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadAll();
  }, []);

  async function handleKbSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!kbQuery.trim()) return;
    try {
      const res = await integrationsApi.knowledgeSearch(kbQuery.trim());
      setKbResults(res.results || res.chunks || []);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Knowledge search failed");
    }
  }

  return (
    <div className="grid" style={{ gap: "1.2rem" }}>
      <div className="between">
        <div>
          <h1>
            <Activity size={21} style={{ verticalAlign: "middle" }} /> Astrology Providers, Usage &amp; Knowledge Base
          </h1>
          <p className="muted" style={{ margin: 0 }}>
            Live provider health, DB API usage telemetry, 19 module capabilities, and classical RAG sources.
          </p>
        </div>
        <button type="button" className="btn btn-secondary" onClick={loadAll} disabled={loading}>
          <RefreshCw size={15} /> Refresh
        </button>
      </div>

      <ErrorBanner error={err} onClose={() => setErr(null)} />

      <div className="grid-2">
        <div className="card">
          <h3>Configured Astrology Providers</h3>
          <div className="table-wrap" style={{ marginTop: "0.6rem" }}>
            <table>
              <thead>
                <tr><th>Provider</th><th>Status</th><th>Configured</th></tr>
              </thead>
              <tbody>
                {providers.map((pr, i) => (
                  <tr key={i}>
                    <td><strong>{pr.provider || pr.name}</strong></td>
                    <td><StatusBadge value={pr.status || (pr.healthy ? "healthy" : "unconfigured")} /></td>
                    <td>{String(pr.configured ?? pr.enabled ?? true)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card">
          <h3>API Usage Telemetry (From DB)</h3>
          <div className="table-wrap" style={{ marginTop: "0.6rem" }}>
            <table>
              <thead>
                <tr><th>Provider</th><th>Total Calls</th><th>Est. Cost (USD)</th></tr>
              </thead>
              <tbody>
                {(usage?.summary_by_provider || []).map((u: any, i: number) => (
                  <tr key={i}>
                    <td><strong>{u.provider}</strong></td>
                    <td>{u.total_calls}</td>
                    <td>${u.total_estimated_cost_usd}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div className="card">
        <h3>
          <BookOpen size={17} style={{ verticalAlign: "middle" }} /> Verified Knowledge Base &amp; Classical RAG Search
        </h3>
        <form onSubmit={handleKbSearch} className="row" style={{ marginTop: "0.65rem" }}>
          <input
            style={{ flex: 1 }}
            placeholder="Search verified astrological rules, Bhava significations, Vimshottari, KP rules..."
            value={kbQuery}
            onChange={(e) => setKbQuery(e.target.value)}
          />
          <button type="submit" className="btn btn-primary">
            <Search size={15} /> Search Knowledge
          </button>
        </form>
        {kbResults.length > 0 && (
          <div className="grid" style={{ marginTop: "0.85rem" }}>
            {kbResults.map((r, i) => (
              <div key={i} className="card-ivory">
                <strong>{r.source_title || r.title || "Rule Chunk"}</strong>
                <div style={{ fontSize: "0.84rem", marginTop: "0.25rem" }}>{r.content || r.chunk_text}</div>
              </div>
            ))}
          </div>
        )}
        <div className="muted" style={{ marginTop: "0.75rem" }}>
          Indexed Verified Sources: {sources.length} • Registered Astrology Catalog Modules: {modules.length}
        </div>
      </div>
    </div>
  );
}
