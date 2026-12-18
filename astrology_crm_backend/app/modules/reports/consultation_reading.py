"""Traditional, evidence-linked consultation prose for the standalone Kundli PDF."""

import re
from dataclasses import dataclass
from datetime import date
from typing import Any

from app.engines.life_analysis.kundli_extractor import compute_planetary_aspects, p_label
from app.modules.reports.consultation_language import HOUSE_COPY, ConsultationLanguage

Copy = tuple[str, str, str]


@dataclass(frozen=True)
class LifeTopic:
    key: str
    title: Copy
    house: int
    support: frozenset[int]
    challenge: frozenset[int]
    experience: Copy
    opportunity: Copy
    action: Copy
    division: str = ""
    kp_key: str = ""


TOPICS = (
    LifeTopic("job", ("नौकरी क्यों अटक सकती है?", "Why might finding a job be difficult?", "Naukri kyun atak sakti hai?"),
              6, frozenset({2, 6, 10, 11}), frozenset({8, 12}),
              ("आवेदन के बाद जवाब देर से मिलना, चयन के अंतिम चरण में रुकावट या काम बदलने की जरूरत",
               "delayed replies, stalled selections or a need to change roles",
               "application ke baad der, selection rukna ya role badalne ki zaroorat"),
              ("नए इंटरव्यू, संपर्क और नियमित नौकरी की कोशिश", "interviews, referrals and a steady job search",
               "naye interview, referrals aur naukri ki niyamit koshish"),
              ("हर सप्ताह लक्षित आवेदन करें, पुराने संपर्कों से बात करें और इंटरव्यू की प्रतिक्रिया लिखें।",
               "Apply for suitable roles weekly, ask contacts for referrals, and record interview feedback.",
               "Har hafte sahi roles ke liye apply karein, contacts se baat karein aur interview feedback likhein."),
              "D10", "job"),
    LifeTopic("promotion", ("पदोन्नति और करियर प्रगति", "Promotion and career progress", "Promotion aur career progress"),
              10, frozenset({2, 6, 10, 11}), frozenset({8, 12}),
              ("काम की जिम्मेदारी बढ़ने के बावजूद पहचान, वेतन या पद मिलने में देर",
               "more responsibility with delayed recognition, pay or title",
               "zimmedari badhne par bhi pehchan, salary ya pad milne mein der"),
              ("नई जिम्मेदारी, वरिष्ठों से समर्थन और पद समीक्षा", "new responsibilities, senior support and a promotion review",
               "nayi zimmedari, senior support aur promotion review"),
              ("अपने नतीजों के प्रमाण और पदोन्नति की स्पष्ट कसौटी लेकर वरिष्ठ से समीक्षा की तारीख तय करें।",
               "Document your results and agree on promotion criteria and a review date with your manager.",
               "Apne results ka proof aur promotion criteria lekar manager se review ki date tay karein."),
              "D10", "career"),
    LifeTopic("business", ("व्यापार में रुकावट और अवसर", "Business difficulties and opportunities", "Business mein rukawat aur mauke"),
              7, frozenset({2, 7, 10, 11}), frozenset({6, 8, 12}),
              ("ग्राहक कम मिलना, भुगतान अटकना, साझेदारी में मतभेद या खर्च का दबाव",
               "weak customer flow, late payments, partnership friction or rising costs",
               "customers kam milna, payment atakna, partnership mein matbhed ya kharch ka dabaav"),
              ("ग्राहकों से नए संपर्क, बिक्री की कोशिश और साझेदारी की समीक्षा",
               "new customer contacts, sales efforts and partnership reviews",
               "naye customers, bikri ki koshish aur partnership review"),
              ("बकाया भुगतान, ग्राहक प्रतिक्रिया और खर्च की साप्ताहिक समीक्षा करें। नए प्रस्ताव को छोटे स्तर पर परखें।",
               "Review outstanding payments, customer feedback and costs each week. Test new offers on a small scale.",
               "Baki payment, customer feedback aur kharch har hafte dekhein. Naya offer chhote star par test karein."),
              "D10", "business"),
    LifeTopic("finance", ("धन और खर्च का दबाव", "Money and spending pressure", "Paise aur kharch ka dabaav"),
              2, frozenset({2, 11}), frozenset({6, 8, 12}),
              ("कमाई के बावजूद बचत कम रहना, भुगतान की चिंता या अचानक खर्च",
               "limited savings despite earnings, payment concerns or unexpected expenses",
               "kamai ke baad bhi kam bachat, payment ki chinta ya achanak kharch"),
              ("कमाई व्यवस्थित करना, बचत और लंबित भुगतान की समीक्षा",
               "organising income, savings and overdue payments", "kamai, bachat aur baki payment ki samiksha"),
              ("आमदनी और जरूरी खर्च लिखकर बजट बनाएं। बड़े आर्थिक फैसले वास्तविक जानकारी के आधार पर लें।",
               "Track income and essential expenses. Base major financial decisions on real information.",
               "Aamdani aur zaroori kharch likhein. Bade paise ke faisle asal jaankari se lein.")),
    LifeTopic("marriage", ("रिश्ते और विवाह", "Relationships and marriage", "Rishte aur shaadi"),
              7, frozenset({2, 5, 7, 11}), frozenset({6, 8, 12}),
              ("अपेक्षाओं में अंतर, संवाद में दूरी या रिश्ते के निर्णय में देरी",
               "different expectations, communication gaps or delayed relationship decisions",
               "ummeedon mein farq, baatcheet mein doori ya rishte ke faisle mein der"),
              ("आपसी बातचीत, सहयोग और रिश्ते की दिशा स्पष्ट करना",
               "conversation, cooperation and clarifying the relationship", "baatcheet, sahyog aur rishte ki disha saaf karna"),
              ("एक वास्तविक मुद्दा चुनें और बिना आरोप के अपनी जरूरत व सामने वाले की बात समझें।",
               "Choose one real issue and discuss both people's needs without blame.",
               "Ek asal mudda chunein aur bina ilzaam ke dono ki baat samjhein."), "D9", "marriage"),
    LifeTopic("family", ("घर, परिवार और जिम्मेदारियाँ", "Home, family and responsibilities", "Ghar, parivar aur zimmedariyan"),
              4, frozenset({2, 4, 11}), frozenset({6, 8, 12}),
              ("घर की जिम्मेदारी बढ़ना, रहने की व्यवस्था में बदलाव या पारिवारिक मतभेद",
               "increased home responsibilities, changes in living arrangements or family friction",
               "ghar ki zimmedari badhna, rehne ki vyavastha badalna ya parivar mein matbhed"),
              ("परिवार से सहयोग और घरेलू व्यवस्था सुधारना", "family cooperation and more workable home arrangements",
               "parivar ka sahyog aur ghar ki vyavastha sudharna"),
              ("घर की एक जिम्मेदारी बाँटें और जरूरी निर्णयों पर परिवार से स्पष्ट बातचीत करें।",
               "Share one household responsibility and discuss important decisions openly.",
               "Ghar ki ek zimmedari baantein aur zaroori faislon par khulkar baat karein.")),
    LifeTopic("education", ("पढ़ाई और कौशल", "Education and skills", "Padhai aur skills"),
              5, frozenset({4, 5, 9, 11}), frozenset({6, 8, 12}),
              ("पढ़ाई की दिशा बदलना, ध्यान बँटना या परिणाम आने में देरी",
               "changes in study direction, divided attention or delayed results",
               "padhai ki disha badalna, dhyaan batna ya result mein der"),
              ("नई सीख, परीक्षा की तैयारी और अनुभवी व्यक्ति की सलाह",
               "learning, exam preparation and mentorship", "nayi seekh, exam ki taiyari aur mentor ki salah"),
              ("एक कौशल तय करें और हर सप्ताह उसका अभ्यास व प्रतिक्रिया लें।",
               "Choose one skill and practise it with weekly feedback.",
               "Ek skill chunein aur har hafte practice aur feedback lein."), kp_key="education"),
    LifeTopic("safety", ("बीते अचानक बदलाव और दुर्घटना का सवाल", "Past sudden setbacks and accident questions", "Beete achanak badlaav aur accident ka sawal"),
              8, frozenset(), frozenset({4, 6, 8, 12}),
              ("अचानक योजना बदलना, काम से विराम लेना या अनियोजित जिम्मेदारी",
               "unexpected changes in plans, interruptions or unplanned responsibilities",
               "achanak plan badalna, kaam rukna ya bin yojana ki zimmedari"),
              ("सुरक्षा और दिनचर्या की समीक्षा", "reviewing safety and routines", "safety aur routine ki samiksha"),
              ("वाहन चलाते समय नियमों का पालन करें। किसी वास्तविक दुर्घटना की वजह उसके वास्तविक परिस्थितियों और रिकॉर्ड से समझें।",
               "Follow ordinary road and workplace safety. Establish the cause of any actual accident from its circumstances and records.",
               "Vehicle chalate waqt niyam maanein. Kisi actual accident ki wajah uski haalat aur records se samjhein.")),
)


