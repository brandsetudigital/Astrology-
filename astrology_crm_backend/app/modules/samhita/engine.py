"""Samhita, Nimitta, Swapna, and Vastu specialized astrology engines."""

from typing import Any

from app.core.enums import AstrologySystem, ModuleStatus
from app.engines.astronomy import astronomy_engine
from app.engines.astronomy.schemas import AstroBirthInput
from app.modules.vedic.engine import calculate_panchang
from app.modules.vedic.schemas import AstrologyModuleResult

# Verified classical Swapna Shastra symbolic motifs (source-attributed)
_SWAPNA_SYMBOLS: dict[str, dict[str, str]] = {
    "water": {
        "symbol": "Clear flowing water / River",
        "traditional_theme": "Emotional renewal, flow of resources, and mental clarity in classical Swapna traditions.",
        "source": "Matsya Purana / Traditional Swapna Shastra",
    },
    "snake": {
        "symbol": "Serpent / Naga",
        "traditional_theme": "Transformation, vigilance around hidden obstacles, or ancestral/Ketu-Rahu contemplative themes.",
        "source": "Traditional Swapna Shastra",
    },
    "temple": {
        "symbol": "Temple / Sacred Shrine / Deity",
        "traditional_theme": "Spiritual inclination, dharmic guidance, and inner reassurance.",
        "source": "Brihat Samhita / Swapna Shastra",
    },
    "elephant": {
        "symbol": "White or auspicious Elephant",
        "traditional_theme": "Traditional symbol of dignity, steadiness, and auspicious momentum.",
        "source": "Classical Swapna Shastra",
    },
    "fire": {
        "symbol": "Bright Flame / Lamp",
        "traditional_theme": "Purification, vitality, and heightened focus; avoid rash conflict if smoke dominates.",
        "source": "Traditional Swapna Shastra",
    },
    "flying": {
        "symbol": "Rising / Flying upward",
        "traditional_theme": "Aspiration, transition, or release from stagnation.",
        "source": "Traditional Swapna Shastra",
    },
}

_NIMITTA_MOTIFS: dict[str, dict[str, str]] = {
    "lamp": {
        "motif": "Bright steady lamp / Diya",
        "traditional_theme": "Traditionally regarded as a serene, auspicious sign before beginning work.",
        "source": "Brihat Samhita (Shakuna / Nimitta traditions)",
    },
    "crow": {
        "motif": "Crow cawing at threshold",
        "traditional_theme": "Traditionally associated with incoming messages, visitors, or heightened alertness.",
        "source": "Classical Shakuna / Nimitta Traditions",
    },
    "rain": {
        "motif": "Gentle rain at departure",
        "traditional_theme": "Traditionally viewed as cooling, nourishing, and steady.",
        "source": "Brihat Samhita",
    },
}

_VASTU_ZONE_RULES: dict[str, dict[str, Any]] = {
    "north_east": {"element": "Water (Ishanya)", "ideal": ["pooja_room", "meditation", "entrance", "water_source"], "avoid": ["toilet", "kitchen", "heavy_storage"]},
    "east": {"element": "Air/Sun (Purva)", "ideal": ["living_room", "entrance", "study"], "avoid": ["toilet", "septic"]},
    "south_east": {"element": "Fire (Agneya)", "ideal": ["kitchen", "electrical_panel"], "avoid": ["water_tank", "pooja_room", "bedroom"]},
    "south": {"element": "Earth/Yama", "ideal": ["bedroom", "storage"], "avoid": ["water_source", "main_entrance"]},
    "south_west": {"element": "Earth (Nairutya)", "ideal": ["master_bedroom", "heavy_storage", "wardrobe"], "avoid": ["entrance", "water_tank", "toilet"]},
    "west": {"element": "Water/Varuna", "ideal": ["dining", "study", "bedroom"], "avoid": ["main_kitchen"]},
    "north_west": {"element": "Air (Vayavya)", "ideal": ["guest_room", "garage", "toilet"], "avoid": ["master_bedroom"]},
    "north": {"element": "Water/Kubera", "ideal": ["entrance", "living_room", "treasury", "study"], "avoid": ["toilet", "kitchen"]},
}


