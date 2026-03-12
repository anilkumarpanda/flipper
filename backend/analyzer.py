"""Deal analyzer — score, lazy seller index, red flags, verdict, timing & seller profile."""

import math
import os
import logging
from datetime import date, datetime
from models import (
    ExtractedSpecs, ListingData, PriceEstimate,
    ScoreReasoning, VerdictReasoning, LazySellerReasoning, RedFlagReasoning,
    TimingAnalysis,
)

logger = logging.getLogger(__name__)

USER_LAT = float(os.getenv("USER_LOCATION_LAT", "52.3083"))
USER_LNG = float(os.getenv("USER_LOCATION_LNG", "5.0425"))

# Rough lat/lng for Dutch cities
DUTCH_CITIES = {
    "amsterdam": (52.3676, 4.9041),
    "rotterdam": (51.9225, 4.4792),
    "den haag": (52.0705, 4.3007),
    "utrecht": (52.0907, 5.1214),
    "eindhoven": (51.4416, 5.4697),
    "tilburg": (51.5555, 5.0913),
    "groningen": (53.2194, 6.5665),
    "almere": (52.3508, 5.2647),
    "breda": (51.5719, 4.7683),
    "nijmegen": (51.8126, 5.8372),
    "haarlem": (52.3874, 4.6462),
    "arnhem": (51.9851, 5.8987),
    "zaandam": (52.4389, 4.8263),
    "amersfoort": (52.1561, 5.3878),
    "apeldoorn": (52.2112, 5.9699),
    "leiden": (52.1601, 4.4970),
    "delft": (52.0116, 4.3571),
    "weesp": (52.3083, 5.0425),
    "hilversum": (52.2292, 5.1765),
    "bussum": (52.2735, 5.1615),
    "naarden": (52.2949, 5.1623),
    "muiden": (52.3323, 5.0706),
    "diemen": (52.3397, 4.9596),
    "duivendrecht": (52.3311, 4.9373),
    "abcoude": (52.2714, 4.9700),
    "laren": (52.2558, 5.2266),
    "huizen": (52.2996, 5.2363),
    "den bosch": (51.6978, 5.3037),
    "'s-hertogenbosch": (51.6978, 5.3037),
    "maastricht": (50.8514, 5.6910),
    "enschede": (52.2215, 6.8937),
    "zwolle": (52.5168, 6.0830),
    "dordrecht": (51.8133, 4.6901),
    "zoetermeer": (52.0575, 4.4931),
    "deventer": (52.2512, 6.1602),
    "alkmaar": (52.6324, 4.7534),
    "hoofddorp": (52.3025, 4.6896),
    "purmerend": (52.5054, 4.9513),
    "schiedam": (51.9217, 4.3989),
    "spijkenisse": (51.8450, 4.3292),
    "leeuwarden": (53.2014, 5.7999),
    "oss": (51.7649, 5.5182),
    "roosendaal": (51.5304, 4.4651),
    "heerlen": (50.8882, 5.9796),
    "gouda": (52.0115, 4.7105),
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate distance in km between two lat/lng points."""
    R = 6371
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def estimate_travel_minutes(location: str) -> int:
    """Estimate travel time from user location to listing location."""
    loc_lower = location.lower().strip()
    for city, (lat, lng) in DUTCH_CITIES.items():
        if city in loc_lower:
            dist = haversine_km(USER_LAT, USER_LNG, lat, lng)
            minutes = round(dist * 1.5)
            logger.debug(f"Travel to {city}: {dist:.1f}km -> {minutes}min")
            return minutes
    logger.debug(f"Unknown location '{location}', defaulting to 45min")
    return 45


# Common Dutch female first names (for seller profile analysis)
DUTCH_FEMALE_NAMES = {
    "anna", "anne", "anja", "anneke", "annemarie", "astrid",
    "barbara", "bianca", "brigitte",
    "carmen", "carolien", "charlotte", "cindy", "corinne",
    "danielle", "daphne", "denise", "diana",
    "eline", "ellen", "els", "elise", "emma", "esther", "eva",
    "femke", "floor", "fleur",
    "gerda", "greetje",
    "hanna", "hanneke", "heleen",
    "ilse", "inge", "ingrid", "iris",
    "jacqueline", "janine", "jessica", "joyce", "julia",
    "karen", "karin", "kim",
    "laura", "lena", "lieke", "linda", "lisa", "lotte", "louise",
    "manon", "marga", "margot", "maria", "marieke", "marjo", "marloes", "maud", "michelle", "miriam", "monique",
    "nathalie", "nicole", "nienke",
    "patricia", "pauline", "petra",
    "renate", "renske", "rianne",
    "sandra", "sanne", "sharon", "silvia", "sophie", "stephanie", "susan", "suzanne", "sylvia",
    "tanja", "tineke",
    "wendy", "wilma",
}


def analyze_listing_timing(listing: ListingData) -> TimingAnalysis:
    """Analyze listing freshness — two sweet spots: fresh (1-2 days) and aging (7-14 days)."""
    days_old = None
    if listing.listing_date:
        try:
            listed = datetime.strptime(listing.listing_date, "%Y-%m-%d").date()
            days_old = (date.today() - listed).days
        except ValueError:
            pass

    views = listing.view_count

    if days_old is None:
        return TimingAnalysis(
            days_old=None, view_count=views, timing_label="unknown",
            score=5.0, detail="Listing date unknown — neutral score",
        )

    if days_old <= 0:
        score, label = 8.0, "just_posted"
        detail = "Just posted today — act fast before others notice"
    elif days_old <= 2 and views < 50:
        score, label = 10.0, "sweet_spot_fresh"
        detail = f"Fresh listing ({days_old}d, {views} views) — prime window before competition"
    elif days_old <= 2:
        score, label = 7.0, "fresh_but_noticed"
        detail = f"Fresh ({days_old}d) but already has {views} views — competition forming"
    elif days_old <= 6:
        score, label = 5.0, "mid_age"
        detail = f"{days_old} days old with {views} views — competitive window"
    elif days_old <= 14:
        score, label = 8.0, "sweet_spot_aging"
        detail = f"Aging listing ({days_old}d) — seller likely getting desperate, open to lower offers"
    elif days_old <= 30:
        score, label = 4.0, "stale"
        detail = f"Stale listing ({days_old}d) — may still negotiate but possibly overpriced"
    else:
        score, label = 3.0, "very_old"
        detail = f"Very old listing ({days_old}d) — likely overpriced or has issues"

    logger.info(f"Timing: {label} (days={days_old}, views={views}, score={score})")
    return TimingAnalysis(days_old=days_old, view_count=views, timing_label=label, score=score, detail=detail)


def analyze_seller_profile(listing: ListingData) -> dict:
    """Analyze seller profile for underpricing signals."""
    name = listing.seller_name.strip()
    name_lower = name.lower()

    likely_female = name_lower in DUTCH_FEMALE_NAMES
    underpricing_signal = likely_female  # In electronics, female sellers tend to underprice

    if underpricing_signal:
        detail = f"Seller '{name}' — historically higher arbitrage opportunity in electronics"
    elif listing.seller_years >= 5:
        detail = f"Seller '{name}' ({listing.seller_years}yr) — established account"
    else:
        detail = f"Seller '{name}' ({listing.seller_years}yr)"

    logger.info(f"Seller profile: name={name}, likely_female={likely_female}, signal={underpricing_signal}")
    return {
        "name": name,
        "years": listing.seller_years,
        "likely_female": likely_female,
        "underpricing_signal": underpricing_signal,
        "detail": detail,
    }


def detect_opportunity_signals(
    listing: ListingData, specs: ExtractedSpecs,
    timing: TimingAnalysis, seller_profile: dict, lazy_index: int,
) -> list[str]:
    """Detect positive opportunity signals (opposite of red flags)."""
    signals = []

    if listing.price_type == "bieden" and listing.save_count < 5:
        signals.append("bidding_no_competition")

    if seller_profile.get("underpricing_signal"):
        signals.append("seller_underpricing_likely")

    if timing.timing_label == "sweet_spot_fresh":
        signals.append("timing_sweet_spot_fresh")
    elif timing.timing_label == "sweet_spot_aging":
        signals.append("timing_sweet_spot_aging")

    if lazy_index >= 60:
        signals.append("high_lazy_seller_index")

    logger.info(f"Opportunity signals: {signals if signals else 'none'}")
    return signals


# --- SEASONAL CALENDAR ---

SEASONAL_CALENDAR = {
    1:  {"demand": "low",    "multiplier": 0.95, "label": "Post-holiday slump",
         "notes": "People selling holiday gifts. Good buying window, slower selling."},
    2:  {"demand": "low",    "multiplier": 0.95, "label": "Post-holiday slump",
         "notes": "Market still recovering from holidays. Good time to accumulate stock."},
    3:  {"demand": "medium", "multiplier": 0.90, "label": "Apple spring event",
         "notes": "New Air/iPad typically announced. Depreciation wave for older models. Buy cautiously, sell existing stock before event."},
    4:  {"demand": "medium", "multiplier": 1.00, "label": "Stable market",
         "notes": "Normal operations. Post-event prices settle."},
    5:  {"demand": "medium", "multiplier": 1.00, "label": "Stable market",
         "notes": "Normal operations. Good time for steady buying and selling."},
    6:  {"demand": "medium", "multiplier": 1.05, "label": "Pre-summer stock-up",
         "notes": "Stock up now for July-August peak selling season."},
    7:  {"demand": "high",   "multiplier": 1.10, "label": "Peak selling — students",
         "notes": "Students buying for college (Amsterdam, Leiden, Utrecht). Peak demand for MacBook Air/Pro."},
    8:  {"demand": "high",   "multiplier": 1.10, "label": "Peak selling — back to school",
         "notes": "Back-to-school peak continues. Best month for MacBook sales."},
    9:  {"demand": "high",   "multiplier": 1.05, "label": "Back to school tail + iPhone event",
         "notes": "Tail end of school buying. New iPhone event may drive some Mac trade-ins."},
    10: {"demand": "medium", "multiplier": 0.90, "label": "Apple fall event — Pro depreciation",
         "notes": "New MacBook Pro/M-series announced. Older Pro models depreciate. Buy cautiously for Pro."},
    11: {"demand": "low",    "multiplier": 0.90, "label": "Black Friday impact",
         "notes": "Black Friday depresses used prices temporarily. Pause buying, wait for desperate sellers."},
    12: {"demand": "high",   "multiplier": 1.05, "label": "Gift buying season",
         "notes": "Holiday gift demand creates selling opportunities. Good for quick flips. Expect January returns."},
}


def get_seasonal_context(month: int | None = None) -> dict:
    """Get seasonal market context for the current (or specified) month.

    Returns dict with: month, demand, multiplier, label, notes, recommendation.
    """
    if month is None:
        month = date.today().month

    season = SEASONAL_CALENDAR.get(month, SEASONAL_CALENDAR[1])

    # Build actionable recommendation
    demand = season["demand"]
    mult = season["multiplier"]
    if demand == "high" and mult >= 1.05:
        recommendation = "Selling conditions favorable. Price confidently, expect faster flips."
    elif demand == "low" and mult < 1.0:
        recommendation = "Buyer's market. Negotiate harder on purchases, be patient on sales."
    elif mult < 1.0:
        recommendation = "Market softening. Factor depreciation risk into buy price."
    else:
        recommendation = "Normal market conditions. Standard buying and selling strategy."

    result = {
        "month": month,
        "demand": demand,
        "multiplier": mult,
        "label": season["label"],
        "notes": season["notes"],
        "recommendation": recommendation,
    }
    logger.info(f"Seasonal context: month={month}, demand={demand}, multiplier={mult}")
    return result


def calculate_lazy_seller_index(listing: ListingData, with_reasoning: bool = False,
                                seller_profile: dict | None = None):
    """Score 0-100: how lazy/uninformed is the seller (higher = more opportunity)."""
    score = 0
    components = []
    desc_len = len(listing.description)

    if desc_len < 100:
        score += 25
        components.append({"factor": f"Very short description ({desc_len} chars < 100)", "points": 25})
    elif desc_len < 200:
        score += 15
        components.append({"factor": f"Short description ({desc_len} chars < 200)", "points": 15})

    # Check if key specs mentioned in title
    title_lower = listing.title.lower()
    specs_in_title = sum(1 for kw in ["gb", "ssd", "i5", "i7", "i9", "m1", "m2", "m3", "m4", "ghz", "ram"]
                         if kw in title_lower)
    if specs_in_title == 0:
        score += 20
        components.append({"factor": "No specs in title", "points": 20})
    elif specs_in_title <= 2:
        score += 10
        components.append({"factor": f"Few specs in title ({specs_in_title})", "points": 10})

    if listing.price_type == "bieden":
        score += 15
        components.append({"factor": "Auction-style listing (bieden)", "points": 15})

    if listing.view_count > 0 and listing.save_count > 0:
        ratio = listing.save_count / listing.view_count
        if ratio < 0.03:
            score += 10
            components.append({"factor": f"Low save/view ratio ({ratio:.3f})", "points": 10})

    if len(listing.photo_urls) <= 3:
        score += 5
        components.append({"factor": f"Few photos ({len(listing.photo_urls)})", "points": 5})

    desc_lower = listing.description.lower()
    generic_phrases = ["werkt nog goed", "alles werkt", "prima staat", "werkt prima", "doet het goed"]
    if any(phrase in desc_lower for phrase in generic_phrases):
        score += 5
        components.append({"factor": "Generic description phrases", "points": 5})

    # Bidding with low engagement — prime negotiation target
    if listing.price_type == "bieden" and listing.save_count <= 5:
        score += 10
        components.append({"factor": f"Bieden + low saves ({listing.save_count}) — no competition", "points": 10})

    # Seller profile underpricing signal
    if seller_profile and seller_profile.get("underpricing_signal"):
        score += 10
        components.append({"factor": "Seller profile suggests potential underpricing", "points": 10})

    # --- NEW FACTORS ---

    # Wrong category listing (+20)
    listing_url = listing.url.lower() if listing.url else ""
    wrong_category_keywords = ["/overige-desktops/", "/overige-laptops/", "/monitoren/",
                                "/toetsenborden/", "/televisies/", "/audio/"]
    if any(kw in listing_url for kw in wrong_category_keywords):
        score += 20
        components.append({"factor": "Listed in wrong category", "points": 20})

    # Missing storage info (+15)
    full_text = f"{listing.title} {listing.description}".lower()
    storage_words = ["ssd", "hdd", "fusion", "opslag", "storage", "gb", "tb"]
    if not any(w in full_text for w in storage_words):
        score += 15
        components.append({"factor": "No storage info in listing", "points": 15})

    # Shipping available (-5) — seller is more savvy
    if any(w in desc_lower for w in ["verzenden", "shipping", "versturen", "ophalen of verzenden", "post"]):
        score -= 5
        components.append({"factor": "Shipping available (seller is savvy)", "points": -5})

    # Detailed technical specs (-10 to -15)
    tech_keywords = ["ghz", "ddr", "sata", "nvme", "retina", "5k", "4k", "thunderbolt"]
    detailed_count = sum(1 for kw in tech_keywords if kw in desc_lower)
    if detailed_count >= 3:
        score -= 15
        components.append({"factor": f"Very detailed specs ({detailed_count} technical terms)", "points": -15})
    elif detailed_count >= 1:
        score -= 10
        components.append({"factor": f"Some detailed specs ({detailed_count} technical terms)", "points": -10})

    # Long seller history (-5)
    if listing.seller_years >= 8:
        score -= 5
        components.append({"factor": f"Long seller history ({listing.seller_years} years)", "points": -5})

    # Price reduced signal (+10)
    if hasattr(listing, "price_reduced") and listing.price_reduced:
        score += 10
        components.append({"factor": "Price reduced — seller already flexible", "points": 10})

    total = max(0, min(score, 100))
    logger.info(f"Lazy seller index: {total} ({len(components)} factors)")

    if with_reasoning:
        return total, LazySellerReasoning(components=components, total=total)
    return total


def detect_red_flags(specs: ExtractedSpecs, listing: ListingData, with_reasoning: bool = False):
    """Detect potential red flags in listing."""
    flags = []
    checks = []
    full_text = f"{listing.title} {listing.description}".lower()

    # OCLP detection
    oclp_triggered = False
    if specs.max_macos and specs.model_year:
        from spec_extractor import MAX_MACOS_BY_YEAR
        expected_max = MAX_MACOS_BY_YEAR.get(specs.model_year)
        if expected_max:
            macos_order = ["Catalina", "Big Sur", "Monterey", "Ventura", "Sonoma", "Sequoia"]
            if specs.max_macos in macos_order and expected_max in macos_order:
                if macos_order.index(specs.max_macos) > macos_order.index(expected_max):
                    flags.append("oclp_detected")
                    oclp_triggered = True
    checks.append({"check": "OCLP detection", "triggered": oclp_triggered,
                    "detail": f"max_macos={specs.max_macos}, year={specs.model_year}"})

    # iCloud lock risk
    icloud = False
    if not any(w in full_text for w in ["gewist", "reset", "schoon", "clean", "wiped", "formatted"]):
        if any(w in full_text for w in ["icloud", "activatie", "activation"]):
            flags.append("icloud_locked")
            icloud = True
    checks.append({"check": "iCloud lock risk", "triggered": icloud,
                    "detail": "Mentions activation without reset/wipe keywords"})

    # Screen issues
    screen = any(w in full_text for w in ["scherm gebroken", "screen crack", "barst", "delamination", "vlekken op scherm"])
    if screen:
        flags.append("screen_crack")
    checks.append({"check": "Screen damage", "triggered": screen, "detail": "Keywords: crack, barst, delamination"})

    # Storage ambiguity (claims SSD but likely Fusion)
    fusion = False
    if specs.storage_type == "ssd" and specs.storage_gb:
        if specs.storage_gb > 1024 and specs.storage_gb < 1200:
            flags.append("storage_ambiguity_likely_fusion")
            fusion = True
    checks.append({"check": "Storage ambiguity (Fusion)", "triggered": fusion,
                    "detail": f"type={specs.storage_type}, size={specs.storage_gb}GB"})

    # New seller account
    new_seller = listing.seller_years < 1
    if new_seller:
        flags.append("new_seller_account")
    checks.append({"check": "New seller account", "triggered": new_seller,
                    "detail": f"seller_years={listing.seller_years}"})

    # Too good to be true
    too_good = False
    if specs.model_year and specs.model_year >= 2017 and listing.asking_price and listing.asking_price < 100:
        flags.append("price_too_good")
        too_good = True
    checks.append({"check": "Price too good to be true", "triggered": too_good,
                    "detail": f"year={specs.model_year}, price={listing.asking_price}"})

    # Defect keywords
    defect = any(w in full_text for w in ["defect", "kapot", "broken", "stuk", "niet werkend"])
    if defect:
        flags.append("defect")
    checks.append({"check": "Defect keywords", "triggered": defect, "detail": "Keywords: defect, kapot, broken"})

    # Activation lock
    activation = any(w in full_text for w in ["activatieslot", "activation lock", "locked", "vergrendeld"])
    if activation and "icloud_locked" not in flags:
        flags.append("icloud_locked")
    checks.append({"check": "Activation lock", "triggered": activation, "detail": "Keywords: activatieslot, locked"})

    # --- NEW RED FLAGS ---

    # 9. OpenCore/Hackintosh keywords
    opencore_keywords = ["opencore", "hackintosh", "oc boot", "opencore legacy", "unsupported mac"]
    opencore = any(w in full_text for w in opencore_keywords)
    if opencore:
        flags.append("opencore_hackintosh")
    checks.append({"check": "OpenCore/Hackintosh", "triggered": opencore,
                    "detail": "Keywords: opencore, hackintosh"})

    # 10. Stolen goods signals
    stolen_keywords = ["gevonden", "found", "geen oplader", "no charger", "wachtwoord onbekend",
                        "password unknown", "locked out", "niet mijn"]
    stolen = any(w in full_text for w in stolen_keywords)
    if stolen:
        flags.append("stolen_goods")
    checks.append({"check": "Stolen goods signals", "triggered": stolen,
                    "detail": "Keywords suggesting possibly stolen device"})

    # 11. Firmware lock
    firmware_keywords = ["firmware lock", "firmware wachtwoord", "efi lock", "efi password",
                         "pin lock", "mdm", "beheerd", "managed"]
    firmware = any(w in full_text for w in firmware_keywords)
    if firmware:
        flags.append("firmware_lock")
    checks.append({"check": "Firmware/EFI lock", "triggered": firmware,
                    "detail": "Keywords: firmware lock, efi, mdm"})

    # 12. Swollen battery
    swollen_keywords = ["opgezwollen", "swollen", "bol", "buik", "bulging", "battery expand",
                         "batterij bol", "trackpad omhoog"]
    swollen = any(w in full_text for w in swollen_keywords)
    if swollen:
        flags.append("swollen_battery")
    checks.append({"check": "Swollen battery", "triggered": swollen,
                    "detail": "Keywords: opgezwollen, swollen, bulging"})

    # 13. Water damage
    water_keywords = ["water damage", "waterschade", "vocht", "moisture", "liquid damage",
                       "spillage", "gemorst", "indicator rood", "indicator red"]
    water = any(w in full_text for w in water_keywords)
    if water:
        flags.append("water_damage")
    checks.append({"check": "Water damage", "triggered": water,
                    "detail": "Keywords: waterschade, moisture, liquid"})

    # 14. Storage unknown on Mac
    storage_unknown = specs.storage_type in ("unknown", None) or specs.storage_gb is None
    if storage_unknown and specs.product_type in ("imac", "macbook_pro", "macbook_air", "mac_mini"):
        flags.append("storage_unknown")
    checks.append({"check": "Storage unknown", "triggered": storage_unknown,
                    "detail": f"type={specs.storage_type}, size={specs.storage_gb}"})

    # 15. Suspicious "as new" on old model
    condition_text = listing.condition.lower() if listing.condition else ""
    suspicious_condition = (
        ("zo goed als nieuw" in condition_text or "als nieuw" in full_text)
        and specs.model_year and specs.model_year <= 2018
    )
    if suspicious_condition:
        flags.append("suspicious_condition_claim")
    checks.append({"check": "Suspicious 'as new' claim on old model", "triggered": suspicious_condition,
                    "detail": f"condition={listing.condition}, year={specs.model_year}"})

    # 16. Multiple Macs in listing
    multi_mac_keywords = ["2x", "3x", "twee", "drie", "both", "beide", "set van", "lot of"]
    mac_keywords_in_text = any(w in full_text for w in ["imac", "macbook", "mac mini"])
    multi_mac = any(w in full_text for w in multi_mac_keywords) and mac_keywords_in_text
    if multi_mac:
        flags.append("multiple_macs_listing")
    checks.append({"check": "Multiple Macs in single listing", "triggered": multi_mac,
                    "detail": "Keywords suggesting bundled/lot listing"})

    # 17. Price is firm (not negotiable)
    prijs_vast = "prijs is vast" in full_text or "prijs vast" in full_text or "niet onderhandelbaar" in full_text
    if prijs_vast:
        flags.append("price_firm")
    checks.append({"check": "Price is firm", "triggered": prijs_vast,
                    "detail": "Keywords: prijs is vast, niet onderhandelbaar"})

    # 18. Known hardware failure patterns
    hw_failure = False
    hw_detail = ""
    # iMac 2017 27" GPU failure
    if specs.product_type == "imac" and specs.model_year == 2017 and specs.screen_size and specs.screen_size >= 27:
        if any(w in full_text for w in ["radeon", "gpu", "grafisch", "beeld", "scherm"]):
            hw_failure = True
            hw_detail = "iMac 2017 27\" known Radeon Pro GPU failure risk"
            flags.append("hw_imac2017_gpu")
    # Butterfly keyboard 2016-2019
    if specs.product_type in ("macbook_pro", "macbook_air") and specs.model_year and 2016 <= specs.model_year <= 2019:
        if any(w in full_text for w in ["toetsenbord", "keyboard", "toets", "key", "plakt", "sticky", "dubbel", "double"]):
            hw_failure = True
            hw_detail = "MacBook 2016-2019 butterfly keyboard known failure"
            flags.append("hw_butterfly_keyboard")
    # Flexgate 2016 MacBook Pro
    if specs.product_type == "macbook_pro" and specs.model_year == 2016:
        if any(w in full_text for w in ["flex", "backlight", "achtergrondverlichting", "stage light", "donker onder"]):
            hw_failure = True
            hw_detail = "MacBook Pro 2016 flexgate display cable failure"
            flags.append("hw_flexgate_2016")
    checks.append({"check": "Hardware failure patterns", "triggered": hw_failure,
                    "detail": hw_detail or "No known hardware failure patterns matched"})

    logger.info(f"Red flags: {flags if flags else 'none'}")

    if with_reasoning:
        return flags, RedFlagReasoning(checks_performed=checks)
    return flags


def calculate_spec_quality(specs: ExtractedSpecs) -> tuple[float, str]:
    """Rate spec quality 0-10. Returns (score, detail_string)."""
    score = 5.0
    details = []

    if specs.cpu_type:
        cpu = specs.cpu_type.lower()
        if cpu in ("m4", "m3 max", "m3 pro"):
            score += 3
            details.append(f"CPU {specs.cpu_type} +3.0")
        elif cpu in ("m3", "m2 max", "m2 pro"):
            score += 2.5
            details.append(f"CPU {specs.cpu_type} +2.5")
        elif cpu in ("m2", "m1 max", "m1 pro"):
            score += 2
            details.append(f"CPU {specs.cpu_type} +2.0")
        elif cpu == "m1":
            score += 1.5
            details.append(f"CPU M1 +1.5")
        elif cpu in ("i9",):
            score += 1.5
            details.append("CPU i9 +1.5")
        elif cpu in ("i7",):
            score += 1
            details.append("CPU i7 +1.0")
        elif cpu in ("i5",):
            details.append("CPU i5 +0")
        elif cpu in ("i3",):
            score -= 1
            details.append("CPU i3 -1.0")

    if specs.storage_type == "ssd":
        score += 1
        details.append("SSD +1.0")
    elif specs.storage_type == "fusion":
        score -= 0.5
        details.append("Fusion -0.5")
    elif specs.storage_type == "hdd":
        score -= 1.5
        details.append("HDD -1.5")

    if specs.ram_gb:
        if specs.ram_gb >= 32:
            score += 1.5
            details.append(f"RAM {specs.ram_gb}GB +1.5")
        elif specs.ram_gb >= 16:
            score += 0.5
            details.append(f"RAM {specs.ram_gb}GB +0.5")
        elif specs.ram_gb <= 4:
            score -= 1.5
            details.append(f"RAM {specs.ram_gb}GB -1.5")

    if specs.storage_gb:
        if specs.storage_gb >= 1024:
            score += 0.5
            details.append(f"Storage {specs.storage_gb}GB +0.5")
        elif specs.storage_gb <= 128:
            score -= 1
            details.append(f"Storage {specs.storage_gb}GB -1.0")

    final = max(0, min(10, score))
    detail_str = "base 5.0, " + ", ".join(details) if details else "base 5.0"
    return final, detail_str


def calculate_velocity_score(specs: ExtractedSpecs) -> tuple[float, str]:
    """Estimate resale velocity 0-10. Returns (score, detail_string)."""
    score = 5.0
    details = []

    if specs.product_type in ("macbook_pro", "macbook_air"):
        score += 1.5
        details.append(f"{specs.product_type} +1.5")
    elif specs.product_type == "imac":
        score += 0.5
        details.append("imac +0.5")

    if specs.model_year:
        if specs.model_year >= 2022:
            score += 2
            details.append(f"year {specs.model_year} +2.0")
        elif specs.model_year >= 2020:
            score += 1.5
            details.append(f"year {specs.model_year} +1.5")
        elif specs.model_year >= 2018:
            score += 0.5
            details.append(f"year {specs.model_year} +0.5")
        elif specs.model_year <= 2015:
            score -= 1.5
            details.append(f"year {specs.model_year} -1.5")

    if specs.cpu_type and specs.cpu_type.lower().startswith("m"):
        score += 1
        details.append("M-chip +1.0")

    final = max(0, min(10, score))
    detail_str = "base 5.0, " + ", ".join(details) if details else "base 5.0"
    return final, detail_str


def calculate_deal_score(specs: ExtractedSpecs, listing: ListingData, pricing: PriceEstimate,
                         timing: TimingAnalysis | None = None,
                         seller_profile: dict | None = None,
                         with_reasoning: bool = False):
    """Calculate overall deal score 0-10."""
    # Margin potential (35%)
    buy_price = listing.asking_price or pricing.sweet_spot
    if buy_price and buy_price > 0:
        margin_ratio = pricing.estimated_profit_high / buy_price
        margin_score = min(10, max(0, margin_ratio * 10))
        margin_detail = f"profit_high({pricing.estimated_profit_high}) / buy({buy_price}) = {margin_ratio:.2f} -> {margin_score:.1f}"
    else:
        margin_score = 0
        margin_detail = "no buy price -> 0"

    # Spec quality (15%)
    spec_score, spec_detail = calculate_spec_quality(specs)

    # Lazy seller / opportunity index (20%)
    lazy = calculate_lazy_seller_index(listing, seller_profile=seller_profile)
    lazy_score = lazy / 10  # 0-10
    lazy_detail = f"lazy_index({lazy}) / 10 = {lazy_score:.1f}"

    # Timing (10%)
    if timing is None:
        timing = analyze_listing_timing(listing)
    timing_score = timing.score
    timing_detail = f"{timing.timing_label}: {timing.detail}"

    # Convenience (10%) — 6-tier with shipping + distance-margin threshold
    travel = estimate_travel_minutes(listing.location)
    if travel <= 10:
        conv_score = 10
    elif travel <= 20:
        conv_score = 9
    elif travel <= 30:
        conv_score = 8
    elif travel <= 45:
        conv_score = 6
    elif travel <= 60:
        conv_score = 4
    else:
        conv_score = 2
    conv_detail = f"travel {travel}min -> {conv_score}"

    # Shipping bonus: if available, minimum convenience score is 5
    shipping_available = hasattr(listing, "shipping_available") and listing.shipping_available
    if not shipping_available:
        desc_lower_conv = listing.description.lower()
        shipping_available = any(w in desc_lower_conv
            for w in ["verzenden", "shipping", "versturen", "ophalen of verzenden"])
    if shipping_available and conv_score < 5:
        conv_score = 5
        conv_detail += " +shipping(min 5)"

    # Distance-margin threshold: if travel > 60min, need profit > EUR200
    if travel > 60 and pricing.estimated_profit_high < 200:
        conv_score = max(0, conv_score - 3)
        conv_detail += " (profit too low for distance)"

    # Velocity (10%)
    velocity_score, velocity_detail = calculate_velocity_score(specs)

    total = (
        margin_score * 0.35
        + spec_score * 0.15
        + lazy_score * 0.20
        + timing_score * 0.10
        + conv_score * 0.10
        + velocity_score * 0.10
    )
    total = round(min(10, max(0, total)), 1)

    total_formula = (
        f"{margin_score:.1f}*0.35 + {spec_score:.1f}*0.15 + {lazy_score:.1f}*0.20 "
        f"+ {timing_score:.1f}*0.10 + {conv_score:.0f}*0.10 + {velocity_score:.1f}*0.10 = {total}"
    )

    logger.info(f"Deal score: {total} ({total_formula})")

    if with_reasoning:
        reasoning = ScoreReasoning(
            margin_score=round(margin_score, 1),
            margin_weight=0.35,
            margin_detail=margin_detail,
            spec_score=round(spec_score, 1),
            spec_weight=0.15,
            spec_detail=spec_detail,
            lazy_score=round(lazy_score, 1),
            lazy_detail=lazy_detail,
            timing_score=round(timing_score, 1),
            timing_detail=timing_detail,
            convenience_score=conv_score,
            convenience_detail=conv_detail,
            velocity_score=round(velocity_score, 1),
            velocity_detail=velocity_detail,
            total_formula=total_formula,
        )
        return total, reasoning
    return total


def determine_verdict(score: float, profit_low: float, profit_high: float,
                      red_flags: list[str], specs: ExtractedSpecs,
                      listing: ListingData | None = None,
                      pricing: "PriceEstimate | None" = None,
                      timing: TimingAnalysis | None = None,
                      velocity_score: float | None = None,
                      with_reasoning: bool = False):
    """Determine deal verdict: YES, MAYBE, or NO.

    Decision tree:
    1. Hard overrides (instant NO) — business rules that override any score
    2. Score-based: >=7.5 YES, 5.5-7.4 MAYBE, <5.5 NO
    """
    checks = []

    def _finish(verdict, path):
        logger.info(f"Verdict: {verdict} ({path})")
        if with_reasoning:
            return verdict, VerdictReasoning(decision_path=path, checks=checks)
        return verdict

    # --- HARD OVERRIDES (instant NO) ---

    # 1. Model year too old
    if specs.model_year and specs.model_year < 2015:
        checks.append({"check": "Model year < 2015", "result": "NO", "passed": False})
        return _finish("NO", f"year={specs.model_year} < 2015 -> NO (too old)")
    checks.append({"check": "Model year >= 2015", "result": "OK", "passed": True})

    # 2. Buy price exceeds EUR800 anti-pattern
    if pricing and pricing.max_bid > 800:
        checks.append({"check": f"max_bid EUR{pricing.max_bid} > EUR800", "result": "NO", "passed": False})
        return _finish("NO", f"max_bid={pricing.max_bid} > EUR800 -> NO (pro reseller territory)")
    checks.append({"check": "Buy price <= EUR800", "result": "OK", "passed": True})

    # 3. macOS end-of-life on Intel
    eol_macos = {"Monterey", "Big Sur", "Catalina"}
    is_apple_silicon = specs.cpu_type and specs.cpu_type.lower().startswith("m")
    if specs.max_macos and specs.max_macos in eol_macos and not is_apple_silicon:
        checks.append({"check": f"macOS {specs.max_macos} on Intel", "result": "NO", "passed": False})
        return _finish("NO", f"macOS={specs.max_macos} on Intel -> NO (end-of-life)")
    checks.append({"check": "macOS support OK", "result": "OK", "passed": True})

    # 4. Fusion Drive on old model
    if specs.storage_type == "fusion" and specs.model_year and specs.model_year <= 2017:
        checks.append({"check": f"Fusion Drive + year {specs.model_year} <= 2017", "result": "NO", "passed": False})
        return _finish("NO", f"Fusion Drive + year={specs.model_year} <= 2017 -> NO (too slow)")
    checks.append({"check": "Storage OK", "result": "OK", "passed": True})

    # 5. Listing reserved or sold
    if listing:
        condition_lower = (listing.condition or "").lower()
        title_lower = (listing.title or "").lower()
        if any(w in condition_lower or w in title_lower for w in ["gereserveerd", "verkocht", "reserved", "sold"]):
            checks.append({"check": "Listing reserved/sold", "result": "NO", "passed": False})
            return _finish("NO", "Listing is reserved/sold -> NO")
    checks.append({"check": "Listing available", "result": "OK", "passed": True})

    # 6. Asking price too far above max bid (fixed price)
    if listing and pricing and listing.price_type == "fixed" and listing.asking_price:
        if listing.asking_price > pricing.max_bid * 2:
            checks.append({"check": f"asking EUR{listing.asking_price} > 2x max_bid EUR{pricing.max_bid}", "result": "NO", "passed": False})
            return _finish("NO", f"asking={listing.asking_price} > 2x max_bid={pricing.max_bid} -> NO (unreachable)")
    checks.append({"check": "Asking price reachable", "result": "OK", "passed": True})

    # 7. Estimated flip time too long
    if velocity_score is not None and velocity_score < 3.0:
        checks.append({"check": f"velocity_score {velocity_score} < 3.0", "result": "NO", "passed": False})
        return _finish("NO", f"velocity_score={velocity_score} < 3.0 -> NO (flip time > 3 weeks)")
    checks.append({"check": "Velocity OK", "result": "OK", "passed": True})

    # 8. Critical red flags
    critical_flags = {"screen_crack", "icloud_locked", "defect", "firmware_lock",
                      "stolen_goods", "swollen_battery", "water_damage"}
    has_critical = any(flag in critical_flags for flag in red_flags)
    if has_critical:
        matched = [f for f in red_flags if f in critical_flags]
        checks.append({"check": f"Critical flags: {matched}", "result": "NO", "passed": False})
        return _finish("NO", f"critical flags {matched} -> NO")
    checks.append({"check": "No critical flags", "result": "OK", "passed": True})

    # --- SCORE-BASED VERDICT ---
    if score >= 7.5:
        checks.append({"check": f"score {score} >= 7.5", "result": "YES", "passed": True})
        return _finish("YES", f"score={score} >= 7.5 -> YES")
    elif score >= 5.5:
        checks.append({"check": f"score {score} >= 5.5", "result": "MAYBE", "passed": True})
        return _finish("MAYBE", f"score={score} >= 5.5 -> MAYBE")
    else:
        checks.append({"check": f"score {score} < 5.5", "result": "NO", "passed": False})
        return _finish("NO", f"score={score} < 5.5 -> NO")
