import React from "react";

export function StatusBadge({ value }: { value: string | undefined | null }) {
  const v = (value || "unknown").toLowerCase();
  let cls = "badge-neutral";
  if (["approved", "completed", "consultations_completed", "consultation_completed", "ok", "healthy", "connected", "paid", "verified", "active", "sent_sandbox"].includes(v)) {
    cls = "badge-ok";
  } else if (["draft", "under_review", "review_pending", "assigned", "analysis_in_progress", "partial", "scheduled", "medium", "high", "pending"].includes(v)) {
    cls = "badge-warn";
  } else if (["rejected", "failed", "unavailable", "urgent", "overdue", "cancelled"].includes(v)) {
    cls = "badge-err";
  } else if (["new", "details_completed", "analysis_completed", "remedies_approved", "needs_input"].includes(v)) {
    cls = "badge-info";
  }
  return <span className={`badge ${cls}`}>{v.replace(/_/g, " ")}</span>;
}

export function ErrorBanner({ error, onClose }: { error: string | null; onClose?: () => void }) {
  if (!error) return null;
  return (
    <div className="alert alert-err between">
      <span>{error}</span>
      {onClose && (
        <button type="button" className="btn btn-sm btn-secondary" onClick={onClose}>
          Dismiss
        </button>
      )}
    </div>
  );
}

export function SuccessBanner({ message, onClose }: { message: string | null; onClose?: () => void }) {
  if (!message) return null;
  return (
    <div className="alert alert-ok between">
      <span>{message}</span>
      {onClose && (
        <button type="button" className="btn btn-sm btn-secondary" onClick={onClose}>
          OK
        </button>
      )}
    </div>
  );
}

export function SafeSvgFrame({ title, svg }: { title: string; svg?: string | null }) {
  return (
    <div className="svg-frame">
      <div style={{ fontWeight: 700, color: "var(--navy)", marginBottom: "0.45rem", fontSize: "0.86rem" }}>
        {title}
      </div>
      {svg && svg.includes("<svg") ? (
        <img src={"data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg)} alt={title} style={{ display: "block", maxWidth: "100%", margin: "auto" }} />
      ) : (
        <div className="muted" style={{ padding: "1.5rem 0" }}>
          Chart not returned for this birth accuracy / calculation.
        </div>
      )}
    </div>
  );
}

export function formatAstroLabel(val: unknown): string {
  if (val == null) return "-";
  if (typeof val === "string" || typeof val === "number" || typeof val === "boolean") {
    return String(val) || "-";
  }
  if (typeof val === "object") {
    const obj = val as Record<string, unknown>;
    if (typeof obj.name === "string" && obj.name) {
      return typeof obj.paksha === "string" && obj.paksha ? `${obj.name} (${obj.paksha})` : obj.name;
    }
    if (typeof obj.lord === "string" && obj.lord) return obj.lord;
    return JSON.stringify(obj);
  }
  return "-";
}

export function normalizeBirthTimeInput(val?: string | null): string {
  if (!val) return "";
  return val.trim().slice(0, 5);
}

export function formatBirthTime(val?: string | null): string {
  const short = normalizeBirthTimeInput(val);
  return short || "Unknown";
}
