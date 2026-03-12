# FlipRadar — Claude Code Build Prompt

## Project Overview

Build **FlipRadar**, a single-user web application for analyzing Marktplaats Mac flip opportunities. Cloud-deployable on a single VPS (Hetzner/DigitalOcean). The user (Anil, pen name "Alex") runs a Mac-flipping side business on Marktplaats from Weesp, Netherlands.

---

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                    FRONTEND                          │
│         React + Tailwind + shadcn/ui                │
│         Single Page App (Vite)                       │
│         Port 3000                                    │
├─────────────────────────────────────────────────────┤
│                    BACKEND                           │
│         Python FastAPI                               │
│         Port 8000                                    │
├──────────┬──────────┬───────────┬───────────────────┤
│ Scraper  │ Pricing  │ Analyzer  │ Message Generator │
│ Module   │ Engine   │ Module    │ Module            │
├──────────┴──────────┴───────────┴───────────────────┤
│                  SQLite Database                     │
│         deals.db (single file, easy backup)          │
├─────────────────────────────────────────────────────┤
│              Telegram Bot (alerts)                    │
├─────────────────────────────────────────────────────┤
│          Cron: Saved Search Monitor (every 15 min)   │
└─────────────────────────────────────────────────────┘
```

**Stack:**
- Frontend: React 18 + Vite + Tailwind CSS + shadcn/ui + Recharts
- Backend: Python 3.11+ / FastAPI / SQLAlchemy / httpx / BeautifulSoup4
- Database: SQLite (single file at /data/flipradar.db)
- Alerts: python-telegram-bot
- OCR: Claude Vision API (Anthropic SDK) for screenshot parsing
- Deployment: Docker Compose (nginx reverse proxy + frontend + backend)
- Auth: Simple API key in .env (single user, no login UI needed — just protect API)

---

## Database Schema

```sql
-- Core deal tracking
CREATE TABLE deals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    marktplaats_id TEXT UNIQUE,              -- e.g., "m2366148873"
    url TEXT NOT NULL,
    title TEXT,
    
    -- Listing metadata (scraped)
    asking_price REAL,
    price_type TEXT,                          -- "fixed" or "bieden"
    listing_date TEXT,                        -- ISO date
    view_count INTEGER,
    save_count INTEGER,
    seller_name TEXT,
    seller_years INTEGER,
    location TEXT,
    condition TEXT,
    description TEXT,
    photos_json TEXT,                         -- JSON array of image URLs
    
    -- Extracted specs
    product_type TEXT,                        -- "imac", "macbook_air", "macbook_pro", "monitor", "other"
    model_year INTEGER,
    screen_size REAL,                         -- 21.5, 27, 13, 14, 15, 16
    cpu_type TEXT,                            -- "i5", "i7", "i9", "M1", "M2", "M3", "M4"
    cpu_speed TEXT,                           -- "3.4 GHz"
    cpu_cores INTEGER,
    ram_gb INTEGER,
    ram_upgradeable BOOLEAN,
    storage_type TEXT,                        -- "ssd", "fusion", "hdd", "unknown"
    storage_gb INTEGER,
    gpu_model TEXT,
    gpu_vram_gb INTEGER,
    max_macos TEXT,                           -- "Sequoia", "Sonoma", "Ventura", "Monterey", etc.
    has_keyboard BOOLEAN,
    has_mouse BOOLEAN,
    has_box BOOLEAN,
    has_warranty BOOLEAN,
    warranty_until TEXT,
    battery_health INTEGER,                  -- percentage, for MacBooks
    charge_cycles INTEGER,                   -- for MacBooks
    serial_number TEXT,
    
    -- Analysis results
    deal_score REAL,                          -- 0-10
    verdict TEXT,                             -- "GO", "MAYBE", "PASS", "DEAD"
    lazy_seller_index INTEGER,               -- 0-100
    fair_value_low REAL,
    fair_value_high REAL,
    buy_target REAL,
    max_bid REAL,
    estimated_profit_low REAL,
    estimated_profit_high REAL,
    travel_minutes INTEGER,
    
    -- Red flags (JSON array of strings)
    red_flags_json TEXT,
    
    -- Pipeline state
    state TEXT DEFAULT 'evaluating',          -- evaluating, bid_sent, negotiating, bought, listed, sold, passed, lost
    bid_amount REAL,
    buy_price REAL,
    sell_price REAL,
    actual_profit REAL,
    notes TEXT,
    
    -- Timestamps
    created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT DEFAULT (datetime('now')),
    state_changed_at TEXT DEFAULT (datetime('now')),
    bought_at TEXT,
    sold_at TEXT
);