_QUESTION_PATTERNS = {
    "safety": r"accident|injur|दुर्घटना|एक्सीडेंट|चोट|hadsa|haadsa",
    "promotion": r"promotion|पदोन्नति|प्रमोशन|वेतन|salary|increment",
    "job": r"job|naukri|नौकरी|रोजगार|employment|interview|career|करियर",
    "business": r"business|व्यापार|बिजनेस|व्यवसाय|vyapar|dukan|sales",
    "finance": r"money|debt|loan|finance|धन|पैस|कर्ज|ऋण|खर्च",
    "marriage": r"marri|relationship|shaadi|विवाह|शादी|रिश्त",
    "family": r"family|parivar|परिवार|घर",
    "education": r"study|education|exam|padhai|पढ़ाई|शिक्षा",
}

_HOUSE_PRESSURE: dict[int, Copy] = {
    4: ("घर, वाहन और स्थिरता में बदलाव", "changes involving home, vehicles and stability",
        "ghar, vehicle aur sthirta mein badlaav"),
    6: ("प्रतिस्पर्धा, विवाद या दायित्व", "competition, disputes or obligations", "competition, matbhed ya zimmedari"),
    8: ("अचानक बदलाव और रुकावट", "unexpected changes and interruptions", "achanak badlaav aur rukawat"),
    12: ("खर्च, दूरी या काम से विराम", "expense, distance or interruption", "kharch, doori ya kaam se viraam"),
}


