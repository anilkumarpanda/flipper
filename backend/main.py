"""FlipRadar — FastAPI application."""

import json
import os
import time
import uuid
import logging
from contextlib import asynccontextmanager

from dotenv import load_dotenv
load_dotenv()

from logging_config import setup_logging, request_id_var, deal_url_var
setup_logging()

from fastapi import FastAPI, Depends, HTTPException, Header, UploadFile, File, Form, Query, Request  # noqa: F401
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.responses import StreamingResponse
from sqlalchemy.orm import Session
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from database import init_db, get_db, SessionLocal, Deal, Message, SearchMonitor, PriceReference
from models import (
    AnalyzeRequest, DealUpdate, MessageRequest,
    MonitorCreate, MonitorUpdate, ExtractedSpecs, ListingData,
    FullReasoning,
)
from scraper import scrape_listing
from spec_extractor import extract_specs_from_listing, extract_specs_from_screenshot, extract_specs_from_photos
from pricing import calculate_fair_value
from analyzer import (
    calculate_deal_score, calculate_lazy_seller_index,
    detect_red_flags, determine_verdict, estimate_travel_minutes,
    analyze_listing_timing, analyze_seller_profile, detect_opportunity_signals,
    get_seasonal_context,
)
from checklist import generate_checklist
from monitor import check_all_monitors

logger = logging.getLogger(__name__)

API_KEY = os.getenv("API_KEY", "change-me-to-a-random-api-key")
MONITOR_INTERVAL = int(os.getenv("MONITOR_INTERVAL_MINUTES", "15"))

scheduler = AsyncIOScheduler()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    scheduler.add_job(check_all_monitors, "interval", minutes=MONITOR_INTERVAL, id="monitor_check")
    scheduler.start()
    logger.info(f"Monitor scheduler started (every {MONITOR_INTERVAL} min)")
    yield
    scheduler.shutdown()