-- Message history per deal
CREATE TABLE messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    deal_id INTEGER REFERENCES deals(id),
    direction TEXT,                            -- "sent" or "received"
    content TEXT,
    language TEXT DEFAULT 'nl',                -- "nl" or "en"
    created_at TEXT DEFAULT (datetime('now'))
);

-- Saved search monitors
CREATE TABLE search_monitors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    query TEXT NOT NULL,
    max_price REAL,
    min_score REAL DEFAULT 6.0,
    enabled BOOLEAN DEFAULT 1,
    last_checked_at TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

-- Seen listings (dedup for alerts)
CREATE TABLE seen_listings (
    marktplaats_id TEXT PRIMARY KEY,
    first_seen_at TEXT DEFAULT (datetime('now'))
);

-- Price reference data
CREATE TABLE price_references (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_type TEXT,
    model_year INTEGER,
    screen_size REAL,
    cpu_type TEXT,
    ram_gb INTEGER,
    storage_type TEXT,
    storage_gb INTEGER,
    fair_value_low REAL,
    fair_value_high REAL,
    source TEXT,                               -- "manual", "scraped", "sold"
    updated_at TEXT DEFAULT (datetime('now'))
);
```

---

## Backend API Endpoints

### Deals

```
POST   /api/deals/analyze          — Submit URL for analysis, returns deal scorecard
GET    /api/deals                   — List all deals (filterable by state, verdict)
GET    /api/deals/{id}              — Get single deal with full analysis
PATCH  /api/deals/{id}              — Update deal (state, notes, prices)
DELETE /api/deals/{id}              — Remove deal

POST   /api/deals/{id}/screenshot   — Upload About This Mac screenshot, OCR extract specs
POST   /api/deals/{id}/message      — Generate bid/negotiation message
```

### Search Monitors

```
GET    /api/monitors                — List saved searches
POST   /api/monitors                — Create new search monitor
PATCH  /api/monitors/{id}           — Update monitor (enable/disable, change filters)
DELETE /api/monitors/{id}           — Remove monitor
POST   /api/monitors/check-now      — Force immediate check of all monitors
```

### Stats

```
GET    /api/stats                   — Profit tracker, conversion rates, avg margin
GET    /api/stats/monthly           — Monthly P&L breakdown
```

### Pricing

```
GET    /api/pricing/estimate        — Manual spec-to-price estimate (query params)
GET    /api/pricing/comparables     — Find similar listings on Marktplaats
```

---

## Scraper Module (`backend/scraper.py`)

Scrape Marktplaats listing pages using httpx + BeautifulSoup. Extract:

```python
@dataclass
class ListingData:
    marktplaats_id: str          # from URL: m2366148873
    url: str
    title: str
    description: str
    asking_price: float | None   # None if "Bieden"
    price_type: str              # "fixed" or "bieden"
    listing_date: str            # parse "Sinds 12 feb '26"
    view_count: int
    save_count: int
    seller_name: str
    seller_years: int
    location: str
    condition: str               # "Zo goed als nieuw", "Gebruikt", etc.
    attributes: dict             # All kenmerken key-value pairs
    photo_urls: list[str]
