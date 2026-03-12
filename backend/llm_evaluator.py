"""Multi-model AI evaluation system for FlipRadar.

Queries OpenAI, Gemini, and Anthropic in parallel, aggregates results,
then runs a challenger agent to review findings.
"""

import asyncio
import base64
import json
import logging
import os
import re
import time

import httpx

from models import (
    ModelEvaluation, AggregatedEvaluation, ChallengerResponse,
    FullAIEvaluation, FinalRecommendation,
)

logger = logging.getLogger(__name__)

# Default values for failed model responses
_DEFAULTS = dict(
    fair_value_low=0, fair_value_high=0, buy_target=0,
    estimated_profit_low=0, estimated_profit_high=0,
    confidence=0, verdict="", red_flags=[], reasoning="",
    strengths=[], risks=[],
    listing_timing=None, estimated_flip_days=None,
    seller_motivation_score=None,
)


def _build_evaluation_prompt(
    listing_data: dict, specs_data: dict, pricing_data: dict,
    rule_based: dict | None = None,
    user_context: str | None = None,
    user_overrides: str | None = None,
) -> str:
    """Build the structured evaluation prompt sent to all models."""
    ask = listing_data.get("asking_price")
    ask_str = f"EUR {ask}" if ask else "Bidding (no fixed price)"

    # Rule-based analysis disabled — AI-only evaluation
    rb_section = ""
    domain_section = ""

    return f"""You are an expert Apple hardware resale analyst evaluating a Marktplaats listing for a small-scale flipper based in Weesp, Netherlands.

CONTEXT:
- The flipper (operating as "Alex") buys underpriced Apple Macs on Marktplaats and resells at fair market value.
- Target margin: >=30% return on buy price. Minimum acceptable: EUR100 or 25% of buy price.
- Ideal flip cycle: 1-2 weeks. Capital lock-up > 3 weeks is a penalty.
- Home base: Weesp (gemeente Amsterdam).
- NEVER recommend buying above EUR800. Pro reseller territory.

## Critical Domain Knowledge (MUST apply these rules)

1. FUSION DRIVE ASSUMPTION: Any pre-2020 iMac without explicit "SSD" mention almost certainly has a Fusion Drive.
   Fusion Drives are slow, failure-prone, and significantly reduce resale value (-EUR75).
   IMPORTANT: If the listing or extracted specs explicitly state "SSD", trust that — do NOT override it with a Fusion Drive assumption.

2. macOS CLIFF: Machines stuck on Monterey or older are approaching end-of-life for app compatibility.
   Sonoma support is already declining. Only Sequoia-capable Macs hold strong resale value.

3. OPENCORE LIABILITY: Macs running macOS above their official support (via OpenCore/OCLP) have zero resale premium.
   Most buyers cannot troubleshoot OCLP issues. This is a HARD PASS.

4. M1 OVERSATURATION: The M1 MacBook Air/Pro market is flooded. Margins are thin (typically EUR50-80).
   Only buy M1 devices at steep discounts (< EUR400 for Air, < EUR500 for Pro).

5. BUY PRICE CAP: Never recommend buying above EUR800. Capital lock-up on expensive Macs
   ties up cash that could fund 2-3 cheaper flips with better ROI.

6. KNOWN HARDWARE FAILURES: iMac 2017 27" GPU failures, MacBook 2016-2019 butterfly keyboard,
   MacBook Pro 2016 flexgate. These require risk discounts or hard pass.

## Current Apple Mac Product Reference (March 2026)
ALL of these are REAL, CONFIRMED products. Do NOT flag any of them as non-existent.

MacBook Air 13": M1 (2020) / M2 (2022) / M3 (2024) / M4 (March 2025, 16GB base) / M5 (March 2026)
MacBook Air 15": M2 (2023) / M3 (2024) / M4 (March 2025, 16GB base) / M5 (March 2026)
MacBook Pro 14"/16": M3/M3 Pro/Max (2023) / M4/M4 Pro/Max (late 2024) / M5 Pro/M5 Max (March 2026)
iMac 24": M1 (2021) / M3 (2023) / M4 (late 2024) / Intel 27" (2017-2020, discontinued)
Mac Mini: M2/M2 Pro (2023) / M4/M4 Pro (late 2024)
Mac Studio: M2 Max/Ultra (2023) / M4 Max (2025)
Mac Pro: M2 Ultra (2023)

IMPORTANT: The MacBook Air 15-inch exists in M2, M3, M4, and M5 variants. The M4 MacBook Air 15" was released March 2025. Do NOT claim it doesn't exist.

## Listing Data
Title: {listing_data.get('title', 'Unknown')}
Description: {(listing_data.get('description') or '')[:1500]}
Asking Price: {ask_str}
Price Type: {listing_data.get('price_type', 'unknown')}
Location: {listing_data.get('location', 'Unknown')}
Condition: {listing_data.get('condition', 'Unknown')}
Seller: {listing_data.get('seller_name', 'Unknown')} ({listing_data.get('seller_years', 0)} years on platform)
Views: {listing_data.get('view_count', 0)} | Saves: {listing_data.get('save_count', 0)}

## Extracted Specs
Product Type: {specs_data.get('product_type', 'Unknown')}
Model Year: {specs_data.get('model_year', 'Unknown')}
Screen Size: {specs_data.get('screen_size', 'Unknown')}
CPU: {specs_data.get('cpu_type', 'Unknown')} {specs_data.get('cpu_speed') or ''}
RAM: {specs_data.get('ram_gb', 'Unknown')} GB
Storage: {specs_data.get('storage_gb', 'Unknown')} GB {specs_data.get('storage_type') or ''}
Max macOS: {specs_data.get('max_macos', 'Unknown')}
GPU: {specs_data.get('gpu_model') or 'Integrated'}

## Algorithmic Pricing
Fair Value Range: EUR {pricing_data.get('fair_value_low', 0)} - EUR {pricing_data.get('fair_value_high', 0)}
Buy Target: EUR {pricing_data.get('buy_target', 0)}
Max Bid: EUR {pricing_data.get('max_bid', 0)}
{f"""
## User-Provided Context
The buyer has provided these additional observations:
{user_context}