def run_samhita_module(
    birth_input: AstroBirthInput,
    *,
    approved_chunks: list[dict[str, Any]] | None = None,
) -> AstrologyModuleResult:
    """Source-based Samhita engine combining planetary/nakshatra context with approved knowledge chunks."""
    chart = astronomy_engine.calculate_chart(birth_input)
    panchang = calculate_panchang(
        chart.utc_datetime, birth_input.latitude, birth_input.longitude, birth_input.iana_timezone
    )
    chunks = approved_chunks or []
    status = ModuleStatus.COMPLETED if chunks else ModuleStatus.PARTIAL
    warnings = [] if chunks else [
        "No approved Brihat Samhita manuscript chunks ingested yet; returning astronomical Samhita context only."
    ]
    return AstrologyModuleResult(
        system=AstrologySystem.SAMHITA,
        status=status,
        engine_name="samhita-knowledge-engine",
        engine_version="1.0.0",
        calculation_settings=chart.calculation_settings,
        data={
            "moon_nakshatra": chart.planets["Moon"].nakshatra_name,
            "sun_rashi": chart.planets["Sun"].rashi_name,
            "tithi": panchang.get("tithi"),
            "vaar": panchang.get("vaar"),
            "matched_knowledge_passages": chunks,
        },
        warnings=warnings,
        missing_inputs=[] if chunks else ["approved_samhita_knowledge_chunks"],
        source_references=["Brihat Samhita"],
    )


def run_nimitta_module(
    *,
    omen_description: str | None,
    approved_chunks: list[dict[str, Any]] | None = None,
) -> AstrologyModuleResult:
    """Traditional Nimitta Shastra omen interpretation grounded in approved sources."""
    if not omen_description or not omen_description.strip():
        return AstrologyModuleResult(
            system=AstrologySystem.NIMITTA,
            status=ModuleStatus.NEEDS_INPUT,
            engine_name="nimitta-engine",
            engine_version="1.0.0",
            data={},
            missing_inputs=["omen_description"],
            source_references=["Brihat Samhita"],
        )

    lower = omen_description.lower()
    matched = [v for k, v in _NIMITTA_MOTIFS.items() if k in lower]
    chunks = approved_chunks or []
    status = ModuleStatus.COMPLETED if (matched or chunks) else ModuleStatus.PARTIAL
    return AstrologyModuleResult(
        system=AstrologySystem.NIMITTA,
        status=status,
        engine_name="nimitta-engine",
        engine_version="1.0.0",
        data={
            "omen_description": omen_description.strip(),
            "matched_motifs": matched,
            "matched_knowledge_passages": chunks,
        },
        warnings=[] if (matched or chunks) else ["No matching approved Nimitta rule found for this description."],
        source_references=["Brihat Samhita (Shakuna/Nimitta)"],
    )


def run_swapna_module(
    *,
    dream_description: str | None,
    approved_chunks: list[dict[str, Any]] | None = None,
) -> AstrologyModuleResult:
    """Traditional Swapna Shastra symbolic dream analysis."""
    if not dream_description or not dream_description.strip():
        return AstrologyModuleResult(
            system=AstrologySystem.SWAPNA,
            status=ModuleStatus.NEEDS_INPUT,
            engine_name="swapna-engine",
            engine_version="1.0.0",
            data={},
            missing_inputs=["dream_description"],
            source_references=["Traditional Swapna Shastra"],
        )

    lower = dream_description.lower()
    matched = [v for k, v in _SWAPNA_SYMBOLS.items() if k in lower]
    chunks = approved_chunks or []
    status = ModuleStatus.COMPLETED if (matched or chunks) else ModuleStatus.PARTIAL
    return AstrologyModuleResult(
        system=AstrologySystem.SWAPNA,
        status=status,
        engine_name="swapna-engine",
        engine_version="1.0.0",
        data={
            "dream_description": dream_description.strip(),
            "matched_symbols": matched,
            "matched_knowledge_passages": chunks,
            "note": "Dream motifs are interpreted symbolically per traditional texts and should not be treated as literal predictions.",
        },
        warnings=[] if (matched or chunks) else ["No matching approved dream symbol in curated catalog; ingest Swapna texts for broader coverage."],
        source_references=["Traditional Swapna Shastra Texts"],
    )


