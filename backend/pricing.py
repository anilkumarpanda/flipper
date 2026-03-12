"""Pricing engine for FlipRadar — fair value calculation with modifiers."""

import logging
from models import ExtractedSpecs, ListingData, PriceEstimate, PricingReasoning
from database import SessionLocal, PriceReference

logger = logging.getLogger(__name__)

MACOS_VALUE_MULTIPLIER = {
    "Sequoia": 1.0,
    "Sonoma": 0.85,     # One behind, shrinking buyer pool
    "Ventura": 0.80,
    "Monterey": 0.65,   # Effectively end-of-life for most buyers
    "Big Sur": 0.35,
    "Catalina": 0.20,
}

# Fallback base prices when no reference data matches
FALLBACK_BASE_PRICES = {
    ("imac", 2015, 21.5): (200, 280),
    ("imac", 2015, 27): (300, 420),
    ("imac", 2017, 21.5): (280, 380),
    ("imac", 2017, 27): (400, 550),
    ("imac", 2019, 21.5): (380, 500),
    ("imac", 2019, 27): (500, 700),
    ("imac", 2020, 27): (600, 850),
    ("imac", 2021, 24): (650, 900),
    ("imac", 2023, 24): (900, 1200),
    ("macbook_air", 2017, 13): (200, 300),
    ("macbook_air", 2018, 13): (280, 380),
    ("macbook_air", 2019, 13): (300, 420),
    ("macbook_air", 2020, 13): (500, 650),
    ("macbook_air", 2022, 13): (700, 900),
    ("macbook_air", 2024, 13): (900, 1150),
    ("macbook_pro", 2015, 13): (200, 300),
    ("macbook_pro", 2015, 15): (280, 400),
    ("macbook_pro", 2016, 13): (220, 330),
    ("macbook_pro", 2016, 15): (300, 420),
    ("macbook_pro", 2017, 13): (250, 370),
    ("macbook_pro", 2017, 15): (350, 480),
    ("macbook_pro", 2018, 13): (350, 480),
    ("macbook_pro", 2018, 15): (450, 620),
    ("macbook_pro", 2019, 13): (380, 520),
    ("macbook_pro", 2019, 16): (550, 750),
    ("macbook_pro", 2020, 13): (550, 720),
    ("macbook_pro", 2021, 14): (900, 1200),
    ("macbook_pro", 2021, 16): (1100, 1500),
    ("macbook_pro", 2022, 13): (650, 850),
    ("macbook_pro", 2023, 14): (1200, 1600),
    ("macbook_pro", 2023, 16): (1500, 2000),
    ("mac_mini", 2018, None): (250, 380),
    ("mac_mini", 2020, None): (400, 550),
    ("mac_mini", 2023, None): (450, 600),
}


def lookup_base_price(specs: ExtractedSpecs) -> tuple[float, float, str, str] | None:
    """Look up base price from database, then fallback table.
    Returns (low, high, source_type, source_key) or None.
    """
    db = SessionLocal()
    try:
        query = db.query(PriceReference)
        if specs.product_type:
            query = query.filter(PriceReference.product_type == specs.product_type)
        if specs.model_year:
            query = query.filter(PriceReference.model_year == specs.model_year)
        if specs.screen_size:
            query = query.filter(PriceReference.screen_size == specs.screen_size)
        if specs.cpu_type:
            query = query.filter(PriceReference.cpu_type == specs.cpu_type)

        ref = query.first()
        if ref:
            key = f"db:{specs.product_type}/{specs.model_year}/{specs.screen_size}/{specs.cpu_type}"
            logger.info(f"Base price from database: ({ref.fair_value_low}, {ref.fair_value_high})")
            return (ref.fair_value_low, ref.fair_value_high, "database", key)
    finally:
        db.close()

    # Fallback to hardcoded table
    screen = specs.screen_size
    if screen:
        screen = round(screen)
        if screen in (13, 14):
            screen = 13
        elif screen in (15, 16):
            screen = 15 if specs.model_year and specs.model_year < 2019 else 16

    key = (specs.product_type, specs.model_year, screen)
    if key in FALLBACK_BASE_PRICES:
        prices = FALLBACK_BASE_PRICES[key]
        logger.info(f"Base price from fallback table {key}: {prices}")
        return (*prices, "fallback_table", str(key))

    # Try without screen size
    key_no_screen = (specs.product_type, specs.model_year, None)
    if key_no_screen in FALLBACK_BASE_PRICES:
        prices = FALLBACK_BASE_PRICES[key_no_screen]
        logger.info(f"Base price from fallback (no screen) {key_no_screen}: {prices}")
        return (*prices, "fallback_no_screen", str(key_no_screen))

    # Try closest year
    if specs.product_type and specs.model_year:
        closest = None
        min_diff = 100
        closest_key = ""
        for (pt, yr, sz), prices in FALLBACK_BASE_PRICES.items():
            if pt == specs.product_type and yr is not None:
                diff = abs(yr - specs.model_year)
                if diff < min_diff:
                    min_diff = diff
                    closest = prices
                    closest_key = str((pt, yr, sz))
        if closest:
            logger.info(f"Base price from closest year {closest_key}: {closest}")
            return (*closest, "closest_year", closest_key)

    logger.warning(f"No base price found for {specs.product_type}/{specs.model_year}/{screen}")
    return None


