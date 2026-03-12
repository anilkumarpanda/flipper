"""Message generator for FlipRadar — draft bid/negotiation messages as Alex."""

import re
from models import ExtractedSpecs

TEMPLATES = {
    "opening_bid_low": {
        "nl": "Hoi {seller_name},\n\n{compliment}. {weakness}. Ik bied \u20ac{bid_amount}. {pickup}. Contant of tikkie.\n\nGroet,\nAlex",
        "en": "Hi {seller_name},\n\n{compliment}. {weakness}. I'm offering \u20ac{bid_amount}. {pickup}. Cash or Tikkie.\n\nRegards,\nAlex",
    },
    "counter_offer": {
        "nl": "Hoi {seller_name},\n\nBedankt voor je reactie. Ik kan naar \u20ac{bid_amount} gaan. {weakness}. {pickup}.\n\nGroet,\nAlex",
        "en": "Hi {seller_name},\n\nThanks for your reply. I can go to \u20ac{bid_amount}. {weakness}. {pickup}.\n\nRegards,\nAlex",
    },
    "info_request_with_bid": {
        "nl": "Hoi {seller_name},\n\n{compliment}. {question}\n\nVerder wil ik graag een bod doen van \u20ac{bid_amount}. {pickup}. Contant of tikkie.\n\nGroet,\nAlex",
        "en": "Hi {seller_name},\n\n{compliment}. {question}\n\nI'd also like to make an offer of \u20ac{bid_amount}. {pickup}. Cash or Tikkie.\n\nRegards,\nAlex",
    },
    "rejection_with_price": {
        "nl": "Hoi {seller_name},\n\nBedankt voor het aanbod, maar bij \u20ac{asking_price} is de marge voor mij te krap. Het wordt interessant vanaf \u20ac{profitable_price}.\n\nGroet,\nAlex",
        "en": "Hi {seller_name},\n\nThanks for the offer, but at \u20ac{asking_price} the margin is too tight for me. It becomes interesting from \u20ac{profitable_price}.\n\nRegards,\nAlex",
    },
    # --- SCENARIO-AWARE TEMPLATES ---
    "early_opportunity": {
        "nl": "Hoi {seller_name},\n\nIk zag je advertentie net voorbijkomen, {compliment_lower}. {weakness}. Ik bied \u20ac{bid_amount}, kan vandaag nog ophalen. Contant of tikkie.\n\nGroet,\nAlex",
        "en": "Hi {seller_name},\n\nJust saw your listing, {compliment_lower}. {weakness}. I'm offering \u20ac{bid_amount}, can pick up today. Cash or Tikkie.\n\nRegards,\nAlex",
    },
    "stale_listing": {
        "nl": "Hoi {seller_name},\n\nIk zie dat je {product} al even te koop staat. {weakness}. Ik kan \u20ac{bid_amount} bieden en snel ophalen. Contant of tikkie.\n\nGroet,\nAlex",
        "en": "Hi {seller_name},\n\nI see your {product} has been listed for a while. {weakness}. I can offer \u20ac{bid_amount} and pick up quickly. Cash or Tikkie.\n\nRegards,\nAlex",
    },
    "bidding_no_bids": {
        "nl": "Hoi {seller_name},\n\n{compliment}. Ik bied \u20ac{bid_amount}. {weakness}. {pickup}. Contant of tikkie.\n\nGroet,\nAlex",
        "en": "Hi {seller_name},\n\n{compliment}. I'm offering \u20ac{bid_amount}. {weakness}. {pickup}. Cash or Tikkie.\n\nRegards,\nAlex",
    },
}

COMPLIMENTS_NL = [
    "Mooie {product} die je aanbiedt",
    "Interessante advertentie",
    "Leuke {product}",
]

COMPLIMENTS_EN = [
    "Nice {product} you're offering",
    "Interesting listing",
    "Great {product}",
]

QUESTIONS_NL = [
    "Zou je een foto van 'Over deze Mac' kunnen sturen?",
    "Hoeveel laadcycli heeft de batterij?",
    "Is er nog garantie op?",
    "Wat is de reden van verkoop?",
]

QUESTIONS_EN = [
    "Could you send a screenshot of 'About This Mac'?",
    "How many battery charge cycles does it have?",
    "Is there any warranty left?",
    "What's the reason for selling?",
]


def _product_name(specs: ExtractedSpecs) -> str:
    pt = specs.product_type or "Mac"
    names = {
        "imac": "iMac",
        "macbook_pro": "MacBook Pro",
        "macbook_air": "MacBook Air",
        "mac_mini": "Mac Mini",
        "mac_studio": "Mac Studio",
    }
    name = names.get(pt, "Mac")
    if specs.model_year:
        name += f" {specs.model_year}"
    return name


