"""Success & Practical Life Improvement Guidance Engine (Section 9)."""

from typing import Any

from app.engines.life_analysis.kundli_extractor import norm_lang, p_label

_CATEGORY_SPECS: tuple[tuple[str, str, str, list[str], list[str], list[str], list[str]], ...] = (
    (
        "career_growth",
        "करियर एवं कार्य प्रगति (Career Growth)",
        "Career Growth",
        ["अपना रिज्यूमे/पोर्टफोलियो अपडेट करें और हर सप्ताह लक्षित कौशल का अभ्यास करें।", "वरिष्ठों/मेंटर से नियमित फीडबैक लें।"],
        ["Update skills/portfolio weekly and seek structured mentor feedback."],
        ["सूर्य को नियमित जल अर्घ्य एवं कार्य में समयबद्धता।"],
        ["Morning discipline & Surya Arghya observance."],
    ),
    (
        "business_development",
        "व्यापार विकास (Business Development)",
        "Business Development",
        ["ग्राहक रिकॉर्ड, नकदी प्रवाह (Cashflow) और अनुबंध लिखित रूप में रखें।", "बिना जांच के उधार या साझेदारी जोखिम न लें।"],
        ["Maintain written cashflow tracking and verify client contracts carefully."],
        ["बुधवार को वाणी में संयम एवं गणेश स्मरण।"],
        ["Mindful communication on Wednesdays."],
    ),
    (
        "education_improvement",
        "शिक्षा एवं कौशल उन्नति (Education Improvement)",
        "Education Improvement",
        ["प्रतिदिन 45–90 मिनट गहन अध्ययन (Deep Work) का निश्चित समय तय करें।", "मॉक टेस्ट व नोट्स का साप्ताहिक दोहराव करें।"],
        ["Set daily 45-90 min distraction-free study blocks with weekly revision."],
        ["गुरुवार को गुरुजनों का सम्मान एवं सरस्वती/बृहस्पति मंत्र स्मरण।"],
        ["Thursday study discipline & gratitude toward teachers."],
    ),
    (
        "financial_planning",
        "आर्थिक योजना एवं बचत (Financial Planning)",
        "Financial Planning",
        ["6 माह का इमरजेंसी फंड व मासिक बजट तैयार करें।", "ज्योतिष के आधार पर किसी सट्टे/शेयर निवेश की गारंटी न मानें; प्रमाणित वित्तीय सलाह लें।"],
        ["Maintain a monthly budget and emergency fund; rely on verified financial planning rather than astrology for investment decisions."],
        ["आय का एक छोटा भाग स्वेच्छा से अन्न/विद्या दान में लगाएं।"],
        ["Voluntary charitable giving within comfortable means."],
    ),
    (
        "relationship_communication",
        "रिश्ते एवं संवाद सुधार (Relationship Communication)",
        "Relationship Communication",
        ["सक्रिय श्रवण (Active Listening) अपनाएं और तनाव की स्थिति में तुरंत प्रतिक्रिया देने से बचें।", "परिवार व जीवनसाथी के लिए सप्ताह में गुणवत्तापूर्ण समय निकालें।"],
        ["Practice calm active listening and schedule distraction-free family time."],
        ["शुक्रवार को सौम्य व्यवहार व कृतज्ञता अभ्यास।"],
        ["Gratitude & calm speech observance."],
    ),
    (
        "personal_development",
        "व्यक्तित्व एवं आत्मविकास (Personal Development)",
        "Personal Development",
        ["नियमित नींद, संतुलित आहार व प्रतिदिन 20 मिनट शारीरिक व्यायाम अपनाएं।", "अति-चिंतन कम करने हेतु दैनिक जर्नल लिखें।"],
        ["Maintain consistent sleep, 20 min daily exercise, and reflective journaling."],
        ["सुबह 10 मिनट प्राणायाम एवं मौन ध्यान।"],
        ["10 minutes daily pranayama & quiet mindfulness."],
    ),
    (
        "family_wellbeing",
        "पारिवारिक सामंजस्य (Family Wellbeing)",
        "Family Wellbeing",
        ["माता-पिता व बुजुर्गों की आवश्यकताओं की नियमित देखभाल करें।", "पारिवारिक निर्णयों में पारदर्शिता रखें।"],
        ["Coordinate shared family responsibilities transparently and check in regularly with elders."],
        ["रविवार/बड़ों का अभिवादन एवं पारिवारिक शांति प्रार्थना।"],
        ["Respectful greetings to elders and household harmony."],
    ),
    (
        "spiritual_practices",
        "आध्यात्मिक एवं मानसिक शांति (Spiritual Practices)",
        "Spiritual Practices",
        ["आध्यात्मिक अभ्यास को भय या दबाव के बजाय मानसिक शांति और नैतिक स्पष्टता के रूप में अपनाएं।"],
        ["Adopt spiritual routines for inner clarity and composure, never out of fear."],
        ["ग्राहक की आस्था अनुसार अनुमोदित सरल मंत्र/प्रार्थना।"],
        ["Simple astrologer-approved daily prayer or mantra."],
    ),
    (
        "discipline_and_consistency",
        "अनुशासन एवं निरंतरता (Discipline & Consistency)",
        "Discipline & Consistency",
        ["एक बार में अधिकतम 3 साप्ताहिक प्राथमिकताएँ चुनें और प्रतिदिन उनकी प्रगति जांचें।"],
        ["Focus on top 3 weekly priorities and track daily execution consistently."],
        ["शनिवार को श्रमिक/जरूरतमंद के प्रति सम्मान एवं समयपालन।"],
        ["Saturday punctuality and respectful service observance."],
    ),
)


