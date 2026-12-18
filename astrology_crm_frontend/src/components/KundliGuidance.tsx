import React, { useState } from "react";
import { findNameRashi } from "./nameRashi";

export const GUIDANCE_TOPICS = {
  career: ["Career", "Identify the task where work keeps getting stuck and agree on one next step with the person involved."],
  business: ["Business", "Write down the current bottleneck, who owns the next task, and when you will review it."],
  marriage: ["Marriage", "Choose one recurring disagreement and discuss what each person needs, using a specific example."],
  finance: ["Finances", "List what came in, what went out, and which expense or payment needs your attention first."],
  family: ["Family", "Pick one recurring household responsibility and agree on a fair way to handle it together."],
  general_life_analysis: ["Future planning", "Choose one priority for this month and write down the first small step you can take this week."],
} as const;

export type GuidanceTopic = keyof typeof GUIDANCE_TOPICS;
export type ChartPractice = {
  code: string;
  practice: string;
  deity: string;
  mantra: string;
  count?: string | null;
  when?: string | null;
  source?: string | null;
  dasha_lords: string[];
  dosha?: string | null;
  topics: GuidanceTopic[];
};

export type ChartNumerology = {
  mulank: number;
  bhagyank: number;
  lucky_numbers: number[];
  lucky_colors: string[];
};

export function NameRashi({ givenName, rashiName }: {
  givenName: string;
  rashiName: (sign: string) => string;
}) {
  const [openingSound, setOpeningSound] = useState("");
  const nameRashi = findNameRashi(openingSound || givenName);
  return <div className="grid">
    <p>
      <strong>Naam Rashi</strong> · {nameRashi.signs.length
        ? nameRashi.signs.map(rashiName).join(" / ")
        : "First sound needs confirmation"}
      {nameRashi.signs.length > 0 && <small className="muted"> · {nameRashi.signs.length > 1 ? "Possible matches for" : "Opening sound"} “{nameRashi.sound}”</small>}
    </p>
    <details>
      <summary>Confirm name pronunciation</summary>
      <div className="field">
        <label htmlFor="naam-rashi-sound">Opening sound of the given name</label>
        <input id="naam-rashi-sound" value={openingSound} maxLength={16} placeholder="For example, अ or रा"
          onChange={(event) => setOpeningSound(event.target.value)} />
        <small className="muted">The traditional lookup uses the first sound of the given name. Try Devanagari if the Roman spelling is ambiguous.</small>
      </div>
    </details>
  </div>;
}

export function KundliGuidance({ practices, ratnaReview, numerology, topics, grahaName, estimated }: {
  practices: ChartPractice[];
  ratnaReview: string[];
  numerology?: ChartNumerology;
  topics: GuidanceTopic[];
  grahaName: (planet: string) => string;
  estimated: boolean;
}) {
  const areas: GuidanceTopic[] = topics.length ? topics : ["general_life_analysis"];
  return <section className="card grid" aria-labelledby="kundli-guidance">
    <h3 id="kundli-guidance">What to do next · Upay</h3>
    <div className="grid-2">
      {areas.map((topic) => <div key={topic} className="card-ivory">
        <h4>{GUIDANCE_TOPICS[topic][0]}</h4>
        <p>{GUIDANCE_TOPICS[topic][1]}</p>
      </div>)}
    </div>
    {numerology && <div className="card-ivory">
      <h4>Shubh rang and ank · Birth-date numerology</h4>
      <p>Moolank {numerology.mulank} · Bhagyank {numerology.bhagyank}</p>
      <p><strong>Traditional colours</strong> · {numerology.lucky_colors.join(", ")}</p>
      <p><strong>Traditional numbers</strong> · {numerology.lucky_numbers.join(", ")}</p>
      <small className="muted">Colour and number associations use the Moolank, calculated from the day of birth.</small>
    </div>}
    <h4>Optional mantra and home prayer</h4>
    {estimated && <p className="muted">Any Dasha-based match below uses the estimated birth time.</p>}
    {practices.length === 0 && <p>No catalogue practice matched these selections. You can keep your usual home prayer and focus on the practical step above.</p>}
    <div className="grid-2">
      {practices.map((practice) => {
        const reasons = [
          ...practice.dasha_lords.map((lord) => `${grahaName(lord)} Dasha`),
          practice.dosha,
          ...practice.topics.map((topic) => GUIDANCE_TOPICS[topic][0]),
        ].filter(Boolean);
        return <div className="card-ivory" key={practice.code}>
          <h4>{practice.practice} · {practice.deity}</h4>
          <p lang="hi"><strong>{practice.mantra}</strong></p>
          <p>Optional home practice · {practice.count ? <span lang="hi">{practice.count} · </span> : null}{practice.when}</p>
          <small>Why shown · {reasons.join(" · ")}</small>
          {practice.source && <p className="muted"><small>{practice.source}</small></p>}
        </div>;
      })}
    </div>
    {practices.length > 0 && <p>For a simple home puja, choose one of the prayers shown above and recite it quietly. You can also keep the worship you already follow.</p>}
    <div className="card-ivory">
      <h4>Ratna and formal puja · Astrologer review</h4>
      {ratnaReview.length > 0 && <p>Catalogue option for review · {ratnaReview.join(", ")}</p>}
      <p>Have an astrologer review the complete chart before choosing a gemstone or arranging a formal puja. The mantra and home prayer above are optional traditional practices.</p>
    </div>
  </section>;
}
