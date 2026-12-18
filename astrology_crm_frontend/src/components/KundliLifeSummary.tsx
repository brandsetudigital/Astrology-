import React from "react";
import { nextAntardasha, type KundliDetails } from "./BirthChartDetails";

const COPY = {
  en: {
    title: "Your Kundli in plain language",
    intro: "This traditional reading uses the house rulers, planetary placements and current Dasha. Use it to reflect on your circumstances.",
    now: "What to pay attention to now",
    next: "What changes next",
    past: "How to read the earlier years",
    areas: "What the birth chart suggests by area",
    why: "Chart basis",
    focus: "Practical step",
    topics: ["identity and habits", "family, speech and savings", "skills and initiative", "home and family responsibilities",
      "learning and creativity", "work routine and competition", "marriage and partnerships", "shared obligations and change",
      "higher learning and guidance", "career and responsibilities", "income and networks", "rest, expenses and time alone"],
    steps: ["Choose one habit to practise consistently.", "Review spending and discuss one family expectation calmly.",
      "Set aside time to practise a skill that supports your work.", "Agree on who handles one recurring responsibility at home.",
      "Set a small learning or creative goal.", "Simplify a recurring task and track what delays it.",
      "Discuss expectations and responsibilities with your partner.", "Review shared commitments and clarify who is responsible for what.",
      "Ask a trusted mentor for feedback.", "Choose one work goal and review your progress weekly.",
      "Follow up with people who support your goals.", "Set aside time for rest and review recurring expenses."],
  },
  hinglish: {
    title: "Jeevan ka saar · Simple bhasha mein",
    intro: "Yeh paramparik jyotish ka saar bhav ke swami, grahon ki sthiti aur chal rahi Dasha par aadharit hai. Ise apni asli paristhiti se milakar dekhein.",
    now: "Abhi kis baat par dhyan dein",
    next: "Aage kya badlega",
    past: "Pehle ke saalon ko kaise padhein",
    areas: "Kundli zindagi ke alag pehluon par kya kehti hai",
    why: "Kundli ka aadhar",
    focus: "Ek practical kadam",
    topics: ["swabhav aur aadatein", "parivar, bol-chaal aur bachat", "skills aur khud ki mehnat", "ghar aur parivar ki zimmedari",
      "padhai aur creativity", "kaam ka routine aur competition", "shaadi aur saajhedari", "saajhi zimmedari aur badlav",
      "aage ki padhai aur margdarshan", "career aur kaam ki zimmedari", "kamai aur logon se judav", "aaram, kharch aur apne liye samay"],
    steps: ["Ek aadat chun kar use roz nibhayein.", "Kharch ka hisaab dekhein aur ghar ki ek ummeed par shanti se baat karein.",
      "Kaam mein kaam aane wali ek skill ki practice ke liye samay rakhein.", "Ghar ki ek baar-baar aane wali zimmedari baant kar tay karein.",
      "Padhai ya creativity ka ek chhota lakshya rakhein.", "Roz ke ek kaam ko saral karein aur dekhein ki der kahan hoti hai.",
      "Saathi se ummeedon aur zimmedariyon par khulkar baat karein.", "Saajhi zimmedariyon ka hisaab dekhkar tay karein ki kaun kya karega.",
      "Kisi bharosemand senior se feedback lein.", "Kaam ka ek lakshya chun kar har hafte progress dekhein.",
      "Un logon se dobara baat karein jo aapke lakshya mein madad karte hain.", "Aaram ke liye samay rakhein aur har mahine ke kharch dekhein."],
  },
  hi: {
    title: "जीवन का सार · सरल भाषा में",
    intro: "यह पारंपरिक ज्योतिषीय सार भाव के स्वामी, ग्रहों की स्थिति और वर्तमान दशा पर आधारित है। इसे अपनी वास्तविक परिस्थितियों से मिलाकर देखें।",
    now: "अभी किस बात पर ध्यान दें",
    next: "आगे क्या बदलेगा",
    past: "बीते सालों को कैसे पढ़ें",
    areas: "जीवन के अलग-अलग पहलुओं पर कुंडली के संकेत",
    why: "कुंडली का आधार",
    focus: "एक व्यावहारिक कदम",
    topics: ["स्वभाव और आदतें", "परिवार, बोलचाल और बचत", "कौशल और अपना प्रयास", "घर और पारिवारिक ज़िम्मेदारियाँ",
      "पढ़ाई और रचनात्मकता", "काम की दिनचर्या और प्रतिस्पर्धा", "विवाह और साझेदारी", "साझा ज़िम्मेदारियाँ और बदलाव",
      "उच्च शिक्षा और मार्गदर्शन", "करियर और काम की ज़िम्मेदारियाँ", "आमदनी और संपर्क", "आराम, खर्च और अपने लिए समय"],
    steps: ["एक आदत चुनकर उसे नियमित रूप से निभाएँ।", "खर्च का हिसाब देखें और परिवार की एक अपेक्षा पर शांति से बात करें।",
      "काम में मदद करने वाले किसी कौशल के अभ्यास का समय तय करें।", "घर की किसी नियमित ज़िम्मेदारी का बँटवारा तय करें।",
      "सीखने या रचनात्मक काम का छोटा लक्ष्य रखें।", "किसी नियमित काम को सरल करें और देखें कि देरी कहाँ होती है।",
      "साथी से अपेक्षाओं और ज़िम्मेदारियों पर खुलकर बात करें।", "साझा ज़िम्मेदारियों की समीक्षा करें और तय करें कि कौन क्या करेगा।",
      "किसी भरोसेमंद वरिष्ठ से प्रतिक्रिया लें।", "काम का एक लक्ष्य चुनें और हर हफ़्ते प्रगति देखें।",
      "उन लोगों से दोबारा बात करें जो आपके लक्ष्य में सहयोग करते हैं।", "आराम के लिए समय रखें और नियमित खर्च की समीक्षा करें।"],
  },
};

