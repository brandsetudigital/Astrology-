import React, { useEffect, useRef, useState } from "react";
import { ApiError, apiRequest, postDownloadPdf } from "../api/client";
import { locationsApi } from "../api/endpoints";
import { BirthChartDetails, BirthChartHighlights, type KundliDetails } from "../components/BirthChartDetails";
import { GUIDANCE_TOPICS, KundliGuidance, NameRashi, type ChartNumerology, type ChartPractice, type GuidanceTopic } from "../components/KundliGuidance";
import { KundliLifeSummary } from "../components/KundliLifeSummary";
import { ErrorBanner, SafeSvgFrame } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import type { BirthTimeAccuracy, LocationCandidate } from "../types/api";

type BirthChart = {
  resolved_location?: Pick<LocationCandidate, "latitude" | "longitude" | "iana_timezone">;
  birth_time_known: boolean;
  birth_time_accuracy: BirthTimeAccuracy;
  moon_signs: string[];
  ascendant: string | null;
  moon_nakshatras: string[];
  details: KundliDetails | null;
  numerology?: ChartNumerology;
  guidance?: { practices: ChartPractice[]; ratna_review: string[] };
  planets: Record<string, string[]>;
  signs: { sign: string; column: number; row: number; planets: string[] }[];
};

type ChartLanguage = "hi" | "hinglish" | "en";
type ChartInput = {
  full_name: string;
  date_of_birth: string;
  language: ChartLanguage;
  guidance_topics: GuidanceTopic[];
  birth_place: string;
  birth_time: string | null;
  birth_time_accuracy: BirthTimeAccuracy;
  latitude?: number;
  longitude?: number;
  iana_timezone?: string;
};

function placeLabel(place: LocationCandidate) {
  return place.display_name || [place.city || place.name, place.state, place.country].filter(Boolean).join(", ");
}

const RASHI: Record<string, string> = {
  Aries: "Mesh", Taurus: "Vrishabh", Gemini: "Mithun", Cancer: "Kark",
  Leo: "Singh", Virgo: "Kanya", Libra: "Tula", Scorpio: "Vrishchik",
  Sagittarius: "Dhanu", Capricorn: "Makar", Aquarius: "Kumbh", Pisces: "Meen",
};

const GRAHA: Record<string, string> = {
  Sun: "Surya", Moon: "Chandra", Mars: "Mangal", Mercury: "Budh", Jupiter: "Guru",
  Venus: "Shukra", Saturn: "Shani", Rahu: "Rahu", Ketu: "Ketu",
};

const HINDI_RASHI: Record<string, string> = {
  Aries: "मेष", Taurus: "वृषभ", Gemini: "मिथुन", Cancer: "कर्क",
  Leo: "सिंह", Virgo: "कन्या", Libra: "तुला", Scorpio: "वृश्चिक",
  Sagittarius: "धनु", Capricorn: "मकर", Aquarius: "कुंभ", Pisces: "मीन",
};

const HINDI_GRAHA: Record<string, string> = {
  Sun: "सूर्य", Moon: "चंद्र", Mars: "मंगल", Mercury: "बुध", Jupiter: "गुरु",
  Venus: "शुक्र", Saturn: "शनि", Rahu: "राहु", Ketu: "केतु",
};

const CHART_TEXT = {
  hi: {
    moon: "चंद्र राशि", possibleMoon: "संभावित चंद्र राशियाँ", ascendant: "लग्न", chart: "राशि चार्ट",
    estimated: "यह चार्ट अनुमानित जन्म समय पर आधारित है। सही समय मिलने पर लग्न और कुछ ग्रह स्थितियाँ बदल सकती हैं।",
    unknown: "तारीख पर आधारित राशि चार्ट। लग्न के लिए जन्म समय चाहिए। दिन में राशि बदलने वाले ग्रह नीचे दिए हैं।",
  },
  hinglish: {
    moon: "Chandra rashi", possibleMoon: "Sambhavit Chandra rashiyan", ascendant: "Lagna", chart: "Rashi chart",
    estimated: "Yeh chart anumanit janm samay par aadharit hai. Sahi samay milne par lagna aur kuch grah-sthitiyan badal sakti hain.",
    unknown: "Tareekh par aadharit rashi chart. Lagna ke liye janm samay chahiye. Din mein rashi badalne wale grah neeche diye hain.",
  },
  en: {
    moon: "Moon sign", possibleMoon: "Possible Moon signs", ascendant: "Ascendant", chart: "Zodiac chart",
    estimated: "This chart uses an estimated birth time. The ascendant and some planet positions may change with the exact time.",
    unknown: "This chart uses the birth date. The ascendant requires a birth time. Planets that changed signs that day are listed below.",
  },
};

