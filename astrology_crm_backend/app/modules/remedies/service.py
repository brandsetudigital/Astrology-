"""Verified Personalized Remedies Engine with conflict checking, Hindi localization, and Astrologer approval."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import (
    AstrologySystem,
    CaseStatus,
    KnowledgeApprovalStatus,
    RemedyCategory,
    ReviewStatus,
)
from app.core.exceptions import NotFoundError
from app.engines.astronomy.schemas import RASHI_LORDS
from app.engines.knowledge_engine.service import get_verified_remedy_catalogue
from app.engines.rule_engine.service import extract_chart_facts
from app.modules.case_management.models import CaseStatusHistory
from app.modules.customer_problems.models import CustomerProblem
from app.modules.remedies.models import (
    CustomerRemedy,
    Remedy,
    RemedyExecutionHistory,
    RemedyRule,
)
from app.modules.users.models import User
from app.utils.access import ensure_case_access, ensure_customer_access
from app.utils.audit import record_audit_log

# Curated verified traditional remedies catalog (with verified mantras, cost tiers, conflicts, & Hindi editions)
SEED_REMEDIES: list[dict[str, Any]] = [
    {
        "remedy_code": "MANTRA_HANUMAN_CHALISA_MARS",
        "remedy_name": "Hanuman Chalisa Recitation & Tuesday Seva",
        "remedy_type": RemedyCategory.STOTRA,
        "astrology_system": AstrologySystem.VEDIC,
        "related_planet": "Mars",
        "mantra_text": "ॐ अं अंगारकाय नमः (तथा श्री हनुमान चालीसा पाठ)",
        "repetition_count": "1 पाठ (अथवा 108 जप)",
        "estimated_cost": "निःशुल्क / ₹0 (Free)",
        "traditional_purpose": "Traditional harmonizing observance for Mars-related agitation or Mangal Dosha indicators.",
        "instructions": "Recite Hanuman Chalisa calmly after morning bath; focus on patience and disciplined speech.",
        "materials": ["Clean seating mat", "Optional sesame or ghee diya"],
        "day_and_time": "Tuesdays, morning or evening",
        "duration": "40 consecutive days or weekly Tuesdays",
        "precautions": "No fasting required if medically inadvisable; avoid anger or harsh speech on Tuesdays. No guaranteed outcomes.",
        "alternative_remedy": "Simple silent meditation or donating red lentils (masoor dal) to a local food kitchen.",
        "source_reference": "Traditional Parashari & Bhakti Observances",
        "cost_tier": "free",
        "hi": {
            "remedy_name": "हनुमान चालीसा पाठ एवं मंगलवार सेवा",
            "traditional_purpose": "मंगल दोष संकेतक या मंगल जनित उग्रता में मानसिक संयम व शांति हेतु पारंपरिक अभ्यास।",
            "instructions": "प्रातः स्नान के बाद स्वच्छ आसन पर बैठकर शांत मन से श्री हनुमान चालीसा का पाठ करें तथा वाणी व क्रोध पर नियंत्रण रखें।",
            "day_and_time": "मंगलवार, प्रातः या सायंकाल",
            "duration": "40 दिन निरंतर अथवा प्रत्येक मंगलवार",
            "precautions": "स्वास्थ्य समस्या होने पर उपवास न रखें; किसी चमत्कार की गारंटी न मानें, केवल सकारात्मक अनुशासन अपनाएं।",
            "alternative_remedy": "ज़रूरतमंद भोजनशाला में मसूर दाल का स्वैच्छिक दान अथवा 10 मिनट मौन ध्यान।",
            "source_reference": "बृहत्पाराशर होराशास्त्र एवं पारंपरिक भक्ति विधान",
            "materials": ["स्वच्छ आसन", "तिल या घी का दीपक (वैकल्पिक)"],
        },
        "rule": {
            "condition_name": "Mangal Dosha or Mars in challenging house",
            "dosha_name": "Mangal Dosha",
            "condition_json": {"dosha_present": "Mangal Dosha"},
            "exception_json": None,
            "conflicting_remedy_codes": ["RATNA_RED_CORAL"],
            "priority": 90,
        },
    },
    {
        "remedy_code": "MANTRA_SHANI_SEVA",
        "remedy_name": "Shani Beej Mantra & Saturday Shram Seva",
        "remedy_type": RemedyCategory.SEVA,
        "astrology_system": AstrologySystem.VEDIC,
        "related_planet": "Saturn",
        "mantra_text": "ॐ शं शनैश्चराय नमः",
        "repetition_count": "108 जप (1 माला)",
        "estimated_cost": "निःशुल्क / स्वैच्छिक सेवा",
        "traditional_purpose": "Traditional observance during Saturn Mahadasha/Antardasha or career delays.",
        "instructions": "Chant 'Om Sham Shanicharaya Namah' 108 times with mindfulness and practice respectful service to elderly or labor workers.",
        "materials": ["Rudraksha or Tulsi mala (optional)"],
        "day_and_time": "Saturdays, evening after sunset",
        "duration": "19 Saturdays or during Saturn transit/dasha",
        "precautions": "Avoid superstitious fear; emphasize ethical discipline, punctuality, and honest work.",
        "alternative_remedy": "Donate black sesame or mustard oil only according to personal means.",
        "source_reference": "Brihat Parashara Hora Shastra (Graha Shanti)",
        "cost_tier": "free",
        "hi": {
            "remedy_name": "शनि बीज मंत्र एवं शनिवार श्रम सेवा",
            "traditional_purpose": "शनि महादशा/अंतरदशा या कार्यक्षेत्र में विलंब के समय धैर्य, कर्मनिष्ठा व संतुलन हेतु पारंपरिक उपाय।",
            "instructions": "शनिवार सायंकाल 'ॐ शं शनैश्चराय नमः' का 108 बार शांत मन से जप करें तथा बुजुर्गों और श्रमजीवियों के प्रति सम्मान व सहयोग का भाव रखें।",
            "day_and_time": "शनिवार, सूर्यास्त के बाद सायंकाल",
            "duration": "19 शनिवार अथवा शनि दशा/गोचर अवधि तक",
            "precautions": "किसी अंधविश्वास या भय से बचें; समयपालन, ईमानदार परिश्रम और अनुशासन प्रमुख हैं।",
            "alternative_remedy": "अपनी सुविधा अनुसार काले तिल या सरसों के तेल का स्वैच्छिक दान।",
            "source_reference": "बृहत्पाराशर होराशास्त्र (ग्रह शांति अध्याय)",
            "materials": ["रुद्राक्ष या तुलसी माला (वैकल्पिक)"],
        },
        "rule": {
            "condition_name": "Saturn active dasha or career/job question",
            "planet": "Saturn",
            "condition_json": {"dasha_lord_in": ["Saturn"], "problem_category_in": ["job", "career", "business", "finance", "general_life_analysis"]},
            "exception_json": None,
            "conflicting_remedy_codes": ["RATNA_BLUE_SAPPHIRE"],
            "priority": 85,
        },
    },
    {
        "remedy_code": "MANTRA_GURU_DAAN",
        "remedy_name": "Brihaspati Mantra & Thursday Knowledge Daan",
        "remedy_type": RemedyCategory.DAAN,
        "astrology_system": AstrologySystem.VEDIC,
        "related_planet": "Jupiter",
        "mantra_text": "ॐ बृं बृहस्पतये नमः",
        "repetition_count": "108 जप (प्रत्येक गुरुवार)",
        "estimated_cost": "निःशुल्क / न्यूनतम (₹0–₹150)",
        "traditional_purpose": "Traditional strengthening of wisdom, career ethics, and auspicious guidance.",
        "instructions": "Offer respectful gratitude to teachers/mentors and donate educational books or yellow food items within comfortable means.",
        "materials": ["Books or simple yellow grains (chana dal)"],
        "day_and_time": "Thursdays, morning",
        "duration": "16 Thursdays",
        "precautions": "Never spend beyond comfortable financial capacity; sincere mentorship/study is primary.",
        "alternative_remedy": "Recite 'Om Brim Brihaspataye Namah' 108 times on Thursday mornings.",
        "source_reference": "Phaladeepika & Graha Shanti Vidhi",
        "cost_tier": "low_or_free",
        "hi": {
            "remedy_name": "बृहस्पति मंत्र एवं गुरुवार विद्या/पुस्तक दान",
            "traditional_purpose": "विवेक, सही निर्णय, विवाह/शिक्षा सामंजस्य और कार्यक्षेत्र में नैतिक प्रगति हेतु पारंपरिक उपाय।",
            "instructions": "गुरुवार प्रातः अपने गुरुजनों/वरिष्ठों का सम्मान करें तथा सामर्थ्य अनुसार किसी विद्यार्थी को पुस्तक, कॉपी या चना दाल का दान करें।",
            "day_and_time": "गुरुवार, प्रातःकाल",
            "duration": "16 गुरुवार",
            "precautions": "अपनी आर्थिक क्षमता से अधिक खर्च बिल्कुल न करें; निरंतर अध्ययन व सही सलाह मुख्य आधार है।",
            "alternative_remedy": "केवल गुरुवार प्रातः 'ॐ बृं बृहस्पतये नमः' का 108 बार जप करें (पूर्णतः निःशुल्क)।",
            "source_reference": "फलदीपिका एवं ग्रह शांति विधि",
            "materials": ["अध्ययन पुस्तक या चना दाल (सामर्थ्य अनुसार)"],
        },
        "rule": {
            "condition_name": "Jupiter dasha or career/marriage/education focus",
            "planet": "Jupiter",
            "condition_json": {"problem_category_in": ["career", "job", "education", "marriage", "general_life_analysis"]},
            "exception_json": None,
            "conflicting_remedy_codes": [],
            "priority": 80,
        },
    },
    {
        "remedy_code": "MANTRA_CHANDRA_KEMADRUMA",
        "remedy_name": "Somavaar Shiva Abhishek & Mindful Breathing",
        "remedy_type": RemedyCategory.PUJA,
        "astrology_system": AstrologySystem.VEDIC,
        "related_planet": "Moon",
        "mantra_text": "ॐ सों सोमाय नमः / ॐ नमः शिवाय",
        "repetition_count": "108 जप (सोमवार)",
        "estimated_cost": "निःशुल्क (जल अर्पण)",
        "traditional_purpose": "Traditional calming observance when Moon lacks flanking support (Kemadruma indicator) or emotional stress is reported.",
        "instructions": "Offer clean water or raw milk respectfully at a Shiva shrine on Mondays and practice 10 minutes of calm pranayama.",
        "materials": ["Clean water"],
        "day_and_time": "Mondays, morning",
        "duration": "11 Mondays",
        "precautions": "If medical anxiety or depression exists, seek qualified healthcare support alongside spiritual practices.",
        "alternative_remedy": "Chant 'Om Som Somaya Namah' 108 times on Monday evenings.",
        "source_reference": "Brihat Parashara Hora Shastra",
        "cost_tier": "free",
        "hi": {
            "remedy_name": "सोमवार शिव जलाभिषेक एवं प्राणायाम अभ्यास",
            "traditional_purpose": "चंद्र अंतरदशा, केमद्रुम योग या मानसिक अस्थिरता में मन की शांति व एकाग्रता हेतु पारंपरिक उपाय।",
            "instructions": "सोमवार प्रातः स्वच्छ जल शिवलिंग पर अर्पित करें और प्रतिदिन 10 मिनट शांत मन से प्राणायाम व गहरी सांस का अभ्यास करें।",
            "day_and_time": "सोमवार, प्रातःकाल",
            "duration": "11 सोमवार",
            "precautions": "यदि अत्यधिक मानसिक तनाव या स्वास्थ्य समस्या हो, तो प्रमाणित चिकित्सक की सलाह अवश्य लें।",
            "alternative_remedy": "सोमवार संध्या में 'ॐ सों सोमाय नमः' का 108 बार शांत जप करें।",
            "source_reference": "बृहत्पाराशर होराशास्त्र (चंद्र विचार)",
            "materials": ["तांबे/स्टील का लोटा", "स्वच्छ जल"],
        },
        "rule": {
            "condition_name": "Kemadruma or Moon dasha",
            "dosha_name": "Kemadruma Dosha",
            "condition_json": {"dosha_present": "Kemadruma Dosha"},
            "exception_json": None,
            "conflicting_remedy_codes": [],
            "priority": 88,
        },
    },
    {
        "remedy_code": "MANTRA_RAHU_KETU_SHANTI",
        "remedy_name": "Rahu-Ketu Shanti Mantra & Bird Feeding Seva",
        "remedy_type": RemedyCategory.MANTRA,
        "astrology_system": AstrologySystem.VEDIC,
        "related_planet": "Rahu/Ketu",
        "mantra_text": "ॐ नमः शिवाय (अथवा ॐ रां राहवे नमः)",
        "repetition_count": "108 जप प्रतिदिन",
        "estimated_cost": "न्यूनतम (₹0–₹50)",
        "traditional_purpose": "Traditional observance for Kaal Sarp or Rahu/Ketu Dasha periods.",
        "instructions": "Chant 'Om Namah Shivaya' 108 times daily and feed grains to birds respectfully.",
        "materials": ["Mixed grains for birds"],
        "day_and_time": "Saturdays or Wednesdays, morning",
        "duration": "43 days",
        "precautions": "Do not purchase expensive fear-driven rituals; simple daily mantra and ethical clarity are recommended first.",
        "alternative_remedy": "Donate clean blankets or food to a shelter once a month.",
        "source_reference": "Traditional Graha Shanti Compendium",
        "cost_tier": "low_or_free",
        "hi": {
            "remedy_name": "राहु-केतु शांति मंत्र एवं पक्षी सेवा",
            "traditional_purpose": "कालसर्प संकेतक या राहु/केतु दशा अवधि में भ्रम दूर कर स्पष्टता व संतुलन लाने हेतु पारंपरिक उपाय।",
            "instructions": "प्रतिदिन 108 बार 'ॐ नमः शिवाय' का शांत जप करें तथा प्रातःकाल पक्षियों को दाना व स्वच्छ जल रखें।",
            "day_and_time": "बुधवार या शनिवार, प्रातःकाल",
            "duration": "43 दिन निरंतर",
            "precautions": "किसी महंगे या डराने वाले अनुष्ठान में धन व्यर्थ न करें; सरल मंत्र व स्पष्ट सोच ही मुख्य आधार है।",
            "alternative_remedy": "माह में एक बार किसी आश्रय गृह में भोजन या कंबल का स्वैच्छिक दान।",
            "source_reference": "पारंपरिक ग्रह शांति संग्रह",
            "materials": ["पक्षियों के लिए मिश्रित दाना व स्वच्छ जल"],
        },
        "rule": {
            "condition_name": "Kaal Sarp or Rahu/Ketu dasha",
            "dosha_name": "Kaal Sarp Dosha",
            "condition_json": {"dasha_lord_in": ["Rahu", "Ketu"]},
            "exception_json": None,
            "conflicting_remedy_codes": [],
            "priority": 82,
        },
    },
    {
        "remedy_code": "LAL_KITAB_SUN_COPPER",
        "remedy_name": "Lal Kitab Morning Surya Arghya",
        "remedy_type": RemedyCategory.LAL_KITAB,
        "astrology_system": AstrologySystem.LAL_KITAB,
        "related_planet": "Sun",
        "mantra_text": "ॐ घृणि सूर्याय नमः",
        "repetition_count": "11 अथवा 21 बार अर्घ्य के समय",
        "estimated_cost": "निःशुल्क (तांबे का पात्र)",
        "traditional_purpose": "Traditional Lal Kitab observance for vitality, authority, and workplace recognition.",
        "instructions": "Offer clean water to the rising Sun using a copper vessel in the morning.",
        "materials": ["Copper tumbler", "Clean water"],
        "day_and_time": "Daily within 1 hour of sunrise",
        "duration": "43 consecutive days",
        "precautions": "Avoid looking directly into intense midday sun; keep practice simple and regular.",
        "alternative_remedy": "Offer respectful greetings to father/elders each morning.",
        "source_reference": "Lal Kitab Traditional Upay Compendium",
        "cost_tier": "free",
        "hi": {
            "remedy_name": "लाल किताब प्रातः सूर्य अर्घ्य उपाय",
            "traditional_purpose": "कार्यक्षेत्र में आत्मविश्वास, नेतृत्व क्षमता व सम्मान वृद्धि हेतु लाल किताब का पारंपरिक उपाय।",
            "instructions": "सूर्योदय के 1 घंटे के भीतर तांबे के लोटे में स्वच्छ जल भरकर उगते सूर्य को शांतिपूर्वक अर्घ्य दें।",
            "day_and_time": "प्रतिदिन सूर्योदय के समय",
            "duration": "43 दिन निरंतर",
            "precautions": "तेज़ दोपहर के सूर्य को सीधी आंखों से न देखें; नियमितता बनाए रखें।",
            "alternative_remedy": "प्रत्येक प्रातः पिता व वरिष्ठजनों का चरण स्पर्श/अभिवादन करें।",
            "source_reference": "लाल किताब पारंपरिक उपाय संग्रह",
            "materials": ["तांबे का लोटा", "स्वच्छ जल"],
        },
        "rule": {
            "condition_name": "Sun dasha or career/authority focus",
            "planet": "Sun",
            "condition_json": {"problem_category_in": ["job", "career", "promotion", "general_life_analysis"]},
            "exception_json": None,
            "conflicting_remedy_codes": [],
            "priority": 70,
        },
    },
    {
        "remedy_code": "VRAT_BUDH_GREEN_SEVA",
        "remedy_name": "Budhwar Ganesh Stotra, Vrat & Green Daan",
        "remedy_type": RemedyCategory.VRAT,
        "astrology_system": AstrologySystem.VEDIC,
        "related_planet": "Mercury",
        "mantra_text": "ॐ गं गणपतये नमः",
        "repetition_count": "21 अथवा 108 जप",
        "estimated_cost": "निःशुल्क / न्यूनतम (₹0–₹60)",
        "traditional_purpose": "Traditional Mercury & intellect balancing observance for business communication and studies.",
        "instructions": "Observe sattvic light diet on Wednesdays if healthy, recite Ganesh Atharvashirsha or mantra, and feed green fodder/moong.",
        "materials": ["Clean seat", "Optional whole green moong"],
        "day_and_time": "Wednesdays, morning",
        "duration": "11 Wednesdays",
        "precautions": "Skip fasting if diabetic, pregnant, or advised against fasting by a doctor.",
        "alternative_remedy": "Practice honest written commitments and clear business/study notes.",
        "source_reference": "Narada Purana & Graha Shanti Vidhi",
        "cost_tier": "low_or_free",
        "hi": {
            "remedy_name": "बुधवार गणेश स्तोत्र एवं सात्विक व्रत/सेवा",
            "traditional_purpose": "व्यापार, संचार कौशल, बुद्धि व शिक्षा में स्पष्टता हेतु पारंपरिक बुध शांति उपाय।",
            "instructions": "बुधवार प्रातः 'ॐ गं गणपतये नमः' का जप करें, सात्विक हल्का आहार लें तथा सामर्थ्य अनुसार हरी मूंग या गौ-सेवा करें।",
            "day_and_time": "बुधवार, प्रातःकाल",
            "duration": "11 बुधवार",
            "precautions": "मधुमेह, कमज़ोरी या डॉक्टरी मनाही में उपवास न करें; केवल मंत्र व संयम पर्याप्त है।",
            "alternative_remedy": "दैनिक कार्यों व लेन-देन का लिखित हिसाब रखने की आदत।",
            "source_reference": "नारद पुराण एवं ग्रह शांति विधि",
            "materials": ["स्वच्छ आसन", "साबुत हरी मूंग (वैकल्पिक)"],
        },
        "rule": {
            "condition_name": "Mercury focus for business/education/finance",
            "planet": "Mercury",
            "condition_json": {"problem_category_in": ["business", "education", "finance"]},
            "exception_json": None,
            "conflicting_remedy_codes": [],
            "priority": 74,
        },
    },
    {
        "remedy_code": "YANTRA_SHUKRA_HARMONY",
        "remedy_name": "Shukra Harmony Mantra & Optional Clean Shukra Yantra",
        "remedy_type": RemedyCategory.YANTRA,
        "astrology_system": AstrologySystem.VEDIC,
        "related_planet": "Venus",
        "mantra_text": "ॐ शुं शुक्राय नमः",
        "repetition_count": "108 जप (शुक्रवार)",
        "estimated_cost": "निःशुल्क (कागज पर लिखित/मंत्र केवल)",
        "traditional_purpose": "Traditional harmony observance for marriage, partnership grace, and mutual respect.",
        "instructions": "Maintain cleanliness, practice respectful dialogue with spouse/partner, and optionally keep a clean geometric Shukra Yantra at prayer space.",
        "materials": ["Clean prayer space", "Simple printed/etched Yantra (optional)"],
        "day_and_time": "Fridays, morning",
        "duration": "21 Fridays",
        "precautions": "Avoid buying overpriced 'energized' metal plates; faith and harmonious behavior are primary.",
        "alternative_remedy": "Chant 'Om Shum Shukraya Namah' calmly on Friday mornings.",
        "source_reference": "Brihat Parashara Hora Shastra & Tantra-Sar",
        "cost_tier": "free",
        "hi": {
            "remedy_name": "शुक्र सामंजस्य मंत्र एवं स्वच्छ श्री/शुक्र यंत्र",
            "traditional_purpose": "विवाह, दांपत्य सुख, साझेदारी व पारिवारिक सौहार्द बढ़ाने हेतु पारंपरिक उपाय।",
            "instructions": "शुक्रवार प्रातः स्वच्छ वस्त्र धारण कर 'ॐ शुं शुक्राय नमः' का 108 जप करें तथा जीवनसाथी व परिवार से सम्मानपूर्वक संवाद रखें।",
            "day_and_time": "शुक्रवार, प्रातःकाल",
            "duration": "21 शुक्रवार",
            "precautions": "महंगे कथित 'सिद्ध यंत्र' खरीदने का कोई दबाव नहीं; घर की स्वच्छता व मधुर वाणी ही वास्तविक उपाय है।",
            "alternative_remedy": "शुक्रवार को किसी कन्या या परिवारजन को मीठा/सफेद अन्न प्रेमपूर्वक भेंट करें।",
            "source_reference": "बृहत्पाराशर होराशास्त्र",
            "materials": ["स्वच्छ पूजा स्थान"],
        },
        "rule": {
            "condition_name": "Venus relationship/marriage support",
            "planet": "Venus",
            "condition_json": {"problem_category_in": ["marriage", "relationship"]},
            "exception_json": None,
            "conflicting_remedy_codes": ["RATNA_DIAMOND"],
            "priority": 78,
        },
    },
    {
        "remedy_code": "RUDRAKSHA_5_MUKHI_PEACE",
        "remedy_name": "5-Mukhi Rudraksha (Optional) & Daily Gayatri Jap",
        "remedy_type": RemedyCategory.RUDRAKSHA,
        "astrology_system": AstrologySystem.VEDIC,
        "related_planet": "Jupiter/General",
        "mantra_text": "ॐ भूर्भुवः स्वः तत्सवितुर्वरेण्यं भर्गो देवस्य धीमहि धियो यो नः प्रचोदयात्",
        "repetition_count": "11 अथवा 108 जप",
        "estimated_cost": "निःशुल्क मंत्र (रुद्राक्ष वैकल्पिक)",
        "traditional_purpose": "Universal traditional Sattvic support for clarity, health routine discipline, and mental peace.",
        "instructions": "Practice morning Gayatri Mantra calmly; if personal preference aligns, a simple verified 5-Mukhi Rudraksha may be worn cleanly.",
        "materials": ["None required for mantra", "Optional simple 5-Mukhi Rudraksha"],
        "day_and_time": "Morning after bath",
        "duration": "Daily spiritual habit",
        "precautions": "Rudraksha is strictly optional; never purchase exotic/rare claims from unverified sellers.",
        "alternative_remedy": "Silent morning Gayatri Mantra meditation without wearing any bead.",
        "source_reference": "Shiva Purana (Vidyeshvara Samhita)",
        "cost_tier": "low_or_free",
        "hi": {
            "remedy_name": "दैनिक गायत्री जप एवं (वैकल्पिक) पंचमुखी रुद्राक्ष",
            "traditional_purpose": "मानसिक एकाग्रता, स्वास्थ्य अनुशासन और आत्मिक संतुलन हेतु सार्वभौमिक सात्विक उपाय।",
            "instructions": "प्रातः स्नान के पश्चात शांत मन से गायत्री मंत्र का 11 या 108 बार जप करें। आस्था हो तो सरल पंचमुखी रुद्राक्ष धारण कर सकते हैं।",
            "day_and_time": "प्रतिदिन प्रातःकाल",
            "duration": "नियमित सात्विक अभ्यास",
            "precautions": "पंचमुखी रुद्राक्ष पूर्णतः वैकल्पिक है; महंगे या दुर्लभ मुखी रुद्राक्ष के किसी दावे के झांसे में न आएं।",
            "alternative_remedy": "बिना किसी माला के केवल 5 मिनट गायत्री मंत्र स्मरण।",
            "source_reference": "शिव पुराण (विद्येश्वर संहिता)",
            "materials": ["मंत्र जप हेतु कोई विशेष सामग्री अनिवार्य नहीं"],
        },
        "rule": {
            "condition_name": "Health/General clarity & peace",
            "planet": "Jupiter",
            "condition_json": {"problem_category_in": ["health_concerns", "general_life_analysis", "family", "property"]},
            "exception_json": None,
            "conflicting_remedy_codes": [],
            "priority": 65,
        },
    },
    {
        "remedy_code": "HAVAN_GAYATRI_NAVGRAHA_HOME",
        "remedy_name": "Simple Home Navgraha Smaran & Samidha Prayer",
        "remedy_type": RemedyCategory.HAVAN,
        "astrology_system": AstrologySystem.VEDIC,
        "related_planet": "All Navgraha",
        "mantra_text": "ॐ नवग्रहेभ्यो नमः",
        "repetition_count": "21 आहुति/स्मरण (मासिक)",
        "estimated_cost": "न्यूनतम (घर पर उपलब्ध सामग्री)",
        "traditional_purpose": "Traditional gratitude & harmony prayer for household peace and major Dasha transitions.",
        "instructions": "Offer simple ghee/camphor lamp prayer at home with family during Sankranti or Dasha transitions; no expensive priest ritual required.",
        "materials": ["Clean earthen lamp", "Ghee or camphor"],
        "day_and_time": "Sunday or Purnima morning",
        "duration": "Monthly or at annual birthday",
        "precautions": "Ensure fire safety and ventilation indoors; avoid expensive commercial havan packages.",
        "alternative_remedy": "Recite Navgraha Stotra cleanly without lighting fire if indoors.",
        "source_reference": "Grihya Sutra & Navgraha Shanti Vidhi",
        "cost_tier": "low_or_free",
        "hi": {
            "remedy_name": "सरल गृह नवग्रह स्मरण एवं सात्विक दीप-प्रार्थना",
            "traditional_purpose": "गृह-शांति, पारिवारिक एकता व दशा संधि पर सद्भाव हेतु सरल पारिवारिक प्रार्थना।",
            "instructions": "पूर्णिमा या संक्रांति पर परिवार के साथ घर में शुद्ध घी का दीपक जलाकर 'ॐ नवग्रहेभ्यो नमः' का 21 बार स्मरण करें।",
            "day_and_time": "पूर्णिमा अथवा जन्म-तिथि प्रातः",
            "duration": "मासिक या वार्षिक परंपरा",
            "precautions": "घर के भीतर अग्नि सुरक्षा का ध्यान रखें; किसी महंगे पैकेज अनुष्ठान की आवश्यकता नहीं है।",
            "alternative_remedy": "बिना हवन के केवल नवग्रह स्तोत्र का शांतिपूर्ण पाठ।",
            "source_reference": "गृह्य सूत्र एवं नवग्रह शांति विधि",
            "materials": ["मिट्टी का दीपक", "शुद्ध घी या कपूर"],
        },
        "rule": {
            "condition_name": "Family/Property/Annual transition prayer",
            "condition_json": {"problem_category_in": ["family", "property", "foreign_travel", "general_life_analysis"]},
            "exception_json": None,
            "conflicting_remedy_codes": [],
            "priority": 60,
        },
    },
    {
        "remedy_code": "RATNA_YELLOW_SAPPHIRE",
        "remedy_name": "Pukhraj (Yellow Sapphire) Ratna Option (Review Only)",
        "remedy_type": RemedyCategory.RATNA,
        "astrology_system": AstrologySystem.VEDIC,
        "related_planet": "Jupiter",
        "mantra_text": "ॐ बृं बृहस्पतये नमः",
        "repetition_count": "धारण से पूर्व 108 जप",
        "estimated_cost": "उच्च (वैकल्पिक — मुफ़्त विकल्प प्रथम)",
        "traditional_purpose": "Optional gemstone consideration ONLY if Jupiter is functional benefic in natal Lagna chart and confirmed by Astrologer.",
        "instructions": "Evaluate Jupiter functional lordship first; ALWAYS prefer free Brihaspati mantra & knowledge daan unless customer explicitly asks about Ratna.",
        "materials": ["Only if verified beneficial & financially comfortable"],
        "day_and_time": "Thursday morning (only after Astrologer verification)",
        "duration": "Trial check before permanent adoption",
        "precautions": "HIGH CONFLICT GUARD: Never purchase expensive gemstones under fear or pressure; free mantra/daan equals traditional benefit without cost.",
        "alternative_remedy": "Use free Thursday Brihaspati Mantra & book donation (MANTRA_GURU_DAAN) instead.",
        "source_reference": "Ratna Pariksha & Phaladeepika (Conditional Advisory)",
        "cost_tier": "optional_paid",
        "hi": {
            "remedy_name": "पुखराज रत्न विकल्प (केवल ज्योतिषी परीक्षण के उपरांत)",
            "traditional_purpose": "यदि गुरु जन्म लग्न के लिए पूर्ण योगकारक व शुभ हो तो वैकल्पिक विचार (निःशुल्क मंत्र सदैव प्राथमिकता है)।",
            "instructions": "रत्न खरीदना कतई अनिवार्य नहीं है। पहले 30 दिन बृहस्पति मंत्र व विद्या दान अपनाएं; रत्न केवल ज्योतिषी के सटीक सत्यापन के बाद ही सोचें।",
            "day_and_time": "गुरुवार प्रातः (सत्यापन उपरांत)",
            "duration": "प्रारंभिक परीक्षण अवधि",
            "precautions": "महंगा रत्न खरीदने का कोई दबाव नहीं है; बिना पूरी कुंडली जांच रत्न धारण वर्जित है।",
            "alternative_remedy": "निःशुल्क गुरुवार बृहस्पति मंत्र एवं पुस्तक दान अपनाएं।",
            "source_reference": "रत्न परीक्षा एवं फलदीपिका",
        },
        "rule": {
            "condition_name": "Optional Ratna evaluation for Jupiter (low priority)",
            "planet": "Jupiter",
            "condition_json": {"dasha_lord_in": ["Jupiter"]},
            "exception_json": None,
            "conflicting_remedy_codes": ["MANTRA_SHANI_SEVA", "RATNA_DIAMOND"],
            "priority": 30,
        },
    },
    {
        "remedy_code": "NUMEROLOGY_COLOR_PREFERENCE",
        "remedy_name": "Traditional Numerology Color & Day Alignment",
        "remedy_type": RemedyCategory.NUMEROLOGY,
        "astrology_system": AstrologySystem.NUMEROLOGY,
        "related_planet": "Moolank Ruler",
        "mantra_text": "दैनिक सकारात्मक संकल्प",
        "repetition_count": "दैनिक आदत",
        "estimated_cost": "निःशुल्क (₹0)",
        "traditional_purpose": "Non-intrusive traditional preference aligning attire/schedule with birth number.",
        "instructions": "Optionally incorporate lucky colors and preferred weekday scheduling for important meetings.",
        "materials": ["None"],
        "day_and_time": "On ruling weekday",
        "duration": "Ongoing optional habit",
        "precautions": "Treat strictly as supportive cultural preference, never a substitute for preparation.",
        "alternative_remedy": "Keep a consistent daily planner.",
        "source_reference": "Cheiro & Vedic Numerology Traditions",
        "cost_tier": "free",
        "hi": {
            "remedy_name": "अंक ज्योतिष शुभ रंग एवं दिवस समन्वय",
            "traditional_purpose": "मूलांक और भाग्यांक के अनुरूप वस्त्र रंग व महत्वपूर्ण बैठकों के दिन चुनने की सरल सांस्कृतिक प्राथमिकता।",
            "instructions": "महत्वपूर्ण मीटिंग या साक्षात्कार के दिन अपने मूलांक स्वामी के अनुकूल रंग व शांत समय-सारणी को वैकल्पिक रूप से अपनाएं।",
            "day_and_time": "मूलांक स्वामी के दिन",
            "duration": "नियमित वैकल्पिक आदत",
            "precautions": "यह केवल सहायक सांस्कृतिक प्राथमिकता है; सफलता का आधार वास्तविक तैयारी और परिश्रम ही है।",
            "alternative_remedy": "दैनिक कार्य डायरी (Daily Planner) नियमित रूप से लिखें।",
            "source_reference": "कीरो एवं वैदिक अंकशास्त्र परंपरा",
        },
        "rule": {
            "condition_name": "General Numerology alignment",
            "condition_json": {"problem_category_in": ["job", "career", "business", "numerology", "general_life_analysis"]},
            "exception_json": None,
            "conflicting_remedy_codes": [],
            "priority": 55,
        },
    },
]

_SEED_MAP: dict[str, dict[str, Any]] = {item["remedy_code"]: item for item in SEED_REMEDIES}


def get_remedy_localized_fields(remedy_code: str, language: str = "en") -> dict[str, Any]:
    """Return Hindi-localized verified fields when language is Hindi/hi, else empty override."""
    lang = (language or "en").lower()
    if lang not in ("hi", "hindi"):
        return {}
    entry = _SEED_MAP.get(remedy_code) or {}
    hi_block = dict(entry.get("hi") or {})
    if entry.get("mantra_text"):
        hi_block["mantra_text"] = entry["mantra_text"]
    if entry.get("repetition_count"):
        hi_block["repetition_count"] = entry["repetition_count"]
    if entry.get("estimated_cost"):
        hi_block["estimated_cost"] = entry["estimated_cost"]
    return hi_block


async def ensure_seed_remedies(db: AsyncSession) -> None:
    """Seed or enrich verified master remedies and rules non-destructively."""
    existing_rows = {
        r.remedy_code: r
        for r in (await db.execute(select(Remedy))).scalars().all()
    }
    for item in SEED_REMEDIES:
        existing_row = existing_rows.get(item["remedy_code"])
        if existing_row is not None:
            if not existing_row.mantra_text and item.get("mantra_text"):
                existing_row.mantra_text = item["mantra_text"]
                existing_row.repetition_count = item.get("repetition_count")
                existing_row.estimated_cost = item.get("estimated_cost")
            continue

        rem = Remedy(
            remedy_code=item["remedy_code"],
            remedy_name=item["remedy_name"],
            remedy_type=item["remedy_type"],
            astrology_system=item["astrology_system"],
            related_planet=item["related_planet"],
            traditional_purpose=item["traditional_purpose"],
            instructions=item["instructions"],
            materials=item["materials"],
            day_and_time=item["day_and_time"],
            duration=item["duration"],
            precautions=item["precautions"],
            alternative_remedy=item["alternative_remedy"],
            source_reference=item["source_reference"],
            cost_tier=item["cost_tier"],
            mantra_text=item.get("mantra_text"),
            repetition_count=item.get("repetition_count"),
            estimated_cost=item.get("estimated_cost"),
            verification_status="expert_verified",
            approval_status=KnowledgeApprovalStatus.APPROVED,
            is_active=True,
        )
        db.add(rem)
        await db.flush()
        rule_cfg = item["rule"]
        db.add(
            RemedyRule(
                remedy_id=rem.id,
                condition_name=rule_cfg["condition_name"],
                astrology_system=item["astrology_system"],
                planet=rule_cfg.get("planet"),
                dosha_name=rule_cfg.get("dosha_name"),
                problem_category=None,
                condition_json=rule_cfg["condition_json"],
                exception_json=rule_cfg.get("exception_json"),
                conflicting_remedy_codes=rule_cfg.get("conflicting_remedy_codes"),
                priority=rule_cfg.get("priority", 50),
                approval_status=KnowledgeApprovalStatus.APPROVED,
            )
        )
    await db.flush()


def _rule_matches(rule: RemedyRule, facts: dict[str, Any]) -> bool:
    return remedy_conditions_match(rule.condition_json or {}, facts) and not (
        rule.exception_json and remedy_conditions_match(rule.exception_json, facts, require_category=True)
    )


def remedy_conditions_match(
    cond: dict[str, Any], facts: dict[str, Any], *, require_category: bool = False,
) -> bool:
    if not cond or set(cond) - {"dosha_present", "dasha_lord_in", "problem_category_in"}:
        return False
    if "dosha_present" in cond and cond["dosha_present"] not in facts.get("present_doshas", set()):
        return False
    if "dasha_lord_in" in cond and facts.get("current_mahadasha") not in cond["dasha_lord_in"]:
        if facts.get("current_antardasha") not in cond["dasha_lord_in"]:
            return False
    if "problem_category_in" in cond:
        cats = set(cond["problem_category_in"])
        reported_categories = facts.get("problem_categories", set())
        if (require_category or reported_categories) and not (cats & reported_categories):
            return False
    return True


async def evaluate_eligible_remedies(
    db: AsyncSession,
    *,
    module_results: dict[str, dict[str, Any]],
    problem_categories: list[str],
    language: str = "en",
    limit: int = 5,
) -> list[dict[str, Any]]:
    """Evaluate verified remedies against calculated chart facts, checking conflicts & localizing."""
    await ensure_seed_remedies(db)
    facts = extract_chart_facts(module_results=module_results, problem_categories=problem_categories)
    is_hi = (language or "en").lower() in ("hi", "hindi")

    rows = (
        await db.execute(
            select(Remedy, RemedyRule)
            .join(RemedyRule, RemedyRule.remedy_id == Remedy.id)
            .where(
                Remedy.is_active.is_(True),
                Remedy.approval_status == KnowledgeApprovalStatus.APPROVED,
                RemedyRule.approval_status == KnowledgeApprovalStatus.APPROVED,
            )
            .order_by(RemedyRule.priority.desc())
        )
    ).all()

    selected: list[dict[str, Any]] = []
    selected_codes: set[str] = set()
    blocked_codes: set[str] = set()

    for rem, rule in rows:
        if rem.verification_status != "expert_verified" or not rem.source_reference.strip():
            continue
        if rem.cost_tier not in {"free", "low_or_free", "low"} or rem.remedy_type == RemedyCategory.RATNA:
            continue
        if rem.remedy_code in selected_codes or rem.remedy_code in blocked_codes:
            continue
        if not _rule_matches(rule, facts):
            continue

        conflicts = [
            c for c in (rule.conflicting_remedy_codes or []) if c in selected_codes
        ]
        if conflicts:
            continue

        loc = get_remedy_localized_fields(rem.remedy_code, language)
        if is_hi:
            reason = (
                f"सत्यापित नियम '{rule.condition_name}' के अनुसार चयनित "
                f"(महादशा={facts.get('current_mahadasha') or 'N/A'}, अंतरदशा={facts.get('current_antardasha') or 'N/A'}, "
                f"दोष={sorted(facts.get('present_doshas', [])) or 'कोई नहीं'})।"
            )
        else:
            reason = (
                f"Matched verified rule '{rule.condition_name}' based on "
                f"Mahadasha={facts.get('current_mahadasha') or 'N/A'}, "
                f"Antardasha={facts.get('current_antardasha') or 'N/A'}, "
                f"Doshas={sorted(facts.get('present_doshas', [])) or 'None'}."
            )

        selected.append(
            {
                "remedy_id": str(rem.id),
                "matched_rule_id": str(rule.id),
                "matched_rule_name": rule.condition_name,
                "related_problem_categories": problem_categories,
                "remedy_code": rem.remedy_code,
                "remedy_name": loc.get("remedy_name", rem.remedy_name),
                "remedy_type": rem.remedy_type.value,
                "astrology_system": rem.astrology_system.value,
                "related_planet_or_rule": rem.related_planet or rule.condition_name,
                "reason_for_selection": reason,
                "traditional_purpose": loc.get("traditional_purpose", rem.traditional_purpose),
                "instructions": loc.get("instructions", rem.instructions),
                "mantra_text": loc.get("mantra_text", rem.mantra_text),
                "repetition_count": loc.get("repetition_count", rem.repetition_count),
                "estimated_cost": loc.get("estimated_cost", rem.estimated_cost or rem.cost_tier),
                "materials": rem.materials,
                "day_and_time": loc.get("day_and_time", rem.day_and_time),
                "duration": loc.get("duration", rem.duration),
                "precautions": loc.get("precautions", rem.precautions),
                "alternative_remedy": loc.get("alternative_remedy", rem.alternative_remedy),
                "source_reference": loc.get("source_reference", rem.source_reference),
                "verification_status": rem.verification_status,
                "conflicts_detected": conflicts,
                "approval_status": ReviewStatus.DRAFT.value,
            }
        )
        selected_codes.add(rem.remedy_code)
        blocked_codes.update(rule.conflicting_remedy_codes or [])
        if len(selected) >= limit:
            break

    return selected


_NAV_RATNA_CATALOGUE: dict[str, dict[str, Any]] = {
    "Sun": {
        "name_en": "Manikya (Ruby)", "name_hi": "माणिक्य (Ruby)", "metal": "Gold / Copper",
        "finger": "Ring Finger", "day": "Sunday sunrise", "mantra": "ॐ घृणि सूर्याय नमः",
        "weight_note": "Consult astrologer after full chart dignity review",
        "alternative": "सुबह सूर्य को तांबे के लोटे से जल अर्घ्य (निःशुल्क)",
        "conflicting_planets": ["Saturn", "Rahu", "Ketu", "Venus"],
        "reference": "Brihat Samhita / Ratna Pariksha",
    },
    "Moon": {
        "name_en": "Moti (Pearl)", "name_hi": "मोती (Pearl)", "metal": "Silver",
        "finger": "Little Finger", "day": "Monday morning", "mantra": "ॐ सों सोमाय नमः",
        "weight_note": "Only after checking Moon Paksha & Lagna lordship",
        "alternative": "सोमवार को शिवलिंग पर जल अर्पण व प्राणायाम (निःशुल्क)",
        "conflicting_planets": ["Rahu", "Ketu", "Saturn"],
        "reference": "Garuda Purana / Ratna Pariksha",
    },
    "Mars": {
        "name_en": "Moonga (Red Coral)", "name_hi": "मूंगा (Red Coral)", "metal": "Gold / Copper",
        "finger": "Ring Finger", "day": "Tuesday morning", "mantra": "ॐ अं अंगारकाय नमः",
        "weight_note": "Requires benefic Mars lordship in Lagna",
        "alternative": "मंगलवार हनुमान चालीसा पाठ एवं गुड़-चना दान",
        "conflicting_planets": ["Mercury", "Rahu", "Saturn"],
        "reference": "Ratna Pariksha & BPHS",
    },
    "Mercury": {
        "name_en": "Panna (Emerald)", "name_hi": "पन्ना (Emerald)", "metal": "Gold / Silver",
        "finger": "Little Finger", "day": "Wednesday morning", "mantra": "ॐ बुं बुधाय नमः",
        "weight_note": "Verify Mercury combust/functional house before wearing",
        "alternative": "बुधवार गणेश स्तोत्र व हरी मूंग दान",
        "conflicting_planets": ["Moon", "Mars"],
        "reference": "Ratna Pariksha Compendium",
    },
    "Jupiter": {
        "name_en": "Pukhraj (Yellow Sapphire)", "name_hi": "पुखराज (Yellow Sapphire)", "metal": "Gold",
        "finger": "Index Finger", "day": "Thursday morning", "mantra": "ॐ बृं बृहस्पतये नमः",
        "weight_note": "Only if Jupiter is functional benefic for natal Lagna",
        "alternative": "गुरुवार बृहस्पति मंत्र एवं पुस्तक दान (निःशुल्क/न्यूनतम)",
        "conflicting_planets": ["Venus", "Mercury", "Rahu"],
        "reference": "Phaladeepika & Ratna Pariksha",
    },
    "Venus": {
        "name_en": "Heera (Diamond)", "name_hi": "हीरा / ओपल (Diamond)", "metal": "Silver / Platinum",
        "finger": "Middle or Ring Finger", "day": "Friday morning", "mantra": "ॐ शुं शुक्राय नमः",
        "weight_note": "Strictly verify Lagna before considering Venus gemstone",
        "alternative": "शुक्रवार शुक्र मंत्र व सफेद मिश्री/चावल दान",
        "conflicting_planets": ["Jupiter", "Sun", "Moon"],
        "reference": "Ratna Pariksha Compendium",
    },
    "Saturn": {
        "name_en": "Neelam (Blue Sapphire)", "name_hi": "नीलम (Blue Sapphire)", "metal": "Iron / Silver",
        "finger": "Middle Finger", "day": "Saturday evening", "mantra": "ॐ शं शनैश्चराय नमः",
        "weight_note": "HIGH CAUTION: Never wear without trial and Yogakaraka verification",
        "alternative": "शनिवार शनि मंत्र एवं श्रम-सेवा (निःशुल्क)",
        "conflicting_planets": ["Sun", "Moon", "Mars"],
        "reference": "Ratna Pariksha / Traditional Jyotish",
    },
    "Rahu": {
        "name_en": "Gomed (Hessonite)", "name_hi": "गोमेद (Hessonite)", "metal": "Silver / Ashtadhatu",
        "finger": "Middle Finger", "day": "Saturday evening", "mantra": "ॐ रां राहवे नमः",
        "weight_note": "Advised only when Rahu is supportive in chart & Dasha",
        "alternative": "राहु बीज मंत्र व शनिवार तिल/कंबल दान",
        "conflicting_planets": ["Sun", "Moon", "Mars", "Jupiter"],
        "reference": "Traditional Ratna Texts",
    },
    "Ketu": {
        "name_en": "Lehsunia (Cat's Eye)", "name_hi": "लहसुनिया (Cat's Eye)", "metal": "Silver",
        "finger": "Little / Middle Finger", "day": "Tuesday / Thursday", "mantra": "ॐ कें केतवे नमः",
        "weight_note": "Advised only after Astrologer verification of Ketu placement",
        "alternative": "गणेश स्मरण, ध्यान व कुत्ते को रोटी सेवा",
        "conflicting_planets": ["Sun", "Moon"],
        "reference": "Traditional Ratna Texts",
    },
}

_RUDRAKSHA_1_TO_21: tuple[tuple[int, str, str, str, str, str], ...] = (
    (1, "एकमुखी रुद्राक्ष", "भगवान शिव", "Sun", "आत्मिक स्पष्टता, एकाग्रता एवं नेतृत्व संतुलन", "ॐ ह्रीं नमः"),
    (2, "द्विमुखी रुद्राक्ष", "अर्धनारीश्वर", "Moon", "मनःशांति, भावनात्मक सामंजस्य व संबंध मधुरता", "ॐ नमः"),
    (3, "त्रिमुखी रुद्राक्ष", "अग्नि देव", "Mars", "साहस, आलस्य-निवारण एवं आत्मबल", "ॐ क्लीं नमः"),
    (4, "चतुर्मुखी रुद्राक्ष", "ब्रह्मा जी", "Mercury", "बुद्धि, स्मरण शक्ति, अध्ययन एवं संवाद स्पष्टता", "ॐ ह्रीं नमः"),
    (5, "पंचमुखी रुद्राक्ष", "कालाग्नि रुद्र", "Jupiter", "मानसिक शांति, साधना व सर्वसाधारण संतुलन", "ॐ ह्रीं नमः"),
    (6, "षण्मुखी रुद्राक्ष", "कार्तिकेय", "Venus", "इच्छाशक्ति, धैर्य व कलात्मक स्थिरता", "ॐ ह्रीं हुं नमः"),
    (7, "सप्तमुखी रुद्राक्ष", "महालक्ष्मी / सप्तर्षि", "Saturn", "श्रम-अनुशासन, धैर्य एवं आर्थिक योजना", "ॐ हुं नमः"),
    (8, "अष्टमुखी रुद्राक्ष", "श्री गणेश", "Rahu", "विघ्न-निवारण व एकाग्र निर्णय क्षमता", "ॐ हुं नमः"),
    (9, "नवमुखी रुद्राक्ष", "माँ दुर्गा", "Ketu", "निर्भयता, ध्यान और आंतरिक रक्षा", "ॐ ह्रीं हुं नमः"),
    (10, "दशमुखी रुद्राक्ष", "भगवान विष्णु", "All Grahas", "गृह-शांति व सद्भाव", "ॐ ह्रीं नमः"),
    (11, "एकादशमुखी रुद्राक्ष", "एकादश रुद्र / हनुमान", "Mars", "साहस, संकल्प व भक्ति", "ॐ ह्रीं हुं नमः"),
    (12, "द्वादशमुखी रुद्राक्ष", "द्वादश आदित्य", "Sun", "प्रभाव, तेज व कार्यक्षमता", "ॐ क्रौं क्षौं रौं नमः"),
    (13, "त्रयोदशमुखी रुद्राक्ष", "कामदेव / इंद्र", "Venus", "आकर्षण, सृजनशीलता व सौहार्द", "ॐ ह्रीं नमः"),
    (14, "चतुर्दशमुखी रुद्राक्ष", "हनुमान / शिव", "Saturn", "दूरदृष्टि व कठिन समय में धैर्य", "ॐ नमः"),
    (15, "पंद्रहमुखी रुद्राक्ष", "पशुपतिनाथ", "Mercury", "विवेक व करुणा", "ॐ ह्रीं नमः"),
    (16, "सोलहमुखी रुद्राक्ष", "महामृत्युंजय", "Moon", "निडरता व स्थिर चित्त", "ॐ ह्रीं हुं नमः"),
    (17, "सत्रहमुखी रुद्राक्ष", "विश्वकर्मा / कात्यायनी", "Saturn", "नव-निर्माण व व्यवसायिक धैर्य", "ॐ ह्रीं नमः"),
    (18, "अठारहमुखी रुद्राक्ष", "भूमि देवी", "Earth / Mars", "संपत्ति व स्थायी प्रयासों में धैर्य", "ॐ ह्रीं नमः"),
    (19, "उन्नीसमुखी रुद्राक्ष", "नारायण", "Mercury", "समग्र जीवन संतुलन", "ॐ वं नमः"),
    (20, "बीसमुखी रुद्राक्ष", "जनार्दन ब्रह्मा", "All Grahas", "ज्ञान एवं आध्यात्मिक शांति", "ॐ ह्रीं नमः"),
    (21, "इक्कीसमुखी रुद्राक्ष", "कुबेर देव", "Jupiter", "समृद्धि प्रबंधन व दानशीलता", "ॐ यक्षाय कुबेराय नमः"),
)


def format_pandit_remedy_hi(item: dict[str, Any]) -> str:
    """Format a verified remedy in natural Hindi Pandit-ji consultation structure."""
    planet_label = item.get("related_planet_or_rule") or "ग्रह"
    return (
        f"### {planet_label} से संबंधित उपाय\n"
        f"**ज्योतिषीय आधार:** {item.get('reason_for_selection') or 'सत्यापित कुंडली एवं वर्तमान दशा के अनुरूप चयनित।'}\n\n"
        f"**उपाय:** {item.get('instructions') or item.get('remedy_name')}\n\n"
        f"**मंत्र:** {item.get('mantra_text') or 'ॐ नमः शिवाय।'}\n\n"
        f"**उपाय का पारंपरिक उद्देश्य:** {item.get('traditional_purpose') or 'मानसिक संतुलन, धैर्य व सकारात्मक अभ्यास।'}\n\n"
        f"**सावधानी:** {item.get('precautions') or 'उपाय को चिकित्सा, वित्तीय या अन्य आवश्यक व्यावहारिक सहायता का विकल्प न माना जाए।'}\n\n"
        f"**संदर्भ:** {item.get('source_reference') or 'प्रमाणित पारंपरिक ज्योतिष स्रोत'}"
    )


async def build_remedy_purchase_review(db: AsyncSession, vedic: dict[str, Any]) -> dict[str, Any]:
    """Return staff review evidence for Navaratna (Life/Lucky/Fortune) and 1-21 Mukhi Rudraksha with conflict blocking."""
    catalogue = await get_verified_remedy_catalogue(db)
    chart = vedic.get("chart") or {}
    asc = chart.get("ascendant_rashi_index")
    stones: list[dict[str, Any]] = []
    strength = vedic.get("shadbala") or {}
    cur_maha = ((vedic.get("vimshottari_dasha") or {}).get("current_mahadasha") or {}).get("lord")
    cur_antar = ((vedic.get("vimshottari_dasha") or {}).get("current_antardasha") or {}).get("lord")
    dignities = vedic.get("planetary_dignities") or {}

    if chart.get("birth_time_known") and isinstance(asc, int):
        gemstone_catalogue = catalogue["gemstones"]
        chosen_planets: set[str] = set()
        for category, house in (("life_stone", 1), ("lucky_stone", 5), ("fortune_stone", 9)):
            planet = RASHI_LORDS[(asc + house - 1) % 12]
            nav_meta = _NAV_RATNA_CATALOGUE.get(planet, {})
            stone = gemstone_catalogue.get(planet) or {
                "title": nav_meta.get("name_en", planet),
                "name_hi": nav_meta.get("name_hi", planet),
                "ruling_planet": planet,
                "metal": nav_meta.get("metal"),
                "finger": nav_meta.get("finger"),
                "day": nav_meta.get("day"),
                "mantra": nav_meta.get("mantra"),
                "alternative_remedy": nav_meta.get("alternative"),
                "conflicting_planets": nav_meta.get("conflicting_planets", []),
                "reference": nav_meta.get("reference"),
                "status": "reference_catalog_pending_approval",
            }
            natal = chart["planets"][planet]
            p_dig = (dignities.get(planet) or {}).get("dignity")
            conflicts = [
                p for p in chosen_planets
                if p in (nav_meta.get("conflicting_planets") or [])
                or planet in (_NAV_RATNA_CATALOGUE.get(p, {}).get("conflicting_planets") or [])
            ]
            # Never recommend strengthening Maraka/6-8-12 primary ruler blindly or conflicting pair
            other_houses = [n for n in range(1, 13) if RASHI_LORDS[(asc + n - 1) % 12] == planet and n != house]
            is_trikona_benefic = not conflicts and not (set(other_houses) & {6, 8, 12} and house != 1)
            stones.append({
                "category": category,
                "category_hi": {"life_stone": "जीवन रत्न", "lucky_stone": "शुभ रत्न", "fortune_stone": "भाग्य रत्न"}[category],
                "lordship_house": house,
                "planet": planet,
                "gemstone_name": nav_meta.get("name_en"),
                "gemstone_name_hi": nav_meta.get("name_hi"),
                "other_houses_ruled": other_houses,
                "placement": {"house": natal["house"], "sign": natal["rashi_name"], "dignity": p_dig},
                "strength": (strength.get("planets") or {}).get(planet),
                "strength_verification": strength.get("verification_status", "unverified"),
                "metal": nav_meta.get("metal"),
                "finger": nav_meta.get("finger"),
                "day_and_time": nav_meta.get("day"),
                "mantra": nav_meta.get("mantra"),
                "low_cost_alternative": nav_meta.get("alternative"),
                "catalogue_entry": stone,
                "eligible_without_conflict": is_trikona_benefic,
                "catalogue_conflicts": conflicts,
                "precaution": "रत्न किसी भी रोग, आर्थिक हानि या भाग्य परिवर्तन की गारंटी नहीं देता; ज्योतिषी के अनुमोदन बिना धारण न करें।",
                "recommendation_status": "blocked_conflict_review" if conflicts else "requires_verified_strength_and_case_approval",
            })
            chosen_planets.add(planet)

    target_grahas = [g for g in [
        RASHI_LORDS[asc] if isinstance(asc, int) else None,
        (chart.get("planets") or {}).get("Moon", {}).get("rashi_lord"),
        cur_maha,
        cur_antar,
    ] if g]
    db_rudraksha_map = {item.get("mukhi"): item for item in catalogue["rudraksha"] if item.get("mukhi")}
    rudraksha_catalog = []
    for mukhi, r_hi, deity, graha, purpose_hi, mantra in _RUDRAKSHA_1_TO_21:
        db_entry = db_rudraksha_map.get(mukhi) or {}
        is_relevant = graha in target_grahas or (mukhi == 5)
        rudraksha_catalog.append({
            "mukhi": mukhi,
            "name_hi": r_hi,
            "deity": deity,
            "related_graha": graha,
            "traditional_purpose_hi": purpose_hi,
            "mantra": mantra,
            "recommended_day": "सोमवार प्रातः (शुद्ध लाल/काले धागे या चाँदी में, ज्योतिषी परामर्श उपरांत)",
            "matched_for_chart": is_relevant,
            "approval_status": db_entry.get("status", "source_reference_catalog"),
            "requires_astrologer_approval": True,
            "precaution": "रुद्राक्ष आध्यात्मिक एकाग्रता हेतु है; चिकित्सा उपचार का विकल्प नहीं।",
            "reference": (db_entry.get("reference") or {}).get("source") or "शिव महापुराण (विद्येश्वर संहिता) / पारंपरिक संग्रह",
        })

    return {
        "source_convention": "1st, 5th and 9th lord; this mapping is a review convention with automatic conflict blocking",
        "source_reference": "Brihat Parashara Hora Shastra & Ratna Pariksha",
        "gemstone_review": stones,
        "navaratna_catalogue": _NAV_RATNA_CATALOGUE,
        "rudraksha_catalog": rudraksha_catalog,
        "rudraksha_recommended": [r for r in rudraksha_catalog if r["matched_for_chart"]][:4],
        "purchase_approved": False,
        "rudraksha_catalogue_coverage": sum(r["status"] == "approved_knowledge" for r in catalogue["rudraksha"]),
        "rudraksha_catalogue_slots": 21,
    }


async def generate_remedies_for_case(
    db: AsyncSession,
    *,
    case_id: uuid.UUID,
    actor: User,
    combined_analysis_id: uuid.UUID | None = None,
    language: str | None = None,
    limit: int = 6,
    ip_address: str | None = None,
) -> list[CustomerRemedy]:
    """Generate and persist DRAFT CustomerRemedy recommendations requiring Astrologer approval."""
    from app.modules.vedic.service import get_case_astrology_results

    case = await ensure_case_access(db, case_id, actor)
    customer = await ensure_customer_access(db, case.customer_id, actor)
    eff_lang = (language or case.consultation_language or customer.preferred_language or "en").lower()

    calc_results = await get_case_astrology_results(db, case_id=case.id, actor=actor)
    module_results = calc_results.get("individual_module_results", {})

    problems = (
        await db.execute(select(CustomerProblem).where(CustomerProblem.customer_id == customer.id))
    ).scalars().all()
    categories = [p.category.value for p in problems] or ["general_life_analysis"]

    candidates = await evaluate_eligible_remedies(
        db,
        module_results=module_results,
        problem_categories=categories,
        language=eff_lang,
        limit=limit,
    )

    existing_codes = set(
        (
            await db.execute(
                select(CustomerRemedy.remedy_code).where(
                    CustomerRemedy.case_id == case.id,
                    CustomerRemedy.approval_status.in_([ReviewStatus.DRAFT, ReviewStatus.APPROVED]),
                )
            )
        )
        .scalars()
        .all()
    )

    created_rows: list[CustomerRemedy] = []
    for cand in candidates:
        if cand["remedy_code"] in existing_codes:
            continue
        row = CustomerRemedy(
            case_id=case.id,
            customer_id=customer.id,
            remedy_id=uuid.UUID(cand["remedy_id"]),
            combined_analysis_id=combined_analysis_id,
            remedy_code=cand["remedy_code"],
            remedy_name=cand["remedy_name"],
            remedy_type=cand["remedy_type"],
            astrology_system=cand["astrology_system"],
            related_planet_or_rule=cand["related_planet_or_rule"],
            reason_for_selection=cand["reason_for_selection"],
            traditional_purpose=cand["traditional_purpose"],
            instructions=cand["instructions"],
            mantra_text=cand.get("mantra_text"),
            repetition_count=cand.get("repetition_count"),
            estimated_cost=cand.get("estimated_cost"),
            verification_status=cand.get("verification_status", "expert_verified"),
            materials=cand["materials"],
            day_and_time=cand["day_and_time"],
            duration=cand["duration"],
            precautions=cand["precautions"],
            alternative_remedy=cand["alternative_remedy"],
            source_reference=cand["source_reference"],
            conflicts_detected=cand["conflicts_detected"],
            approval_status=ReviewStatus.DRAFT,
        )
        db.add(row)
        await db.flush()
        db.add(
            RemedyExecutionHistory(
                customer_remedy_id=row.id,
                case_id=case.id,
                customer_id=customer.id,
                event_type="draft_created",
                actor_id=actor.id,
                notes=f"Draft created in language={eff_lang}",
                snapshot_json={"remedy_code": row.remedy_code, "remedy_name": row.remedy_name},
            )
        )
        created_rows.append(row)

    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="remedies.generated_draft",
        resource_type="customer_case",
        resource_id=case.id,
        ip_address=ip_address,
        details={"count": len(created_rows), "language": eff_lang},
    )
    await db.commit()
    for r in created_rows:
        await db.refresh(r)
    return created_rows


async def review_case_remedy(
    db: AsyncSession,
    *,
    case_id: uuid.UUID,
    remedy_id: uuid.UUID,
    actor: User,
    approval_status: ReviewStatus,
    instructions: str | None = None,
    precautions: str | None = None,
    review_notes: str | None = None,
    ip_address: str | None = None,
) -> CustomerRemedy:
    """Astrologer approves, rejects, or adjusts a case remedy, logging execution history."""
    case = await ensure_case_access(db, case_id, actor)
    row = (
        await db.execute(
            select(CustomerRemedy).where(
                CustomerRemedy.id == remedy_id,
                CustomerRemedy.case_id == case.id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError(detail="Case remedy not found", error_code="CASE_REMEDY_NOT_FOUND")

    row.approval_status = approval_status
    if instructions is not None:
        row.instructions = instructions
    if precautions is not None:
        row.precautions = precautions
    row.review_notes = review_notes
    row.reviewed_by = actor.id
    row.reviewed_at = datetime.now(UTC)

    db.add(
        RemedyExecutionHistory(
            customer_remedy_id=row.id,
            case_id=case.id,
            customer_id=case.customer_id,
            event_type=approval_status.value,
            actor_id=actor.id,
            notes=review_notes,
            snapshot_json={"instructions": row.instructions, "precautions": row.precautions},
        )
    )

    if approval_status == ReviewStatus.APPROVED and case.case_status in (
        CaseStatus.ANALYSIS_COMPLETED,
        CaseStatus.REVIEW_PENDING,
    ):
        prev = case.case_status
        case.case_status = CaseStatus.REMEDIES_APPROVED
        case.reviewed_at = case.reviewed_at or datetime.now(UTC)
        db.add(
            CaseStatusHistory(
                case_id=case.id,
                from_status=prev,
                to_status=CaseStatus.REMEDIES_APPROVED,
                changed_by=actor.id,
                reason="Astrologer approved remedies",
            )
        )

    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="remedies.reviewed",
        resource_type="customer_remedy",
        resource_id=row.id,
        ip_address=ip_address,
        details={"case_id": str(case.id), "approval_status": approval_status.value},
    )
    await db.commit()
    await db.refresh(row)
    return row