Factor this into your evaluation — the user may have information not visible in the listing.
""" if user_context else ""}{f"""
## USER CORRECTIONS (TREAT AS CONFIRMED FACTS)
The buyer has personally verified the following. These are NOT suggestions — treat them as ground truth.
Do NOT contradict or question these points. Override any conflicting assumptions or AI observations.

{user_overrides}
""" if user_overrides else ""}{rb_section}{domain_section}
## Evaluation Criteria (priority order)
1. MARGIN — Enough spread between buy target and realistic sell price? Min EUR100 or 25%.
2. VELOCITY — How quickly can this sell? Broad buyer pool = good. Niche (iMac Pro, Xeon) = bad.
3. RISK — Hardware age, macOS cliff, auction uncertainty, cosmetic issues, missing info.
4. SELLER SIGNALS — Lazy seller index, listing age, view-to-save ratio, bid format, description quality.

LISTING TIMING RULES:
- 0-2 days, <50 views: "EARLY_OPPORTUNITY" — grab before competition. Strong offer via direct message.
- 3-13 days: "NEUTRAL" — standard evaluation.
- 14+ days: "STALE" — seller desperate. Bid 10-15% lower than normal.
- 30+ days: "DEEP_STALE" — very aggressive offers may work, but check why it hasn't sold.

BIDDING FORMAT RULES:
- "Bieden" + 0 bids: HIGH OPPORTUNITY — no competition, message with concrete offer.
- "Bieden" + existing bids: Check if current bid still allows profitable entry.
- Fixed price: Standard negotiation, 10-20% below asking is typical.

If photos are included, examine them for condition, accessories, and anything the text doesn't mention.

Respond with ONLY valid JSON (no markdown, no explanation outside JSON):
{{
  "fair_value_low": <EUR number>,
  "fair_value_high": <EUR number>,
  "buy_target": <EUR number>,
  "estimated_profit_low": <EUR number>,
  "estimated_profit_high": <EUR number>,
  "confidence": <0.0 to 1.0>,
  "verdict": "YES" or "MAYBE" or "NO",
  "red_flags": ["list of concerns"],
  "reasoning": "2-3 sentence explanation",
  "strengths": ["list of deal strengths"],
  "risks": ["list of deal risks"],
  "listing_timing": "EARLY_OPPORTUNITY" or "NEUTRAL" or "STALE" or "DEEP_STALE",
  "estimated_flip_days": <integer>,
  "seller_motivation_score": <1-10>
}}"""


