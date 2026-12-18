import React, { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Compass, Download, HeartHandshake, MapPin, Play, ShieldAlert, Sparkles, TrendingUp, Wand2 } from "lucide-react";
import { astrologyApi, casesApi, customersApi, lifeAnalysisApi, locationsApi } from "../api/endpoints";
import { ApiError, postDownloadPdf } from "../api/client";
import type { BirthTimeAccuracy, CaseItem, Customer, LocationCandidate } from "../types/api";
import { ErrorBanner, formatAstroLabel, normalizeBirthTimeInput, SafeSvgFrame, StatusBadge } from "../components/StatusBadge";

export type KundaliViewMode = "generate" | "analysis" | "planets" | "dasha" | "gochar" | "life";

export function KundaliExplorerPage({ mode }: { mode: KundaliViewMode }) {
  const [searchParams] = useSearchParams();
  const initialCustomerId = searchParams.get("customerId") || "";

  const [customers, setCustomers] = useState<Customer[]>([]);
  const [cases, setCases] = useState<CaseItem[]>([]);
  const [custId, setCustId] = useState("");
  const [caseId, setCaseId] = useState("");
  const [fullName, setFullName] = useState("");
  const [dob, setDob] = useState("");
  const [birthTime, setBirthTime] = useState("");
  const [accuracy, setAccuracy] = useState<BirthTimeAccuracy>("unknown");
  const [place, setPlace] = useState("");
  const [lat, setLat] = useState("");
  const [lon, setLon] = useState("");
  const [tz, setTz] = useState("Asia/Kolkata");
  const [ayanamsa, setAyanamsa] = useState("lahiri");
  const [language, setLanguage] = useState("hi");
  const [question, setQuestion] = useState("");
  const [locationChoices, setLocationChoices] = useState<LocationCandidate[]>([]);

  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [vedicRes, setVedicRes] = useState<Record<string, any> | null>(null);
  const [gocharRes, setGocharRes] = useState<Record<string, any> | null>(null);
  const [panditRes, setPanditRes] = useState<Record<string, any> | null>(null);
  const [lifeRes, setLifeRes] = useState<Record<string, any> | null>(null);
  const [reportInput, setReportInput] = useState<Record<string, any> | null>(null);
  const readingMode = mode === "generate" || mode === "analysis" || mode === "life";

  useEffect(() => {
    void Promise.all([customersApi.list("", 1, 50), casesApi.list({ page: 1, page_size: 50 })])
      .then(([cu, ca]) => {
        setCustomers(cu.items);
        setCases(ca.items);
        const preferred = cu.items.find((x) => x.id === initialCustomerId);
        if (preferred) selectCustomer(preferred);
      })
      .catch(() => {});
  }, [initialCustomerId]);

  function selectCustomer(c: Customer) {
    setCustId(c.id);
    setFullName(c.full_name);
    setDob(c.date_of_birth || "");
    setBirthTime(normalizeBirthTimeInput(c.birth_time));
    setAccuracy(c.birth_time ? c.birth_time_accuracy : "unknown");
    setPlace(c.birth_place || "");
    setLocationChoices([]);
    setLat(c.latitude != null ? String(c.latitude) : "");
    setLon(c.longitude != null ? String(c.longitude) : "");
    setTz(c.iana_timezone || "Asia/Kolkata");
    if (c.preferred_language) setLanguage(c.preferred_language);
  }

  function selectPlace(location: LocationCandidate) {
    setLat(String(location.latitude));
    setLon(String(location.longitude));
    setTz(location.iana_timezone);
    setPlace(location.display_name || [location.city || location.name, location.state, location.country].filter(Boolean).join(", ") || place);
    setLocationChoices([]);
    setErr(null);
  }

  async function resolvePlace() {
    const { results } = await locationsApi.search(place.trim());
    if (results.length === 1) {
      selectPlace(results[0]);
      return results[0];
    }
    setLocationChoices(results);
    setErr(results.length ? "List se sahi janm sthan chuniye." : "Janm sthan nahi mila. Shehar, rajya aur desh likhkar dobara try karein.");
    return null;
  }

  async function buildPayload(): Promise<Record<string, any> | null> {
    const payload: Record<string, any> = {
      ayanamsa,
      birth_time_accuracy: birthTime ? accuracy : "unknown",
      iana_timezone: tz || "Asia/Kolkata",
      language,
    };
    if (question.trim()) payload.question = question.trim();
    if (custId && !dob) {
      payload.customer_id = custId;
    } else {
      if (custId) payload.customer_id = custId;
      if (fullName.trim()) payload.full_name = fullName.trim();
      if (dob) payload.date_of_birth = dob;
      if (place.trim()) payload.birth_place = place.trim();
      if (birthTime && accuracy !== "unknown") payload.birth_time = normalizeBirthTimeInput(birthTime);
      if (lat && lon) {
        payload.latitude = Number(lat);
        payload.longitude = Number(lon);
      } else if (place.trim()) {
        const location = await resolvePlace();
        if (!location) return null;
        payload.birth_place = location.display_name || payload.birth_place;
        payload.latitude = location.latitude;
        payload.longitude = location.longitude;
        payload.iana_timezone = location.iana_timezone;
      }
    }
    return payload;
  }

  async function downloadCustomerPdf() {
    if (!reportInput) return;
    setErr(null);
    setBusy(true);
    try {
      const { blob, filename } = await postDownloadPdf(
        "/astrology/pandit-reading/pdf",
        reportInput,
        "Kundali_Jeevan_Darpan.pdf"
      );
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Failed to generate customer PDF");
    } finally {
      setBusy(false);
    }
  }

  async function runCalculation() {
    setErr(null);
    if (readingMode && !custId && (!fullName.trim() || !dob || place.trim().length < 2)) {
      setErr("Naam, janm ki tareekh aur janm sthan bhariye.");
      return;
    }
    setReportInput(null);
    setPanditRes(null);
    setVedicRes(null);
    setGocharRes(null);
    setLifeRes(null);
    setBusy(true);
    try {
      const payload = await buildPayload();
      if (!payload) return;
      const pandit = readingMode ? await astrologyApi.panditReading(payload) : null;
      if (pandit) {
        setPanditRes(pandit);
        setReportInput(payload);
      }
      if (!pandit || pandit.person_profile?.birth_time_accuracy !== "unknown") {
        const [ved, goc] = await Promise.all([
          astrologyApi.runDirectEndpoint("/astrology/vedic", payload),
          astrologyApi.runDirectEndpoint("/astrology/gochar", payload).catch(() => null),
        ]);
        setVedicRes(ved);
        setGocharRes(goc);
      }
      if (mode === "life" && caseId && cases.some((item) => item.id === caseId && item.customer_id === custId)) {
        const life = await lifeAnalysisApi.getLatest(caseId).catch(() => null);
        setLifeRes(life);
      }
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Astronomical calculation failed");
    } finally {
      setBusy(false);
    }
  }

  const data = vedicRes?.data || {};
  const planetsMap: Record<string, any> = data?.chart?.planets || {};
  const dignities: Record<string, any> = data?.planetary_dignities || {};
  const dasha = data?.vimshottari_dasha || {};
  const yogas = data?.yogas_and_doshas?.yogas || [];
  const doshas = data?.yogas_and_doshas?.doshas || [];
  const panchang = data?.birth_panchang || {};

  const titles: Record<KundaliViewMode, string> = {
    generate: "Pandit-ji Janam Kundali, Rashi & Jeevan Vishleshan",
    analysis: "Kundali Analysis — Rashi, Swabhav, Yogas, Doshas & Upay",
    planets: "Planetary Positions (Nine Grahas, Degrees, Nakshatra, Pada & Retrograde)",
    dasha: "Vimshottari Mahadasha, Antardasha & Current Period Analysis",
    gochar: "Live Gochar (Planetary Transit) Analysis",
    life: "Complete Personalized Life Analysis Explorer",
  };

  return (
    <div className="grid" style={{ gap: "1.15rem" }}>
      <div className="between">
        <div>
          <h1>
            <Compass size={21} style={{ verticalAlign: "middle" }} /> {titles[mode]}
          </h1>
          <p className="muted" style={{ margin: 0 }}>
            Real calculations via Swiss Ephemeris / Local Astronomy Engine + Pandit-ji Traditional Jeevan Vishleshan &amp; Upay.
          </p>
        </div>
      </div>

      <ErrorBanner error={err} onClose={() => setErr(null)} />

      <form className="card" onSubmit={(event) => { event.preventDefault(); void runCalculation(); }}>
        <div className="grid-3">
          <div className="field">
            <label htmlFor="reading-name">Naam</label>
            <input id="reading-name" autoComplete="off" maxLength={150} value={fullName} onChange={(e) => { setCustId(""); setFullName(e.target.value); }} />
          </div>
          <div className="field">
            <label htmlFor="reading-dob">Janm ki tareekh</label>
            <input id="reading-dob" type="date" value={dob} onChange={(e) => { setCustId(""); setDob(e.target.value); }} />
          </div>
          <div className="field">
            <label htmlFor="reading-place">Janm sthan</label>
            <input id="reading-place" placeholder="Jaipur, Rajasthan, India" maxLength={200} value={place} onChange={(e) => {
              setPlace(e.target.value);
              setCustId("");
              setLat("");
              setLon("");
              setLocationChoices([]);
            }} />
          </div>
        </div>
        {locationChoices.length > 0 && (
          <fieldset className="grid" style={{ marginTop: "0.75rem" }}>
            <legend>Sahi janm sthan chuniye</legend>
            {locationChoices.map((location) => (
              <button key={`${location.latitude},${location.longitude}`} className="btn btn-secondary" type="button" disabled={busy} onClick={() => selectPlace(location)}>
                <MapPin size={14} /> {location.display_name || [location.city || location.name, location.state, location.country].filter(Boolean).join(", ")}
              </button>
            ))}
          </fieldset>
        )}
        <details style={{ marginTop: "0.75rem" }}>
          <summary>Janm samay, saved customer aur report language</summary>
        <div className="grid-4" style={{ marginTop: "0.75rem" }}>
          <div className="field">
            <label>Select Customer</label>
            <select
              value={custId}
              onChange={(e) => {
                const picked = customers.find((x) => x.id === e.target.value);
                if (picked) selectCustomer(picked);
                else {
                  setCustId("");
                  setCaseId("");
                  setFullName("");
                  setDob("");
                  setPlace("");
                  setBirthTime("");
                  setAccuracy("unknown");
                  setLat("");
                  setLon("");
                  setTz("Asia/Kolkata");
                  setLocationChoices([]);
                }
              }}
            >
              <option value="">Naya janm vivaran</option>
              {customers.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.full_name} ({c.customer_code})
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>Accuracy &amp; Birth Time</label>
            <div className="row">
              <select style={{ width: 110 }} value={accuracy} onChange={(e) => setAccuracy(e.target.value as BirthTimeAccuracy)}>
                <option value="exact">exact</option>
                <option value="estimated">estimated</option>
                <option value="unknown">unknown</option>
              </select>
              <input
                type="time"
                style={{ flex: 1 }}
                disabled={accuracy === "unknown"}
                value={birthTime}
                onChange={(e) => setBirthTime(e.target.value)}
              />
            </div>
          </div>
        </div>

        <div className="grid-4" style={{ marginTop: "0.75rem" }}>
          <div className="field">
            <label>Latitude / Longitude</label>
            <div className="row">
              <input type="number" step="0.0001" placeholder="Lat" value={lat} onChange={(e) => setLat(e.target.value)} />
              <input type="number" step="0.0001" placeholder="Lon" value={lon} onChange={(e) => setLon(e.target.value)} />
            </div>
          </div>
          <div className="field">
            <label>Language (Pandit-ji Report)</label>
            <select value={language} onChange={(e) => setLanguage(e.target.value)}>
              <option value="hi">हिन्दी (Hindi)</option>
              <option value="hinglish">Hinglish (Simple Hindi-English)</option>
              <option value="en">English</option>
            </select>
          </div>
          <div className="field">
            <label>Ayanamsa &amp; TZ</label>
            <div className="row">
              <select style={{ width: 110 }} value={ayanamsa} onChange={(e) => setAyanamsa(e.target.value)}>
                <option value="lahiri">Lahiri</option>
                <option value="kp">KP</option>
                <option value="raman">Raman</option>
                <option value="tropical">Tropical</option>
              </select>
              <input style={{ flex: 1 }} value={tz} onChange={(e) => setTz(e.target.value)} />
            </div>
          </div>
        </div>

        <div className="row" style={{ marginTop: "0.75rem", alignItems: "flex-end" }}>
          <div className="field" style={{ flex: 1 }}>
            <label>Main Question / Life Problem (Optional — Career, Shaadi, Paisa, Mental Peace...)</label>
            <input
              placeholder="e.g. Job mein rukawat aa rahi hai / business ya shaadi ke baare mein batayein"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
            />
          </div>
        </div>
        </details>
        <div className="row" style={{ marginTop: "0.75rem" }}>
          <button type="submit" className="btn btn-gold" disabled={busy}>
            <Play size={15} /> {busy ? "Report taiyar ho rahi hai…" : "Kundli aur Jeevan Report banayein"}
          </button>
        </div>

        {mode === "life" && (
          <div className="row" style={{ marginTop: "0.75rem" }}>
            <div className="field" style={{ flex: 1 }}>
              <label>Select Consultation Case for Persisted Life Analysis</label>
              <select value={caseId} onChange={(e) => setCaseId(e.target.value)}>
                <option value="">Optional consultation case</option>
                {cases.filter((ca) => ca.customer_id === custId).map((ca) => (
                  <option key={ca.id} value={ca.id}>
                    {ca.case_number} — {ca.case_type} ({ca.case_status})
                  </option>
                ))}
              </select>
            </div>
            {caseId && (
              <Link to={`/cases/${caseId}`} className="btn btn-secondary" style={{ alignSelf: "flex-end" }}>
                Open Case Workbench
              </Link>
            )}
          </div>
        )}

        {(accuracy !== "exact" || !birthTime) && (
          <div className="alert alert-warn" style={{ marginTop: "0.75rem", marginBottom: 0 }}>
            {accuracy === "unknown" || !birthTime
              ? "Janm samay ke bina tareekh par aadharit Kundli milegi. Lagna, sahi ansh aur dasha ke liye samay chahiye."
              : "Anumanit janm samay ke karan lagna aur dasha mein badlav ho sakta hai."}
          </div>
        )}
      </form>

      {/* Pandit-ji Human Consultation View */}
      {panditRes && (
        <div className="grid" style={{ gap: "1rem" }}>
          <div className="cosmic-hero">
            <div className="between" style={{ alignItems: "flex-start" }}>
              <div>
                <div style={{ fontSize: "0.76rem", color: "#d4af37", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em" }}>
                  Pandit-ji Samagra Kundali Darpan • {panditRes.person_profile?.full_name}
                </div>
                <h2 style={{ marginTop: "0.25rem", marginBottom: "0.45rem", color: "#fff" }}>
                  Janam Rashi: {panditRes.person_profile?.janam_rashi}
                </h2>
                <p style={{ margin: 0, color: "#e2e8f0", lineHeight: 1.55, fontSize: "0.95rem" }}>
                  {panditRes.pandit_opening}
                </p>
              </div>
              <div className="row">
                <button type="button" className="btn btn-gold btn-sm" disabled={busy} onClick={() => void downloadCustomerPdf()}>
                  <Download size={14} /> Customer PDF Download Karein
                </button>
                <Link to="/ebooks/generate" className="btn btn-secondary btn-sm">
                  <Wand2 size={14} /> Full PDF eBook Banayein
                </Link>
              </div>
            </div>
            <div className="row" style={{ marginTop: "0.85rem", flexWrap: "wrap" }}>
              {panditRes.person_profile?.sun_sign && <span className="badge badge-info">Surya Rashi: {panditRes.person_profile.sun_sign}</span>}
              {panditRes.person_profile?.rashi_lord && <span className="badge badge-info">Rashi Swami: {panditRes.person_profile.rashi_lord}</span>}
              {panditRes.person_profile?.birth_time_accuracy !== "unknown" && <span className="badge badge-info">Lagna: {panditRes.person_profile?.lagna}</span>}
            </div>
          </div>

          {/* 1. About Person & Rashi Swabhav */}
          <div className="card grid" style={{ gap: "0.7rem" }}>
            <h3><Sparkles size={18} style={{ verticalAlign: "middle", color: "#b8860b" }} /> Kundli ke janm sanket</h3>
            <p style={{ margin: 0, lineHeight: 1.65, fontSize: "0.95rem" }}>
              {panditRes.about_person?.rashi_personality}
            </p>
            {panditRes.about_person?.core_needs && (
              <div className="card-ivory" style={{ borderLeft: "4px solid #321b69" }}>
                <strong>Aapko Jeevan Mein Kya Chahiye:</strong> {panditRes.about_person.core_needs}
              </div>
            )}
            {(panditRes.about_person?.chart_highlights || []).length > 0 && (
              <div className="grid" style={{ gap: "0.45rem" }}>
                {panditRes.about_person.chart_highlights.map((note: string, idx: number) => (
                    <div key={idx} className="card-ivory" style={{ lineHeight: 1.5 }}>{note}</div>
                ))}
              </div>
            )}
            {(panditRes.about_person?.positive_yogas || []).length > 0 && (
              <div className="grid-2">
                {panditRes.about_person.positive_yogas.map((y: any, idx: number) => (
                  <div key={idx} className="card-ivory">
                    <strong>✨ {y.name}</strong>
                    <div className="muted" style={{ marginTop: "0.2rem" }}>{y.description}</div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* 2. Present Life — What is happening now */}
          <div className="card grid" style={{ gap: "0.75rem" }}>
            <div className="between">
              <h3><HeartHandshake size={18} style={{ verticalAlign: "middle", color: "#321b69" }} /> Abhi kin baaton par dhyan dein?</h3>
              {panditRes.current_life?.active_mahadasha?.lord && <span className="badge badge-warn">
                Dasha: {panditRes.current_life?.active_mahadasha?.lord} / {panditRes.current_life?.active_antardasha?.lord}
              </span>}
            </div>
            <p style={{ margin: 0, fontWeight: 600 }}>{panditRes.current_life?.summary}</p>
            <div className="grid-2">
              {(panditRes.current_life?.life_cards || []).length > 0
                ? panditRes.current_life.life_cards.map((lc: any, i: number) => (
                    <div key={i} className="card-ivory grid" style={{ gap: "0.25rem", lineHeight: 1.55 }}>
                      <strong>{lc.area}</strong>
                      <span>{lc.text}</span>
                    </div>
                  ))
                : (panditRes.current_life?.themes || []).map((t: string, i: number) => (
                    <div key={i} className="card-ivory" style={{ lineHeight: 1.55 }}>{t}</div>
                  ))}
            </div>
            {(panditRes.current_life?.priorities || []).length > 0 && (
              <div className="card-ivory">
                <strong>Aaj Ke Liye Mukhya Salah (Priorities):</strong>
                <ul style={{ marginBottom: 0, marginTop: "0.35rem" }}>
                  {panditRes.current_life.priorities.map((pr: string, idx: number) => (
                    <li key={idx}>{pr}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          {/* 3. Future Outlook */}
          <div className="card grid" style={{ gap: "0.75rem" }}>
            <h3><TrendingUp size={18} style={{ verticalAlign: "middle", color: "#15803d" }} /> Aage kin baaton ko dekhein?</h3>
            {!panditRes.future_outlook?.horizons?.length && <div className="muted">{panditRes.future_outlook?.summary}</div>}
            <div className="grid-2">
              {(panditRes.future_outlook?.horizons || []).map((h: any, idx: number) => (
                <div key={idx} className="card-ivory grid" style={{ gap: "0.35rem" }}>
                  <div className="between">
                    <strong>{h.horizon_label}</strong>
                    <span className="muted">{h.start_date} → {h.end_date}</span>
                  </div>
                  {h.applicable_dasha && <div className="muted">
                    Dasha: {h.applicable_dasha?.mahadasha} / {h.applicable_dasha?.antardasha}
                  </div>}
                  {h.plain_summary && <div>{h.plain_summary}</div>}
                  {h.plain_caution && <div className="muted">{h.plain_caution}</div>}
                  {(h.traditional_opportunities || []).map((op: string, j: number) => (
                    <div key={j} style={{ fontSize: "0.86rem" }}>• <strong>Shubh Sanket:</strong> {op}</div>
                  ))}
                  {(h.traditional_challenges || []).map((ch: string, j: number) => (
                    <div key={j} style={{ fontSize: "0.86rem", color: "#92400e" }}>• <strong>Savdhani:</strong> {ch}</div>
                  ))}
                </div>
              ))}
            </div>
          </div>

          {/* 4. Issues / Doshas & How to Fix Them (Upay) */}
          <div className="card grid" style={{ gap: "0.85rem" }}>
            <h3><ShieldAlert size={18} style={{ verticalAlign: "middle", color: "#b91c1c" }} /> Dikkat kahan aati hai aur kya kar sakte hain?</h3>
            {panditRes.issues_and_remedies?.dosha_summary && (
              <div className="card-ivory" style={{ fontWeight: 600 }}>
                {panditRes.issues_and_remedies.dosha_summary}
              </div>
            )}
            {(panditRes.issues_and_remedies?.daily_habits || []).length > 0 && (
              <div className="card-ivory">
                <strong>Rozana Karne Yogya Aasaan Aadat (Free Practical Steps):</strong>
                <ul style={{ marginBottom: 0, marginTop: "0.35rem" }}>
                  {panditRes.issues_and_remedies.daily_habits.map((dh: string, i: number) => (
                    <li key={i}>{dh}</li>
                  ))}
                </ul>
              </div>
            )}
            <div className="grid-2">
              {(panditRes.issues_and_remedies?.doshas || []).map((d: any, idx: number) => (
                <div key={idx} className={d.present ? "alert alert-warn" : "card-ivory"} style={{ marginBottom: 0 }}>
                  <div className="between">
                    <strong>{d.name}</strong>
                    <span className={`badge ${d.present ? "badge-warn" : "badge-ok"}`}>
                      {d.present ? "Active Dosha" : "Mitigated / Inactive"}
                    </span>
                  </div>
                  <div style={{ fontSize: "0.84rem", marginTop: "0.25rem" }}>{d.description}</div>
                </div>
              ))}
            </div>

            <div className="grid" style={{ gap: "0.7rem" }}>
              {(panditRes.issues_and_remedies?.remedies || []).map((rem: any) => (
                <div key={rem.remedy_code} className="card-ivory grid" style={{ gap: "0.35rem", borderLeft: "4px solid #d4af37" }}>
                  <div className="between">
                    <strong>🙏 {rem.remedy_name}</strong>
                    <span className="badge badge-ok">{rem.related_planet} • {rem.estimated_cost}</span>
                  </div>
                  <div className="muted"><strong>Kyon Bataya Gaya:</strong> {rem.why_suggested}</div>
                  <div><strong>Mantra:</strong> <code>{rem.mantra_text}</code> ({rem.repetition_count})</div>
                  <div><strong>Vidhi (Kaise Karein):</strong> {rem.instructions}</div>
                  <div className="muted"><strong>Din / Samay:</strong> {rem.day_and_time} • <strong>Avadhi:</strong> {rem.duration}</div>
                  <div style={{ fontSize: "0.82rem", color: "#92400e" }}><strong>Savdhani:</strong> {rem.precautions}</div>
                </div>
              ))}
            </div>

            <div className="muted" style={{ fontSize: "0.8rem" }}>
              <strong>Note:</strong> {panditRes.disclaimer}
            </div>
          </div>
        </div>
      )}

      {/* Technical Kundali & Dasha Section */}
      {vedicRes && (
        <>
          <div className="grid-4">
            <div className="stat-card">
              <div className="stat-label">Lagna / Ascendant</div>
              <div className="stat-value" style={{ fontSize: "1.2rem" }}>{data.lagna || "Omitted"}</div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Janam Rashi (Moon)</div>
              <div className="stat-value" style={{ fontSize: "1.2rem" }}>{data.janam_rashi || data.moon_sign || "-"}</div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Sun Sign &amp; Nakshatra</div>
              <div className="stat-value" style={{ fontSize: "1.1rem" }}>
                {data.sun_sign || "-"} • {data.janam_nakshatra || "-"} ({data.nakshatra_pada ?? "-"})
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Panchang (Tithi / Vaar)</div>
              <div className="stat-value" style={{ fontSize: "1.05rem" }}>
                {formatAstroLabel(panchang.tithi)} • {formatAstroLabel(panchang.vaar)}
              </div>
            </div>
          </div>

          {(mode === "generate" || mode === "analysis") && data.chart_layouts && (
            <div className="grid-2">
              <SafeSvgFrame title="North Indian Lagna Kundali (D1)" svg={data.chart_layouts.north_indian_svg} />
              <SafeSvgFrame title="South Indian Lagna Kundali (D1)" svg={data.chart_layouts.south_indian_svg} />
            </div>
          )}

          {(mode === "planets" || mode === "generate") && (
            <div className="card">
              <h3>Planetary Positions (Graha Sthiti)</h3>
              <div className="table-wrap" style={{ marginTop: "0.5rem" }}>
                <table>
                  <thead>
                    <tr><th>Graha</th><th>Rashi</th><th>Degree</th><th>Nakshatra (Pada)</th><th>House</th><th>Dignity</th><th>Retrograde</th></tr>
                  </thead>
                  <tbody>
                    {Object.entries(planetsMap).map(([pl, info]: [string, any]) => (
                      <tr key={pl}>
                        <td><strong>{pl}</strong></td>
                        <td>{info.rashi_name || "-"}</td>
                        <td>{info.degree_in_rashi ?? "-"}°</td>
                        <td>{info.nakshatra_name || "-"} ({info.pada ?? "-"})</td>
                        <td>{info.house ?? "-"}</td>
                        <td>{dignities[pl]?.dignity || "-"}</td>
                        <td>{info.retrograde ? "Yes (R)" : "Direct"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {(mode === "analysis" || mode === "generate") && (
            <div className="grid-2">
              <div className="card">
                <h3>Detected Yogas &amp; Doshas</h3>
                {yogas.map((y: any, i: number) => (
                  <div key={i} className="card-ivory" style={{ marginTop: "0.5rem" }}>
                    <strong>[Yoga] {y.name}</strong>
                    <div className="muted">{y.description}</div>
                  </div>
                ))}
                {doshas.map((d: any, i: number) => (
                  <div key={i} className="alert alert-warn" style={{ marginTop: "0.5rem" }}>
                    <strong>[Dosha] {d.name}</strong> — {d.present ? "Present" : "Mitigated"}
                    <div style={{ fontSize: "0.8rem" }}>{d.description}</div>
                  </div>
                ))}
              </div>
              <div className="card">
                <h3>Shodashavarga Divisional Signs (D1, D9, D10)</h3>
                <div className="table-wrap" style={{ marginTop: "0.5rem" }}>
                  <table>
                    <thead><tr><th>Chart</th><th>Lagna</th><th>Planet Placements</th></tr></thead>
                    <tbody>
                      {["D1", "D9", "D10"].map((k) => {
                        const v = data.shodashavarga?.[k];
                        if (!v) return null;
                        return (
                          <tr key={k}>
                            <td><strong>{k}</strong></td>
                            <td>{v.ascendant_rashi || v.lagna || "-"}</td>
                            <td className="muted">
                              {Object.entries(v.planets || {})
                                .filter(([pn]) => ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu"].includes(pn))
                                .map(([pn, pv]: [string, any]) => `${pn.slice(0, 2)}: ${(pv?.rashi_name || "").slice(0, 3)} (H${pv?.house ?? "-"})`)
                                .join(" • ") || "-"}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {(mode === "dasha" || mode === "generate") && (
            <div className="card">
              <h3>Vimshottari Mahadasha &amp; Antardasha</h3>
              <div className="card-ivory" style={{ marginBottom: "0.75rem" }}>
                <strong>Current Mahadasha:</strong> {dasha.current_mahadasha?.lord} ({dasha.current_mahadasha?.start_date} – {dasha.current_mahadasha?.end_date}) •{" "}
                <strong>Current Antardasha:</strong> {dasha.current_antardasha?.lord} ({dasha.current_antardasha?.start_date} – {dasha.current_antardasha?.end_date})
              </div>
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Mahadasha Lord</th><th>Start</th><th>End</th><th>Years</th></tr></thead>
                  <tbody>
                    {(dasha.mahadasha_timeline || dasha.mahadashas || []).map((m: any, i: number) => (
                      <tr key={i}>
                        <td><strong>{m.lord}</strong></td>
                        <td>{String(m.start || m.start_date || "").slice(0, 10)}</td>
                        <td>{String(m.end || m.end_date || "").slice(0, 10)}</td>
                        <td>{m.duration_years ?? m.years ?? "-"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {(mode === "gochar" || mode === "generate") && gocharRes && (
            <details className="card">
              <summary style={{ cursor: "pointer", fontWeight: 700 }}>Raw Gochar (Current Planetary Transits JSON)</summary>
              <pre style={{ background: "#0b1026", color: "#e2e8f0", padding: "0.9rem", borderRadius: 8, overflow: "auto", maxHeight: 360, fontSize: "0.78rem", marginTop: "0.7rem" }}>
                {JSON.stringify(gocharRes, null, 2)}
              </pre>
            </details>
          )}

          {mode === "life" && lifeRes && (
            <div className="card">
              <div className="between">
                <h3>Persisted Life Analysis Snapshot</h3>
                <StatusBadge value={lifeRes.review_status || lifeRes.status} />
              </div>
              <p>{lifeRes.combined_summary}</p>
            </div>
          )}
        </>
      )}
    </div>
  );
}