```

**Important scraping notes:**
- Marktplaats may require headers (User-Agent, Accept-Language: nl)
- Handle rate limiting gracefully (1-2 second delays between requests)
- Cache scraped results to avoid repeated hits
- The listing page contains structured data in the "Kenmerken" section — parse these reliably
- View count, save count, and listing date are on every listing page
- Seller tenure ("X jaar op Marktplaats") is in the seller section

---

## Spec Extractor Module (`backend/spec_extractor.py`)

Parse scraped listing data into structured Mac specs. Two modes:

### Mode 1: Extract from listing text
Use regex + heuristics on title + description + attributes:

```python
def extract_specs_from_listing(listing: ListingData) -> ExtractedSpecs:
    """
    Parse specs from listing text.
    
    Examples to handle:
    - "iMac 27" 2017 topmodel 4,2Ghz Quadcore i7 512SSD/32GB"
    - "iMac met toetsenbord alles van Apple. Werkt nog goed."
    - "3,3 GHz Quad-Core Intel Core i7"
    - "16GB RAM DDR4"
    - "1TB Fusion Drive" vs "512GB SSD" vs "1,2TB SSD" (often Fusion)
    
    Key patterns:
    - Model year: 2015-2024, "late 2015", "mid 2017", "eind 2015"
    - Screen: 21.5/21,5/27/13/14/15/16 inch
    - CPU: i5/i7/i9/M1/M2/M3/M4 + speed in GHz
    - RAM: \d+GB (watch for DDR3 vs DDR4)
    - Storage: \d+GB/TB + SSD/Fusion/HDD
    - GPU: Radeon Pro/Intel Iris/AMD
    """
```

### Mode 2: Extract from screenshot (Claude Vision API)
```python
async def extract_specs_from_screenshot(image_bytes: bytes) -> ExtractedSpecs:
    """
    Send About This Mac screenshot to Claude Vision API.
    
    Prompt: "Extract the following from this macOS About This Mac screenshot:
    - Model name and year
    - Processor (chip, speed, cores)
    - Memory (GB, speed, type)
    - Graphics/GPU
    - Serial number
    - macOS version
    - Storage (if visible: type and capacity)
    
    Return as JSON."
    """
```

### Model Identifier Mapping
Map Apple model identifiers to human-readable names and max macOS:

```python
MODEL_MAP = {
    # iMac 21.5" 4K
    "iMac16,2": {"name": "iMac 21.5\" 4K Late 2015", "max_macos": "Monterey", "screen": 21.5},
    "iMac18,2": {"name": "iMac 21.5\" 4K 2017", "max_macos": "Ventura", "screen": 21.5},
    "iMac19,2": {"name": "iMac 21.5\" 4K 2019", "max_macos": "Sequoia", "screen": 21.5},
    "iMac20,1": {"name": "iMac 27\" 5K 2020", "max_macos": "Sequoia", "screen": 27},
    # iMac 27" 5K
    "iMac17,1": {"name": "iMac 27\" 5K Late 2015", "max_macos": "Monterey", "screen": 27},
    "iMac18,3": {"name": "iMac 27\" 5K 2017", "max_macos": "Ventura", "screen": 27},
    "iMac19,1": {"name": "iMac 27\" 5K 2019", "max_macos": "Sequoia", "screen": 27},
    "iMac20,1": {"name": "iMac 27\" 5K 2020", "max_macos": "Sequoia", "screen": 27},
    "iMac20,2": {"name": "iMac 27\" 5K 2020", "max_macos": "Sequoia", "screen": 27},
    # MacBook Air
    "MacBookAir10,1": {"name": "MacBook Air M1 2020", "max_macos": "Sequoia", "screen": 13.3},
    "Mac14,2": {"name": "MacBook Air M2 2022", "max_macos": "Sequoia", "screen": 13.6},
    "Mac15,12": {"name": "MacBook Air M3 2024", "max_macos": "Sequoia", "screen": 13.6},
    # Add more as needed
}
```

---

## Pricing Engine (`backend/pricing.py`)

```python
def calculate_fair_value(specs: ExtractedSpecs) -> PriceEstimate:
    """
    1. Look up base price from price_references table
    2. If no exact match, find closest match and interpolate
    3. Apply modifiers (see below)
    4. Return low/high range
    """

def apply_modifiers(base_low: float, base_high: float, specs: ExtractedSpecs, listing: ListingData) -> tuple[float, float]:
    """
    Modifiers (applied additively to both low and high):
    
    POSITIVE:
    +€75  Pure SSD vs Fusion Drive expected
    +€75  i7 vs i5
    +€75  16GB+ RAM vs 8GB (on models where 8GB is base)
    +€125 32GB+ RAM
    +€40  Dedicated GPU upgrade (e.g., 580 8GB vs 570 4GB)
    +€25  Apple keyboard included (iMac only)
    +€20  Apple mouse included (iMac only)
    +€25  Original box included
    +€75  Active Apple warranty

    NEGATIVE:
    -€75  Cosmetic damage mentioned
    -€200 Screen damage (crack, delamination)
    -€40  OCLP/patched macOS detected
    -€60  HDD only (no SSD component)
    -€25  Missing keyboard (iMac only)
    -€25  Missing mouse (iMac only)
    -€25  Non-QWERTY keyboard layout
    """