function ConsultationFields({ language, setLanguage, topics, toggleTopic, pastEvent, setPastEvent, currentConcern, setCurrentConcern }: {
  language: ChartLanguage;
  setLanguage: (language: ChartLanguage) => void;
  topics: GuidanceTopic[];
  toggleTopic: (topic: GuidanceTopic) => void;
  pastEvent: string;
  setPastEvent: (value: string) => void;
  currentConcern: string;
  setCurrentConcern: (value: string) => void;
}) {
  return (
    <>
      <details>
        <summary>Personal details and preferred language (optional)</summary>
        <div className="grid-3" style={{ marginTop: "0.75rem" }}>
          <div className="field">
            <label htmlFor="chart-gender">Gender</label>
            <select id="chart-gender" defaultValue="">
              <option value="">Select</option><option>Female</option><option>Male</option>
              <option>Other</option><option>Prefer not to say</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="chart-marital-status">Marital status</label>
            <select id="chart-marital-status" defaultValue="">
              <option value="">Select</option><option>Single</option><option>Married</option>
              <option>Separated</option><option>Divorced</option><option>Widowed</option>
              <option>Prefer not to say</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="chart-occupation">Occupation</label>
            <input id="chart-occupation" maxLength={150} />
          </div>
          <div className="field">
            <label htmlFor="chart-education">Education</label>
            <input id="chart-education" maxLength={150} />
          </div>
          <div className="field">
            <label htmlFor="chart-language">Preferred chart language</label>
            <select id="chart-language" value={language} onChange={(event) => setLanguage(event.target.value as ChartLanguage)}>
              <option value="hi">Hindi</option><option value="hinglish">Hinglish</option><option value="en">English</option>
            </select>
          </div>
        </div>
      </details>
      <details>
        <summary>परामर्श PDF के लिए अपनी बात जोड़ें (वैकल्पिक)</summary>
        <div className="grid" style={{ marginTop: "0.75rem" }}>
          <div className="field">
            <label htmlFor="chart-past-event">आपने बताया हुआ कोई पुराना बदलाव (महीना या साल, यदि याद हो)</label>
            <textarea id="chart-past-event" rows={2} maxLength={240} value={pastEvent} onChange={event => setPastEvent(event.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="chart-current-problems">अभी की स्थिति या सबसे ज़रूरी सवाल</label>
            <textarea id="chart-current-problems" rows={2} maxLength={240} value={currentConcern} onChange={event => setCurrentConcern(event.target.value)} />
          </div>
          <fieldset style={{ margin: 0, padding: "0.5rem", border: "1px solid var(--border)" }}>
            <legend>Which topics need practical steps or upay?</legend>
            <div className="row" style={{ flexWrap: "wrap" }}>
              {(Object.keys(GUIDANCE_TOPICS) as GuidanceTopic[]).map((topic) => (
                <label className="row" key={topic}>
                  <input type="checkbox" style={{ width: "auto" }} checked={topics.includes(topic)}
                    onChange={() => toggleTopic(topic)} /> {GUIDANCE_TOPICS[topic][0]}
                </label>
              ))}
            </div>
          </fieldset>
          <p className="muted">ये बातें PDF में आपके बताए विवरण के रूप में दिखाई देंगी।</p>
        </div>
      </details>
      <details>
        <summary>Palmistry photos (optional)</summary>
        <div className="grid-3" style={{ marginTop: "0.75rem" }}>
          <div className="field">
            <label htmlFor="chart-left-palm">Left palm photo</label>
            <input id="chart-left-palm" type="file" accept="image/jpeg,image/png,image/webp" />
          </div>
          <div className="field">
            <label htmlFor="chart-right-palm">Right palm photo</label>
            <input id="chart-right-palm" type="file" accept="image/jpeg,image/png,image/webp" />
          </div>
          <div className="field">
            <label htmlFor="chart-dominant-hand">Dominant hand</label>
            <select id="chart-dominant-hand" defaultValue="">
              <option value="">Select</option><option value="left">Left</option><option value="right">Right</option>
            </select>
          </div>
        </div>
        <p className="muted">Photo selection is local to this page. This form does not upload or analyze photos.</p>
      </details>
    </>
  );
}

export function BirthChartPage() {
  const { logout } = useAuth();
  const [givenName, setGivenName] = useState("");
  const [surname, setSurname] = useState("");
  const [topics, setTopics] = useState<GuidanceTopic[]>([]);
  const [pastEvent, setPastEvent] = useState("");
  const [currentConcern, setCurrentConcern] = useState("");
  const [mobile, setMobile] = useState("");
  const [birthDate, setBirthDate] = useState("");
  const [birthPlace, setBirthPlace] = useState("");
  const [timeAccuracy, setTimeAccuracy] = useState<BirthTimeAccuracy>("unknown");
  const [birthTime, setBirthTime] = useState("");
  const [language, setLanguage] = useState<ChartLanguage>("en");
  const [pdfLanguage, setPdfLanguage] = useState<ChartLanguage>("hi");
  const [choices, setChoices] = useState<LocationCandidate[]>([]);
  const [selectedPlace, setSelectedPlace] = useState<LocationCandidate | null>(null);
  const [placeFocused, setPlaceFocused] = useState(false);
  const [placeOptions, setPlaceOptions] = useState<{ query: string; results: LocationCandidate[]; failed?: boolean } | null>(null);
  const [activePlace, setActivePlace] = useState(-1);
  const [result, setResult] = useState<{ name: string; givenName: string; topics: GuidanceTopic[]; chart: BirthChart; input: ChartInput } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [pdfLoading, setPdfLoading] = useState(false);
  const [pdfError, setPdfError] = useState<string | null>(null);
  const resultHeading = useRef<HTMLHeadingElement>(null);
  const placeQuery = birthPlace.trim();
  const placeOptionsOpen = placeFocused && !selectedPlace && placeQuery.length >= 2 && !loading && !choices.length;
  const currentOptions = placeOptions?.query === placeQuery ? placeOptions : null;
  const suggestions = placeOptionsOpen ? currentOptions?.results ?? [] : [];
  const chartText = CHART_TEXT[language];
  const rashiName = (sign: string) => (language === "hi" ? HINDI_RASHI[sign] : language === "hinglish" ? RASHI[sign] : sign) || sign;
  const rashiLabel = (sign: string) => language === "en" && RASHI[sign] ? `${sign} (${RASHI[sign]})` : rashiName(sign);
  const grahaName = (planet: string) => (language === "hi" ? HINDI_GRAHA[planet] : language === "hinglish" ? GRAHA[planet] : planet) || planet;

  useEffect(() => {
    if (result) resultHeading.current?.focus();
  }, [result]);

  useEffect(() => {
    if (!placeOptionsOpen) return;
    let current = true;
    const timer = window.setTimeout(async () => {
      try {
        const { results } = await locationsApi.search(placeQuery, 6, true);
        if (current) setPlaceOptions({ query: placeQuery, results });
      } catch {
        if (current) setPlaceOptions({ query: placeQuery, results: [], failed: true });
      }
    }, 275);
    return () => {
      current = false;
      window.clearTimeout(timer);
    };
  }, [placeOptionsOpen, placeQuery]);

  function selectPlace(location: LocationCandidate) {
    setSelectedPlace(location);
    setBirthPlace(placeLabel(location));
    setPlaceFocused(false);
    setActivePlace(-1);
    resetResult();
  }

  async function calculate(location = selectedPlace ?? undefined) {
    setError(null);
    setPdfError(null);
    setChoices([]);
    setResult(null);
    const firstName = givenName.trim();
    if (!firstName) {
      setError("Enter a given name.");
      return;
    }
    const fullName = [firstName, surname.trim()].filter(Boolean).join(" ");
    const phoneNumber = mobile.replace(/[\s().-]/g, "");
    if (!/^(?:(?:\+91|0)?[6-9]\d{9}|\+(?!91)[1-9]\d{6,14})$/.test(phoneNumber)) {
      setError("Enter a valid 10-digit Indian mobile number or an international number with its country code.");
      return;
    }
    setLoading(true);
    try {
      const input: ChartInput = {
        full_name: fullName, date_of_birth: birthDate, language, guidance_topics: topics,
        birth_place: location ? placeLabel(location) : placeQuery,
        birth_time: timeAccuracy === "unknown" ? null : birthTime, birth_time_accuracy: timeAccuracy,
        latitude: location?.latitude, longitude: location?.longitude, iana_timezone: location?.iana_timezone,
      };
      const chart = await apiRequest<BirthChart>("/astrology/kundli/chart", {
        method: "POST", body: input,
      });
      setResult({ name: fullName, givenName: firstName, topics, chart, input: { ...input, ...chart.resolved_location } });
      if (location) {
        setSelectedPlace(location);
        setBirthPlace(placeLabel(location));
      }
    } catch (err) {
      if (err instanceof ApiError && err.code === "BIRTH_PLACE_UNRESOLVED") {
        const candidates: LocationCandidate[] = err.details?.candidates || [];
        setChoices(candidates);
        if (!candidates.length) setError("Birthplace not found. Enter the village or city along with its district and state.");
      } else {
        setError(err instanceof ApiError ? err.message : "The birth chart could not be calculated. Please try again.");
      }
    } finally {
      setLoading(false);
    }
  }

  function resetResult() {
    setChoices([]);
    setResult(null);
    setError(null);
    setPdfError(null);
  }

  async function downloadPdf(input: ChartInput) {
    setPdfLoading(true);
    setPdfError(null);
    try {
      const { blob, filename } = await postDownloadPdf("/astrology/kundli/chart/pdf", {
        ...input, pdf_language: pdfLanguage, reported_past_event: pastEvent.trim(), current_concern: currentConcern.trim(),
      }, `janam-kundli-${pdfLanguage}.pdf`);
      const personName = input.full_name.replace(/[<>:"/\\|?*]+/g, "").trim();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      const suffix = { hi: "Hindi", en: "English", hinglish: "Hinglish" }[pdfLanguage];
      link.download = personName ? `${personName} - Kundli Consultation (${suffix}).pdf` : filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (err) {
      setPdfError(err instanceof ApiError ? err.message : "Kundli PDF could not be downloaded. Please try again.");
    } finally {
      setPdfLoading(false);
    }
  }

  return (
    <main className="grid" style={{ width: "min(100% - 2rem, 52rem)", margin: "2rem auto" }}>
      <div className="between">
        <h1>Birth Chart</h1>
        <button type="button" className="btn btn-secondary" onClick={() => void logout()}>Sign out</button>
      </div>
      <ErrorBanner error={error} onClose={() => setError(null)} />
      <form className="card grid" onSubmit={(event) => { event.preventDefault(); void calculate(); }}>
        <fieldset disabled={loading || pdfLoading} className="grid" style={{ padding: 0, margin: 0, border: 0, minWidth: 0 }}>
          <div className="grid-3">
            <div className="field">
              <label htmlFor="chart-name">Given name <span aria-hidden="true">*</span></label>
              <input id="chart-name" autoComplete="given-name" required maxLength={100} value={givenName} onChange={(e) => { setGivenName(e.target.value); resetResult(); }} />
            </div>
            <div className="field">
              <label htmlFor="chart-surname">Surname (optional)</label>
              <input id="chart-surname" autoComplete="family-name" maxLength={49} value={surname} onChange={(e) => { setSurname(e.target.value); resetResult(); }} />
            </div>
            <div className="field">
              <label htmlFor="chart-mobile">Mobile number <span aria-hidden="true">*</span></label>
              <input id="chart-mobile" type="tel" autoComplete="tel" required maxLength={24} value={mobile} onChange={(e) => { setMobile(e.target.value); resetResult(); }} />
            </div>
            <div className="field">
              <label htmlFor="chart-email">Email ID (optional)</label>
              <input id="chart-email" type="email" autoComplete="email" maxLength={254} />
            </div>
            <div className="field">
              <label htmlFor="chart-date">Date of birth <span aria-hidden="true">*</span></label>
              <input id="chart-date" type="date" required value={birthDate} onChange={(e) => { setBirthDate(e.target.value); resetResult(); }} />
            </div>
            <div className="field" style={{ position: "relative" }}>
              <label htmlFor="chart-place">Birthplace <span aria-hidden="true">*</span></label>
              <input id="chart-place" placeholder="Village or city, e.g. Ameli" autoComplete="off"
                required minLength={2} maxLength={200} value={birthPlace} role="combobox" aria-autocomplete="list"
                aria-expanded={suggestions.length > 0} aria-controls={suggestions.length ? "chart-place-options" : undefined}
                aria-activedescendant={suggestions[activePlace] ? `chart-place-option-${activePlace}` : undefined}
                onFocus={() => setPlaceFocused(true)} onBlur={() => { setPlaceFocused(false); setActivePlace(-1); }}
                onChange={(event) => {
                  setBirthPlace(event.target.value);
                  setSelectedPlace(null);
                  setPlaceFocused(true);
                  setActivePlace(-1);
                  resetResult();
                }}
                onKeyDown={(event) => {
                  if (event.key === "Escape") {
                    setPlaceFocused(false);
                    setActivePlace(-1);
                  } else if (suggestions.length && (event.key === "ArrowDown" || event.key === "ArrowUp")) {
                    event.preventDefault();
                    const step = event.key === "ArrowDown" ? 1 : -1;
                    setActivePlace(index => index < 0 ? (step === 1 ? 0 : suggestions.length - 1) :
                      (index + step + suggestions.length) % suggestions.length);
                  } else if (event.key === "Enter" && suggestions[activePlace]) {
                    event.preventDefault();
                    selectPlace(suggestions[activePlace]);
                  }
                }} />
              {suggestions.length > 0 && <ul id="chart-place-options" className="birthplace-suggestions" role="listbox">
                {suggestions.map((place, index) => (
                  <li key={`${index}-${place.latitude}-${place.longitude}`} id={`chart-place-option-${index}`}
                    role="option" aria-selected={index === activePlace}
                    onPointerDown={event => event.preventDefault()} onClick={() => selectPlace(place)}>
                    {placeLabel(place)}
                  </li>
                ))}
              </ul>}
              {placeOptionsOpen && !suggestions.length && <small className="muted" role="status">
                {!currentOptions ? "Finding places…" : currentOptions.failed ? "Suggestions unavailable. Enter the district and state." :
                  "No suggestions found. Try a spelling variant or add the district."}
              </small>}
            </div>
            <div className="field">
              <label htmlFor="chart-time-accuracy">Birth time accuracy</label>
              <select id="chart-time-accuracy" value={timeAccuracy} onChange={(e) => { setTimeAccuracy(e.target.value as BirthTimeAccuracy); resetResult(); }}>
                <option value="unknown">Unknown</option>
                <option value="exact">Exact time known</option>
                <option value="estimated">Approximate time known</option>
              </select>
            </div>
            {timeAccuracy !== "unknown" && <div className="field">
              <label htmlFor="chart-time">{timeAccuracy === "estimated" ? "Approximate birth time" : "Birth time"} <span aria-hidden="true">*</span></label>
              <input id="chart-time" type="time" required value={birthTime} onChange={(e) => { setBirthTime(e.target.value); resetResult(); }} />
            </div>}
          </div>
          <ConsultationFields language={language} setLanguage={setLanguage} topics={topics}
            pastEvent={pastEvent} setPastEvent={setPastEvent} currentConcern={currentConcern} setCurrentConcern={setCurrentConcern}
            toggleTopic={(topic) => {
              setTopics((current) => current.includes(topic) ? current.filter((item) => item !== topic) : [...current, topic]);
              resetResult();
            }} />
          {choices.length > 0 && <div className="grid">
            <strong>Select the correct birthplace</strong>
            {choices.map((choice) => <button key={`${choice.latitude},${choice.longitude}`} type="button" className="btn btn-secondary" onClick={(event) => {
              if (event.currentTarget.form?.reportValidity()) void calculate(choice);
            }}>
              {choice.display_name || [choice.city, choice.state, choice.country].filter(Boolean).join(", ")}
            </button>)}
          </div>}
          <div><button type="submit" className="btn btn-gold">{loading ? "Calculating…" : "Generate birth chart"}</button></div>
        </fieldset>
      </form>
      {result && <>
        <section className="card grid" aria-labelledby="kundli-result">
          <div className="between" style={{ gap: "0.75rem", flexWrap: "wrap" }}>
            <h2 id="kundli-result" ref={resultHeading} tabIndex={-1}>
              {result.chart.details ? "Birth Kundli" : "Date-based birth chart"} · {result.name}
            </h2>
            <div className="row" style={{ alignItems: "end", flexWrap: "wrap" }}>
              <label className="field" htmlFor="kundli-pdf-language">PDF भाषा / Language
                <select id="kundli-pdf-language" value={pdfLanguage} disabled={pdfLoading}
                  onChange={event => setPdfLanguage(event.target.value as ChartLanguage)}>
                  <option value="hi">हिंदी</option>
                  <option value="en">English</option>
                  <option value="hinglish">Hinglish</option>
                </select>
              </label>
              <button type="button" className="btn btn-gold" disabled={pdfLoading} onClick={() => void downloadPdf(result.input)}>
                {pdfLoading ? "PDF बन रही है…" : "परामर्श PDF डाउनलोड करें"}
              </button>
            </div>
          </div>
          <ErrorBanner error={pdfError} onClose={() => setPdfError(null)} />
          <div className="grid-2">
            <div>
              <p><strong>{result.chart.moon_signs.length === 1 ? `Janma Rashi (${chartText.moon})` : chartText.possibleMoon}</strong> · {result.chart.moon_signs.map(rashiLabel).join(" / ")}</p>
              {result.chart.ascendant && <p><strong>{chartText.ascendant}</strong> · {rashiLabel(result.chart.ascendant)}</p>}
            </div>
            <NameRashi givenName={result.givenName} rashiName={rashiLabel} />
          </div>
          {result.chart.birth_time_accuracy === "estimated" && <div className="card-ivory">
            <strong>Approximate Kundli</strong>
            <p>{chartText.estimated} Houses, divisional charts and Dasha dates can also change.</p>
          </div>}
          {!result.chart.birth_time_known && <>
            <p className="muted">{chartText.unknown} Enter a birth time for houses, divisional charts and Dasha dates.</p>
            {!!result.chart.moon_nakshatras?.length && <p><strong>Possible birth Nakshatra</strong> · {result.chart.moon_nakshatras.join(" / ")}</p>}
          </>}
          {result.chart.details && <BirthChartHighlights details={result.chart.details} rashiName={rashiName} />}
          <a href="#kundli-guidance">See practical steps, upay, colours and numbers</a>
          {result.chart.details && <div className="row" style={{ flexWrap: "wrap" }}>
            {result.chart.details.bhavas?.length ? <a href="#kundli-life-summary">Read the life summary</a> : null}
            <a href="#kundli-houses">See all 12 bhava degrees</a>
          </div>}
          <div className={result.chart.details ? "grid-2" : "grid"} style={{ alignItems: "center" }}>
            {result.chart.details && <SafeSvgFrame title="D1 Rashi Kundli · North Indian" svg={result.chart.details.north_indian_svg} />}
            <div aria-label={chartText.chart} style={{ display: "grid", gridTemplateColumns: "repeat(4, minmax(0, 1fr))", gridTemplateRows: "repeat(4, minmax(4rem, auto))", gap: 2, width: "min(100%, 30rem)", justifySelf: "center" }}>
              {result.chart.signs.map(({ sign, column, row, planets }) => <div key={sign} className="card-ivory" style={{ gridColumn: column, gridRow: row, padding: "0.3rem", textAlign: "center", overflowWrap: "anywhere" }}>
                <strong>{rashiName(sign)}</strong>
                <div>{[...(sign === result.chart.ascendant ? [chartText.ascendant] : []), ...planets.map(grahaName)].join(", ")}</div>
              </div>)}
              <div style={{ gridColumn: "2 / 4", gridRow: "2 / 4", alignSelf: "center", textAlign: "center" }}>
                <strong>{chartText.chart}</strong><br /><small>South Indian</small>
              </div>
            </div>
          </div>
          {Object.entries(result.chart.planets).filter(([, signs]) => signs.length > 1).map(([planet, signs]) => <div key={planet}>
            {grahaName(planet)} · {signs.map(rashiName).join(" / ")}
          </div>)}
        </section>
        {result.chart.details && <KundliLifeSummary details={result.chart.details} language={language} grahaName={grahaName} />}
        <KundliGuidance practices={result.chart.guidance?.practices ?? []} ratnaReview={result.chart.guidance?.ratna_review ?? []}
          numerology={result.chart.numerology} topics={result.topics}
          grahaName={grahaName} estimated={result.chart.birth_time_accuracy === "estimated"} />
        {result.chart.details && <BirthChartDetails details={result.chart.details} rashiName={rashiName} grahaName={grahaName} />}
      </>}
    </main>
  );
}
