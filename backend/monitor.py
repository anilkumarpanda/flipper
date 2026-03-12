"""Background search monitor — checks saved searches on Marktplaats."""

import asyncio
import logging
from datetime import datetime, timezone

from database import SessionLocal, SearchMonitor, SeenListing, Deal, init_db
from scraper import scrape_listing, search_marktplaats
from spec_extractor import extract_specs_from_listing
from pricing import calculate_fair_value
from analyzer import (
    calculate_deal_score,
    calculate_lazy_seller_index,
    detect_red_flags,
    determine_verdict,
    estimate_travel_minutes,
)
from telegram_bot import send_deal_alert

logger = logging.getLogger(__name__)


async def check_single_monitor(monitor_id: int) -> list[dict]:
    """Check a single monitor and return new deals found."""
    db = SessionLocal()
    new_deals = []
    try:
        monitor = db.query(SearchMonitor).filter(SearchMonitor.id == monitor_id).first()
        if not monitor or not monitor.enabled:
            return []

        logger.info(f"Checking monitor '{monitor.name}': query='{monitor.query}'")

        results = await search_marktplaats(monitor.query)

        for result in results:
            mp_id = result["marktplaats_id"]

            # Skip already seen
            seen = db.query(SeenListing).filter(SeenListing.marktplaats_id == mp_id).first()
            if seen:
                continue

            # Mark as seen
            db.add(SeenListing(marktplaats_id=mp_id))
            db.commit()

            try:
                # Rate limit
                await asyncio.sleep(1.5)

                listing = await scrape_listing(result["url"])
                specs = extract_specs_from_listing(listing)
                pricing = calculate_fair_value(specs, listing)
                lazy_index = calculate_lazy_seller_index(listing)
                red_flags = detect_red_flags(specs, listing)
                deal_score = calculate_deal_score(specs, listing, pricing)
                verdict = determine_verdict(
                    deal_score, pricing.estimated_profit_low,
                    pricing.estimated_profit_high, red_flags, specs,
                )
                travel = estimate_travel_minutes(listing.location)

                # Check against monitor filters
                if monitor.max_price and listing.asking_price and listing.asking_price > monitor.max_price:
                    continue
                if deal_score < (monitor.min_score or 6.0):
                    continue

                # Save deal to DB
                import json
                deal = Deal(
                    marktplaats_id=listing.marktplaats_id,
                    url=listing.url,
                    title=listing.title,
                    description=listing.description,
                    asking_price=listing.asking_price,
                    price_type=listing.price_type,
                    listing_date=listing.listing_date,
                    view_count=listing.view_count,
                    save_count=listing.save_count,
                    seller_name=listing.seller_name,
                    seller_years=listing.seller_years,
                    location=listing.location,
                    condition=listing.condition,
                    photos_json=json.dumps(listing.photo_urls),
                    product_type=specs.product_type,
                    model_year=specs.model_year,
                    screen_size=specs.screen_size,
                    cpu_type=specs.cpu_type,
                    cpu_speed=specs.cpu_speed,
                    cpu_cores=specs.cpu_cores,
                    ram_gb=specs.ram_gb,
                    ram_upgradeable=specs.ram_upgradeable,
                    storage_type=specs.storage_type,
                    storage_gb=specs.storage_gb,
                    gpu_model=specs.gpu_model,
                    gpu_vram_gb=specs.gpu_vram_gb,
                    max_macos=specs.max_macos,
                    has_keyboard=specs.has_keyboard,
                    has_mouse=specs.has_mouse,
                    has_box=specs.has_box,
                    has_warranty=specs.has_warranty,
                    battery_health=specs.battery_health,
                    charge_cycles=specs.charge_cycles,
                    serial_number=specs.serial_number,
                    deal_score=deal_score,
                    verdict=verdict,
                    lazy_seller_index=lazy_index,
                    fair_value_low=pricing.fair_value_low,
                    fair_value_high=pricing.fair_value_high,
                    buy_target=pricing.buy_target,
                    max_bid=pricing.max_bid,
                    estimated_profit_low=pricing.estimated_profit_low,
                    estimated_profit_high=pricing.estimated_profit_high,
                    travel_minutes=travel,
                    red_flags_json=json.dumps(red_flags),
                    state="evaluating",
                )
                db.add(deal)
                db.commit()

                deal_data = {
                    "title": listing.title,
                    "url": listing.url,
                    "location": listing.location,
                    "travel_minutes": travel,
                    "listing_date": listing.listing_date,
                    "asking_price": listing.asking_price,
                    "fair_value_low": pricing.fair_value_low,
                    "fair_value_high": pricing.fair_value_high,
                    "lazy_seller_index": lazy_index,
                    "buy_target": pricing.buy_target,
                    "estimated_profit_low": pricing.estimated_profit_low,
                    "estimated_profit_high": pricing.estimated_profit_high,
                    "deal_score": deal_score,
                    "verdict": verdict,
                    "red_flags": red_flags,
                }
                new_deals.append(deal_data)

                # Send Telegram alert
                await send_deal_alert(deal_data)

            except Exception as e:
                logger.error(f"Error processing listing {mp_id}: {e}")
                continue

        # Update last checked
        monitor.last_checked_at = datetime.now(timezone.utc).isoformat()
        db.commit()

    finally:
        db.close()

    return new_deals


async def check_all_monitors() -> list[dict]:
    """Check all enabled monitors."""
    db = SessionLocal()
    try:
        monitors = db.query(SearchMonitor).filter(SearchMonitor.enabled == True).all()
        monitor_ids = [m.id for m in monitors]
    finally:
        db.close()

    all_deals = []
    for mid in monitor_ids:
        deals = await check_single_monitor(mid)
        all_deals.extend(deals)
        await asyncio.sleep(2)  # Rate limit between monitors

    logger.info(f"Monitor check complete: {len(all_deals)} new deals found")
    return all_deals