def calculate_buy_target(fair_value_low: float, fair_value_high: float) -> tuple[float, float, float]:
    """
    Returns (opening_bid, sweet_spot, max_bid)
    
    Rules:
    - opening_bid = fair_value_low * 0.50  (start at 50% of low estimate)
    - sweet_spot = fair_value_low * 0.60   (60% of low estimate)
    - max_bid = fair_value_low * 0.70      (never exceed 70% of low estimate)
    
    Additional rules:
    - If estimated_profit < €50: auto PASS
    - If estimated_profit < €100 and travel > 45min: auto PASS
    """
```

### macOS Value Multiplier

```python
MACOS_VALUE_MULTIPLIER = {
    "Sequoia": 1.0,
    "Sonoma": 0.95,
    "Ventura": 0.80,
    "Monterey": 0.60,
    "Big Sur": 0.35,
    "Catalina": 0.20,
}
```

---

## Analyzer Module (`backend/analyzer.py`)

### Deal Score (0-10)

```python
def calculate_deal_score(specs, listing, pricing) -> float:
    """
    Weighted score:
    
    - Margin potential (40%): profit / buy_price ratio
      10 = margin > 100%, 0 = margin < 0%
      
    - Spec quality (20%): how desirable is this config
      i7 > i5, SSD > Fusion > HDD, 16GB+ > 8GB, etc.
      
    - Lazy seller index (20%): arbitrage opportunity
      Higher = more opportunity
      
    - Convenience (10%): travel time, pickup ease
      0-15 min = 10, 15-30 = 8, 30-60 = 5, 60+ = 2
      
    - Velocity estimate (10%): how fast will this resell
      MacBooks > iMacs, newer > older, popular configs > niche
    """
```

### Lazy Seller Index (0-100)

```python
def calculate_lazy_seller_index(listing: ListingData) -> int:
    """
    Score signals:
    
    +25  Description length < 100 chars
    +15  Description length 100-200 chars
    +20  Key specs missing from title (no CPU/RAM/storage mentioned)
    +10  Some specs missing from title
    +15  Price type is "Bieden" (no fixed price)
    +15  Listing age > 14 days
    +8   Listing age 7-14 days
    +10  Save/view ratio < 3% (people look but don't save)
    +5   Only 1-3 photos
    +5   Contains generic phrases: "werkt nog goed", "alles werkt"
    
    Cap at 100.
    """
```

### Red Flag Detection

```python
def detect_red_flags(specs, listing) -> list[str]:
    """
    Check for:
    - OCLP detected (macOS version > model's max)
    - iCloud lock risk (not mentioned as wiped/reset)
    - Screen issues mentioned in description
    - Storage ambiguity (claims SSD but specs suggest Fusion)
    - Seller account < 1 year (higher fraud risk)
    - Serial number mismatch (if multiple screenshots)
    - Price too good to be true (< 20% of fair value)
    - "Defect" or "kapot" in description
    - Activation lock keywords
    """
```

### Verdict Logic

```python
def determine_verdict(score, profit_low, profit_high, red_flags, specs) -> str:
    if specs.model_year and specs.model_year < 2015:
        return "DEAD"
    if any(critical in red_flags for critical in ["screen_crack", "icloud_locked", "defect"]):
        return "DEAD"
    if profit_low > 150 and score >= 7.0 and len(red_flags) == 0:
        return "GO"
    if profit_low > 50 or score >= 5.0:
        return "MAYBE"
    return "PASS"