app = FastAPI(title="FlipRadar", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def logging_middleware(request: Request, call_next):
    rid = str(uuid.uuid4())[:8]
    request_id_var.set(rid)
    start = time.perf_counter()
    logger.info(f">> {request.method} {request.url.path}")
    try:
        response = await call_next(request)
        elapsed = round((time.perf_counter() - start) * 1000)
        logger.info(f"<< {response.status_code} ({elapsed}ms)")
        return response
    except Exception as exc:
        elapsed = round((time.perf_counter() - start) * 1000)
        logger.error(f"<< ERROR ({elapsed}ms): {exc}")
        raise


# --- Auth dependency ---

async def verify_api_key(authorization: str = Header(default="")):
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization header")
    token = authorization.replace("Bearer ", "").strip()
    if token != API_KEY:
        raise HTTPException(status_code=403, detail="Invalid API key")


# --- Health ---

@app.get("/api/health")
async def health():
    return {"status": "ok", "version": "1.0.0"}


# --- Deals ---

@app.post("/api/deals/analyze", dependencies=[Depends(verify_api_key)])
async def analyze_deal(
    url: str = Form(...),
    additional_context: str = Form(None),
    images: list[UploadFile] = File(None),
    db: Session = Depends(get_db),
):
    """Submit a Marktplaats URL for full analysis. Returns SSE stream with step progress."""
    from models import PhotoAnalysis, FullAIEvaluation, FinalRecommendation
    from llm_evaluator import evaluate_deal as llm_evaluate

    # Read uploaded images eagerly (UploadFile can't be read inside async generator after request ends)
    user_images: list[tuple[str, bytes]] = []
    if images:
        for img in images:
            content = await img.read()
            if content:
                ct = img.content_type or "image/jpeg"
                user_images.append((ct, content))
        logger.info(f"User uploaded {len(user_images)} images")

    user_context = (additional_context or "").strip() or None

    async def pipeline():
        """Generator that yields SSE events for each pipeline step."""
        deal_url_var.set(url)
        pipeline_start = time.perf_counter()

        def step_event(step: int, total: int, label: str):
            return f"event: step\ndata: {json.dumps({'step': step, 'total': total, 'label': label})}\n\n"

        # Step 1: Scrape
        yield step_event(1, 10, "Scraping listing")
        try:
            listing = await scrape_listing(url)
        except Exception as e:
            yield f"event: error\ndata: {json.dumps({'detail': f'Failed to scrape listing: {e}'})}\n\n"
            return

        # Step 2: Extract specs from text
        yield step_event(2, 10, "Extracting specs")
        specs = extract_specs_from_listing(listing)

        # Step 3: Analyze photos with AI vision
        yield step_event(3, 10, "Analyzing photos with AI")
        photo_analysis = PhotoAnalysis()
        all_photo_urls = listing.photo_urls or []
        if all_photo_urls or user_images:
            try:
                photo_analysis = await extract_specs_from_photos(
                    all_photo_urls, extra_images=user_images,
                )
                if photo_analysis.specs_extracted:
                    specs_dict = specs.model_dump()
                    for key, value in photo_analysis.specs_extracted.items():
                        if key in specs_dict and specs_dict[key] is None and value is not None:
                            setattr(specs, key, value)
            except Exception as e:
                logger.error(f"Photo analysis failed: {e}")

        # Step 4: Calculate fair value
        yield step_event(4, 10, "Calculating fair value")
        pricing, pricing_reasoning = calculate_fair_value(specs, listing, with_reasoning=True)

        # Step 5: Lazy seller index + timing + seller profile
        yield step_event(5, 10, "Analyzing seller & timing signals")
        timing_analysis = analyze_listing_timing(listing)
        seller_profile = analyze_seller_profile(listing)
        lazy_index, lazy_reasoning = calculate_lazy_seller_index(
            listing, with_reasoning=True, seller_profile=seller_profile,
        )

        # Step 6: Red flags
        yield step_event(6, 10, "Detecting red flags")
        red_flags, red_flag_reasoning = detect_red_flags(specs, listing, with_reasoning=True)
        if photo_analysis.defects_detected:
            for defect in photo_analysis.defects_detected:
                flag = f"photo_defect: {defect}"
                red_flags.append(flag)
                red_flag_reasoning.checks_performed.append({
                    "check": f"Photo defect: {defect}",
                    "triggered": True,
                    "detail": "Detected by AI vision analysis of listing photos",
                })

        # Step 7: Deal score
        yield step_event(7, 10, "Calculating deal score")
        deal_score, score_reasoning = calculate_deal_score(
            specs, listing, pricing,
            timing=timing_analysis, seller_profile=seller_profile,
            with_reasoning=True,
        )

        # Step 8: Verdict
        yield step_event(8, 10, "Determining verdict")
        verdict, verdict_reasoning = determine_verdict(
            deal_score, pricing.estimated_profit_low,
            pricing.estimated_profit_high, red_flags, specs,
            listing=listing, pricing=pricing, timing=timing_analysis,
            velocity_score=score_reasoning.velocity_score,
            with_reasoning=True,
        )

        # Step 9: Travel time
        yield step_event(9, 10, "Estimating travel time")
        travel = estimate_travel_minutes(listing.location)

        # Step 10: AI evaluation
        yield step_event(10, 10, "Running AI evaluation (GPT-5.4, Gemini 3.1, Claude 4.5)")
        opportunity_signals = detect_opportunity_signals(
            listing, specs, timing_analysis, seller_profile, lazy_index,
        )
        rule_based_analysis = {
            "deal_score": deal_score, "verdict": verdict,
            "lazy_seller_index": lazy_index, "red_flags": red_flags,
            "fair_value_low": pricing.fair_value_low, "fair_value_high": pricing.fair_value_high,
            "buy_target": pricing.buy_target, "max_bid": pricing.max_bid,
            "opportunity_signals": opportunity_signals,
            "timing_analysis": {
                "days_old": timing_analysis.days_old,
                "views": timing_analysis.view_count,
                "label": timing_analysis.timing_label,
                "detail": timing_analysis.detail,
            },
            "seller_profile": {
                "name": seller_profile["name"],
                "years": seller_profile["years"],
                "likely_female": seller_profile["likely_female"],
                "detail": seller_profile["detail"],
            },
            "travel_minutes": travel,
            "seasonal": get_seasonal_context(),
        }
        try:
            ai_evaluation = await llm_evaluate(
                listing_data=listing.model_dump(), specs_data=specs.model_dump(),
                pricing_data=pricing.model_dump(), rule_based=None,
                photo_urls=listing.photo_urls,
                uploaded_images=user_images or None,
                user_context=user_context,
            )
        except Exception as e:
            logger.error(f"AI evaluation failed: {e}")
            ai_evaluation = FullAIEvaluation(
                final_recommendation=FinalRecommendation(
                    decision="YES" if verdict in ("YES", "GO") else "NO",
                    buying_price_low=pricing.buy_target if verdict in ("YES", "GO") else None,
                    buying_price_high=pricing.max_bid if verdict in ("YES", "GO") else None,
                    reason=f"AI evaluation failed ({e}). Falling back to rule-based verdict: {verdict}.",
                )
            )

        # Assemble reasoning
        reasoning = FullReasoning(
            pricing=pricing_reasoning, score=score_reasoning,
            verdict=verdict_reasoning, lazy_seller=lazy_reasoning,
            red_flags=red_flag_reasoning, timing=timing_analysis,
            photo_analysis=photo_analysis if photo_analysis.photos_analyzed > 0 else None,
        )

        total_ms = round((time.perf_counter() - pipeline_start) * 1000)
        logger.info(f"Pipeline complete ({total_ms}ms): score={deal_score}, verdict={verdict}, "
                    f"final={ai_evaluation.final_recommendation.decision}")

        # Save to DB
        existing = db.query(Deal).filter(Deal.marktplaats_id == listing.marktplaats_id).first()
        deal = existing if existing else Deal(marktplaats_id=listing.marktplaats_id, url=listing.url)
        if not existing:
            db.add(deal)

        deal.url = listing.url
        deal.title = listing.title
        deal.description = listing.description
        deal.asking_price = listing.asking_price
        deal.price_type = listing.price_type
        deal.listing_date = listing.listing_date
        deal.view_count = listing.view_count
        deal.save_count = listing.save_count
        deal.seller_name = listing.seller_name
        deal.seller_years = listing.seller_years
        deal.location = listing.location
        deal.condition = listing.condition
        deal.photos_json = json.dumps(listing.photo_urls)
        deal.product_type = specs.product_type
        deal.model_year = specs.model_year
        deal.screen_size = specs.screen_size
        deal.cpu_type = specs.cpu_type
        deal.cpu_speed = specs.cpu_speed
        deal.cpu_cores = specs.cpu_cores
        deal.ram_gb = specs.ram_gb
        deal.ram_upgradeable = specs.ram_upgradeable
        deal.storage_type = specs.storage_type
        deal.storage_gb = specs.storage_gb
        deal.gpu_model = specs.gpu_model
        deal.gpu_vram_gb = specs.gpu_vram_gb
        deal.max_macos = specs.max_macos
        deal.has_keyboard = specs.has_keyboard
        deal.has_mouse = specs.has_mouse
        deal.has_box = specs.has_box
        deal.has_warranty = specs.has_warranty
        deal.battery_health = specs.battery_health
        deal.charge_cycles = specs.charge_cycles
        deal.serial_number = specs.serial_number
        deal.deal_score = deal_score
        deal.verdict = verdict
        deal.lazy_seller_index = lazy_index
        deal.fair_value_low = pricing.fair_value_low
        deal.fair_value_high = pricing.fair_value_high
        deal.buy_target = pricing.buy_target
        deal.max_bid = pricing.max_bid
        deal.estimated_profit_low = pricing.estimated_profit_low
        deal.estimated_profit_high = pricing.estimated_profit_high
        deal.travel_minutes = travel
        deal.red_flags_json = json.dumps(red_flags)
        deal.additional_context = user_context
        deal.ai_evaluation_json = json.dumps(ai_evaluation.model_dump())

        db.commit()
        db.refresh(deal)

        # Generate pre-purchase checklist
        checklist = generate_checklist(specs, listing)

        result = {
            "id": deal.id,
            "marktplaats_id": deal.marktplaats_id,
            "url": deal.url,
            "title": deal.title,
            "listing": listing.model_dump(),
            "specs": specs.model_dump(),
            "pricing": pricing.model_dump(),
            "analysis": {
                "deal_score": deal_score,
                "verdict": verdict,
                "lazy_seller_index": lazy_index,
                "red_flags": red_flags,
                "opportunity_signals": opportunity_signals,
                "travel_minutes": travel,
                "timing": timing_analysis.model_dump(),
                "seller_profile": seller_profile,
                "seasonal": get_seasonal_context(),
            },
            "reasoning": reasoning.model_dump(),
            "ai_evaluation": ai_evaluation.model_dump(),
            "final_recommendation": ai_evaluation.final_recommendation.model_dump(),
            "checklist": checklist,
        }
        yield f"event: result\ndata: {json.dumps(result)}\n\n"

    return StreamingResponse(pipeline(), media_type="text/event-stream")


@app.get("/api/deals", dependencies=[Depends(verify_api_key)])
async def list_deals(
    state: str | None = None,
    verdict: str | None = None,
    db: Session = Depends(get_db),
):
    """List all deals, optionally filtered."""
    query = db.query(Deal).order_by(Deal.created_at.desc())
    if state:
        query = query.filter(Deal.state == state)
    if verdict:
        query = query.filter(Deal.verdict == verdict)

    deals = query.all()
    return [_deal_to_dict(d) for d in deals]


@app.get("/api/deals/{deal_id}", dependencies=[Depends(verify_api_key)])
async def get_deal(deal_id: int, db: Session = Depends(get_db)):
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")
    result = _deal_to_dict(deal)
    result["messages"] = [
        {"id": m.id, "direction": m.direction, "content": m.content,
         "language": m.language, "created_at": m.created_at}
        for m in deal.messages
    ]
    return result


@app.patch("/api/deals/{deal_id}", dependencies=[Depends(verify_api_key)])
async def update_deal(deal_id: int, update: DealUpdate, db: Session = Depends(get_db)):
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    update_data = update.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(deal, key, value)

    if "state" in update_data:
        from datetime import datetime, timezone
        deal.state_changed_at = datetime.now(timezone.utc).isoformat()

    # Auto-calculate actual profit when sold
    if deal.sell_price and deal.buy_price:
        deal.actual_profit = deal.sell_price - deal.buy_price

    deal.updated_at = __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()
    db.commit()
    db.refresh(deal)
    return _deal_to_dict(deal)


@app.delete("/api/deals/{deal_id}", dependencies=[Depends(verify_api_key)])
async def delete_deal(deal_id: int, db: Session = Depends(get_db)):
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")
    db.delete(deal)
    db.commit()
    return {"deleted": True}


@app.post("/api/deals/{deal_id}/screenshot", dependencies=[Depends(verify_api_key)])
async def upload_screenshot(deal_id: int, file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Upload About This Mac screenshot for OCR spec extraction."""
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    image_bytes = await file.read()
    specs = await extract_specs_from_screenshot(image_bytes)

    # Update deal with extracted specs (only overwrite non-None values)
    specs_data = specs.model_dump(exclude_none=True)
    for key, value in specs_data.items():
        setattr(deal, key, value)

    # Re-run pricing and analysis with updated specs
    listing = ListingData(
        marktplaats_id=deal.marktplaats_id,
        url=deal.url,
        title=deal.title or "",
        description=deal.description or "",
        asking_price=deal.asking_price,
        price_type=deal.price_type or "fixed",
        view_count=deal.view_count or 0,
        save_count=deal.save_count or 0,
        seller_name=deal.seller_name or "",
        seller_years=deal.seller_years or 0,
        location=deal.location or "",
        condition=deal.condition or "",
    )
    merged_specs = ExtractedSpecs(**{col.name: getattr(deal, col.name) for col in Deal.__table__.columns if hasattr(specs, col.name) and col.name in ExtractedSpecs.model_fields})

    pricing = calculate_fair_value(merged_specs, listing)
    red_flags = detect_red_flags(merged_specs, listing)
    deal_score = calculate_deal_score(merged_specs, listing, pricing)
    verdict = determine_verdict(deal_score, pricing.estimated_profit_low, pricing.estimated_profit_high, red_flags, merged_specs)

    deal.deal_score = deal_score
    deal.verdict = verdict
    deal.fair_value_low = pricing.fair_value_low
    deal.fair_value_high = pricing.fair_value_high
    deal.buy_target = pricing.buy_target
    deal.max_bid = pricing.max_bid
    deal.estimated_profit_low = pricing.estimated_profit_low
    deal.estimated_profit_high = pricing.estimated_profit_high
    deal.red_flags_json = json.dumps(red_flags)

    db.commit()
    db.refresh(deal)

    return {
        "specs_extracted": specs.model_dump(exclude_none=True),
        "updated_analysis": {
            "deal_score": deal_score,
            "verdict": verdict,
            "fair_value_low": pricing.fair_value_low,
            "fair_value_high": pricing.fair_value_high,
        },
    }


@app.post("/api/deals/{deal_id}/re-evaluate", dependencies=[Depends(verify_api_key)])
async def re_evaluate_deal(
    deal_id: int,
    user_overrides: str = Form(...),
    images: list[UploadFile] = File(None),
    db: Session = Depends(get_db),
):
    """Re-evaluate a deal with user corrections treated as confirmed facts. Returns SSE stream."""
    from models import FullAIEvaluation, FinalRecommendation
    from llm_evaluator import evaluate_deal as llm_evaluate

    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    # Read uploaded images eagerly (before request ends)
    user_images: list[tuple[str, bytes]] = []
    if images:
        for img in images:
            content = await img.read()
            if content:
                ct = img.content_type or "image/jpeg"
                user_images.append((ct, content))

    # Extract all deal data eagerly (session closes after handler returns)
    deal_snapshot = {
        "id": deal.id,
        "listing_data": {
            "title": deal.title, "description": deal.description,
            "asking_price": deal.asking_price, "price_type": deal.price_type,
            "listing_date": deal.listing_date, "view_count": deal.view_count,
            "save_count": deal.save_count, "seller_name": deal.seller_name,
            "seller_years": deal.seller_years, "location": deal.location,
            "condition": deal.condition,
        },
        "specs_data": {
            "product_type": deal.product_type, "model_year": deal.model_year,
            "screen_size": deal.screen_size, "cpu_type": deal.cpu_type,
            "cpu_speed": deal.cpu_speed, "cpu_cores": deal.cpu_cores,
            "ram_gb": deal.ram_gb, "storage_type": deal.storage_type,
            "storage_gb": deal.storage_gb, "gpu_model": deal.gpu_model,
            "gpu_vram_gb": deal.gpu_vram_gb, "max_macos": deal.max_macos,
        },
        "pricing_data": {
            "fair_value_low": deal.fair_value_low, "fair_value_high": deal.fair_value_high,
            "buy_target": deal.buy_target, "max_bid": deal.max_bid,
            "estimated_profit_low": deal.estimated_profit_low,
            "estimated_profit_high": deal.estimated_profit_high,
        },
        "rule_based": {
            "deal_score": deal.deal_score, "verdict": deal.verdict,
            "lazy_seller_index": deal.lazy_seller_index,
            "red_flags": json.loads(deal.red_flags_json) if deal.red_flags_json else [],
        },
        "photo_urls": json.loads(deal.photos_json) if deal.photos_json else [],
        "additional_context": deal.additional_context,
    }

    async def pipeline():
        yield f"event: step\ndata: {json.dumps({'step': 1, 'total': 2, 'label': 'Re-evaluating with your corrections'})}\n\n"

        try:
            ai_evaluation = await llm_evaluate(
                listing_data=deal_snapshot["listing_data"],
                specs_data=deal_snapshot["specs_data"],
                pricing_data=deal_snapshot["pricing_data"],
                rule_based=None,
                photo_urls=deal_snapshot["photo_urls"],
                uploaded_images=user_images or None,
                user_context=deal_snapshot["additional_context"],
                user_overrides=user_overrides,
            )
        except Exception as e:
            logger.error(f"Re-evaluation failed: {e}")
            ai_evaluation = FullAIEvaluation(
                final_recommendation=FinalRecommendation(
                    decision="NO",
                    reason=f"Re-evaluation failed ({e}). Previous verdict stands.",
                )
            )

        yield f"event: step\ndata: {json.dumps({'step': 2, 'total': 2, 'label': 'Finalizing'})}\n\n"

        # Save with a fresh session (original session is closed during streaming)
        save_db = SessionLocal()
        try:
            d = save_db.query(Deal).filter(Deal.id == deal_snapshot["id"]).first()
            if d:
                d.user_overrides = user_overrides
                d.ai_evaluation_json = json.dumps(ai_evaluation.model_dump())
                d.updated_at = __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()
                save_db.commit()
        finally:
            save_db.close()

        result = {
            "id": deal_snapshot["id"],
            "ai_evaluation": ai_evaluation.model_dump(),
            "final_recommendation": ai_evaluation.final_recommendation.model_dump(),
            "user_overrides": user_overrides,
        }
        yield f"event: result\ndata: {json.dumps(result)}\n\n"

    return StreamingResponse(pipeline(), media_type="text/event-stream")


@app.post("/api/deals/{deal_id}/message", dependencies=[Depends(verify_api_key)])
async def generate_deal_message(deal_id: int, req: MessageRequest, db: Session = Depends(get_db)):
    """Generate a bid/negotiation message for a deal."""
    deal = db.query(Deal).filter(Deal.id == deal_id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    from message_generator import generate_message

    specs = ExtractedSpecs(
        product_type=deal.product_type,
        model_year=deal.model_year,
        screen_size=deal.screen_size,
        cpu_type=deal.cpu_type,
        ram_gb=deal.ram_gb,
        storage_type=deal.storage_type,
        storage_gb=deal.storage_gb,
        max_macos=deal.max_macos,
        has_keyboard=deal.has_keyboard,
        has_mouse=deal.has_mouse,
    )

    bid = req.bid_amount or deal.buy_target or 0
    message = generate_message(
        template_name=req.template,
        language=req.language,
        seller_name=deal.seller_name or "verkoper",
        bid_amount=bid,
        specs=specs,
        asking_price=deal.asking_price,
    )

    # Save message to history
    msg = Message(
        deal_id=deal.id,
        direction="sent",
        content=message,
        language=req.language,
    )
    db.add(msg)
    db.commit()

    return {"message": message, "template": req.template, "language": req.language}


# --- Monitors ---

@app.get("/api/monitors", dependencies=[Depends(verify_api_key)])
async def list_monitors(db: Session = Depends(get_db)):
    monitors = db.query(SearchMonitor).order_by(SearchMonitor.created_at.desc()).all()
    return [
        {
            "id": m.id, "name": m.name, "query": m.query,
            "max_price": m.max_price, "min_score": m.min_score,
            "enabled": m.enabled, "last_checked_at": m.last_checked_at,
            "created_at": m.created_at,
        }
        for m in monitors
    ]


@app.post("/api/monitors", dependencies=[Depends(verify_api_key)])
async def create_monitor(req: MonitorCreate, db: Session = Depends(get_db)):
    monitor = SearchMonitor(
        name=req.name, query=req.query,
        max_price=req.max_price, min_score=req.min_score,
    )
    db.add(monitor)
    db.commit()
    db.refresh(monitor)
    return {"id": monitor.id, "name": monitor.name, "query": monitor.query}


@app.patch("/api/monitors/{monitor_id}", dependencies=[Depends(verify_api_key)])
async def update_monitor(monitor_id: int, update: MonitorUpdate, db: Session = Depends(get_db)):
    monitor = db.query(SearchMonitor).filter(SearchMonitor.id == monitor_id).first()
    if not monitor:
        raise HTTPException(status_code=404, detail="Monitor not found")
    for key, value in update.model_dump(exclude_unset=True).items():
        setattr(monitor, key, value)
    db.commit()
    db.refresh(monitor)
    return {"id": monitor.id, "name": monitor.name, "enabled": monitor.enabled}


@app.delete("/api/monitors/{monitor_id}", dependencies=[Depends(verify_api_key)])
async def delete_monitor(monitor_id: int, db: Session = Depends(get_db)):
    monitor = db.query(SearchMonitor).filter(SearchMonitor.id == monitor_id).first()
    if not monitor:
        raise HTTPException(status_code=404, detail="Monitor not found")
    db.delete(monitor)
    db.commit()
    return {"deleted": True}


@app.post("/api/monitors/check-now", dependencies=[Depends(verify_api_key)])
async def check_monitors_now():
    """Force immediate check of all monitors."""
    deals = await check_all_monitors()
    return {"checked": True, "new_deals": len(deals), "deals": deals}


# --- Stats ---

@app.get("/api/stats", dependencies=[Depends(verify_api_key)])
async def get_stats(db: Session = Depends(get_db)):
    deals = db.query(Deal).all()
    sold = [d for d in deals if d.state == "sold" and d.actual_profit is not None]
    bought = [d for d in deals if d.state in ("bought", "listed", "sold")]

    total_profit = sum(d.actual_profit for d in sold)
    avg_margin = (total_profit / len(sold)) if sold else 0
    total_evaluated = len(deals)
    total_bought = len(bought)
    total_sold = len(sold)
    conversion_rate = (total_bought / total_evaluated * 100) if total_evaluated else 0

    return {
        "total_profit": round(total_profit),
        "avg_margin": round(avg_margin),
        "total_evaluated": total_evaluated,
        "total_bought": total_bought,
        "total_sold": total_sold,
        "conversion_rate": round(conversion_rate, 1),
        "pipeline": {
            "evaluating": len([d for d in deals if d.state == "evaluating"]),
            "bid_sent": len([d for d in deals if d.state == "bid_sent"]),
            "negotiating": len([d for d in deals if d.state == "negotiating"]),
            "bought": len([d for d in deals if d.state == "bought"]),
            "listed": len([d for d in deals if d.state == "listed"]),
            "sold": total_sold,
            "passed": len([d for d in deals if d.state == "passed"]),
            "lost": len([d for d in deals if d.state == "lost"]),
        },
    }


@app.get("/api/stats/monthly", dependencies=[Depends(verify_api_key)])
async def get_monthly_stats(db: Session = Depends(get_db)):
    sold = db.query(Deal).filter(Deal.state == "sold", Deal.actual_profit.isnot(None)).all()
    monthly = {}
    for d in sold:
        month = (d.sold_at or d.updated_at or "")[:7]  # YYYY-MM
        if month:
            if month not in monthly:
                monthly[month] = {"revenue": 0, "cost": 0, "profit": 0, "count": 0}
            monthly[month]["revenue"] += d.sell_price or 0
            monthly[month]["cost"] += d.buy_price or 0
            monthly[month]["profit"] += d.actual_profit or 0
            monthly[month]["count"] += 1

    return {"monthly": dict(sorted(monthly.items()))}


# --- Pricing ---

@app.get("/api/pricing/estimate", dependencies=[Depends(verify_api_key)])
async def pricing_estimate(
    product_type: str = Query(...),
    model_year: int = Query(...),
    screen_size: float | None = None,
    cpu_type: str | None = None,
    ram_gb: int | None = None,
    storage_type: str | None = None,
    storage_gb: int | None = None,
):
    """Manual spec-to-price estimate."""
    specs = ExtractedSpecs(
        product_type=product_type, model_year=model_year,
        screen_size=screen_size, cpu_type=cpu_type, ram_gb=ram_gb,
        storage_type=storage_type, storage_gb=storage_gb,
    )
    dummy_listing = ListingData(
        marktplaats_id="manual", url="", title="Manual estimate",
        description="",
    )
    pricing = calculate_fair_value(specs, dummy_listing)
    return pricing.model_dump()


# --- Helpers ---

def _deal_to_dict(deal: Deal) -> dict:
    return {
        "id": deal.id,
        "marktplaats_id": deal.marktplaats_id,
        "url": deal.url,
        "title": deal.title,
        "asking_price": deal.asking_price,
        "price_type": deal.price_type,
        "listing_date": deal.listing_date,
        "view_count": deal.view_count,
        "save_count": deal.save_count,
        "seller_name": deal.seller_name,
        "seller_years": deal.seller_years,
        "location": deal.location,
        "condition": deal.condition,
        "product_type": deal.product_type,
        "model_year": deal.model_year,
        "screen_size": deal.screen_size,
        "cpu_type": deal.cpu_type,
        "cpu_speed": deal.cpu_speed,
        "ram_gb": deal.ram_gb,
        "storage_type": deal.storage_type,
        "storage_gb": deal.storage_gb,
        "gpu_model": deal.gpu_model,
        "max_macos": deal.max_macos,
        "has_keyboard": deal.has_keyboard,
        "has_mouse": deal.has_mouse,
        "has_box": deal.has_box,
        "deal_score": deal.deal_score,
        "verdict": deal.verdict,
        "lazy_seller_index": deal.lazy_seller_index,
        "fair_value_low": deal.fair_value_low,
        "fair_value_high": deal.fair_value_high,
        "buy_target": deal.buy_target,
        "max_bid": deal.max_bid,
        "estimated_profit_low": deal.estimated_profit_low,
        "estimated_profit_high": deal.estimated_profit_high,
        "travel_minutes": deal.travel_minutes,
        "red_flags": json.loads(deal.red_flags_json) if deal.red_flags_json else [],
        "state": deal.state,
        "bid_amount": deal.bid_amount,
        "buy_price": deal.buy_price,
        "sell_price": deal.sell_price,
        "actual_profit": deal.actual_profit,
        "notes": deal.notes,
        "created_at": deal.created_at,
        "updated_at": deal.updated_at,
        "photos": json.loads(deal.photos_json) if deal.photos_json else [],
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