def get_weakness_points(specs: ExtractedSpecs, language: str = "nl",
                        timing_days_old: int | None = None,
                        view_count: int = 0, save_count: int = 0) -> list[str]:
    """Generate legitimate negotiation points based on specs and timing."""
    points = []
    nl = language == "nl"

    if specs.ram_gb and specs.ram_gb <= 8:
        points.append("de 8GB RAM is wel het instapmodel" if nl else "the 8GB RAM is the base model")

    if specs.storage_gb and specs.storage_gb <= 256:
        points.append("de 256GB opslag is aan de krappe kant" if nl else "256GB storage is on the tight side")

    if specs.storage_type == "fusion":
        points.append("Fusion Drive maakt hem wat trager dan een SSD model" if nl else "Fusion Drive makes it slower than an SSD model")

    if specs.storage_type == "hdd":
        points.append("een HDD is tegenwoordig echt traag" if nl else "an HDD is really slow nowadays")

    if specs.max_macos and specs.max_macos in ("Monterey", "Big Sur", "Catalina"):
        points.append(f"{specs.max_macos} is de maximale macOS, dat beperkt de levensduur" if nl else f"{specs.max_macos} is the max macOS, limiting its lifespan")

    if specs.product_type == "imac" and specs.has_keyboard is False and specs.has_mouse is False:
        points.append("zonder toetsenbord en muis erbij" if nl else "without keyboard and mouse included")

    if specs.model_year and specs.model_year <= 2017:
        points.append("het is wel een ouder model" if nl else "it's an older model")

    if specs.battery_health and specs.battery_health < 85:
        points.append(f"de batterij is op {specs.battery_health}%" if nl else f"the battery is at {specs.battery_health}%")

    if specs.charge_cycles and specs.charge_cycles > 500:
        points.append(f"{specs.charge_cycles} laadcycli is aan de hoge kant" if nl else f"{specs.charge_cycles} charge cycles is on the high side")

    # Timing-based leverage
    if timing_days_old is not None and timing_days_old > 14:
        points.append(
            "hij staat al even te koop, dat houdt kopers weg" if nl
            else "it's been listed for a while, that keeps buyers away"
        )

    if view_count and view_count > 100 and save_count < 5:
        points.append(
            "veel bekeken maar weinig opgeslagen" if nl
            else "many views but few saves"
        )

    return points


def generate_message(
    template_name: str,
    language: str,
    seller_name: str,
    bid_amount: float,
    specs: ExtractedSpecs,
    asking_price: float | None = None,
    pickup_location: str = "Weesp",
    timing_days_old: int | None = None,
    view_count: int = 0,
    save_count: int = 0,
) -> str:
    """Generate a formatted message from template."""
    template_set = TEMPLATES.get(template_name)
    if not template_set:
        return f"Unknown template: {template_name}"

    template = template_set.get(language, template_set.get("nl", ""))
    nl = language == "nl"

    product = _product_name(specs)
    weaknesses = get_weakness_points(specs, language, timing_days_old, view_count, save_count)
    weakness = weaknesses[0] if weaknesses else (
        "Ik kijk er graag naar" if nl else "I'd like to take a look"
    )

    compliments = COMPLIMENTS_NL if nl else COMPLIMENTS_EN
    compliment = compliments[0].format(product=product)
    compliment_lower = compliment[0].lower() + compliment[1:] if compliment else ""

    questions = QUESTIONS_NL if nl else QUESTIONS_EN
    question = questions[0]

    pickup = (
        f"Ik kan hem ophalen in de buurt van {pickup_location}" if nl
        else f"I can pick it up near {pickup_location}"
    )

    # For rejection, calculate profitable price (70% of asking or bid * 1.3)
    profitable_price = round(bid_amount * 0.85, -1) if bid_amount else 0
    if asking_price:
        profitable_price = round(asking_price * 0.60, -1)

    message = template.format(
        seller_name=seller_name,
        compliment=compliment,
        compliment_lower=compliment_lower,
        weakness=weakness,
        bid_amount=round(bid_amount),
        pickup=pickup,
        question=question,
        asking_price=round(asking_price) if asking_price else 0,
        profitable_price=round(profitable_price),
        product=product,
    )

    # --- ENFORCE RULES ---

    # 1. Always sign as Alex
    if "Alex" not in message and "alex" not in message.lower():
        message = message.rstrip() + "\n\nGroet,\nAlex"

    # 2. Never include links (Marktplaats fraud risk)
    message = re.sub(r'https?://\S+', '[link removed]', message)

    # 3. Always state profitable buy price when rejecting
    if template_name == "rejection_with_price" and profitable_price:
        if "\u20ac" not in message.split("interessant")[-1] if "interessant" in message else True:
            pass  # Already included in template

    # Enforce max length
    if len(message) > 500:
        message = message[:497] + "..."

    return message