```

---

## Message Generator (`backend/message_generator.py`)

```python
TEMPLATES = {
    "opening_bid_low": {
        "nl": """Hoi {seller_name},

{compliment}. {weakness_point}. Ik bied €{bid_amount}. {pickup_offer}. Contant of tikkie.

Groet,
Alex""",
        "en": """Hi {seller_name},

{compliment}. {weakness_point}. I'm offering €{bid_amount}. {pickup_offer}. Cash or Tikkie.

Regards,
Alex"""
    },
    
    "counter_offer": {
        "nl": """Hoi {seller_name},

{acknowledgment}. Ik kan naar €{bid_amount} gaan. {justification}. {pickup_offer}.

Groet,
Alex""",
        "en": """Hi {seller_name},

{acknowledgment}. I can go to €{bid_amount}. {justification}. {pickup_offer}.

Regards,
Alex"""
    },
    
    "info_request_with_bid": {
        "nl": """Hoi {seller_name},

{compliment}. {question}

Verder wil ik graag een bod doen van €{bid_amount}. {pickup_offer}. Contant of tikkie.

Groet,
Alex""",
        "en": """Hi {seller_name},

{compliment}. {question}

I'd also like to make an offer of €{bid_amount}. {pickup_offer}. Cash or Tikkie.

Regards,
Alex"""
    },
    
    "rejection_with_price": {
        "nl": """Hoi {seller_name},

Bedankt voor het aanbod, maar bij €{asking_price} is de marge voor mij te krap. Het wordt interessant vanaf €{profitable_price}.

Groet,
Alex""",
        "en": """Hi {seller_name},

Thanks for the offer, but at €{asking_price} the margin is too tight for me. It becomes interesting from €{profitable_price}.

Regards,
Alex"""
    }
}
```

**Weakness point generator:**
```python
def get_weakness_points(specs) -> list[str]:
    """
    Generate legitimate negotiation points based on specs:
    - "de 8GB RAM is wel het instapmodel"
    - "de 250GB opslag is aan de krappe kant"
    - "Fusion Drive maakt hem wat trager dan een SSD model"
    - "Monterey is de maximale macOS, dat beperkt de levensduur"
    - "zonder toetsenbord en muis erbij" (iMac only)
    """
```

**Rules (CRITICAL — enforce in all message generation):**
- ALWAYS sign as "Alex" (never "Anil")
- NEVER include hyperlinks
- When rejecting: ALWAYS state the price at which the deal becomes profitable
- Keep messages concise (< 500 chars)
- No emojis in messages

---

## Telegram Alert Bot (`backend/telegram_bot.py`)

```python
async def send_deal_alert(deal: Deal):
    """
    Format:
    
    🟢 NEW DEAL — Score {score}/10
    
    {product_summary}
    📍 {location} ({travel_minutes} min)
    ⏰ Listed {listing_age}
    💰 Ask: €{asking_price} | Value: €{fair_low}-€{fair_high}
    📊 Lazy Index: {lazy_index}/100
    🎯 Buy target: €{buy_target} | Profit: €{profit_low}-€{profit_high}
    
    {red_flags if any}
    
    🔗 {url}
    """
```

---

## Search Monitor (`backend/monitor.py`)

Runs as a background task (APScheduler or similar):

```python
async def check_monitors():
    """
    Every 15 minutes:
    1. For each enabled search_monitor, query Marktplaats search
    2. Parse results, check against seen_listings
    3. For new listings not in seen_listings:
       a. Quick-scrape the listing
       b. Run pricing engine
       c. Calculate deal score
       d. If score >= monitor.min_score: send Telegram alert
       e. Add to seen_listings
    """