def run_vastu_module(
    *,
    property_direction: str | None,
    room_placements: dict[str, str] | None = None,
    plot_shape: str | None = None,
) -> AstrologyModuleResult:
    """Deterministic Vastu Shastra directional and layout rule engine."""
    if not property_direction or not property_direction.strip():
        return AstrologyModuleResult(
            system=AstrologySystem.VASTU,
            status=ModuleStatus.NEEDS_INPUT,
            engine_name="vastu-rule-engine",
            engine_version="1.0.0",
            data={},
            missing_inputs=["property_direction"],
            source_references=["Classical Vastu Shastra Texts"],
        )

    facing = property_direction.strip().lower().replace("-", "_").replace(" ", "_")
    entrance_rule = _VASTU_ZONE_RULES.get(facing)
    findings: list[dict[str, Any]] = []
    defects: list[dict[str, Any]] = []
    score = 75

    if entrance_rule:
        if "entrance" in entrance_rule["ideal"]:
            score += 15
            findings.append({
                "zone": facing,
                "aspect": "main_entrance",
                "alignment": "favorable",
                "detail": f"{facing.replace('_', ' ').title()} facing entrance aligns with {entrance_rule['element']} zone.",
            })
        elif "entrance" in entrance_rule["avoid"] or "main_entrance" in entrance_rule["avoid"]:
            score -= 15
            defects.append({
                "zone": facing,
                "aspect": "main_entrance",
                "severity": "moderate",
                "detail": f"{facing.replace('_', ' ').title()} entrance requires traditional non-structural balancing.",
            })

    placements = room_placements or {}
    for room_name, zone_raw in placements.items():
        zone = zone_raw.strip().lower().replace("-", "_").replace(" ", "_")
        room_key = room_name.strip().lower().replace(" ", "_")
        rule = _VASTU_ZONE_RULES.get(zone)
        if not rule:
            continue
        if room_key in rule["ideal"]:
            score += 5
            findings.append({
                "zone": zone,
                "aspect": room_key,
                "alignment": "ideal",
                "detail": f"{room_key.replace('_', ' ').title()} in {zone.replace('_', ' ').title()} aligns with {rule['element']}.",
            })
        elif room_key in rule["avoid"]:
            score -= 10
            defects.append({
                "zone": zone,
                "aspect": room_key,
                "severity": "high" if room_key in ("toilet", "kitchen") else "moderate",
                "detail": f"{room_key.replace('_', ' ').title()} in {zone.replace('_', ' ').title()} conflicts with {rule['element']} principles.",
            })

    score = max(0, min(100, score))
    return AstrologyModuleResult(
        system=AstrologySystem.VASTU,
        status=ModuleStatus.COMPLETED,
        engine_name="vastu-rule-engine",
        engine_version="1.0.0",
        data={
            "property_direction": facing,
            "plot_shape": plot_shape or "unspecified",
            "vastu_compliance_score": score,
            "favorable_alignments": findings,
            "detected_imbalances": defects,
            "guidance": "Prefer practical, non-structural adjustments (decluttering, lighting, directional arrangement) before any physical changes.",
        },
        source_references=["Vishwakarma Vastu Shastra", "Samarangana Sutradhara"],
    )