def build_success_guidance(
    *,
    vedic_data: dict[str, Any],
    problem_categories: list[str],
    language: str = "hinglish",
) -> dict[str, Any]:
    """Generate categorized guidance and 5 timed action-plan horizons without artificial percentages."""
    lang = norm_lang(language)
    dasha = vedic_data.get("vimshottari_dasha") or {}
    m_lord = (dasha.get("current_mahadasha") or {}).get("lord")
    a_lord = (dasha.get("current_antardasha") or {}).get("lord")
    cats = set(problem_categories or ["general_life_analysis"])

    guidance_items: list[dict[str, Any]] = []
    for cat_key, label_hi, label_en, prac_hi, prac_en, trad_hi, trad_en in _CATEGORY_SPECS:
        high_prio = any(k in cat_key for k in cats) or cat_key in ("career_growth", "discipline_and_consistency")
        if not (m_lord and a_lord):
            challenges = []
        elif lang == "hi":
            challenges = [f"सक्रिय {p_label(m_lord, 'hi')} / {p_label(a_lord, 'hi')} अवधि में अधीरता व बिखराव से बचना आवश्यक है।"]
        else:
            challenges = [f"Avoid impatience and scattered focus during {m_lord}/{a_lord} period."]

        guidance_items.append(
            {
                "category": cat_key,
                "category_title": label_hi if lang == "hi" else label_en,
                "priority_level": "high" if high_prio else "medium",
                "practical_actions": prac_hi if lang == "hi" else prac_en,
                "traditional_practices": trad_hi if lang == "hi" else trad_en,
                "challenges_to_consider": challenges,
                "evidence_note": (
                    "व्यावहारिक कदम आधुनिक कार्य-प्रबंधन पर आधारित हैं; पारंपरिक अभ्यास वैकल्पिक आध्यात्मिक सहयोग हैं (कोई कृत्रिम सफलता प्रतिशत या गारंटी नहीं)।"
                    if lang == "hi"
                    else "Practical steps are evidence-informed habits kept distinct from traditional spiritual observances; no artificial success percentages."
                ),
            }
        )

    if lang == "hi":
        action_plan = [
            {
                "horizon": "immediate",
                "horizon_label": "तत्काल कार्ययोजना (Immediate: 1–7 दिन)",
                "practical_steps": [
                    "मुख्य समस्या से जुड़े सभी तथ्य, दस्तावेज़ और लक्ष्य एक स्थान पर लिखें।",
                    "दैनिक नींद, समय-सारिणी और अनावश्यक खर्च पर रोक की शुरुआत करें।",
                ],
                "traditional_observance": "अनुमोदित सरल मंत्र/सूर्य अर्घ्य शांतिपूर्वक प्रारंभ करें।",
            },
            {
                "horizon": "30_days",
                "horizon_label": "30-दिवसीय कार्ययोजना (30-Day Plan)",
                "practical_steps": [
                    "चयनित मुख्य क्षेत्र (करियर/व्यवसाय/शिक्षा/परिवार) में प्रतिदिन 60 मिनट केंद्रित प्रयास।",
                    "सप्ताह में एक बार अपनी प्रगति व वित्तीय बजट की समीक्षा करें।",
                ],
                "traditional_observance": f"{p_label(a_lord, 'hi')} से जुड़े साप्ताहिक अनुशासन/दान अभ्यास को नियमित रखें।",
            },
            {
                "horizon": "90_days",
                "horizon_label": "90-दिवसीय कार्ययोजना (90-Day Plan)",
                "practical_steps": [
                    "एक नए प्रमाणित कौशल या व्यावसायिक सुधार को पूरा करें और परिणामों का मूल्यांकन करें।",
                    "ज्योतिषी के साथ 90-दिन की फॉलो-अप समीक्षा करें।",
                ],
                "traditional_observance": "40/43 दिवसीय सरल साधना या सेवा चक्र पूर्ण कर अनुभव साझा करें।",
            },
            {
                "horizon": "6_months",
                "horizon_label": "6-माह कार्ययोजना (6-Month Plan)",
                "practical_steps": [
                    "वित्तीय सुरक्षा निधि व करियर/व्यापार स्थिरता मानकों की समीक्षा व विस्तार।",
                ],
                "traditional_observance": "आगामी अंतरदशा/गोचर परिवर्तन के अनुसार नए प्राथमिकता क्षेत्र तय करें।",
            },
            {
                "horizon": "long_term",
                "horizon_label": "दीर्घकालिक लक्ष्य (Long-Term Goals: 1–5 वर्ष)",
                "practical_steps": [
                    "निरंतर सीखने, स्वास्थ्य संरक्षण और संतुलित पारिवारिक विकास के स्थायी स्तंभ बनाएं।",
                ],
                "traditional_observance": f"वर्तमान {p_label(m_lord, 'hi')} महादशा के दीर्घकालिक सबक को जीवन-मूल्यों में उतारें।",
            },
        ]
    else:
        action_plan = [
            {
                "horizon": "immediate",
                "horizon_label": "Immediate Plan (Days 1-7)",
                "practical_steps": [
                    "Document top 1-2 measurable goals and eliminate avoidable daily distractions.",
                    "Stabilize sleep schedule and immediate expense tracking.",
                ],
                "traditional_observance": "Begin astrologer-approved daily grounding prayer/mantra calmly.",
            },
            {
                "horizon": "30_days",
                "horizon_label": "30-Day Action Plan",
                "practical_steps": [
                    "Dedicate 60 minutes daily to core career, study, or relationship priority.",
                    "Complete 4 weekly progress reviews.",
                ],
                "traditional_observance": f"Maintain weekly discipline aligned with {a_lord} Antardasha.",
            },
            {
                "horizon": "90_days",
                "horizon_label": "90-Day Action Plan",
                "practical_steps": [
                    "Finish one concrete skill, outreach, or financial stabilization milestone.",
                    "Schedule Astrologer consultation follow-up review.",
                ],
                "traditional_observance": "Complete 40/43-day simple observance cycle.",
            },
            {
                "horizon": "6_months",
                "horizon_label": "6-Month Action Plan",
                "practical_steps": ["Review savings buffer, work progression, and upcoming transit shifts."],
                "traditional_observance": "Re-evaluate optional practices ahead of next Antardasha shift.",
            },
            {
                "horizon": "long_term",
                "horizon_label": "Long-Term Goals (1-5 Years)",
                "practical_steps": ["Build resilient skills, health habits, and ethical wealth over Dasha cycles."],
                "traditional_observance": f"Integrate steady lessons of {m_lord} Mahadasha.",
            },
        ]

    return {
        "success_guidance": guidance_items,
        "practical_action_plan": action_plan,
    }
