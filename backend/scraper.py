"""Marktplaats listing scraper for FlipRadar."""

import re
import asyncio
import logging
import httpx
from bs4 import BeautifulSoup
from models import ListingData

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "nl-NL,nl;q=0.9,en;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def extract_marktplaats_id(url: str) -> str:
    """Extract listing ID (e.g., m2366148873) from URL."""
    match = re.search(r"(m\d{8,})", url)
    if match:
        return match.group(1)
    # Try extracting from path
    parts = url.rstrip("/").split("/")
    for part in reversed(parts):
        if part.startswith("m") and part[1:].isdigit():
            return part
    raise ValueError(f"Cannot extract Marktplaats ID from URL: {url}")


def parse_price(text: str) -> tuple[float | None, str]:
    """Parse price text into (amount, type)."""
    if not text:
        return None, "bieden"
    text = text.strip().lower()
    if "bieden" in text:
        return None, "bieden"
    # Match €X.XXX,XX or €X,XX or just numbers
    match = re.search(r"€?\s*([\d.]+),?(\d{2})?", text.replace(".", "").replace(",", ".") if "," in text else text)
    if match:
        try:
            price_str = text.replace("€", "").replace(" ", "").strip()
            # Handle Dutch number format: 1.250,00 -> 1250.00
            if "," in price_str and "." in price_str:
                price_str = price_str.replace(".", "").replace(",", ".")
            elif "," in price_str:
                price_str = price_str.replace(",", ".")
            price = float(re.sub(r"[^\d.]", "", price_str))
            return price, "fixed"
        except ValueError:
            pass
    return None, "bieden"


def parse_seller_years(text: str) -> int:
    """Extract seller years from text like 'X jaar op Marktplaats'."""
    match = re.search(r"(\d+)\s*jaar", text)
    return int(match.group(1)) if match else 0


def parse_listing_date(text: str) -> str | None:
    """Parse Dutch date text like 'Sinds 12 feb '26' to ISO date."""
    months = {
        "jan": "01", "feb": "02", "mrt": "03", "apr": "04",
        "mei": "05", "jun": "06", "jul": "07", "aug": "08",
        "sep": "09", "okt": "10", "nov": "11", "dec": "12",
    }
    match = re.search(r"(\d{1,2})\s+(jan|feb|mrt|apr|mei|jun|jul|aug|sep|okt|nov|dec)\s*['\u2019]?(\d{2,4})", text, re.IGNORECASE)
    if match:
        day = int(match.group(1))
        month = months.get(match.group(2).lower(), "01")
        year = match.group(3)
        if len(year) == 2:
            year = f"20{year}"
        return f"{year}-{month}-{day:02d}"
    return None


