import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { MapPin, Plus, Search, UserPlus } from "lucide-react";
import { customersApi, locationsApi } from "../api/endpoints";
import { ApiError } from "../api/client";
import type { BirthTimeAccuracy, Customer, LocationCandidate } from "../types/api";
import { ErrorBanner, formatBirthTime, normalizeBirthTimeInput, StatusBadge, SuccessBanner } from "../components/StatusBadge";

export function CustomersPage() {
  const [items, setItems] = useState<Customer[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<string | null>(null);
  const [okMsg, setOkMsg] = useState<string | null>(null);

  // Create customer modal state
  const [showCreate, setShowCreate] = useState(false);
  const [fullName, setFullName] = useState("");
  const [mobile, setMobile] = useState("");
  const [email, setEmail] = useState("");
  const [dob, setDob] = useState("");
  const [birthTime, setBirthTime] = useState("");
  const [accuracy, setAccuracy] = useState<BirthTimeAccuracy>("exact");
  const [birthPlace, setBirthPlace] = useState("");
  const [latitude, setLatitude] = useState<string>("");
  const [longitude, setLongitude] = useState<string>("");
  const [timezone, setTimezone] = useState("Asia/Kolkata");
  const [prefLang, setPrefLang] = useState("hi");
  const [occupation, setOccupation] = useState("");
  const [education, setEducation] = useState("");
  const [maritalStatus, setMaritalStatus] = useState("");
  const [gender, setGender] = useState("");
  const [locResults, setLocResults] = useState<LocationCandidate[]>([]);
  const [dupCandidates, setDupCandidates] = useState<Array<Record<string, any>> | null>(null);
  const [saving, setSaving] = useState(false);

  async function loadCustomers(q = search, pg = page) {
    setLoading(true);
    setErr(null);
    try {
      const res = await customersApi.list(q, pg, 15);
      setItems(res.items);
      setTotal(res.total);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to load customers");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadCustomers(search, page);
  }, [page]);

  async function handleLocationLookup() {
    if (birthPlace.trim().length < 2) return;
    setErr(null);
    try {
      const s = await locationsApi.search(birthPlace.trim(), 5);
      setLocResults(s.results || []);
      if (s.results && s.results.length > 0) {
        const first = s.results[0];
        setLatitude(String(first.latitude));
        setLongitude(String(first.longitude));
        setTimezone(first.iana_timezone || "Asia/Kolkata");
        if (first.display_name) setBirthPlace(first.display_name);
      } else {
        const resolved = await locationsApi.resolve(birthPlace.trim());
        setLatitude(String(resolved.latitude));
        setLongitude(String(resolved.longitude));
        setTimezone(resolved.iana_timezone || "Asia/Kolkata");
      }
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Location resolution failed");
    }
  }

  async function submitCustomer(allowDuplicate = false) {
    setErr(null);
    setOkMsg(null);
    setSaving(true);
    try {
      const payload: Record<string, any> = {
        full_name: fullName.trim(),
        mobile_number: mobile.trim(),
        preferred_language: prefLang,
        birth_time_accuracy: accuracy,
        allow_duplicate: allowDuplicate,
      };
      if (email.trim()) payload.email = email.trim();
      if (dob) payload.date_of_birth = dob;
      if (birthTime && accuracy !== "unknown") payload.birth_time = normalizeBirthTimeInput(birthTime);
      if (birthPlace.trim()) payload.birth_place = birthPlace.trim();
      if (latitude && longitude) {
        payload.latitude = Number(latitude);
        payload.longitude = Number(longitude);
      }
      if (timezone.trim()) payload.iana_timezone = timezone.trim();
      if (occupation.trim()) payload.occupation = occupation.trim();
      if (education.trim()) payload.education = education.trim();
      if (maritalStatus.trim()) payload.marital_status = maritalStatus.trim();
      if (gender.trim()) payload.gender = gender.trim();

      const created = await customersApi.create(payload);
      setOkMsg(`Customer created: ${created.full_name} (${created.customer_code})`);
      setShowCreate(false);
      setDupCandidates(null);
      setFullName("");
      setMobile("");
      setEmail("");
      setBirthPlace("");
      setLatitude("");
      setLongitude("");
      await loadCustomers(search, 1);
    } catch (e) {
      if (e instanceof ApiError && e.code === "POTENTIAL_DUPLICATE_CUSTOMER") {
        setDupCandidates(e.details?.potential_duplicates || []);
        setErr(e.message);
      } else {
        setErr(e instanceof ApiError ? e.message : "Failed to create customer");
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="grid" style={{ gap: "1rem" }}>
      <div className="between">
        <div>
          <h1>Customers &amp; Birth Intake</h1>
          <p className="muted" style={{ margin: 0 }}>
            Real customer directory from <code>GET /api/v1/customers</code> ({total} records accessible)
          </p>
        </div>
        <button type="button" className="btn btn-primary" onClick={() => setShowCreate(true)}>
          <UserPlus size={16} /> New Customer Intake
        </button>
      </div>

      <ErrorBanner error={err} onClose={() => setErr(null)} />
      <SuccessBanner message={okMsg} onClose={() => setOkMsg(null)} />

      <div className="card">
        <form
          className="row"
          onSubmit={(e) => {
            e.preventDefault();
            setPage(1);
            void loadCustomers(search, 1);
          }}
        >
          <input
            style={{ flex: 1, minWidth: 240 }}
            placeholder="Search by full name, mobile number, or customer code..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <button type="submit" className="btn btn-secondary">
            <Search size={15} /> Search
          </button>
        </form>

        <div className="table-wrap" style={{ marginTop: "1rem" }}>
          <table>
            <thead>
              <tr>
                <th>Code</th>
                <th>Full Name</th>
                <th>Mobile</th>
                <th>Birth Details</th>
                <th>Language</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {items.length === 0 ? (
                <tr>
                  <td colSpan={6} className="muted" style={{ textAlign: "center", padding: "1.4rem" }}>
                    {loading ? "Loading customers..." : "No customers match your query."}
                  </td>
                </tr>
              ) : (
                items.map((c) => (
                  <tr key={c.id}>
                    <td>
                      <code>{c.customer_code}</code>
                    </td>
                    <td>
                      <strong>{c.full_name}</strong>
                      <div className="muted">{c.occupation || c.email || "-"}</div>
                    </td>
                    <td>{c.mobile_number}</td>
                    <td>
                      <div>
                        {c.date_of_birth || "DOB missing"} • {formatBirthTime(c.birth_time)}{" "}
                        <StatusBadge value={c.birth_time_accuracy} />
                      </div>
                      <div className="muted">{c.birth_place || "No birth place"}</div>
                    </td>
                    <td>{c.preferred_language.toUpperCase()}</td>
                    <td>
                      <Link to={`/customers/${c.id}`} className="btn btn-sm btn-primary">
                        Open 360°
                      </Link>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <div className="between" style={{ marginTop: "0.9rem" }}>
          <span className="muted">
            Page {page} • Showing {items.length} of {total}
          </span>
          <div className="row">
            <button
              type="button"
              className="btn btn-sm btn-secondary"
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
            >
              Previous
            </button>
            <button
              type="button"
              className="btn btn-sm btn-secondary"
              disabled={page * 15 >= total}
              onClick={() => setPage((p) => p + 1)}
            >
              Next
            </button>
          </div>
        </div>
      </div>

      {showCreate && (
        <div className="modal-backdrop">
          <div className="modal-panel" style={{ maxWidth: 760 }}>
            <div className="between" style={{ marginBottom: "0.75rem" }}>
              <h3>New Customer &amp; Birth Profile Intake</h3>
              <button
                type="button"
                className="btn btn-sm btn-secondary"
                onClick={() => {
                  setShowCreate(false);
                  setDupCandidates(null);
                }}
              >
                Close
              </button>
            </div>

            {dupCandidates && dupCandidates.length > 0 && (
              <div className="alert alert-warn">
                <strong>Potential Duplicate Customer Detected (HTTP 409):</strong>
                <ul style={{ margin: "0.4rem 0" }}>
                  {dupCandidates.map((d, idx) => (
                    <li key={idx}>
                      {d.full_name} ({d.customer_code}) — {d.masked_mobile}{" "}
                      <Link to={`/customers/${d.customer_id}`} className="btn btn-sm btn-secondary">
                        Open Existing
                      </Link>
                    </li>
                  ))}
                </ul>
                <button type="button" className="btn btn-sm btn-gold" onClick={() => submitCustomer(true)}>
                  Create Anyway (allow_duplicate = true)
                </button>
              </div>
            )}

            <form
              onSubmit={(e) => {
                e.preventDefault();
                void submitCustomer(false);
              }}
              className="grid"
            >
              <div className="grid-3">
                <div className="field">
                  <label>Full Name *</label>
                  <input required minLength={2} value={fullName} onChange={(e) => setFullName(e.target.value)} />
                </div>
                <div className="field">
                  <label>Mobile Number *</label>
                  <input required placeholder="+9198XXXXXXXX" value={mobile} onChange={(e) => setMobile(e.target.value)} />
                </div>
                <div className="field">
                  <label>Email</label>
                  <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
                </div>
              </div>

              <div className="grid-3">
                <div className="field">
                  <label>Date of Birth</label>
                  <input type="date" value={dob} onChange={(e) => setDob(e.target.value)} />
                </div>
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
                  <input
                    type="time"
                    disabled={accuracy === "unknown"}
                    value={birthTime}
                    onChange={(e) => setBirthTime(e.target.value)}
                  />
                </div>
              </div>

              <div className="field">
                <label>Birth Place (City, State, Country)</label>
                <div className="row">
                  <input
                    style={{ flex: 1 }}
                    placeholder="e.g., Jaipur, Rajasthan, India"
                    value={birthPlace}
                    onChange={(e) => setBirthPlace(e.target.value)}
                  />
                  <button type="button" className="btn btn-secondary" onClick={handleLocationLookup}>
                    <MapPin size={15} /> Resolve Lat/Lon &amp; TZ
                  </button>
                </div>
                {locResults.length > 1 && (
                  <select
                    style={{ marginTop: "0.35rem" }}
                    onChange={(e) => {
                      const picked = locResults[Number(e.target.value)];
                      if (picked) {
                        setBirthPlace(picked.display_name || birthPlace);
                        setLatitude(String(picked.latitude));
                        setLongitude(String(picked.longitude));
                        setTimezone(picked.iana_timezone);
                      }
                    }}
                  >
                    <option value="">Select matched location...</option>
                    {locResults.map((r, i) => (
                      <option key={i} value={i}>
                        {r.display_name || r.name} ({r.latitude}, {r.longitude} • {r.iana_timezone})
                      </option>
                    ))}
                  </select>
                )}
              </div>

              <div className="grid-3">
                <div className="field">
                  <label>Latitude</label>
                  <input type="number" step="0.0001" value={latitude} onChange={(e) => setLatitude(e.target.value)} />
                </div>
                <div className="field">
                  <label>Longitude</label>
                  <input type="number" step="0.0001" value={longitude} onChange={(e) => setLongitude(e.target.value)} />
                </div>
                <div className="field">
                  <label>IANA Timezone</label>
                  <input value={timezone} onChange={(e) => setTimezone(e.target.value)} />
                </div>
              </div>

              <div className="grid-4">
                <div className="field">
                  <label>Preferred Language</label>
                  <select value={prefLang} onChange={(e) => setPrefLang(e.target.value)}>
                    <option value="hi">Hindi (hi)</option>
                    <option value="hinglish">Hinglish</option>
                    <option value="en">English (en)</option>
                  </select>
                </div>
                <div className="field">
                  <label>Gender</label>
                  <select value={gender} onChange={(e) => setGender(e.target.value)}>
                    <option value="">--</option>
                    <option value="male">Male</option>
                    <option value="female">Female</option>
                    <option value="other">Other</option>
                  </select>
                </div>
                <div className="field">
                  <label>Marital Status</label>
                  <input value={maritalStatus} onChange={(e) => setMaritalStatus(e.target.value)} />
                </div>
                <div className="field">
                  <label>Occupation</label>
                  <input value={occupation} onChange={(e) => setOccupation(e.target.value)} />
                </div>
              </div>

              <div className="field">
                <label>Education</label>
                <input value={education} onChange={(e) => setEducation(e.target.value)} />
              </div>

              <div className="row" style={{ justifyContent: "flex-end", marginTop: "0.5rem" }}>
                <button type="submit" className="btn btn-primary" disabled={saving}>
                  <Plus size={15} /> {saving ? "Saving..." : "Save Customer"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