export function KundliLifeSummary({ details, language, grahaName }: {
  details: KundliDetails;
  language: keyof typeof COPY;
  grahaName: (planet: string) => string;
}) {
  const text = COPY[language];
  const { chart, bhavas, vimshottari_dasha: dasha } = details;
  if (!bhavas?.length) return null;

  const topic = (house: number) => text.topics[house - 1];
  const maha = dasha.current_mahadasha;
  const antar = dasha.current_antardasha;
  const pratyantar = dasha.current_pratyantardasha;
  const focusPlanet = antar ?? maha;
  const focusHouse = focusPlanet ? chart.planets[focusPlanet.lord]?.house : null;
  const next = nextAntardasha(dasha);
  const nextHouse = next ? chart.planets[next.lord]?.house : null;
  const sharesMoonHouse = focusPlanet && focusPlanet.lord !== "Moon" && focusHouse === chart.planets.Moon.house;
  const dates = new Intl.DateTimeFormat(language === "hi" ? "hi-IN" : "en-IN", { dateStyle: "medium", timeZone: chart.iana_timezone });
  const houseLabel = (house: number) => language === "hi" ? `भाव ${house}` : language === "hinglish" ? `Bhav ${house}` : `House ${house}`;
  const phase = [maha, antar, pratyantar].flatMap((period) => period ? [grahaName(period.lord)] : []).join(" / ");
  const basis = (planet: string, house: number) => `${grahaName(planet)} · ${houseLabel(house)} · ${topic(house)}`;
  return <section className="card grid" aria-labelledby="kundli-life-summary">
    <h3 id="kundli-life-summary">{text.title}</h3>
    <p className="muted">{text.intro}</p>
    <div className="grid-2">
      {focusPlanet && focusHouse && <div className="card-ivory">
        <h4>{text.now}</h4>
        <p>{language === "hi"
          ? `वर्तमान दशा क्रम ${phase} है। इस पढ़त में ${topic(focusHouse)} पर ध्यान देना उपयोगी हो सकता है।`
          : language === "hinglish"
            ? `Abhi ${phase} ka Dasha kram chal raha hai. Is padhat mein ${topic(focusHouse)} par dhyan dene ka sanket milta hai.`
            : `The current Dasha sequence is ${phase}. This reading puts ${topic(focusHouse)} in focus.`}</p>
        {sharesMoonHouse && <p>{language === "hi"
          ? "वर्तमान अंतरदशा का ग्रह और चंद्रमा एक ही भाव में हैं। इस विषय पर भावनाएँ तेज़ लगें तो प्रतिक्रिया देने से पहले थोड़ा समय लें।"
          : language === "hinglish"
            ? "Is Dasha ka grah aur Chandra ek hi bhav mein hain. Is mudde par jazbaat tez lagein to jawab dene se pehle thoda waqt lein."
            : "The active period ruler shares this house with the Moon. If the subject feels emotionally charged, give yourself time before responding."}</p>}
        <p><strong>{text.focus}</strong> · {text.steps[focusHouse - 1]}</p>
        <small>{text.why} · {basis(focusPlanet.lord, focusHouse)}</small>
      </div>}
      {next && nextHouse && <div className="card-ivory">
        <h4>{text.next}</h4>
        <p>{language === "hi"
          ? `${dates.format(new Date(next.start_date))} से ${grahaName(next.lord)} की अंतरदशा शुरू होती है। पारंपरिक पढ़त में ध्यान ${topic(nextHouse)} की ओर जा सकता है।`
          : language === "hinglish"
            ? `${dates.format(new Date(next.start_date))} se ${grahaName(next.lord)} ki Antardasha shuru hoti hai. Paramparik padhat mein ${topic(nextHouse)} par dhyan ja sakta hai.`
            : `${grahaName(next.lord)} Antardasha begins on ${dates.format(new Date(next.start_date))}. The traditional emphasis shifts toward ${topic(nextHouse)}.`}</p>
        <small>{text.why} · {basis(next.lord, nextHouse)}</small>
      </div>}
    </div>
    <h4>{text.areas}</h4>
    <div className="grid-2">
      {[1, 10, 2, 7, 4, 5].map((number) => {
        const house = bhavas.find((entry) => entry.house_number === number);
        if (!house?.lord_placed_in_house) return null;
        const lordHouse = house.lord_placed_in_house;
        const description = language === "hi"
          ? `इस भाव का स्वामी ${grahaName(house.lord)} ${houseLabel(lordHouse)} में है। पारंपरिक पढ़त इसे ${topic(lordHouse)} से जोड़ती है।`
          : language === "hinglish"
            ? `Is bhav ka swami ${grahaName(house.lord)} ${houseLabel(lordHouse)} mein hai. Paramparik padhat ise ${topic(lordHouse)} se jodti hai.`
            : `Its ruler ${grahaName(house.lord)} sits in house ${lordHouse}. This traditionally links the area to ${topic(lordHouse)}.`;
        return <div className="card-ivory" key={number}>
          <h4 style={{ textTransform: "capitalize" }}>{topic(number)}</h4>
          <p>{description}</p>
          <small>{text.why} · {houseLabel(number)}{house.occupants.length > 0 && ` · ${house.occupants.map(grahaName).join(", ")}`}</small>
        </div>;
      })}
    </div>
    <details>
      <summary>{text.past}</summary>
      <p>{language === "hi"
        ? `जन्म के समय ${grahaName(dasha.birth_nakshatra_lord)} महादशा के लगभग ${dasha.balance_at_birth_years.toFixed(2)} वर्ष बचे थे। बीती दशाओं की तारीखें नीचे की समयरेखा में हैं। अपने जीवन की घटनाओं की जानकारी आपसे ही मिलती है।`
        : language === "hinglish"
          ? `Janm ke waqt ${grahaName(dasha.birth_nakshatra_lord)} Mahadasha ke lagbhag ${dasha.balance_at_birth_years.toFixed(2)} saal baaki the. Beeti Dasha ki dates neeche timeline mein hain. Zindagi mein asal mein kya hua, yeh aapke anubhav se pata chalta hai.`
          : `At birth, about ${dasha.balance_at_birth_years.toFixed(2)} years of ${grahaName(dasha.birth_nakshatra_lord)} Mahadasha remained. The timeline below lists the earlier periods. Your own experiences provide the history behind those years.`}</p>
    </details>
  </section>;
}
