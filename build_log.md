# FlipRadar Build Log

## Project Overview

**FlipRadar** is a single-user web application for analyzing and managing Apple Mac flip opportunities on Marktplaats (the Dutch equivalent of eBay/Craigslist). Built for a Mac-flipping side business operated from Weesp, Netherlands, under the pen name "Alex."

The system automates the entire deal evaluation pipeline: scraping listings, extracting hardware specs, calculating fair market value, scoring deal quality, generating negotiation messages, and monitoring for new opportunities via Telegram alerts.

---

## Architecture Decisions

### 1. Monolith over Microservices

**Decision:** Single FastAPI backend + React SPA frontend, no microservice decomposition.

**Rationale:** Single-user tool with modest scale requirements. A monolith keeps deployment simple (one VPS), avoids inter-service communication complexity, and allows rapid iteration. All modules (scraper, pricing, analyzer, etc.) are Python modules imported directly rather than separate services.

### 2. SQLite over PostgreSQL

**Decision:** SQLite as the sole database, stored as a single file at `data/flipradar.db`.

**Rationale:** Single-user, single-writer workload. SQLite provides zero-configuration persistence, trivial backup (copy one file), and sufficient performance for the expected volume (tens of deals per week). SQLAlchemy ORM provides an abstraction layer if migration to PostgreSQL is ever needed.

### 3. Server-Sent Events (SSE) for Analysis Pipeline

**Decision:** The `/api/deals/analyze` endpoint returns a `StreamingResponse` with SSE events rather than a synchronous JSON response.

**Rationale:** The analysis pipeline involves 10 sequential steps (scraping, spec extraction, photo analysis, pricing, seller analysis, red flag detection, scoring, verdict, travel estimation, and multi-model AI evaluation), which can take 30-60 seconds. SSE provides real-time step-by-step progress to the frontend without WebSocket complexity. The frontend renders a progress indicator showing each pipeline step as it completes.

### 4. Multi-Model AI Evaluation (Ensemble)

**Decision:** Three LLMs (OpenAI GPT-5.4, Google Gemini 3.1 Pro, Anthropic Claude Sonnet 4.5) are queried in parallel, their results aggregated, then reviewed by a "challenger" agent (also Claude Sonnet 4.5).

**Rationale:** No single model consistently produces the best deal evaluations. The ensemble approach:
- Calls all 3 models in parallel via `asyncio.gather` for latency parity with a single call.
- Aggregates results using confidence-weighted averaging for pricing and majority vote for verdict.
- Runs a skeptical "challenger" agent that reviews all outputs for overconfidence, missed risks, and factual errors.
- Produces a final YES/NO recommendation synthesized from the challenger's judgment and consensus.

This provides a more robust evaluation than any single model and catches model-specific blind spots (e.g., one model may miss Fusion Drive assumptions while another catches it).

### 5. Rule-Based + AI Hybrid Scoring

**Decision:** Two-layer evaluation system: a deterministic rule-based engine first, then AI evaluation on top.

**Rationale:** The rule-based engine provides:
- **Predictability:** Same listing always gets the same base score.
- **Speed:** Instant results while AI evaluation runs.
- **Domain encoding:** Hard business rules (never buy above EUR 800, Fusion Drive penalties, macOS version multipliers) are enforced deterministically.
- **Transparency:** Full reasoning chains are exposed (every modifier, every score component is logged with formulas).

The AI layer adds nuance, catches edge cases, and provides natural-language reasoning that the rule engine cannot.

### 6. Tailwind CSS (v4) without shadcn/ui

**Decision:** The frontend uses Tailwind CSS v4 with the `@tailwindcss/vite` plugin but does not use shadcn/ui despite the original spec calling for it.

**Rationale:** The UI is relatively straightforward (dark theme, card-based layouts, simple forms). Custom Tailwind classes provide sufficient styling without the overhead of a component library. The dark theme is implemented via direct `bg-gray-900`, `text-white`, etc. classes throughout.

