import React, { useEffect, useState } from "react";
import { Calculator, MapPin, Play } from "lucide-react";
import { astrologyApi, customersApi, locationsApi } from "../api/endpoints";
import { ApiError } from "../api/client";
import type { BirthTimeAccuracy, Customer } from "../types/api";
import { ErrorBanner, normalizeBirthTimeInput, SafeSvgFrame, StatusBadge } from "../components/StatusBadge";

const DIRECT_ENDPOINTS = [
  { key: "/astrology/kundli", label: "Vedic / Janam Kundli" },
  { key: "/astrology/kp", label: "KP System" },
  { key: "/astrology/jaimini", label: "Jaimini Sutras" },
  { key: "/astrology/lal-kitab", label: "Lal Kitab" },
  { key: "/astrology/western", label: "Western Tropical" },
  { key: "/astrology/chinese", label: "Chinese BaZi" },
  { key: "/astrology/varshphal", label: "Tajika Varshphal" },
  { key: "/astrology/panchang", label: "Panchang" },
  { key: "/astrology/dasha", label: "Vimshottari Dasha" },
  { key: "/astrology/transits", label: "Live Gochar / Transits" },
  { key: "/astrology/yogas", label: "Yogas" },
  { key: "/astrology/doshas", label: "Doshas" },
  { key: "/astrology/prashna", label: "Prashna (Horary)" },
  { key: "/astrology/siddhanta", label: "Siddhanta" },
  { key: "/astrology/samhita", label: "Samhita" },
  { key: "/astrology/jatak", label: "Jatak Shastra" },
];