```

Marktplaats search URL pattern:
```
https://www.marktplaats.nl/l/computers-en-software/apple-desktops/q/{query}/
```

---

## Frontend Pages

### 1. Dashboard (`/`)
- Pipeline summary cards: Evaluating (X), Bid Sent (X), Bought (X), Sold (X)
- Recent alerts feed
- Quick stats: total profit, avg margin, deals this month
- Quick-add URL input at top

### 2. Analyze (`/analyze`)
- Large URL input field
- "Analyze" button → shows loading → renders Deal Scorecard
- Optional: screenshot upload area
- Scorecard display with all analysis sections (see spec doc)
- Action buttons: "Add to Pipeline", "Draft Message", "Pass"

### 3. Pipeline (`/pipeline`)
- Kanban board with columns: Evaluating → Bid Sent → Negotiating → Bought → Listed → Sold
- Drag-and-drop between states
- Each card shows: product, score, verdict badge, asking price, your bid, est. profit
- Click card → detail panel with full analysis + message history + notes

### 4. Monitors (`/monitors`)
- List of saved searches with enable/disable toggle
- Add new monitor form: name, search query, max price, min score
- "Check Now" button
- Log of recent alerts sent

### 5. Stats (`/stats`)
- Profit over time chart (Recharts line chart)
- Deals funnel: Evaluated → Bid → Bought → Sold with conversion rates
- Avg days to sell
- Best/worst deals table
- Monthly P&L table

---

## Environment Variables (`.env`)

```bash
# API Security
API_KEY=your-random-api-key-here

# Telegram
TELEGRAM_BOT_TOKEN=your-bot-token
TELEGRAM_CHAT_ID=your-chat-id

# Claude API (for screenshot OCR)
ANTHROPIC_API_KEY=your-anthropic-key

# User config
USER_LOCATION_LAT=52.3083
USER_LOCATION_LNG=5.0425
USER_LOCATION_NAME=Weesp
MAX_TRAVEL_RADIUS_KM=60
MIN_PROFIT_THRESHOLD=50

# App
DATABASE_URL=sqlite:///data/flipradar.db
MONITOR_INTERVAL_MINUTES=15
```

---

## Docker Compose (`docker-compose.yml`)

```yaml
version: '3.8'
services:
  backend:
    build: ./backend
    ports:
      - "8000:8000"
    volumes:
      - ./data:/data
    env_file: .env
    restart: unless-stopped
    
  frontend:
    build: ./frontend
    ports:
      - "3000:3000"
    depends_on:
      - backend
    restart: unless-stopped
    
  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/conf.d/default.conf
      - ./certbot/conf:/etc/letsencrypt
    depends_on:
      - backend
      - frontend
    restart: unless-stopped
```

---

## File Structure

```
flipradar/
├── docker-compose.yml
├── .env
├── nginx.conf
├── data/
│   └── flipradar.db
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── main.py                    # FastAPI app, routes, startup
│   ├── database.py                # SQLAlchemy models, session
│   ├── scraper.py                 # Marktplaats scraping
│   ├── spec_extractor.py          # Parse specs from text + screenshots
│   ├── pricing.py                 # Fair value calculator + modifiers
│   ├── analyzer.py                # Deal score, lazy index, red flags, verdict
│   ├── message_generator.py       # Draft messages as Alex
│   ├── monitor.py                 # Background search monitoring
│   ├── telegram_bot.py            # Telegram alert sender
│   ├── models.py                  # Pydantic models for API
│   └── seed_prices.py             # Seed initial price reference data
└── frontend/
    ├── Dockerfile
    ├── package.json
    ├── vite.config.js
    ├── index.html
    ├── src/
    │   ├── App.jsx
    │   ├── main.jsx
    │   ├── api.js                 # API client (fetch wrapper with API key)
    │   ├── pages/
    │   │   ├── Dashboard.jsx
    │   │   ├── Analyze.jsx
    │   │   ├── Pipeline.jsx
    │   │   ├── Monitors.jsx
    │   │   └── Stats.jsx
    │   └── components/
    │       ├── DealScoreCard.jsx   # Full analysis display
    │       ├── PipelineCard.jsx    # Kanban card
    │       ├── VerdictBadge.jsx    # GO/MAYBE/PASS/DEAD badge
    │       ├── SpecRating.jsx      # Bar chart for spec quality
    │       ├── MessageComposer.jsx # Message draft UI
    │       ├── URLInput.jsx        # URL paste + analyze button
    │       └── Layout.jsx          # Nav sidebar + main content
    └── tailwind.config.js