### 7. Bearer Token Auth (No Login UI)

**Decision:** API protection via a static Bearer token from `.env`, stored in `localStorage` on the frontend. No login page, no session management.

**Rationale:** Single-user application. The API key is set once and persists in the browser. All API endpoints (except `/api/health`) require the `Authorization: Bearer {API_KEY}` header. This avoids the complexity of user management while still protecting the API from unauthorized access.

### 8. APScheduler for Background Monitoring

**Decision:** Background monitoring uses `APScheduler` (AsyncIOScheduler) running inside the FastAPI process, not a separate worker/celery queue.

**Rationale:** Simple enough for a single-user tool. The scheduler fires every 15 minutes (configurable via `MONITOR_INTERVAL_MINUTES`), checks all enabled search monitors against Marktplaats, and sends Telegram alerts for qualifying deals. Running in-process avoids the operational overhead of a separate task queue.

---

## Module Architecture

### Backend Modules

```
backend/
  main.py              FastAPI app, routes, middleware, SSE pipeline, lifespan
  database.py          SQLAlchemy models (Deal, Message, SearchMonitor, SeenListing, PriceReference)
  models.py            Pydantic models for API request/response and internal data structures
  scraper.py           Marktplaats listing scraper (httpx + BeautifulSoup)
  spec_extractor.py    Mac spec extraction from text (regex) and photos (Claude Vision)
  pricing.py           Fair value calculator with base prices, modifiers, macOS multiplier
  analyzer.py          Deal score, lazy seller index, red flags, verdict, timing, seller profile
  llm_evaluator.py     Multi-model AI evaluation (OpenAI, Gemini, Anthropic) + challenger
  message_generator.py Template-based negotiation message drafting (Dutch/English)
  checklist.py         Pre-purchase verification checklist generator
  monitor.py           Background Marktplaats search monitoring
  telegram_bot.py      Telegram alert sender
  logging_config.py    Structured JSON logging with request correlation
  seed_prices.py       Price reference data seeder (100+ Mac configurations)
```

### Frontend Structure

```
frontend/src/
  App.jsx              React Router setup (5 routes)
  api.js               API client with SSE stream parsing and Bearer auth
  main.jsx             Entry point with BrowserRouter
  pages/
    Dashboard.jsx      Pipeline summary, quick stats, URL input, recent deals
    Analyze.jsx        URL input + 10-step pipeline progress + full scorecard
    Pipeline.jsx       Kanban board (6 columns) with deal detail panel
    Monitors.jsx       Saved search management
    Stats.jsx          Profit charts, funnel, P&L
  components/
    Layout.jsx         Sidebar navigation + main content area
    URLInput.jsx       URL paste + optional context + image upload
    DealScoreCard.jsx  Full analysis display (specs, pricing, score breakdown)
    VerdictBadge.jsx   YES/MAYBE/NO/DEAD color-coded badge
    PipelineCard.jsx   Compact deal card for pipeline/dashboard
    MessageComposer.jsx  Message drafting UI with template selection
    ReasoningPanel.jsx   Collapsible reasoning transparency panel
    AIEvaluationPanel.jsx  Multi-model AI evaluation results display
    FinalRecommendationBanner.jsx  YES/NO banner with re-evaluation
```

---

## Data Model

### Core Tables

| Table | Purpose |
|-------|---------|
| `deals` | Central deal tracking: listing metadata, extracted specs, analysis results, pipeline state, financial tracking |
| `messages` | Message history per deal (sent/received, Dutch/English) |
| `search_monitors` | Saved search configurations with auto-check scheduling |
| `seen_listings` | Deduplication table for monitor alerts |
| `price_references` | Base price lookup table (100+ Mac configurations) |

### Deal Lifecycle States

```
evaluating -> bid_sent -> negotiating -> bought -> listed -> sold
                                      \-> passed
                                      \-> lost
```

---

## Key Algorithms

### Pricing Engine