def _build_challenger_prompt(
    aggregated: dict, listing_data: dict,
    rule_based: dict | None = None,
    specs_data: dict | None = None,
    user_overrides: str | None = None,
) -> str:
    """Build the challenger agent prompt."""
    evals = aggregated.get("model_evaluations", [])
    eval_summary = []
    for e in evals:
        if e.get("success"):
            eval_summary.append(
                f"- {e['model_name']}: verdict={e['verdict']}, fair={e['fair_value_low']}-{e['fair_value_high']}, "
                f"confidence={e['confidence']}, flags={e['red_flags']}"
            )
    eval_text = "\n".join(eval_summary) if eval_summary else "No successful evaluations."

    # Rule-based analysis disabled — AI-only evaluation
    rb_section = ""
    domain_section = ""

    return f"""You are a skeptical deal analyst reviewing the outputs of three AI models that evaluated a Marktplaats Apple Mac listing. Your job is to find flaws, overconfidence, and missed risks.

NOTE: All Apple Silicon Macs (M1 through M5) are real products. M4 MacBook Air (13" AND 15"), M4 iMac, M4 Mac Mini were released 2024-2025. M5 MacBook Air and M5 Pro/Max MacBook Pro were released March 2026. The MacBook Air 15-inch exists in M2, M3, M4, and M5 variants — do NOT claim any of these don't exist.

## Listing
Title: {listing_data.get('title', 'Unknown')}
Description: {(listing_data.get('description') or '')[:1500]}
Asking Price: EUR {listing_data.get('asking_price', 'Bidding')}
Seller: {listing_data.get('seller_name', 'Unknown')} ({listing_data.get('seller_years', 0)} years)
{f"""
## Extracted Specs
Product Type: {specs_data.get('product_type', 'Unknown')}
Model Year: {specs_data.get('model_year', 'Unknown')}
Screen Size: {specs_data.get('screen_size', 'Unknown')}
CPU: {specs_data.get('cpu_type', 'Unknown')} {specs_data.get('cpu_speed') or ''}
RAM: {specs_data.get('ram_gb', 'Unknown')} GB
Storage: {specs_data.get('storage_gb', 'Unknown')} GB {specs_data.get('storage_type') or ''}
Max macOS: {specs_data.get('max_macos', 'Unknown')}
GPU: {specs_data.get('gpu_model') or 'Integrated'}
""" if specs_data else ""}
{f"""## USER CORRECTIONS (TREAT AS CONFIRMED FACTS)
The buyer has personally verified the following. These override any conflicting AI observations or photo analysis.
Do NOT challenge or contradict these points — they are ground truth.

{user_overrides}
""" if user_overrides else ""}{rb_section}{domain_section}
## AI Model Evaluations
{eval_text}

## AI Consensus
Fair Value: EUR {aggregated.get('consensus_fair_value_low', 0)} - EUR {aggregated.get('consensus_fair_value_high', 0)}
Buy Target: EUR {aggregated.get('consensus_buy_target', 0)}
Verdict: {aggregated.get('consensus_verdict', 'Unknown')}
Agreement: {aggregated.get('agreement_level', 'Unknown')}

## Review Framework (score each category 1-10)

### 1. Factual Accuracy
- Are the extracted specs correct? Cross-check against the listing description above.
- Does the model year match the specs?
- Pre-2020 iMac without "SSD" mention → almost certainly Fusion Drive. But if the listing description explicitly says "SSD", trust that.
- If the description mentions "Fusion Drive" but specs say "ssd", the description is more reliable — flag the discrepancy.

### 2. Confidence Calibration
- Is confidence > 0.8 despite missing specs or "Bieden" format?
- "Bieden" with no asking price is inherently uncertain — flag high confidence.

### 3. Pricing Sanity
- Does fair value match current Dutch Marktplaats resale prices (not retail)?
- Is the buy target achievable? Would estimated profit survive a 10% pricing error?
- Any buy target > EUR800 should be flagged (pro reseller territory).

### 4. Missed Risks
- Hardware failure patterns? (iMac 2017 GPU, butterfly keyboard 2016-2019, flexgate 2016)
- OpenCore/OCLP signs? No return policy on Marktplaats private sales?
- Condition red flags in photos but not in text?

### 5. Timing Assessment
- Is listing timing correctly assessed? Is estimated flip time realistic?
- Seasonal factors? (Back-to-school Aug-Sep boosts demand; holiday Dec mixed)

### 6. Overconfident Claims
- Precise fair value range when no asking price exists?
- YES verdict on auction without knowing final price?
- Deal scores calculated without knowing actual buy price?

## Your Task
Review ALL analyses using the 6-category framework above, then make a FINAL buying decision.
If photos are included, examine them for defects or details overlooked.

Respond with ONLY valid JSON:
{{
  "categories": {{
    "factual_accuracy": {{"score": <1-10>, "issues": ["..."]}},
    "confidence_calibration": {{"score": <1-10>, "issues": ["..."]}},
    "pricing_sanity": {{"score": <1-10>, "issues": ["..."]}},
    "missed_risks": {{"score": <1-10>, "issues": ["..."]}},
    "timing_assessment": {{"score": <1-10>, "issues": ["..."]}},
    "overconfident_claims": {{"score": <1-10>, "issues": ["..."]}}
  }},
  "challenges": [{{"claim": "...", "counter_argument": "...", "severity": "high" or "medium" or "low"}}],
  "missed_risks": ["risks not mentioned by models"],
  "overconfident_claims": ["claims with insufficient evidence"],
  "decision": "YES" or "NO",
  "buying_price_low": <EUR or null>,
  "buying_price_high": <EUR or null>,
  "adjusted_buy_target": <EUR or null>,
  "reason": "2-3 sentence final decision"
}}"""