```

---

## Build Order

Build in this exact order to have a working system incrementally:

### Phase 1: Core Analysis (Day 1-2)
1. `database.py` — SQLAlchemy models + create tables
2. `seed_prices.py` — populate price_references from the pricing matrix in the spec
3. `scraper.py` — fetch + parse a single Marktplaats listing URL
4. `spec_extractor.py` — extract specs from listing text
5. `pricing.py` — calculate fair value from specs
6. `analyzer.py` — deal score, lazy seller index, red flags, verdict
7. `main.py` — FastAPI with `POST /api/deals/analyze` endpoint
8. Test: paste a URL, get back a complete analysis JSON

### Phase 2: Frontend (Day 2-3)
9. Scaffold React app with Vite + Tailwind + shadcn/ui
10. `Layout.jsx` — sidebar nav with pages
11. `Analyze.jsx` + `URLInput.jsx` — paste URL, call API, show results
12. `DealScoreCard.jsx` — render full analysis (the big scorecard from spec)
13. `Pipeline.jsx` + `PipelineCard.jsx` — Kanban board
14. `Dashboard.jsx` — summary cards + quick URL input

### Phase 3: Messages + Pipeline (Day 3-4)
15. `message_generator.py` — template-based message drafting
16. `MessageComposer.jsx` — UI for generating + copying messages
17. Pipeline state management (PATCH endpoint + drag-drop UI)
18. Message history per deal

### Phase 4: Monitoring + Alerts (Day 4-5)
19. `monitor.py` — background task for checking saved searches
20. `telegram_bot.py` — send alerts
21. `Monitors.jsx` — UI for managing saved searches
22. Screenshot OCR endpoint using Claude Vision API

### Phase 5: Stats + Polish (Day 5-6)
23. `Stats.jsx` — profit charts, funnel, P&L table
24. Docker Compose setup + nginx config
25. Seed data from today's actual deals for testing

---

## Testing Data

Seed these real deals from today's evaluation session:

```python
TEST_DEALS = [
    {
        "url": "https://www.marktplaats.nl/v/computers-en-software/apple-desktops/m2366148873",
        "title": "iMac 27\" 2017 topmodel 4,2Ghz Quadcore i7 512SSD/32GB",
        "expected_verdict": "GO",
        "expected_score_range": (7.5, 9.0),
    },
    {
        "url": "https://www.marktplaats.nl/v/computers-en-software/apple-desktops/m2369130955",
        "title": "iMac (2015 4K i7 16GB Fusion)",
        "expected_verdict": "GO",
        "expected_score_range": (6.0, 8.0),
    },
    {
        "url": "https://www.marktplaats.nl/v/computers-en-software/apple-desktops/m2373409851",
        "title": "iMac 27 inch 2012",
        "expected_verdict": "DEAD",
        "expected_score_range": (0, 2.0),
    },
    {
        "url": "https://www.marktplaats.nl/v/computers-en-software/apple-macbooks/m2362532061",
        "title": "MacBook Pro 2022 M2 256GB",
        "expected_verdict": "PASS",
        "expected_score_range": (2.0, 4.0),
    },
]
```

---

## Critical Implementation Notes

1. **Marktplaats scraping is fragile** — their HTML structure changes. Use CSS selectors on the structured "Kenmerken" section which is more stable than free-text parsing.

2. **Fusion Drive detection** — if storage shows as 1.02TB, 1.12TB, 2.12TB it's almost certainly Fusion. True SSDs come in 256/512/1024/2048 GB. If a listing explicitly states "SSD" with a standard SSD size (e.g. "512SSD"), trust it.

3. **OCLP detection** — if the installed macOS version exceeds the model's max_macos in MODEL_MAP, flag as OCLP patched.

4. **RAM upgradeability** — 27" iMacs (all years) have user-upgradeable RAM. 21.5" iMacs (2012+) have SOLDERED RAM. This is critical for flip analysis — an 8GB 27" can be upgraded cheaply, an 8GB 21.5" is stuck.

5. **Price reference decay** — Mac values depreciate ~15-20% per year. The seeded price matrix should have an `updated_at` field and the pricing engine should warn if data is > 3 months old.

6. **Message rules are sacred** — ALWAYS sign as Alex, NEVER include links, ALWAYS state profitable buy price when rejecting.

7. **Travel time calculation** — use a simple Haversine distance formula from user's location to listing location. Approximate driving time as distance_km * 1.5 minutes.

8. **Single user security** — protect all API endpoints with a simple Bearer token from .env. No user registration, no login page. Just `Authorization: Bearer {API_KEY}` on all requests.
