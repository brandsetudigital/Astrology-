# AstroTalk reference upgrade

The 57-page reference was used to identify report sections and workflow gaps. It records a 2026 birth year, so its planetary values, periods, and recommendations were excluded from numerical validation. The application retains its own visual design and staff workflow.

| Area | Before this upgrade | Delivery and verification boundary |
| --- | --- | --- |
| Birth details | Birth input, local and UTC time, Panchang, sunrise and sunset, decimal degrees | Added Avakhada Chakra, two explicitly named Paya methods, naming syllable, DMS and an outer-planet option on direct and case calculations. Unknown birth time suppresses the precise new fields. |
| Lucky numbers and colors | Birth-date numerology and a Mulank preference mapping | Added Hindi color labels and the Mulank convention to the versioned result, Kundli screen and both book formats. The personal Kundli shows these values on page 3. |
| Chart views | All 16 divisional placements already calculated. Only part of the set was rendered together in the case workflow | Added all 16 charts in the case view and advanced book. Added Sun, Moon, both transit perspectives and Sripati Bhav Chalit views. Distinct chart conventions and source dates travel with the results. |
| Shadbala and Bhava Bala | Six approximate components and required Rupas | Added ratio, rank and explicitly approximate Ishta and Kashta estimates. Added the documented lord-plus-one-Rupa base for each of the 12 houses. Full classical Shadbala, classical Ishta and Bhava Dig/Drik Bala still require an independently validated implementation. |
| Ashtakavarga | Classical seven-planet BAV and summed SAV | Added eight chart views derived from the existing samples of bindus. No changes to the original BAV rules. |
| KP | Krishnamurti ayanamsa, Placidus cusps, sign/star/sub/sub-sub lords, ruling planets and significators | Reused the existing KP calculation, added its Bhav Chalit view and recorded cusp quality. The fallback Placidus and KP offset remain approximate. Exact software-to-Swiss verification requires a configured and licensed Swiss engine. |
| Dasha | Vimshottari Mahadasha and Antardasha, and only the current Pratyantardasha | Added complete nested Vimshottari periods with one source of time boundaries. Added Yogini using the documented 36-year order, four passes, lunar birth balance and the selected year length. The remaining length of the first cycle depends on the birth balance. |
| Hindi Phaladesh | Life-area, timeline, question and combined analysis, with an approved rules framework | Added structured Hindi Lagna, Rashi, Nakshatra, nine Graha, 12 Bhava, and past/current/upcoming Dasha readings. Calculations, source-linked synthesis and staff-approved rule matches have different provenance. Full approved rule coverage by planet, house, dasha and language requires curated rule material. |
| Yog and Dosh | Existing structural rules, Manglik, Kemadruma, Kaal Sarp indicator, Sade Sati | Added Sunapha, explicit Adhi and Vasumathi variants, the Venus-and-ninth-lord Lakshmi variant, Dhaiya and 12 Kaal Sarp candidate labels. Variant-dependent formations and exceptions remain review evidence. Dosha-specific approval continues to depend on the existing eligible remedy workflow. |
| Rudraksha | A limited optional legacy entry | Added 21 catalogue slots and a staff-only registration workflow that requires an authorized source and explicit astrologer approval. Slots without a verified entry show source review required. A full certified 1–21 corpus with planet, deity, mantra and wearing instructions was not imported. |
| Gemstones | Legacy and external suggestions already existed | Added Life, Lucky and Fortune review candidates using the 1st, 5th and 9th lords, natal placement, dignity, strength quality and registered conflicts. Authorized catalogue entries store wearing details. Purchase publication remains unavailable pending validated strength, eligibility and case-specific approval. |
| Remedies | Existing categories, eligibility, review and case approval | Added handling for rule exceptions and conflicts in both directions and excluded Ratna from automatic selection. Specialized Mantra, Puja, Havan, Daan, Seva, Yantra, Graha Shanti, Lal Kitab and other additions still depend on authorized sources and reviewed rules. |
| PDF and roles | Approved 3-, 6- and 12-month book and compact Hindi guide | Added an optional Advanced Astrology Book in the same workflow with separate chapters and a separate version key. Standard books remain available. Existing case access and astrologer approval apply before publication. |
| Numerical validation | Swiss reference fixture, timezone/DST boundaries and approval checks | Expanded validation to all divisional charts and nested Dasha intervals. Added tests for a separate analytic Yogini case, exact periods, unknown time, outer planets, catalogue authorization, advanced book approval and export. |