def _parse_json_response(text: str) -> dict | None:
    """Extract JSON from model response text."""
    # Try direct parse first
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Try extracting JSON block
    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass
    return None


_EVAL_FIELDS = set(ModelEvaluation.model_fields.keys())


def _clean_model_data(data: dict) -> dict:
    """Strip None values and unknown keys so Pydantic doesn't choke."""
    return {k: v for k, v in data.items() if v is not None and k in _EVAL_FIELDS}


def _make_failed_eval(model_name: str, error: str, elapsed_ms: int = 0) -> ModelEvaluation:
    """Create a failed ModelEvaluation."""
    return ModelEvaluation(
        model_name=model_name, success=False, error=error,
        response_time_ms=elapsed_ms, **_DEFAULTS,
    )


async def _download_images(photo_urls: list[str], max_images: int = 3) -> list[tuple[str, bytes]]:
    """Download listing photos, returns list of (content_type, bytes)."""
    images = []
    async with httpx.AsyncClient(timeout=10.0) as client:
        for url in photo_urls[:max_images]:
            try:
                resp = await client.get(url)
                if resp.status_code == 200:
                    ct = resp.headers.get("content-type", "image/jpeg")
                    images.append((ct, resp.content))
            except Exception as e:
                logger.debug(f"Failed to download image {url}: {e}")
    return images


# --- Individual model callers ---