export function CalculatorsPage() {
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [selectedCustId, setSelectedCustId] = useState("");
  const [fullName, setFullName] = useState("");
  const [dob, setDob] = useState("");
  const [birthTime, setBirthTime] = useState("");
  const [accuracy, setAccuracy] = useState<BirthTimeAccuracy>("exact");
  const [place, setPlace] = useState("");
  const [lat, setLat] = useState("");
  const [lon, setLon] = useState("");
  const [tz, setTz] = useState("Asia/Kolkata");
  const [ayanamsa, setAyanamsa] = useState("lahiri");
  const [houseSys, setHouseSys] = useState("whole_sign");
  const [endpoint, setEndpoint] = useState("/astrology/kundli");
  const [businessName, setBusinessName] = useState("");

  // Optional Kundli Milan state
  const [milanOpen, setMilanOpen] = useState(false);
  const [p2Name, setP2Name] = useState("");
  const [p2Dob, setP2Dob] = useState("");
  const [p2Time, setP2Time] = useState("");
  const [p2Lat, setP2Lat] = useState("");
  const [p2Lon, setP2Lon] = useState("");
  const [p2Timezone, setP2Timezone] = useState("");
  const [p2Place, setP2Place] = useState("");

  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [result, setResult] = useState<Record<string, any> | null>(null);

  useEffect(() => {
    void customersApi
      .list("", 1, 30)
      .then((r) => setCustomers(r.items))
      .catch(() => {});
  }, []);

  function pickCustomer(cid: string) {
    setSelectedCustId(cid);
    const c = customers.find((x) => x.id === cid);
    if (!c) return;
    setFullName(c.full_name);
    setDob(c.date_of_birth || "");
    setBirthTime(normalizeBirthTimeInput(c.birth_time));
    setAccuracy(c.birth_time_accuracy);
    setPlace(c.birth_place || "");
    setLat(c.latitude != null ? String(c.latitude) : "");
    setLon(c.longitude != null ? String(c.longitude) : "");
    setTz(c.iana_timezone || "Asia/Kolkata");
  }

  async function resolvePlace(target: "main" | "p2") {
    const query = target === "main" ? place.trim() : p2Place.trim();
    if (!query) return;
    setErr(null);
    try {
      const r = await locationsApi.resolve(query);
      if (target === "main") {
        setLat(String(r.latitude));
        setLon(String(r.longitude));
        setTz(r.iana_timezone);
        if (r.display_name) setPlace(r.display_name);
      } else {
        setP2Timezone(r.iana_timezone);
        setP2Lat(String(r.latitude));
        setP2Lon(String(r.longitude));
        if (r.display_name) setP2Place(r.display_name);
      }
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to resolve location");
    }
  }

  function buildBirthPayload(): Record<string, any> {
    if (selectedCustId && !dob) {
      return { customer_id: selectedCustId, ayanamsa, house_system: houseSys };
    }
    const p: Record<string, any> = {
      ayanamsa,
      house_system: houseSys,
      birth_time_accuracy: accuracy,
      iana_timezone: tz || "Asia/Kolkata",
    };
    if (selectedCustId) p.customer_id = selectedCustId;
    if (fullName.trim()) p.full_name = fullName.trim();
    if (dob) p.date_of_birth = dob;
    if (birthTime && accuracy !== "unknown") p.birth_time = normalizeBirthTimeInput(birthTime);
    if (lat && lon) {
      p.latitude = Number(lat);
      p.longitude = Number(lon);
    }
    return p;
  }

  async function handleRunEndpoint() {
    setErr(null);
    setBusy(true);
    try {
      const res = await astrologyApi.runDirectEndpoint(endpoint, buildBirthPayload());
      setResult(res);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Calculation failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleRunNumerology() {
    setErr(null);
    setBusy(true);
    try {
      const res = await astrologyApi.runDirectEndpoint("/astrology/numerology", {
        customer_id: selectedCustId || undefined,
        full_name: fullName.trim() || undefined,
        date_of_birth: dob || undefined,
        business_name: businessName.trim() || undefined,
      });
      setResult(res);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Numerology calculation failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleRunMilan() {
    if (![dob, p2Dob, lat, lon, p2Lat, p2Lon, tz, p2Timezone].every((value) => value.trim())) {
      setErr("Enter the birth date, coordinates, and timezone for both partners.");
      return;
    }
    setErr(null);
    setBusy(true);
    try {
      const res = await astrologyApi.runDirectEndpoint("/astrology/kundli-milan", {
        bride: {
          full_name: fullName || "Partner 1",
          date_of_birth: dob,
          birth_time: accuracy === "unknown" ? null : normalizeBirthTimeInput(birthTime) || null,
          birth_time_accuracy: accuracy,
          latitude: Number(lat),
          longitude: Number(lon),
          iana_timezone: tz || "Asia/Kolkata",
        },
        groom: {
          full_name: p2Name || "Partner 2",
          date_of_birth: p2Dob,
          birth_time: p2Time ? normalizeBirthTimeInput(p2Time) : null,
          birth_time_accuracy: p2Time ? "exact" : "unknown",
          latitude: Number(p2Lat),
          longitude: Number(p2Lon),
          iana_timezone: p2Timezone.trim(),
        },
      });
      setResult(res);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Kundli Milan calculation failed");
    } finally {
      setBusy(false);
    }
  }

  const vedicLayouts = result?.data?.chart_layouts || result?.chart_layouts;

  return (
    <div className="grid" style={{ gap: "1.2rem" }}>
      <div className="between">
        <div>
          <h1>
            <Calculator size={22} style={{ verticalAlign: "middle" }} /> 19-System Astrology Workbench
          </h1>
          <p className="muted" style={{ margin: 0 }}>
            Execute any backend calculation engine directly with a real CRM customer or resolved birth place.
          </p>
        </div>
      </div>

      <ErrorBanner error={err} onClose={() => setErr(null)} />

      <div className="card">
        <div className="grid-3">
          <div className="field">
            <label>Load Real CRM Customer (Optional)</label>
            <select value={selectedCustId} onChange={(e) => pickCustomer(e.target.value)}>
              <option value="">-- Enter manual birth details --</option>
              {customers.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.full_name} ({c.customer_code})
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>Full Name</label>
            <input value={fullName} onChange={(e) => setFullName(e.target.value)} placeholder="Customer full name" />
          </div>
          <div className="field">
            <label>DOB</label>
            <input type="date" value={dob} onChange={(e) => setDob(e.target.value)} />
          </div>
        </div>

        <div className="grid-4" style={{ marginTop: "0.75rem" }}>
          <div className="field">
            <label>Birth Time Accuracy</label>
            <select value={accuracy} onChange={(e) => setAccuracy(e.target.value as BirthTimeAccuracy)}>
              <option value="exact">exact</option>
              <option value="estimated">estimated</option>
              <option value="unknown">unknown</option>
            </select>
          </div>
          <div className="field">
            <label>Birth Time (HH:MM)</label>
            <input type="time" disabled={accuracy === "unknown"} value={birthTime} onChange={(e) => setBirthTime(e.target.value)} />
          </div>
          <div className="field">
            <label>Ayanamsa</label>
            <select value={ayanamsa} onChange={(e) => setAyanamsa(e.target.value)}>
              <option value="lahiri">lahiri</option>
              <option value="kp">kp</option>
              <option value="raman">raman</option>
              <option value="tropical">tropical</option>
            </select>
          </div>
          <div className="field">
            <label>House System</label>
            <select value={houseSys} onChange={(e) => setHouseSys(e.target.value)}>
              <option value="whole_sign">whole_sign</option>
              <option value="placidus">placidus</option>
              <option value="equal">equal</option>
              <option value="sripati">sripati</option>
            </select>
          </div>
        </div>

        <div className="grid-4" style={{ marginTop: "0.75rem" }}>
          <div className="field">
            <label>Birth Place</label>
            <div className="row">
              <input style={{ flex: 1 }} value={place} onChange={(e) => setPlace(e.target.value)} placeholder="e.g., Jaipur, India" />
              <button type="button" className="btn btn-sm btn-secondary" onClick={() => void resolvePlace("main")}>
                <MapPin size={14} /> Lookup
              </button>
            </div>
          </div>
          <div className="field">
            <label>Latitude</label>
            <input type="number" step="0.0001" value={lat} onChange={(e) => setLat(e.target.value)} />
          </div>
          <div className="field">
            <label>Longitude</label>
            <input type="number" step="0.0001" value={lon} onChange={(e) => setLon(e.target.value)} />
          </div>
          <div className="field">
            <label>Timezone</label>
            <input value={tz} onChange={(e) => setTz(e.target.value)} />
          </div>
        </div>

        <div className="row" style={{ marginTop: "1rem", paddingTop: "0.85rem", borderTop: "1px solid var(--border)" }}>
          <select style={{ width: 250 }} value={endpoint} onChange={(e) => setEndpoint(e.target.value)}>
            {DIRECT_ENDPOINTS.map((ep) => (
              <option key={ep.key} value={ep.key}>
                {ep.label}
              </option>
            ))}
          </select>
          <button type="button" className="btn btn-primary" disabled={busy} onClick={handleRunEndpoint}>
            <Play size={15} /> {busy ? "Calculating..." : "Calculate Selected Module"}
          </button>
          <input
            style={{ width: 180 }}
            placeholder="Business name (Numerology)"
            value={businessName}
            onChange={(e) => setBusinessName(e.target.value)}
          />
          <button type="button" className="btn btn-gold" disabled={busy} onClick={handleRunNumerology}>
            Run Numerology
          </button>
          <button type="button" className="btn btn-secondary" onClick={() => setMilanOpen((o) => !o)}>
            {milanOpen ? "Hide Kundli Milan" : "Open Kundli Milan"}
          </button>
        </div>

        {milanOpen && (
          <div className="card-ivory" style={{ marginTop: "1rem" }}>
            <h4>Partner 2 (for 36-Point Ashtakoot Kundli Milan)</h4>
            <div className="grid-4" style={{ marginTop: "0.5rem" }}>
              <input placeholder="Partner 2 Name" value={p2Name} onChange={(e) => setP2Name(e.target.value)} />
              <input type="date" value={p2Dob} onChange={(e) => setP2Dob(e.target.value)} />
              <input type="time" value={p2Time} onChange={(e) => setP2Time(e.target.value)} />
              <div className="row">
                <input style={{ flex: 1 }} placeholder="Place" value={p2Place} onChange={(e) => setP2Place(e.target.value)} />
                <button type="button" className="btn btn-sm btn-secondary" onClick={() => void resolvePlace("p2")}>
                  Find
                </button>
              </div>
              <input placeholder="Lat" value={p2Lat} onChange={(e) => setP2Lat(e.target.value)} />
              <input placeholder="Lon" value={p2Lon} onChange={(e) => setP2Lon(e.target.value)} />
              <input aria-label="Partner 2 timezone" placeholder="IANA timezone" value={p2Timezone} onChange={(e) => setP2Timezone(e.target.value)} />
              <button type="button" className="btn btn-primary" disabled={busy} onClick={handleRunMilan}>
                Compute 36-Guna Milan
              </button>
            </div>
          </div>
        )}
      </div>

      {result && (
        <div className="grid" style={{ gap: "1rem" }}>
          {vedicLayouts && (
            <div className="grid-2">
              <SafeSvgFrame title="North Indian D1 SVG" svg={vedicLayouts.north_indian_svg} />
              <SafeSvgFrame title="South Indian D1 SVG" svg={vedicLayouts.south_indian_svg} />
            </div>
          )}
          <div className="card">
            <div className="between" style={{ marginBottom: "0.5rem" }}>
              <h3>Real Backend JSON Output</h3>
              {result.status && <StatusBadge value={result.status} />}
            </div>
            <pre
              style={{
                background: "#0b1220",
                color: "#e2e8f0",
                padding: "1rem",
                borderRadius: 8,
                overflow: "auto",
                maxHeight: 480,
                fontSize: "0.8rem",
              }}
            >
              {JSON.stringify(result, null, 2)}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
}