## Where to use it

- In the case Kundli panel, generate a current case calculation to see divisional and reference charts. Enable **Include outer planets** before running the applicable systems to review that calculation with Uranus, Neptune and Pluto.
- In the case reports tab, approve a fresh life analysis and choose **Advanced Astrology Book**. Select the edition start and 3, 6 or 12 months. The API uses the existing books endpoint with `advanced: true`.
- `GET /api/v1/knowledge/remedy-catalogue` exposes catalogue coverage to authenticated astrologers. The same path accepts an astrologer-approved catalogue entry linked to an authorized knowledge source. Catalogue approval does not authorize an individual purchase.

## Sample exports

- `output/pdf/sample-personalized-astrology-book.pdf` is a 24-page customer guide generated from a synthetic case. Its lucky numbers and colors appear on page 5.
- `output/pdf/sample-advanced-hindi-astrology-book.pdf` is a 49-page advanced edition generated from the same synthetic case. Its lucky numbers and colors appear in the numerology chapter on page 46.

## Verification

- All 56 backend tests passed across two runs, with 18 focused tests and 38 remaining tests. Ruff passed.
- The frontend production build passed. Vite reported a JavaScript bundle size warning.
- The personal Kundli and both synthetic PDF exports were checked for the expected page counts. The pages containing lucky numbers and colors were rendered and reviewed visually.

## Reference methods

- [Swiss Ephemeris house calculation programming interface](https://www.astro.com/swisseph/swephprg.htm)
- [Avakhada attributes and Paya variants](https://nidarshanavedh.com/calculators/avakhada-chakra-calculator/)
- [Naming syllables by pada](https://www.venkateswaratemple.org/flyer/2026_27_EnglishPanchangamFinal.pdf#page=73)
- [Yogini birth balance and sequence](https://www.tempora.ltd/findings/yogini-dasha-explained)
- [Phaladeepika, including house strength and traditional chapter references](https://ignca.gov.in/Asi_data/6945.pdf)
- [Phaladeepika chapter 6 formation variants](https://nithinpalal.com/granthalaya/jyotisha/phaladipika/6)
- [Kaal Sarp classification names](https://www.bivs.com/kaal-sarp-dosh/)
- [One documented 1st, 5th and 9th lord gemstone convention](https://www.astromandap.com/gemstone-recommendation)

## Customer guide follow-up

- The customer guide uses question-led wording and different layouts for the opening, timing calendar, career, relationships and FAQs. The career and relationship readings use D10 and D9 when the saved birth profile supports them. Dates are limited to the edition selected at generation.
- The local KP ayanamsa was corrected against the Swiss Krishnamurti offset. Three independent synthetic fixtures compare all twelve Placidus cusps in Northern, Southern and near-polar latitudes. The error was below one arcsecond in those fixtures. Polar substitutions are labelled as Porphyry. The fixtures cover cusps and do not certify all planet or sub-lord boundaries.
- Dig Bala for planets and the direction component of Bhava Bala use the angular distance in BPHS chapter 27. Saptavargaja now sums D1/D2/D3/D7/D9/D12/D30 using natal temporary friendship and sign-level D1 moolatrikona. Ojayugma checks D1 and D9 parity separately. Full Shadbala, Ishta Phala and Bhava Bala totals still include approximations. [Chapter 27](https://vedic-astro.s3.amazonaws.com/books/bhrihat_parasara_hora_shastra.pdf#page=40)
- The staff Rudraksha catalogue shows scripture references for 1–14 mukhi as review material and keeps 15–21 slots open for approved sources. The customer PDF includes eligible case-approved remedies with verified records and a source. The remaining Rudraksha associations and gemstone purchase approval require further source and strength verification. [Shiva Purana, Vidyeshvara Samhita, chapter 25](https://www.wisdomlib.org/hinduism/book/shiva-purana-english/d/doc225964.html)
- Open the case reports tab, generate the approved Hindi customer guide, and use Download to save it for manual sharing. The report workflow requires no price, order, or payment. Online payment is deferred.
- The 24-page sample was rendered and reviewed visually. The backend tests cover approval and the existing private download permissions.