async def _call_openai(prompt: str, images: list[tuple[str, bytes]] = None) -> ModelEvaluation:
    """Call OpenAI GPT-5.4 via httpx (bypasses SDK Pydantic compat bug)."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return _make_failed_eval("GPT-5.4", "OPENAI_API_KEY not configured")

    start = time.perf_counter()
    try:
        content = []
        if images:
            for ct, img_bytes in images:
                b64 = base64.b64encode(img_bytes).decode()
                content.append({
                    "type": "image_url",
                    "image_url": {"url": f"data:{ct};base64,{b64}", "detail": "low"},
                })
        content.append({"type": "text", "text": prompt})

        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "gpt-5.4",
                    "messages": [
                        {"role": "system", "content": "Always respond with valid JSON only. No markdown, no explanation."},
                        {"role": "user", "content": content},
                    ],
                    "max_completion_tokens": 1024,
                    "temperature": 0.3,
                },
            )
            resp.raise_for_status()
            result = resp.json()

        elapsed = round((time.perf_counter() - start) * 1000)

        text = result["choices"][0]["message"]["content"]
        data = _parse_json_response(text)
        if not data:
            return _make_failed_eval("GPT-5.4", "No valid JSON in response", elapsed)

        logger.info(f"OpenAI responded ({elapsed}ms): verdict={data.get('verdict')}")
        return ModelEvaluation(model_name="GPT-5.4", success=True, response_time_ms=elapsed, **_clean_model_data(data))

    except Exception as e:
        elapsed = round((time.perf_counter() - start) * 1000)
        logger.error(f"OpenAI call failed ({elapsed}ms): {e}")
        return _make_failed_eval("GPT-5.4", str(e), elapsed)


async def _call_gemini(prompt: str, images: list[tuple[str, bytes]] = None) -> ModelEvaluation:
    """Call Google Gemini 3.1 Pro."""
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        return _make_failed_eval("Gemini 3.1 Pro", "GOOGLE_API_KEY not configured")

    start = time.perf_counter()
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)

        parts = []
        if images:
            for ct, img_bytes in images:
                parts.append(types.Part.from_bytes(data=img_bytes, mime_type=ct))
        parts.append(types.Part.from_text(text=prompt))

        response = await asyncio.to_thread(
            client.models.generate_content,
            model="gemini-3.1-pro-preview",
            contents=parts,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.3,
            ),
        )
        elapsed = round((time.perf_counter() - start) * 1000)

        data = _parse_json_response(response.text)
        if not data:
            return _make_failed_eval("Gemini 3.1 Pro", "No valid JSON in response", elapsed)

        logger.info(f"Gemini responded ({elapsed}ms): verdict={data.get('verdict')}")
        return ModelEvaluation(model_name="Gemini 3.1 Pro", success=True, response_time_ms=elapsed, **_clean_model_data(data))

    except Exception as e:
        elapsed = round((time.perf_counter() - start) * 1000)
        logger.error(f"Gemini call failed ({elapsed}ms): {e}")
        return _make_failed_eval("Gemini 3.1 Pro", str(e), elapsed)


async def _call_anthropic(prompt: str, images: list[tuple[str, bytes]] = None) -> ModelEvaluation:
    """Call Anthropic Claude Sonnet."""
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        return _make_failed_eval("Claude Sonnet 4.5", "ANTHROPIC_API_KEY not configured")

    start = time.perf_counter()
    try:
        import anthropic
        client = anthropic.AsyncAnthropic(api_key=api_key)

        content = []
        if images:
            for ct, img_bytes in images:
                b64 = base64.b64encode(img_bytes).decode()
                content.append({
                    "type": "image",
                    "source": {"type": "base64", "media_type": ct, "data": b64},
                })
        content.append({"type": "text", "text": prompt})

        message = await client.messages.create(
            model="claude-sonnet-4-5-20250929",
            max_tokens=1024,
            messages=[{"role": "user", "content": content}],
        )
        elapsed = round((time.perf_counter() - start) * 1000)

        data = _parse_json_response(message.content[0].text)
        if not data:
            return _make_failed_eval("Claude Sonnet 4.5", "No valid JSON in response", elapsed)

        logger.info(f"Anthropic responded ({elapsed}ms): verdict={data.get('verdict')}")
        return ModelEvaluation(model_name="Claude Sonnet 4.5", success=True, response_time_ms=elapsed, **_clean_model_data(data))

    except Exception as e:
        elapsed = round((time.perf_counter() - start) * 1000)
        logger.error(f"Anthropic call failed ({elapsed}ms): {e}")
        return _make_failed_eval("Claude Sonnet 4.5", str(e), elapsed)


async def _call_challenger(prompt: str, images: list[tuple[str, bytes]] = None) -> tuple[ChallengerResponse, dict]:
    """Call Anthropic Claude as the challenger agent. Returns (response, raw_data)."""
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        return ChallengerResponse(
            final_recommendation="Challenger unavailable: ANTHROPIC_API_KEY not configured"
        ), {}

    start = time.perf_counter()
    try:
        import anthropic
        client = anthropic.AsyncAnthropic(api_key=api_key)

        content = []
        if images:
            for ct, img_bytes in images:
                b64 = base64.b64encode(img_bytes).decode()
                content.append({
                    "type": "image",
                    "source": {"type": "base64", "media_type": ct, "data": b64},
                })
        content.append({"type": "text", "text": prompt})

        message = await client.messages.create(
            model="claude-sonnet-4-5-20250929",
            max_tokens=1024,
            messages=[{"role": "user", "content": content}],
        )
        elapsed = round((time.perf_counter() - start) * 1000)

        data = _parse_json_response(message.content[0].text)
        if not data:
            logger.warning(f"Challenger returned no valid JSON ({elapsed}ms)")
            return ChallengerResponse(
                final_recommendation="Challenger failed to return structured response"
            ), {}

        logger.info(f"Challenger responded ({elapsed}ms): {len(data.get('challenges', []))} challenges, decision={data.get('decision')}")
        return ChallengerResponse(
            challenges=data.get("challenges", []),
            missed_risks=data.get("missed_risks", []),
            overconfident_claims=data.get("overconfident_claims", []),
            final_recommendation=data.get("reason", data.get("final_recommendation", "")),
            adjusted_verdict=data.get("decision"),
            adjusted_buy_target=data.get("adjusted_buy_target"),
            category_scores=data.get("categories"),
        ), data

    except Exception as e:
        elapsed = round((time.perf_counter() - start) * 1000)
        logger.error(f"Challenger call failed ({elapsed}ms): {e}")
        return ChallengerResponse(final_recommendation=f"Challenger failed: {e}"), {}


# --- Aggregation ---

def _aggregate_evaluations(evaluations: list[ModelEvaluation]) -> AggregatedEvaluation:
    """Aggregate successful model evaluations into consensus."""
    successful = [e for e in evaluations if e.success]
    failed = [e for e in evaluations if not e.success]

    if not successful:
        return AggregatedEvaluation(
            model_evaluations=evaluations,
            consensus_verdict="UNKNOWN",
            agreement_level="none",
            areas_of_disagreement=["All models failed"],
            models_failed=len(failed),
        )

    # Weighted average by confidence
    total_conf = sum(e.confidence for e in successful)
    if total_conf == 0:
        total_conf = len(successful)
        weights = {e.model_name: 1.0 / len(successful) for e in successful}
    else:
        weights = {e.model_name: e.confidence / total_conf for e in successful}

    consensus_low = sum(e.fair_value_low * weights[e.model_name] for e in successful)
    consensus_high = sum(e.fair_value_high * weights[e.model_name] for e in successful)
    consensus_target = sum(e.buy_target * weights[e.model_name] for e in successful)

    # Verdict by majority vote
    verdict_counts = {}
    for e in successful:
        verdict_counts[e.verdict] = verdict_counts.get(e.verdict, 0) + 1
    consensus_verdict = max(verdict_counts, key=verdict_counts.get)

    # Agreement analysis
    verdicts = set(e.verdict for e in successful)
    avg_value = (consensus_low + consensus_high) / 2
    price_spread = max(e.fair_value_high for e in successful) - min(e.fair_value_low for e in successful)

    if len(verdicts) == 1 and (avg_value == 0 or price_spread / max(avg_value, 1) < 0.3):
        agreement = "strong"
    elif len(verdicts) <= 2 and (avg_value == 0 or price_spread / max(avg_value, 1) < 0.5):
        agreement = "moderate"
    else:
        agreement = "divergent"

    agreements = []
    disagreements = []

    if len(verdicts) == 1:
        agreements.append(f"All models agree: {consensus_verdict}")
    else:
        disagreements.append(f"Verdict split: {dict(verdict_counts)}")

    # Shared red flags
    all_flags = set()
    for e in successful:
        all_flags.update(e.red_flags)
    common_flags = [f for f in all_flags if sum(1 for e in successful if f in e.red_flags) > 1]
    unique_flags = [f for f in all_flags if sum(1 for e in successful if f in e.red_flags) == 1]
    if common_flags:
        agreements.append(f"Shared red flags: {', '.join(common_flags)}")
    if unique_flags:
        disagreements.append(f"Unique flags: {', '.join(unique_flags)}")

    # Price agreement
    if successful:
        low_range = max(e.fair_value_low for e in successful) - min(e.fair_value_low for e in successful)
        if low_range < 100:
            agreements.append(f"Tight price agreement (spread: EUR {low_range:.0f})")
        elif low_range > 300:
            disagreements.append(f"Wide price disagreement (spread: EUR {low_range:.0f})")

    return AggregatedEvaluation(
        model_evaluations=evaluations,
        consensus_fair_value_low=round(consensus_low),
        consensus_fair_value_high=round(consensus_high),
        consensus_buy_target=round(consensus_target),
        consensus_verdict=consensus_verdict,
        agreement_level=agreement,
        areas_of_agreement=agreements,
        areas_of_disagreement=disagreements,
        models_succeeded=len(successful),
        models_failed=len(failed),
    )


# --- Main orchestration ---

def _synthesize_recommendation(
    challenger_data: dict,
    aggregated: AggregatedEvaluation,
    rule_based: dict | None = None,
) -> FinalRecommendation:
    """Build the final YES/NO recommendation from challenger + AI consensus only."""
    # If challenger produced a clear decision, use it
    decision = challenger_data.get("decision", "").upper()
    if decision in ("YES", "NO"):
        return FinalRecommendation(
            decision=decision,
            buying_price_low=challenger_data.get("buying_price_low"),
            buying_price_high=challenger_data.get("buying_price_high"),
            reason=challenger_data.get("reason", ""),
        )

    # Fallback: synthesize from AI consensus only (rule-based disabled)
    ai_verdict = aggregated.consensus_verdict
    positive_verdicts = {"GO", "YES"}
    negative_verdicts = {"DEAD", "PASS", "NO"}

    if ai_verdict in positive_verdicts:
        buy_low = aggregated.consensus_buy_target
        buy_high = round(aggregated.consensus_buy_target * 1.15) if aggregated.consensus_buy_target else None
        return FinalRecommendation(
            decision="YES",
            buying_price_low=buy_low,
            buying_price_high=buy_high,
            reason=f"AI consensus: {ai_verdict}. Proceed with caution.",
        )
    if ai_verdict in negative_verdicts:
        return FinalRecommendation(
            decision="NO",
            reason=f"AI consensus recommends against buying ({ai_verdict}).",
        )

    # MAYBE or unknown — default to NO
    return FinalRecommendation(
        decision="NO",
        reason=f"Uncertain AI signal ({ai_verdict}). More research recommended.",
    )


async def evaluate_deal(
    listing_data: dict,
    specs_data: dict,
    pricing_data: dict,
    rule_based: dict | None = None,
    photo_urls: list[str] | None = None,
    uploaded_images: list[tuple[str, bytes]] | None = None,
    user_context: str | None = None,
    user_overrides: str | None = None,
) -> FullAIEvaluation:
    """Run full multi-model evaluation pipeline.

    Args:
        listing_data: Scraped listing info (title, description, price, etc.)
        specs_data: Extracted specs (product_type, model_year, cpu, etc.)
        pricing_data: Algorithmic pricing (fair_value, buy_target, etc.)
        rule_based: Rule-based analysis (deal_score, verdict, red_flags, etc.)
        photo_urls: Listing photo URLs (from scraping)
        uploaded_images: User-uploaded images as (content_type, bytes) tuples
        user_context: Additional text context provided by the user
        user_overrides: User corrections to treat as confirmed facts during re-evaluation
    """
    start = time.perf_counter()

    prompt = _build_evaluation_prompt(listing_data, specs_data, pricing_data, rule_based, user_context=user_context, user_overrides=user_overrides)

    # Prepare images: combine downloaded listing photos + user uploads
    images = []
    if photo_urls:
        logger.info(f"Downloading {min(len(photo_urls), 3)} listing photos for AI evaluation")
        images = await _download_images(photo_urls, max_images=3)
        logger.info(f"Downloaded {len(images)} photos")
    if uploaded_images:
        images.extend(uploaded_images)
        logger.info(f"Added {len(uploaded_images)} user-uploaded images")

    # Step 1: Call all 3 models in parallel
    logger.info("Starting parallel AI evaluation with 3 models")
    evaluations = await asyncio.gather(
        _call_openai(prompt, images),
        _call_gemini(prompt, images),
        _call_anthropic(prompt, images),
    )
    eval_list = list(evaluations)
    succeeded = sum(1 for e in eval_list if e.success)
    logger.info(f"Model evaluations complete: {succeeded}/3 succeeded")

    # Step 2: Aggregate
    aggregated = _aggregate_evaluations(eval_list)

    # Step 3: Challenger reviews (with images for visual verification)
    challenger = ChallengerResponse(final_recommendation="No successful evaluations to challenge")
    challenger_data = {}
    if succeeded > 0:
        logger.info("Running challenger agent (with images)")
        challenger_prompt = _build_challenger_prompt(aggregated.model_dump(), listing_data, rule_based, specs_data=specs_data, user_overrides=user_overrides)
        challenger, challenger_data = await _call_challenger(challenger_prompt, images=images if images else None)

    # Step 4: Synthesize final YES/NO recommendation
    final_rec = _synthesize_recommendation(challenger_data, aggregated, rule_based)
    logger.info(f"Final recommendation: {final_rec.decision} "
                f"(range: {final_rec.buying_price_low}-{final_rec.buying_price_high})")

    total_ms = round((time.perf_counter() - start) * 1000)
    logger.info(f"AI evaluation pipeline complete ({total_ms}ms)")

    return FullAIEvaluation(
        aggregated=aggregated,
        challenger=challenger,
        final_recommendation=final_rec,
        total_time_ms=total_ms,
    )