def apply_modifiers(base_low: float, base_high: float, specs: ExtractedSpecs,
                    listing: ListingData) -> tuple[float, float, list[dict], float | None, str | None]:
    """Apply price modifiers. Returns (low, high, modifiers_list, macos_multiplier, macos_version)."""
    low, high = base_low, base_high
    modifiers = []

    # Positive modifiers
    if specs.storage_type == "ssd" and specs.storage_gb and specs.storage_gb >= 512:
        low += 75
        high += 75
        modifiers.append({"name": "SSD >= 512GB", "impact": "+€75"})

    if specs.cpu_type and specs.cpu_type.lower() in ("i7", "i9"):
        low += 75
        high += 75
        modifiers.append({"name": f"CPU {specs.cpu_type}", "impact": "+€75"})

    if specs.ram_gb:
        if specs.ram_gb >= 32:
            low += 125
            high += 125
            modifiers.append({"name": f"RAM {specs.ram_gb}GB (>=32)", "impact": "+€125"})
        elif specs.ram_gb >= 16:
            low += 75
            high += 75
            modifiers.append({"name": f"RAM {specs.ram_gb}GB (>=16)", "impact": "+€75"})

    if specs.gpu_vram_gb and specs.gpu_vram_gb >= 8:
        low += 40
        high += 40
        modifiers.append({"name": f"GPU VRAM {specs.gpu_vram_gb}GB", "impact": "+€40"})

    if specs.product_type == "imac":
        if specs.has_keyboard:
            low += 25
            high += 25
            modifiers.append({"name": "Keyboard included", "impact": "+€25"})

        if specs.has_mouse:
            low += 20
            high += 20
            modifiers.append({"name": "Mouse included", "impact": "+€20"})

    if specs.has_box:
        low += 30
        high += 30
        modifiers.append({"name": "Original box", "impact": "+€30"})

    if specs.has_warranty:
        low += 75
        high += 75
        modifiers.append({"name": "Warranty/AppleCare", "impact": "+€75"})

    # Negative modifiers
    full_text = f"{listing.title} {listing.description}".lower()

    if any(w in full_text for w in ["kras", "scratch", "dent", "deuk", "beschadigd", "schade"]):
        low -= 75
        high -= 75
        modifiers.append({"name": "Cosmetic damage", "impact": "-€75"})

    if any(w in full_text for w in ["scherm gebroken", "screen crack", "barst", "delaminat"]):
        low -= 200
        high -= 200
        modifiers.append({"name": "Screen damage", "impact": "-€200"})

    if any(w in full_text for w in ["oclp", "opencore", "patched"]):
        low -= 40
        high -= 40
        modifiers.append({"name": "OCLP patched", "impact": "-€40"})

    if specs.storage_type == "hdd":
        low -= 60
        high -= 60
        modifiers.append({"name": "HDD (not SSD)", "impact": "-€60"})
    elif specs.storage_type == "fusion":
        low -= 75
        high -= 75
        modifiers.append({"name": "Fusion Drive", "impact": "-€75"})

    if specs.product_type == "imac":
        if not specs.has_keyboard:
            low -= 25
            high -= 25
            modifiers.append({"name": "Missing keyboard", "impact": "-€25"})
        if not specs.has_mouse:
            low -= 25
            high -= 25
            modifiers.append({"name": "Missing mouse", "impact": "-€25"})

    # Battery health penalty (MacBooks only)
    if specs.battery_health is not None and specs.battery_health < 80:
        if specs.battery_health < 70:
            penalty = 100
        else:
            penalty = 50
        low -= penalty
        high -= penalty
        modifiers.append({"name": f"Battery health {specs.battery_health}% (<80%)", "impact": f"-€{penalty}"})

    # High charge cycles penalty (MacBooks only)
    if specs.charge_cycles is not None and specs.charge_cycles > 500:
        low -= 25
        high -= 25
        modifiers.append({"name": f"High charge cycles ({specs.charge_cycles} > 500)", "impact": "-€25"})

    # macOS value multiplier
    macos_mult = None
    macos_ver = None
    if specs.max_macos and specs.max_macos in MACOS_VALUE_MULTIPLIER:
        macos_mult = MACOS_VALUE_MULTIPLIER[specs.max_macos]
        macos_ver = specs.max_macos
        low *= macos_mult
        high *= macos_mult
        modifiers.append({"name": f"macOS {specs.max_macos} multiplier", "impact": f"x{macos_mult}"})

    logger.debug(f"Modifiers applied: {len(modifiers)}")
    return max(low, 0), max(high, 0), modifiers, macos_mult, macos_ver