1. **Base price lookup:** Database first, then hardcoded fallback table (50+ product/year/screen combinations), then closest-year interpolation.
2. **Modifiers applied additively:** SSD (+75), i7 (+75), 16GB+ RAM (+75), 32GB+ RAM (+125), keyboard (+25), mouse (+20), box (+30), warranty (+75). Negatives for damage, Fusion Drive, missing accessories, low battery.
3. **macOS value multiplier:** Sequoia (1.0x), Sonoma (0.85x), Ventura (0.80x), Monterey (0.65x), Big Sur (0.35x), Catalina (0.20x).
4. **Buy targets:** Opening bid = 50% of fair_low, Sweet spot = 60%, Max bid = 70%.
5. **Product-specific caps:** Hard maximum buy prices per model (e.g., iMac 2017 27" capped at EUR 400).
6. **Anti-pattern rule:** Never buy above EUR 800 (pro reseller territory, capital lock-up risk).

### Deal Score (0-10, weighted)

| Component | Weight | Source |
|-----------|--------|--------|
| Margin potential | 35% | profit_high / buy_price ratio |
| Lazy seller index | 20% | Seller laziness = opportunity |
| Spec quality | 15% | CPU, RAM, storage, age |
| Timing | 10% | Listing freshness (sweet spots: 1-2 days, 7-14 days) |
| Convenience | 10% | Travel time from Weesp (Haversine + 1.5x road factor) |
| Velocity | 10% | How fast will it resell (MacBooks > iMacs, newer > older) |

### Lazy Seller Index (0-100)

Scores seller laziness as an arbitrage signal. Positive factors: short description, missing specs in title, "bieden" format, low save/view ratio, few photos, generic phrases, wrong category, no storage info, price reduced. Negative factors: detailed technical specs, shipping available, long seller history.

### Verdict Logic

Three-tier: YES (score >= 7.5), MAYBE (>= 5.5), NO (< 5.5). Hard overrides for: model year < 2015, buy price > EUR 800, end-of-life macOS on Intel, Fusion Drive on pre-2017, reserved/sold listings, unreachable asking price, critical red flags (screen crack, iCloud lock, defect, firmware lock, stolen goods, swollen battery, water damage).

### Red Flag Detection

18 automated checks including: OCLP detection (macOS above model max), iCloud lock risk, screen damage, Fusion Drive ambiguity, new seller accounts, price-too-good-to-be-true, defect keywords, OpenCore/Hackintosh, stolen goods signals, firmware lock, swollen battery, water damage, suspicious condition claims, multiple Macs in listing, firm price, and hardware failure patterns (iMac 2017 GPU, butterfly keyboard 2016-2019, flexgate 2016).

### Seasonal Calendar

12-month market cycle with demand levels and price multipliers. Peak selling: July-August (students), December (gifts). Buyer's market: January-February (post-holiday), November (Black Friday). Apple event depreciation: March (spring Air/iPad), October (fall Pro/M-series).

---

## Spec Extraction

### Text-Based (Regex + Heuristics)

Parses listing title, description, and Kenmerken attributes for:
- Product type (iMac, MacBook Pro/Air, Mac Mini, Mac Studio)
- Model year (2012-2025, handling "late 2015", "eind 2017")
- Screen size (13/14/15/16/21.5/24/27 inch)
- CPU type (i3/i5/i7/i9, M1-M4 Pro/Max/Ultra)
- RAM (4-128 GB, validated against standard sizes)
- Storage (SSD/Fusion/HDD, with Fusion Drive detection for non-standard sizes like 1.02TB/1.12TB)
- Accessories (keyboard, mouse, box, warranty)
- Battery health and charge cycles (MacBooks)

### Photo-Based (Claude Vision API)

Two modes:
1. **Screenshot OCR:** `extract_specs_from_screenshot` sends About This Mac screenshots to Claude Sonnet for structured JSON extraction.
2. **Listing photo analysis:** `extract_specs_from_photos` downloads up to 5 listing photos + user uploads, sends to Claude Vision for spec extraction, defect detection, and condition assessment.

### Model Identifier Mapping

50+ Apple model identifiers (e.g., `iMac18,3` -> iMac 27" 5K 2017, max macOS Ventura) mapped to human-readable names, max macOS versions, and screen sizes.

---

## Message Generation

Template-based message system with 7 templates:
- `opening_bid_low` - Initial lowball offer
- `counter_offer` - Response to seller counter
- `info_request_with_bid` - Ask for info + include bid
- `rejection_with_price` - Decline with profitable threshold
- `early_opportunity` - Fast response for fresh listings
- `stale_listing` - Leverage for aging listings
- `bidding_no_bids` - Bid on zero-competition auctions

Each template has Dutch and English variants. Messages include contextual weakness points generated from specs (e.g., "de 8GB RAM is wel het instapmodel", "Fusion Drive maakt hem wat trager").

**Sacred rules enforced in code:**
- Always signed as "Alex" (never "Anil")
- No hyperlinks (Marktplaats fraud risk)
- Rejection messages always state the profitable buy price
- Max 500 characters

---

## Pre-Purchase Checklist

Context-aware verification checklist generated based on specs. Categories:
- **Identity:** Serial number verification, Apple coverage check, Activation Lock
- **Condition:** Battery health (MacBooks), screen inspection, cosmetic check
- **Functionality:** Port testing, WiFi/Bluetooth, speakers, storage type verification (critical for Fusion Drive), butterfly keyboard testing (2016-2019)
- **Accessories:** Keyboard, mouse (iMac), power cable, original box
- **Seller:** Reason for selling

Each item has a priority level (critical/important/nice_to_have) and automated verification status where specs data is available.

---

## Logging & Observability

- **Console:** Human-readable format (`HH:MM:SS [LEVEL] module: message`)
- **File:** Structured JSON lines with request correlation (`request_id`, `deal_url`), rotated at 5MB with 10 backups
- **Request middleware:** Logs every HTTP request with method, path, status code, and elapsed time
- **Pipeline logging:** Each analysis step logs timing and key results

---

## Technology Stack

### Backend
| Component | Technology | Version |
|-----------|-----------|---------|
| Framework | FastAPI | 0.115.6 |
| Server | Uvicorn | 0.34.0 |
| ORM | SQLAlchemy | 2.0.36 |
| HTTP Client | httpx | 0.28.1 |
| HTML Parser | BeautifulSoup4 | 4.12.3 |
| Scheduler | APScheduler | 3.10.4 |
| AI (Vision/Challenger) | anthropic | 0.42.0 |
| AI (Evaluation) | openai, google-genai | Latest |
| Validation | Pydantic | 2.10.4 |
| Telegram | python-telegram-bot | 21.9 |

### Frontend
| Component | Technology | Version |
|-----------|-----------|---------|
| Framework | React | 19.2.0 |
| Build Tool | Vite | 7.3.1 |
| CSS | Tailwind CSS | 4.2.1 |
| Routing | react-router-dom | 7.13.1 |
| Charts | Recharts | 3.8.0 |
| Icons | lucide-react | 0.577.0 |

### Infrastructure
| Component | Technology |
|-----------|-----------|
| Database | SQLite |
| Deployment target | Docker Compose on VPS (Hetzner/DigitalOcean) |
| Reverse proxy | nginx |
| Alerts | Telegram Bot API |

---

## API Endpoints

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/api/deals/analyze` | Submit URL for full analysis (SSE stream) |
| GET | `/api/deals` | List deals (filterable by state, verdict) |
| GET | `/api/deals/{id}` | Get deal with messages |
| PATCH | `/api/deals/{id}` | Update deal (state, notes, prices) |
| DELETE | `/api/deals/{id}` | Remove deal |
| POST | `/api/deals/{id}/screenshot` | Upload screenshot for OCR |
| POST | `/api/deals/{id}/re-evaluate` | Re-evaluate with user corrections (SSE) |
| POST | `/api/deals/{id}/message` | Generate negotiation message |
| GET | `/api/monitors` | List search monitors |
| POST | `/api/monitors` | Create monitor |
| PATCH | `/api/monitors/{id}` | Update monitor |
| DELETE | `/api/monitors/{id}` | Delete monitor |
| POST | `/api/monitors/check-now` | Force immediate check |
| GET | `/api/stats` | Profit tracker, pipeline counts |
| GET | `/api/stats/monthly` | Monthly P&L breakdown |
| GET | `/api/pricing/estimate` | Manual spec-to-price estimate |
| GET | `/api/health` | Health check (no auth) |

---

## Domain-Specific Business Rules

1. **Fusion Drive assumption:** Pre-2020 iMacs without explicit "SSD" mention are assumed to have Fusion Drives.
2. **RAM upgradeability:** 27" iMacs have user-upgradeable RAM; 21.5" iMacs (2012+) have soldered RAM.
3. **macOS cliff:** Machines stuck on Monterey or older are approaching end-of-life for app compatibility.
4. **M1 oversaturation:** M1 MacBook Air/Pro market is flooded; margins are thin (EUR 50-80 typical).
5. **EUR 800 buy cap:** Never recommend buying above EUR 800 to avoid capital lock-up in pro reseller territory.
6. **Hardware failure awareness:** iMac 2017 27" GPU failures, MacBook 2016-2019 butterfly keyboard, MacBook Pro 2016 flexgate.
7. **Dutch localization:** Prices in EUR, listing dates parsed from Dutch format ("Sinds 12 feb '26"), seller tenure from "X jaar op Marktplaats", travel times calculated from Dutch city coordinates.
8. **Seller profile analysis:** Includes gender-based underpricing signal detection for electronics category.
9. **Seasonal pricing:** 12-month market cycle encoded with demand levels and price multipliers.
10. **Travel time estimation:** Haversine distance from Weesp to 60+ Dutch cities, converted to driving time at 1.5 min/km.

---

## Build Phases (as executed)

### Phase 1: Core Analysis Engine
- `database.py` - SQLAlchemy models and table creation
- `seed_prices.py` - 100+ Mac configuration price references
- `scraper.py` - Marktplaats scraper with JSON + CSS extraction
- `spec_extractor.py` - Text regex + Claude Vision OCR + photo analysis
- `pricing.py` - Base prices, modifiers, macOS multiplier, buy targets
- `analyzer.py` - Deal score, lazy seller index, red flags, verdict, timing, travel

### Phase 2: API + Frontend
- `main.py` - FastAPI with SSE streaming pipeline, CRUD endpoints
- `models.py` - Pydantic models for all data structures + reasoning chains
- Frontend scaffold: React 19 + Vite 7 + Tailwind 4
- `Analyze.jsx` - 10-step pipeline progress + full scorecard
- `Dashboard.jsx` - Pipeline summary + quick stats
- `Pipeline.jsx` - Kanban board with 6 columns

### Phase 3: AI Evaluation + Messages
- `llm_evaluator.py` - Multi-model evaluation (3 models parallel + challenger)
- `message_generator.py` - 7 templates, Dutch/English, weakness point generation
- `checklist.py` - Context-aware pre-purchase checklist
- `AIEvaluationPanel.jsx` + `FinalRecommendationBanner.jsx` - AI results display
- `ReasoningPanel.jsx` - Full transparency into scoring logic

### Phase 4: Monitoring + Alerts
- `monitor.py` - Background APScheduler task for saved searches
- `telegram_bot.py` - Formatted Telegram alerts with deal scorecards
- `Monitors.jsx` - Monitor management UI

### Phase 5: Logging + Polish
- `logging_config.py` - Structured JSON logging with correlation
- Re-evaluation endpoint with user corrections as confirmed facts
- Image upload support (user photos alongside listing photos)
