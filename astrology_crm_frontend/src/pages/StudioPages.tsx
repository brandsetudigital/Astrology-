import { useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export type PreviewDuration = 3 | 6 | 12;
type PreviewPackage = { id: string; name: string; months: PreviewDuration; priceInr: number; available: boolean };
const defaults: PreviewPackage[] = [
  { id: "3m", name: "Three Months Report", months: 3, priceInr: 499, available: true },
  { id: "6m", name: "Six Months Report", months: 6, priceInr: 999, available: true },
  { id: "12m", name: "One Year Report", months: 12, priceInr: 1999, available: true },
];

const key = (userId: string) => "astro-preview-packages:" + userId;

export function readPreviewPackages(userId: string): PreviewPackage[] {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(key(userId)) ?? "null");
    if (!Array.isArray(saved)) return defaults;
    return defaults.map((item) => {
      const entry = saved.find((candidate) => candidate?.id === item.id);
      if (!entry || typeof entry.name !== "string" || !entry.name.trim() ||
        !Number.isFinite(entry.priceInr) || entry.priceInr < 0 || typeof entry.available !== "boolean") return item;
      return { ...item, name: entry.name, priceInr: entry.priceInr, available: entry.available };
    });
  } catch {
    return defaults;
  }
}

export function PackageStudioPage() {
  const { user } = useAuth();
  const userId = user?.id ?? "";
  const [packages, setPackages] = useState(() => readPreviewPackages(userId));
  const [message, setMessage] = useState("");
  function update(id: string, changes: Partial<PreviewPackage>) {
    setMessage("");
    setPackages((current) => current.map((item) => item.id === id ? { ...item, ...changes } : item));
  }
  return <div className="grid">
    <header><h1>Packages and pricing</h1><p className="muted">Configure the packages shown in your staff preview wizard on this browser.</p></header>
    <form className="grid" onSubmit={(event) => {
      event.preventDefault();
      if (packages.some((item) => !item.name.trim() || !Number.isFinite(item.priceInr) || item.priceInr < 0)) {
        setMessage("Enter a valid name and price for each package.");
        return;
      }
      try {
        localStorage.setItem(key(userId), JSON.stringify(packages));
        setMessage("Preview packages saved on this browser.");
      } catch {
        setMessage("Browser storage is unavailable.");
      }
    }}>
      <div className="grid-3">{packages.map((item) => <section key={item.id} className="card grid">
        <h2>{item.months}-month package</h2>
        <label className="field">Package name<input required maxLength={60} value={item.name} onChange={(e) => update(item.id, { name: e.target.value })} /></label>
        <label className="field">Price (INR)<input type="number" required min={0} max={10000000} step=".01" value={Number.isFinite(item.priceInr) ? item.priceInr : ""} onChange={(e) => update(item.id, { priceInr: e.target.valueAsNumber })} /></label>
        <label className="row"><input type="checkbox" style={{ width: "auto" }} checked={item.available} onChange={(e) => update(item.id, { available: e.target.checked })} /> Available in wizard</label>
      </section>)}</div>
      <div className="row"><button className="btn btn-primary">Save preview packages</button><Link className="btn btn-secondary" to="/ebooks/generate">Open wizard</Link></div>
      <div role="status">{message}</div>
    </form>
  </div>;
}