def _matching_topic(question: str) -> LifeTopic | None:
    key = next((key for key, pattern in _QUESTION_PATTERNS.items() if re.search(pattern, question, re.IGNORECASE)), None)
    return next((topic for topic in TOPICS if topic.key == key), None)


def _numbers(values: set[int] | frozenset[int]) -> str:
    return ", ".join(map(str, sorted(values)))


def _period_dates(row: dict[str, Any]) -> tuple[date, date]:
    return date.fromisoformat(row["local_start_date"]), date.fromisoformat(row["local_end_date"])


def _range(first: date, last: date, t: ConsultationLanguage) -> str:
    return t(f"{first:%d-%m-%Y} से {last:%d-%m-%Y}", f"{first:%d-%m-%Y} to {last:%d-%m-%Y}",
             f"{first:%d-%m-%Y} se {last:%d-%m-%Y}")


class Reading:
    """Use the natal and timing results already calculated by the astronomy engines."""

    def __init__(self, details: dict[str, Any], timeline: list[dict[str, Any]], t: ConsultationLanguage) -> None:
        self.details = details
        self.timeline = timeline
        self.t = t
        self.planets = (details.get("chart") or {}).get("planets") or {}
        self.bhavas = {b["house_number"]: b for b in details.get("bhavas") or []}
        self.aspects = {a["planet"]: set(a["aspected_houses"]) for a in compute_planetary_aspects(self.planets)}

    def planet(self, name: str) -> str:
        return p_label(name, self.t.code)

    def links(self, lord: str) -> set[int]:
        placed = self.planets.get(lord, {}).get("house")
        houses = {n for n, bh in self.bhavas.items() if bh.get("lord") == lord}
        return houses | ({placed} if placed else set())

    def period_links(self, row: dict[str, Any]) -> set[int]:
        return self.links(row.get("mahadasha", "")) | self.links(row.get("lord", ""))

    def period_name(self, row: dict[str, Any]) -> str:
        md, ad = self.planet(row.get("mahadasha", "")), self.planet(row["lord"])
        return self.t(f"{md} महादशा / {ad} अंतरदशा", f"{md} Mahadasha / {ad} Antardasha",
                      f"{md} Mahadasha / {ad} Antardasha")

    def evidence(self, topic: LifeTopic, row: dict[str, Any] | None) -> tuple[str, str]:
        t = self.t
        bh = self.bhavas.get(topic.house, {})
        lord, pos = bh.get("lord"), bh.get("lord_placed_in_house")
        if not lord or not pos:
            return "", ""
        name = self.planet(lord)
        natal = t(f"भाव {topic.house} के स्वामी {name} जन्म के भाव {pos} में हैं।",
                  f"Your house {topic.house} lord {name} occupies natal house {pos}.",
                  f"Aapke bhav {topic.house} ke swami {name} janm bhav {pos} mein hain.")
        associated = topic.support | topic.challenge | {topic.house}
        links = self.period_links(row) if row else set()
        pressure = ({pos} | links) & topic.challenge
        support = ({pos} | links) & topic.support
        if pressure:
            themes = ", ".join(t(*_HOUSE_PRESSURE[house]) for house in sorted(pressure))
            natal += t(f" भाव {_numbers(pressure)} के संबंध से इस विषय में {themes} का पारंपरिक संकेत मिलता है।",
                       f" Houses {_numbers(pressure)} traditionally refer to {themes} in this interpretation.",
                       f" Bhav {_numbers(pressure)} se is vishay mein {themes} ka paramparik sanket milta hai.")
        if support:
            natal += t(f" भाव {_numbers(support)} का संबंध प्रयास और अवसर का विषय भी खोलता है।",
                       f" The link with house(s) {_numbers(support)} also highlights effort and opportunity.",
                       f" Bhav {_numbers(support)} ka sambandh prayas aur maukon ka sanket bhi deta hai.")
        if row:
            dasha = self.period_name(row)
            factors = []
            for name in dict.fromkeys((row.get("mahadasha"), row.get("lord"))):
                if not name:
                    continue
                linked = self.links(name) & associated
                if linked:
                    factors.append(t(f"{self.planet(name)} भाव {_numbers(linked)} से जुड़े हैं",
                                     f"{self.planet(name)} links to houses {_numbers(linked)}",
                                     f"{self.planet(name)} bhav {_numbers(linked)} se jude hain"))
            if factors:
                active = dasha + ". " + ", ".join(factors) + "."
            else:
                active = t(f"{dasha} में इस विषय का सीधा भाव-संबंध स्पष्ट नहीं है।",
                           f"{dasha} has no clear direct house connection to this topic.",
                           f"{dasha} mein is vishay ka seedha bhav-sambandh saaf nahin hai.")
        else:
            active = ""
        saturn_contacts = self.aspects.get("Saturn", set()) & {topic.house}
        if saturn_contacts and self.planets.get("Saturn", {}).get("house"):
            natal += t(f" शनि की दृष्टि भाव {topic.house} पर है, जिसे पारंपरिक रूप से धैर्य और धीमी प्रगति से जोड़ा जाता है।",
                       f" Saturn aspects house {topic.house}, traditionally associated with patience and slower progress.",
                       f" Shani ki drishti bhav {topic.house} par hai; ise dhairya aur dheemi pragati se joda jata hai.")
        return natal, active

    def additional_evidence(self, topic: LifeTopic) -> str:
        t = self.t
        lines = []
        if topic.division:
            division = (self.details.get("shodashavarga") or {}).get(topic.division) or {}
            lord = (self.bhavas.get(topic.house) or {}).get("lord")
            placed = (division.get("planets", {}).get(lord) or {}).get("house")
            if isinstance(placed, int) and 1 <= placed <= 12:
                en, roman, _, _ = HOUSE_COPY[placed]
                lines.append(t(f"{topic.division} में {self.planet(lord)} भाव {placed} में हैं। यह इस विषय के लिए सहायक दृष्टि है।",
                               f"{topic.division}: {self.planet(lord)} occupies house {placed}, emphasising {en}.",
                               f"{topic.division} mein {self.planet(lord)} bhav {placed} mein hain; {roman} par dhyaan dein."))
        kp = ((self.details.get("kp") or {}).get("kp_domain_analysis") or {}).get(topic.kp_key) or {}
        if kp.get("cusp_sub_lord") and kp.get("sub_lord_signifies"):
            planet = self.planet(kp["cusp_sub_lord"])
            matched = set(kp.get("supportive_houses_matched", []))
            if matched:
                lines.append(t(f"कृष्णमूर्ति पद्धति (KP) में उपस्वामी {planet} का भाव {_numbers(matched)} से संबंध अवसर की दिशा दिखाता है।",
                               f"KP: cusp sub-lord {planet} signifies relevant houses {_numbers(matched)}, an opportunity theme.",
                               f"KP mein upswami {planet} ka bhav {_numbers(matched)} se sambandh mauke ka sanket hai."))
            else:
                lines.append(t(f"KP में उपस्वामी {planet} का अपेक्षित भावों से सीधा मेल नहीं मिला।",
                               f"KP: cusp sub-lord {planet} has no match with the expected houses.",
                               f"KP mein upswami {planet} ka zaroori bhavon se seedha mel nahin mila."))
        return " ".join(lines)

    def past_topics(self, row: dict[str, Any]) -> str:
        t = self.t
        links = self.period_links(row)
        selected = sorted(TOPICS, key=lambda topic: (topic.house in links, len(links & topic.challenge)), reverse=True)
        related = [topic for topic in selected if topic.house in links or links & topic.challenge][:2]
        themes = "; ".join(t(*topic.experience) for topic in related)
        if not themes:
            return t("इस अवधि के लिए स्पष्ट जीवन-विषय संबंध नहीं मिला।", "No clear topic connection was found for this period.",
                     "Is daur ke liye saaf jeevan-vishay sambandh nahin mila.")
        return t(f"भाव {_numbers(links)} के संबंध से संभावित अनुभव हैं — {themes}। अपने वास्तविक अनुभव से मिलाएँ।",
                 f"Houses {_numbers(links)} suggest possible themes of {themes}. Compare with your actual experience.",
                 f"Bhav {_numbers(links)} ke sambandh se sambhavit anubhav: {themes}. Apne asal anubhav se milayein.")

    def future(self, topic: LifeTopic, start: date, end: date) -> str:
        t = self.t
        if not topic.support:
            return t("सुरक्षा की कोई निश्चित तारीख या दुर्घटना का पूर्वानुमान इस गणना से नहीं दिया जा सकता।",
                     "The calculation cannot establish a date of safety or predict an accident.",
                     "Is ganana se accident ya safety ki pakki tareekh tay nahin hoti.")
        for row in self.timeline:
            first, last = _period_dates(row)
            if first >= end or last <= start:
                continue
            matched = self.links(row["lord"]) & topic.support
            if not matched:
                continue
            pressure = self.period_links(row) & topic.challenge
            window = _range(max(first, start), min(last, end), t)
            name = self.period_name(row)
            theme = t(*topic.opportunity)
            result = t(f"{window} में {name} भाव {_numbers(matched)} सक्रिय करती है। इस समय {theme} पर ध्यान दें।",
                       f"{window}: {name} connects to houses {_numbers(matched)}. Focus on {theme}.",
                       f"{window} mein {name} ka bhav {_numbers(matched)} se sambandh hai. {theme} par dhyaan dein.")
            if pressure:
                result += t(f" भाव {_numbers(pressure)} भी जुड़े हैं, इसलिए बदलाव में देरी संभव है।",
                            f" Houses {_numbers(pressure)} also connect, so progress may involve delays.",
                            f" Bhav {_numbers(pressure)} bhi jude hain, isliye badlaav mein der sambhav hai.")
            return result
        return t("इस रिपोर्ट अवधि में संबंधित अनुकूल अंतरदशा का सीधा मेल नहीं मिला। नियमित प्रयास जारी रखें।",
                 "No directly matching supportive Antardasha was found in this edition. Continue steady efforts.",
                 "Is report ki avadhi mein seedha anukul Antardasha mel nahin mila. Niyamit prayas jaari rakhein.")