def calculate_buy_targets(fair_low: float, fair_high: float) -> tuple[float, float, float]:
    """Calculate (opening_bid, sweet_spot, max_bid)."""
    opening = round(fair_low * 0.50, -1)  # Round to nearest 10
    sweet_spot = round(fair_low * 0.60, -1)
    max_bid = round(fair_low * 0.70, -1)
    return opening, sweet_spot, max_bid


def calculate_fair_value(specs: ExtractedSpecs, listing: ListingData,
                         with_reasoning: bool = False) -> "PriceEstimate | tuple[PriceEstimate, PricingReasoning]":
    """Full pricing pipeline: base lookup -> modifiers -> buy targets."""
    base = lookup_base_price(specs)
    warnings = []
    reasoning = PricingReasoning() if with_reasoning else None

    if base is None:
        estimate = PriceEstimate(
            fair_value_low=0,
            fair_value_high=0,
            buy_target=0,
            sweet_spot=0,
            max_bid=0,
            estimated_profit_low=0,
            estimated_profit_high=0,
            warnings=["No price reference found for this configuration"],
        )
        if with_reasoning:
            reasoning.base_price_source = "none"
            reasoning.base_price_key = f"{specs.product_type}/{specs.model_year}/{specs.screen_size}"
            return estimate, reasoning
        return estimate

    base_low, base_high, source_type, source_key = base
    fair_low, fair_high, modifiers, macos_mult, macos_ver = apply_modifiers(base_low, base_high, specs, listing)

    opening, sweet_spot, max_bid = calculate_buy_targets(fair_low, fair_high)

    # ANTI-PATTERN: Never buy above EUR800 — pro reseller territory
    if max_bid > 800:
        warnings.append("ANTI-PATTERN: Buy price exceeds EUR800 threshold. Capital lock-up risk.")

    # Product-specific buy caps (from market experience)
    PRODUCT_BUY_CAPS = {
        ("imac", 2015, 21): 200, ("imac", 2015, 22): 200,
        ("imac", 2017, 21): 250, ("imac", 2017, 22): 250,
        ("imac", 2019, 21): 350, ("imac", 2019, 22): 350,
        ("imac", 2015, 27): 300,
        ("imac", 2017, 27): 400,
        ("imac", 2019, 27): 500,
        ("imac", 2020, 27): 600,
        ("macbook_air", 2020, None): 400,   # M1 oversaturated
    }
    screen_rounded = round(specs.screen_size) if specs.screen_size else None
    cap_key = (specs.product_type, specs.model_year, screen_rounded)
    cap_key_no_screen = (specs.product_type, specs.model_year, None)
    cap = PRODUCT_BUY_CAPS.get(cap_key) or PRODUCT_BUY_CAPS.get(cap_key_no_screen)
    if cap and max_bid > cap:
        warnings.append(f"Product-specific cap: max buy EUR{cap} for this model")
        max_bid = min(max_bid, cap)
        sweet_spot = min(sweet_spot, round(cap * 0.85, -1))
        opening = min(opening, round(cap * 0.70, -1))

    # Profit estimates (sell at fair value minus platform fees ~5%)
    sell_low = fair_low * 0.95
    sell_high = fair_high * 0.95

    ask = listing.asking_price or sweet_spot
    profit_low = sell_low - ask
    profit_high = sell_high - ask

    if profit_high < 50:
        warnings.append("Estimated profit <€50: auto PASS recommended")

    estimate = PriceEstimate(
        fair_value_low=round(fair_low),
        fair_value_high=round(fair_high),
        buy_target=round(opening),
        sweet_spot=round(sweet_spot),
        max_bid=round(max_bid),
        estimated_profit_low=round(profit_low),
        estimated_profit_high=round(profit_high),
        warnings=warnings,
    )

    if with_reasoning:
        reasoning.base_price_source = source_type
        reasoning.base_price_key = source_key
        reasoning.base_low = base_low
        reasoning.base_high = base_high
        reasoning.modifiers_applied = modifiers
        reasoning.macos_multiplier = macos_mult
        reasoning.macos_version = macos_ver
        reasoning.final_low = round(fair_low)
        reasoning.final_high = round(fair_high)
        reasoning.buy_target_formula = f"fair_low({round(fair_low)}) * 0.50 = €{round(opening)}"
        reasoning.sweet_spot_formula = f"fair_low({round(fair_low)}) * 0.60 = €{round(sweet_spot)}"
        reasoning.max_bid_formula = f"fair_low({round(fair_low)}) * 0.70 = €{round(max_bid)}"
        reasoning.profit_formula = f"sell_range(€{round(sell_low)}-€{round(sell_high)}) - ask(€{ask}) = €{round(profit_low)}-€{round(profit_high)}"
        return estimate, reasoning

    return estimate