async def scrape_listing(url: str) -> ListingData:
    """Scrape a Marktplaats listing page and extract structured data."""
    marktplaats_id = extract_marktplaats_id(url)
    logger.info(f"Scraping listing {marktplaats_id} from {url}")

    async with httpx.AsyncClient(headers=HEADERS, follow_redirects=True, timeout=15.0) as client:
        response = await client.get(url)
        response.raise_for_status()

    logger.debug(f"HTTP {response.status_code}, content length: {len(response.text)}")
    soup = BeautifulSoup(response.text, "html.parser")

    # Advertisement ID — prefer embedded JSON (itemId) over URL-parsed ID
    for script in soup.find_all("script"):
        script_text = script.string or ""
        if '"itemId"' in script_text:
            item_id_match = re.search(r'"itemId"\s*:\s*"(m\d+)"', script_text)
            if item_id_match:
                marktplaats_id = item_id_match.group(1)
                logger.info(f"Advertisement ID from page JSON: {marktplaats_id}")
                break

    # Title
    title_el = soup.select_one("h1")
    title = title_el.get_text(strip=True) if title_el else ""

    # Description
    desc_el = soup.select_one("[data-testid='description']") or soup.select_one(".Description-root")
    if not desc_el:
        # Try broader selectors
        for selector in [".listing-description", "#description", "[class*='description']", "[class*='Description']"]:
            desc_el = soup.select_one(selector)
            if desc_el:
                break
    description = desc_el.get_text(strip=True) if desc_el else ""

    # Price
    price_el = soup.select_one("[data-testid='price']") or soup.select_one(".Price")
    if not price_el:
        for selector in [".price", "[class*='price']", "[class*='Price']"]:
            price_el = soup.select_one(selector)
            if price_el:
                break
    price_text = price_el.get_text(strip=True) if price_el else ""
    asking_price, price_type = parse_price(price_text)

    # Photos — extract from gallery JSON in script tags (contains all images),
    # falling back to img tags (only first image in static HTML)
    photo_urls = []
    for script in soup.find_all("script"):
        script_text = script.string or ""
        if '"imageUrls"' not in script_text:
            continue
        match = re.search(r'"imageUrls"\s*:\s*\[([^\]]+)\]', script_text)
        if match:
            try:
                import json as _json
                raw_urls = _json.loads("[" + match.group(1) + "]")
                for u in raw_urls:
                    u = u.replace("\\u002F", "/")
                    if not u.startswith("http"):
                        u = "https:" + u
                    # Use large image size rule, strip template placeholder
                    u = re.sub(r"\?rule=.*$", "?rule=ecg_mp_eps$_86", u)
                    if u not in photo_urls:
                        photo_urls.append(u)
            except Exception:
                pass
            break

    # Fallback: img tags (only finds first image from static HTML)
    if not photo_urls:
        for img in soup.select("img[src*='images.marktplaats']"):
            src = img.get("src", "")
            if src:
                if not src.startswith("http"):
                    src = "https:" + src
                if src not in photo_urls:
                    photo_urls.append(src)

    # Full page text (used by multiple extractors below)
    page_text = soup.get_text()

    # Seller info — extract from embedded JSON in script tags first (most reliable),
    # then fall back to CSS selectors and page text
    seller_name = ""
    seller_years = 0
    for script in soup.find_all("script"):
        script_text = script.string or ""
        if '"activeYears"' not in script_text:
            continue
        # Extract activeYears directly
        years_match = re.search(r'"activeYears"\s*:\s*(\d+)', script_text)
        if years_match:
            seller_years = int(years_match.group(1))
        # Extract seller name from the same seller block (name appears before activeYears)
        name_match = re.search(r'"seller"\s*:\s*\{[^}]*"name"\s*:\s*"([^"]+)"', script_text)
        if not name_match:
            # Try standalone pattern near activeYears
            name_match = re.search(r'"name"\s*:\s*"([^"]+)"[^}]*"activeYears"', script_text)
        if name_match:
            seller_name = name_match.group(1)
        if seller_name or seller_years:
            logger.info(f"Seller from JSON: name={seller_name}, years={seller_years}")
            break

    # Fallback: CSS selectors
    if not seller_name and not seller_years:
        seller_el = soup.select_one("[class*='seller']") or soup.select_one("[class*='Seller']")
        if seller_el:
            name_el = seller_el.select_one("a") or seller_el.select_one("span")
            if name_el:
                seller_name = name_el.get_text(strip=True)
            seller_text = seller_el.get_text()
            seller_years = parse_seller_years(seller_text)

    # Fallback: search page text for "X jaar op Marktplaats"
    if not seller_years:
        years_from_text = parse_seller_years(page_text)
        if years_from_text:
            seller_years = years_from_text
            logger.info(f"Seller years from page text: {seller_years}")

    # Location — extract from embedded JSON first, fall back to CSS
    location = ""
    for script in soup.find_all("script"):
        script_text = script.string or ""
        if '"cityName"' in script_text:
            city_match = re.search(r'"cityName"\s*:\s*"([^"]+)"', script_text)
            if city_match:
                location = city_match.group(1)
                logger.info(f"Location from JSON: {location}")
                break
    if not location:
        loc_el = soup.select_one("[class*='location']") or soup.select_one("[class*='Location']")
        if loc_el:
            location = loc_el.get_text(strip=True)

    # Attributes (Kenmerken section)
    attributes = {}
    for row in soup.select("[class*='Attribute'], [class*='attribute'], [class*='kenmerken'] tr, dl dt"):
        if row.name == "dt":
            dd = row.find_next_sibling("dd")
            if dd:
                attributes[row.get_text(strip=True)] = dd.get_text(strip=True)
        else:
            cells = row.select("td, span, div")
            if len(cells) >= 2:
                key = cells[0].get_text(strip=True)
                val = cells[1].get_text(strip=True)
                if key and val:
                    attributes[key] = val

    # View count and save count from page text
    view_count = 0
    save_count = 0
    view_match = re.search(r"(\d+)\s*(?:keer\s+)?(?:bekeken|views?|bezocht)", page_text, re.IGNORECASE)
    if view_match:
        view_count = int(view_match.group(1))
    save_match = re.search(r"(\d+)\s*(?:keer\s+)?(?:opgeslagen|saved|favorieten)", page_text, re.IGNORECASE)
    if save_match:
        save_count = int(save_match.group(1))

    # Listing date
    listing_date = None
    date_match = re.search(r"[Ss]inds\s+(.+?)(?:\s*[|·\n]|$)", page_text)
    if date_match:
        listing_date = parse_listing_date(date_match.group(1))

    # Condition
    condition = attributes.get("Staat", attributes.get("Conditie", ""))

    # Price reduction detection
    price_reduced = False
    for text_node in soup.find_all(string=re.compile(r"[Pp]rijs verlaagd|[Pp]rice reduced")):
        price_reduced = True
        break
    if not price_reduced and soup.select_one("[class*='price-reduced'], [class*='PriceReduced'], [class*='prijs-verlaagd']"):
        price_reduced = True

    # Shipping availability detection
    shipping_available = bool(soup.select_one("[class*='shipping'], [class*='Shipping'], [class*='verzend']"))
    if not shipping_available:
        shipping_available = any(w in page_text.lower() for w in ["verzenden mogelijk", "shipping available", "ophalen of verzenden"])

    # Category detection from URL
    listing_category = ""
    url_lower = url.lower()
    if "/apple-desktops/" in url_lower:
        listing_category = "apple_desktops"
    elif "/apple-macbooks/" in url_lower or "/apple-laptops/" in url_lower:
        listing_category = "apple_laptops"
    elif "/monitoren/" in url_lower:
        listing_category = "monitors"
    elif "/overige-desktops/" in url_lower or "/overige-laptops/" in url_lower:
        listing_category = "wrong_category"
    elif "/televisies/" in url_lower:
        listing_category = "wrong_category"
    else:
        listing_category = "other"

    logger.info(f"Scraped: title={'yes' if title else 'NO'}, price={asking_price}, "
                f"photos={len(photo_urls)}, attrs={len(attributes)}, "
                f"seller={seller_name} ({seller_years}yr), location={location}, "
                f"price_reduced={price_reduced}, shipping={shipping_available}, category={listing_category}")
    if not title:
        logger.warning("No title found — selectors may have changed")
    if not description:
        logger.warning("No description found — selectors may have changed")

    return ListingData(
        marktplaats_id=marktplaats_id,
        url=url,
        title=title,
        description=description,
        asking_price=asking_price,
        price_type=price_type,
        listing_date=listing_date,
        view_count=view_count,
        save_count=save_count,
        seller_name=seller_name,
        seller_years=seller_years,
        location=location,
        condition=condition,
        attributes=attributes,
        photo_urls=photo_urls,
        price_reduced=price_reduced,
        shipping_available=shipping_available,
        listing_category=listing_category,
    )


async def search_marktplaats(query: str, max_results: int = 20) -> list[dict]:
    """Search Marktplaats and return listing summaries."""
    search_url = f"https://www.marktplaats.nl/l/computers-en-software/apple-desktops/q/{query}/"

    async with httpx.AsyncClient(headers=HEADERS, follow_redirects=True, timeout=15.0) as client:
        await asyncio.sleep(1)  # Rate limiting
        response = await client.get(search_url)
        response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    results = []

    for item in soup.select("[class*='listing'], [class*='Listing'], article")[:max_results]:
        link = item.select_one("a[href*='/v/']")
        if not link:
            continue
        href = link.get("href", "")
        if not href.startswith("http"):
            href = f"https://www.marktplaats.nl{href}"

        title_el = item.select_one("h3, [class*='title'], [class*='Title']")
        price_el = item.select_one("[class*='price'], [class*='Price']")

        try:
            mp_id = extract_marktplaats_id(href)
        except ValueError:
            continue

        results.append({
            "marktplaats_id": mp_id,
            "url": href,
            "title": title_el.get_text(strip=True) if title_el else "",
            "price_text": price_el.get_text(strip=True) if price_el else "",
        })

    return results