def build_consultation_chapters(
    payload: dict[str, Any], details: dict[str, Any], start: date, end: date, *,
    reported_event: str, current_question: str, purchase_review: dict[str, Any], t: ConsultationLanguage,
) -> list:
    from app.modules.reports.customer_life_guide import Chapter, _short

    timeline = payload.get("antardasha_timeline") or []
    accuracy = payload["customer_details"].get("birth_time_accuracy")
    reading = Reading(details, timeline, t)
    summary = payload.get("kundli_summary") or {}
    minor = summary.get("antardasha") or {}
    major = summary.get("mahadasha") or {}
    active = {**minor, "mahadasha": major["lord"]} if minor and major.get("lord") else None
    exact = accuracy == "exact"
    overview = [
        (t("आपकी बताई पिछली घटना", "Your reported past event", "Aapki batayi purani ghatna"),
         reported_event or t("अभी कोई सत्यापित पिछली घटना दर्ज नहीं है।", "No past event has been reported yet.", "Abhi koi purani ghatna darj nahin hai.")),
        (t("आपका वर्तमान सवाल", "Your current concern", "Aapka abhi ka sawal"),
         current_question or t("नौकरी, व्यापार, धन, संबंध और जीवन में बदलाव।", "Work, business, money, relationships and life changes.", "Naukri, business, paisa, rishte aur badlaav.")),
    ]
    if active and accuracy == "exact":
        overview.append((t("विंशोत्तरी दशा — इस समय का संकेत", "Vimshottari Dasha — current period", "Vimshottari Dasha — abhi ka daur"),
                         reading.period_name(active) + " · " + _range(*_period_dates(active), t)))
    certainty = t("ये ज्योतिषीय संकेत परंपरा पर आधारित हैं। पिछली घटना की पुष्टि आपके अनुभव से होगी और भविष्य का परिणाम परिस्थितियों व प्रयासों पर निर्भर है।",
                  "These are traditional astrological interpretations. Confirm past events with your own experience; future outcomes depend on circumstances and effort.",
                  "Yeh paramparik jyotish ke sanket hain. Purani ghatna ka mel apne anubhav se karein; aage ka nateeja haalat aur prayas par nirbhar hai.")
    chapters = [Chapter(t("आपके जीवन में अभी क्या चल रहा है?", "What is happening in your life?", "Aapke jeevan mein abhi kya chal raha hai?"),
                        t("आपके सवाल और जीवन के विषयों का व्यक्तिगत ज्योतिषीय परामर्श।",
                          "A personal consultation on your questions and life themes.",
                          "Aapke sawalon aur jeevan ke vishayon par vyaktigat paramarsh."),
                        tuple(overview), certainty, layout="highlights")]
    if accuracy != "exact":
        chapters.append(Chapter(t("जन्म समय की अनिश्चितता", "Birth-time uncertainty", "Janm samay ki anishchitata"),
            t("जन्म समय की सटीकता से भाव और दशा की विश्वसनीयता जुड़ी है।",
              "House and period interpretations depend on birth-time accuracy.", "Bhav aur dasha sahi janm samay par nirbhar hain."),
            ((t("गणना की सीमा", "Calculation limits", "Ganana ki seema"),
              t("जन्म समय अज्ञात या अनुमानित है। इसलिए सटीक घटना, भाव या समयावधि का निष्कर्ष सीमित है।",
                "The birth time is unknown or estimated. Exact events, houses and periods cannot be established confidently.",
                "Janm samay agyaat ya anumanit hai. Sateek ghatna, bhav aur avadhi ka nishkarsh seemit hai.")),),
            t("मूल जन्म रिकॉर्ड से समय की पुष्टि करें।", "Confirm the time using the original birth record.", "Asal janm record se samay ki pushti karein.")))
    if accuracy == "unknown" or not reading.bhavas:
        return chapters

    # A reported year selects the periods that actually overlap it, otherwise use recent completed periods.
    past = [row for row in timeline if _period_dates(row)[1] <= start]
    reported_year = re.search(r"\b(?:19|20)\d{2}\b", reported_event)
    if reported_year:
        year = int(reported_year.group())
        relevant = [row for row in timeline if _period_dates(row)[0].year <= year <= _period_dates(row)[1].year and _period_dates(row)[0] < start]
    else:
        relevant = past[-3:]
    event_topic = _matching_topic(reported_event)
    for row in relevant[-3:]:
        first, last = _period_dates(row)
        blocks = [
            (t("विंशोत्तरी दशा का आधार", "Vimshottari Dasha basis", "Vimshottari Dasha ka aadhaar"), reading.period_name(row)),
            (t("उस दौर में क्या अनुभव हुआ हो सकता है?", "What might have been experienced?", "Us daur mein kya anubhav hua ho sakta hai?"), reading.past_topics(row)),
        ]
        if event_topic and reported_year:
            natal, dasha = reading.evidence(event_topic, row)
            blocks.append((t("आपकी बताई घटना का ज्योतिषीय मेल", "Traditional comparison with your reported event",
                             "Aapki batayi ghatna ka jyotishiya mel"), " ".join(filter(None, (natal, dasha)))))
        chapters.append(Chapter(t("बीते जीवन की संभावित स्थिति", "Possible past life themes", "Beete jeevan ki sambhavit sthiti"),
            _range(first, min(last, start), t),
            tuple(blocks),
            t("यदि आपने कोई घटना अनुभव की है, उसका महीना और परिस्थितियाँ मिलाकर देखें। ग्रह किसी घटना का वास्तविक कारण सिद्ध नहीं करते।",
              "Compare any actual event with the period and its real circumstances. Planetary positions do not establish real-world causation.",
              "Kisi asal ghatna ka mahina aur haalat milayein. Grah uski asal wajah siddh nahin karte."), layout="timeline"))

    concern_topic = _matching_topic(current_question)
    ordered_topics = sorted(TOPICS, key=lambda topic: topic != concern_topic) if concern_topic else TOPICS
    for topic in ordered_topics:
        natal, dasha = reading.evidence(topic, active)
        links = reading.period_links(active) if active else set()
        pos = (reading.bhavas.get(topic.house) or {}).get("lord_placed_in_house")
        pressure = (links | ({pos} if pos else set())) & topic.challenge
        support = (links | ({pos} if pos else set())) & topic.support
        if pressure:
            meaning = t(f"यदि आप {t(*topic.experience)} अनुभव कर रहे हैं, तो ऊपर के भाव-संबंध को ज्योतिषीय परंपरा बदलाव और दबाव से जोड़ती है।",
                        f"If you are experiencing {t(*topic.experience)}, traditional interpretation associates the above links with adjustment and pressure.",
                        f"Agar {t(*topic.experience)} ho raha hai, to jyotish parampara upar ke sambandh ko badlaav aur dabaav se jodti hai.")
        elif support:
            meaning = t(f"इस विषय में {t(*topic.opportunity)} के संकेत हैं। रुकावट की स्पष्ट पुष्टि नहीं मिली।",
                        f"The discernible theme is {t(*topic.opportunity)}. There is no clear indication of a specific setback.",
                        f"Yahan {t(*topic.opportunity)} ka sanket hai. Khaas rukawat ka saaf mel nahin mila.")
        else:
            meaning = t("इस विषय में खास रुकावट या अवसर का स्पष्ट भाव-संबंध नहीं मिला।",
                        "There is no clear house link indicating a specific difficulty or opportunity.",
                        "Yahan khaas rukawat ya mauke ka saaf bhav-sambandh nahin mila.")
        if topic.key == "safety":
            meaning += t(" दुर्घटना हुई है या उसका कारण ग्रह थे, ऐसा कुंडली से स्थापित नहीं किया जा सकता।",
                         " A chart cannot establish whether an accident occurred or whether planets caused it.",
                         " Kundli se accident hua tha ya grah uski wajah the, yeh siddh nahin hota.")
        blocks = [
            (t("पराशरी ज्योतिष और विंशोत्तरी दशा", "Parashari Jyotish and Vimshottari Dasha", "Parashari Jyotish aur Vimshottari Dasha"),
             " ".join(filter(None, (natal, dasha)))),
            (t("आपके जीवन में इसका क्या अर्थ है?", "What could this mean in your life?", "Aapke jeevan mein iska kya matlab hai?"), meaning),
        ]
        extra = reading.additional_evidence(topic) if exact else ""
        if extra:
            blocks.append((t("विभागीय गणना / कृष्णमूर्ति पद्धति", "Divisional analysis / KP Astrology", "Vibhagiya ganana / KP Astrology"), extra))
        if exact:
            blocks.append((t("आने वाले समय का संकेत", "Upcoming timing indication", "Aane wale samay ka sanket"), reading.future(topic, start, end)))
        chapters.append(Chapter(t(*topic.title), "", tuple(blocks), t(*topic.action), layout="highlights"))

    transit = (details.get("gochar") or {}).get("planets") or {}
    for planet in ("Saturn", "Jupiter"):
        row = transit.get(planet) or {}
        house = row.get("house_from_natal_lagna")
        if not isinstance(house, int) or not 1 <= house <= 12:
            continue
        en, roman, _, _ = HOUSE_COPY[house]
        name = reading.planet(planet)
        themes = [t(*topic.opportunity) for topic in TOPICS if topic.house == house]
        meaning = ", ".join(themes) or t("उस जीवन क्षेत्र की समीक्षा", en, roman)
        chapters.append(Chapter(t(f"गोचर ज्योतिष — {name}", f"Transit astrology — {name}", f"Gochar Jyotish — {name}"),
            t(f"लग्न से भाव {house} में वर्तमान परिकलित गोचर।", f"Calculated current transit in house {house} from the ascendant.",
              f"Lagna se bhav {house} mein vartaman gochar."),
            ((t("जीवन में संभावित विषय", "Life theme", "Jeevan ka sambhavit vishay"),
              t(f"इस गोचर में {meaning} पर ध्यान देना उपयोगी हो सकता है।", f"This transit traditionally emphasises {meaning}.",
                f"Is gochar mein {meaning} par dhyaan dena upyogi ho sakta hai.")),),
            certainty, layout="highlights"))

    for practice in purchase_review.get("practices", []) if exact else []:
        lords = ", ".join(reading.planet(lord) for lord in practice.get("dasha_lords", []))
        reason = (t(f"आपकी सक्रिय दशा में {lords} का संबंध है।", f"Your active Dasha includes {lords}.",
                    f"Aapki active Dasha mein {lords} ka sambandh hai.") if lords else
                  t("कुंडली में इस उपाय की पारंपरिक शर्त मिली है।", "The chart matches this traditional remedy condition.",
                    "Kundli mein is upay ki paramparik shart mili hai."))
        instructions = practice.get("instructions") or practice.get("purpose") or ""
        chapters.append(Chapter(t("आपके लिए पारंपरिक उपाय", "Your traditional remedy", "Aapke liye paramparik upay"),
            practice.get("remedy_name") or practice.get("practice") or "",
            ((t("क्यों चुना गया", "Why it was selected", "Kyun chuna gaya"), reason),
             (t("कैसे करें", "How to practise", "Kaise karein"), _short(instructions, 400)),
             (t("समय और संदर्भ", "Timing and reference", "Samay aur sandarbh"),
              " · ".join(str(value) for value in (practice.get("mantra"), practice.get("when"), practice.get("duration"), practice.get("source")) if value))),
            t("यह स्वैच्छिक पारंपरिक अभ्यास है। वास्तविक समस्या के समाधान के लिए उचित व्यावहारिक कदम भी लें।",
              "This is a voluntary traditional practice. Continue appropriate practical steps for your actual circumstances.",
              "Yeh ichchha se kiya jaane wala paramparik upay hai. Asal samasya ke liye vyavaharik kadam bhi lein."), layout="highlights"))
    if not exact or not purchase_review.get("practices"):
        chapters.append(Chapter(t("सरल उपाय और आगे के कदम", "Simple practices and next steps", "Aasan upay aur agle kadam"),
            t("अपनी आस्था के अनुसार रोज़ शांत प्रार्थना, सेवा या पाठ करें।",
              "Choose a calm daily prayer, service or recitation according to your beliefs.",
              "Apni aastha ke anusaar roz shaant prarthana, seva ya paath karein."),
            ((t("व्यक्तिगत उपाय", "Personal remedy", "Vyaktigat upay"),
              t("सटीक व्यक्तिगत उपाय के लिए स्पष्ट कुंडली-आधार और वास्तविक समस्या की जानकारी चाहिए।",
                "A targeted traditional remedy requires a clear chart match and the actual situation.",
                "Khaas vyaktigat upay ke liye saaf kundli aadhaar aur asal samasya ki jaankari chahiye.")),), certainty))
    return chapters
