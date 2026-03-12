"""Extract Mac specs from listing text and screenshots."""

import re
import os
import logging
from models import ExtractedSpecs, ListingData, PhotoAnalysis

logger = logging.getLogger(__name__)

MODEL_MAP = {
    # iMac 21.5"
    "iMac16,1": {"name": "iMac 21.5\" Late 2015", "max_macos": "Monterey", "screen": 21.5},
    "iMac16,2": {"name": "iMac 21.5\" 4K Late 2015", "max_macos": "Monterey", "screen": 21.5},
    "iMac18,1": {"name": "iMac 21.5\" 2017", "max_macos": "Ventura", "screen": 21.5},
    "iMac18,2": {"name": "iMac 21.5\" 4K 2017", "max_macos": "Ventura", "screen": 21.5},
    "iMac19,2": {"name": "iMac 21.5\" 4K 2019", "max_macos": "Sequoia", "screen": 21.5},
    # iMac 27"
    "iMac17,1": {"name": "iMac 27\" 5K Late 2015", "max_macos": "Monterey", "screen": 27},
    "iMac18,3": {"name": "iMac 27\" 5K 2017", "max_macos": "Ventura", "screen": 27},
    "iMac19,1": {"name": "iMac 27\" 5K 2019", "max_macos": "Sequoia", "screen": 27},
    "iMac20,1": {"name": "iMac 27\" 5K 2020", "max_macos": "Sequoia", "screen": 27},
    "iMac20,2": {"name": "iMac 27\" 5K 2020", "max_macos": "Sequoia", "screen": 27},
    # iMac M1/M2/M3
    "iMac21,1": {"name": "iMac 24\" M1 2021", "max_macos": "Sequoia", "screen": 24},
    "iMac21,2": {"name": "iMac 24\" M1 2021", "max_macos": "Sequoia", "screen": 24},
    "Mac15,4": {"name": "iMac 24\" M3 2023", "max_macos": "Sequoia", "screen": 24},
    "Mac15,5": {"name": "iMac 24\" M3 2023", "max_macos": "Sequoia", "screen": 24},
    # MacBook Air
    "MacBookAir10,1": {"name": "MacBook Air M1 2020", "max_macos": "Sequoia", "screen": 13.3},
    "Mac14,2": {"name": "MacBook Air M2 2022", "max_macos": "Sequoia", "screen": 13.6},
    "Mac15,12": {"name": "MacBook Air M3 2024", "max_macos": "Sequoia", "screen": 13.6},
    "Mac15,13": {"name": "MacBook Air M3 15\" 2024", "max_macos": "Sequoia", "screen": 15.3},
    # MacBook Pro
    "MacBookPro14,1": {"name": "MacBook Pro 13\" 2017", "max_macos": "Ventura", "screen": 13},
    "MacBookPro14,2": {"name": "MacBook Pro 13\" 2017 TB", "max_macos": "Ventura", "screen": 13},
    "MacBookPro14,3": {"name": "MacBook Pro 15\" 2017", "max_macos": "Ventura", "screen": 15},
    "MacBookPro15,1": {"name": "MacBook Pro 15\" 2018/2019", "max_macos": "Sequoia", "screen": 15},
    "MacBookPro15,2": {"name": "MacBook Pro 13\" 2018/2019 TB", "max_macos": "Sequoia", "screen": 13},
    "MacBookPro16,1": {"name": "MacBook Pro 16\" 2019", "max_macos": "Sequoia", "screen": 16},
    "MacBookPro16,2": {"name": "MacBook Pro 13\" 2020", "max_macos": "Sequoia", "screen": 13},
    "MacBookPro17,1": {"name": "MacBook Pro 13\" M1 2020", "max_macos": "Sequoia", "screen": 13.3},
    "Mac14,7": {"name": "MacBook Pro 13\" M2 2022", "max_macos": "Sequoia", "screen": 13.3},
    "Mac14,5": {"name": "MacBook Pro 14\" M2 Pro 2023", "max_macos": "Sequoia", "screen": 14.2},
    "Mac14,6": {"name": "MacBook Pro 16\" M2 Pro/Max 2023", "max_macos": "Sequoia", "screen": 16.2},
    "Mac15,3": {"name": "MacBook Pro 14\" M3 2023", "max_macos": "Sequoia", "screen": 14.2},
    "Mac15,6": {"name": "MacBook Pro 14\" M3 Pro 2023", "max_macos": "Sequoia", "screen": 14.2},
    "Mac15,8": {"name": "MacBook Pro 16\" M3 Pro 2023", "max_macos": "Sequoia", "screen": 16.2},
    "Mac15,10": {"name": "MacBook Pro 14\" M3 Max 2023", "max_macos": "Sequoia", "screen": 14.2},
    "Mac15,11": {"name": "MacBook Pro 16\" M3 Max 2023", "max_macos": "Sequoia", "screen": 16.2},
}

# Max macOS by model year for rough estimation
MAX_MACOS_BY_YEAR = {
    2012: "Catalina",
    2013: "Big Sur",
    2014: "Big Sur",
    2015: "Monterey",
    2016: "Monterey",
    2017: "Ventura",
    2018: "Sequoia",
    2019: "Sequoia",
    2020: "Sequoia",
    2021: "Sequoia",
    2022: "Sequoia",
    2023: "Sequoia",
    2024: "Sequoia",
}


def extract_specs_from_listing(listing: ListingData) -> ExtractedSpecs:
    """Parse specs from listing title, description, and attributes."""
    text = f"{listing.title} {listing.description}".lower()
    attrs_text = " ".join(f"{k} {v}" for k, v in listing.attributes.items()).lower()
    full_text = f"{text} {attrs_text}"

    specs = ExtractedSpecs()

    # Product type
    if "macbook pro" in full_text:
        specs.product_type = "macbook_pro"
    elif "macbook air" in full_text:
        specs.product_type = "macbook_air"
    elif "macbook" in full_text:
        specs.product_type = "macbook_pro"
    elif "imac" in full_text:
        specs.product_type = "imac"
    elif "mac mini" in full_text:
        specs.product_type = "mac_mini"
    elif "mac studio" in full_text:
        specs.product_type = "mac_studio"
    elif "monitor" in full_text or "display" in full_text:
        specs.product_type = "monitor"
    else:
        specs.product_type = "other"

    # Model year
    year_match = re.search(r"(?:20)(1[2-9]|2[0-5])", full_text)
    if not year_match:
        year_match = re.search(r"(201[2-9]|202[0-5])", full_text)
    if year_match:
        year_str = year_match.group(0)
        if len(year_str) == 2:
            year_str = f"20{year_str}"
        specs.model_year = int(year_str)

    # Screen size
    screen_match = re.search(r'(13[.,]?[36]?|14[.,]?[2]?|15[.,]?[36]?|16[.,]?[2]?|21[.,]5|24|27)\s*["\'\u2033\-\s]?\s*(?:inch|"|\'\u2033)?', full_text)
    if screen_match:
        size_str = screen_match.group(1).replace(",", ".")
        try:
            specs.screen_size = float(size_str)
        except ValueError:
            pass

    # CPU type
    cpu_patterns = [
        (r"\b(m[1-4])\s*(pro|max|ultra)?\b", lambda m: f"{m.group(1).upper()}{(' ' + m.group(2).capitalize()) if m.group(2) else ''}"),
        (r"\b(i[3579])\b", lambda m: m.group(1)),
    ]
    for pattern, formatter in cpu_patterns:
        cpu_match = re.search(pattern, full_text, re.IGNORECASE)
        if cpu_match:
            specs.cpu_type = formatter(cpu_match)
            break

    # CPU speed
    speed_match = re.search(r"(\d[.,]\d+)\s*ghz", full_text, re.IGNORECASE)
    if speed_match:
        specs.cpu_speed = speed_match.group(0).strip()

    # CPU cores
    cores_match = re.search(r"(\d+)[- ]?core", full_text, re.IGNORECASE)
    if not cores_match:
        cores_match = re.search(r"(quad|dual|hexa|octa)", full_text, re.IGNORECASE)
        if cores_match:
            core_map = {"dual": 2, "quad": 4, "hexa": 6, "octa": 8}
            specs.cpu_cores = core_map.get(cores_match.group(1).lower())
    else:
        specs.cpu_cores = int(cores_match.group(1))

    # RAM
    ram_match = re.search(r"(\d{1,3})\s*gb\s*(?:ram|geheugen|ddr|memory)", full_text, re.IGNORECASE)
    if not ram_match:
        ram_match = re.search(r"(?:ram|geheugen|memory)\s*(\d{1,3})\s*gb", full_text, re.IGNORECASE)
    if not ram_match:
        # Try pattern like /32GB or 32GB in title context
        ram_match = re.search(r"[/\s](\d{1,3})gb\b", full_text, re.IGNORECASE)
    if ram_match:
        ram = int(ram_match.group(1))
        if ram in (4, 8, 16, 32, 64, 128):
            specs.ram_gb = ram

    # RAM upgradeability
    if specs.product_type == "imac" and specs.screen_size:
        specs.ram_upgradeable = specs.screen_size >= 27

    # Storage
    storage_match = re.search(r"(\d+)\s*(?:gb|tb)\s*(?:ssd|fusion|hdd|flash|opslag|storage)", full_text, re.IGNORECASE)
    if not storage_match:
        storage_match = re.search(r"(?:ssd|fusion|hdd)\s*(\d+)\s*(?:gb|tb)", full_text, re.IGNORECASE)
    if not storage_match:
        storage_match = re.search(r"(\d+)\s*(?:ssd|hdd)", full_text, re.IGNORECASE)

    if storage_match:
        size_str = storage_match.group(0).lower()
        size_num = int(storage_match.group(1))
        if "tb" in size_str:
            size_num *= 1024
        specs.storage_gb = size_num

        # Determine storage type
        if "fusion" in size_str:
            specs.storage_type = "fusion"
        elif "hdd" in size_str:
            specs.storage_type = "hdd"
        elif "ssd" in size_str or "flash" in size_str:
            specs.storage_type = "ssd"
        else:
            specs.storage_type = "unknown"

        # Fusion Drive detection: unusual sizes like 1024+24/32/128 = 1048/1056/1152
        if specs.storage_gb and specs.storage_type != "fusion":
            fusion_sizes = [1024 + 24, 1024 + 32, 1024 + 128, 2048 + 128, 1020, 1100, 1120, 1150, 2100, 2120, 3000]
            if specs.storage_gb in fusion_sizes or (1000 < specs.storage_gb < 1024) or (1024 < specs.storage_gb < 1200) or (2048 < specs.storage_gb < 2200):
                specs.storage_type = "fusion"

    # Full-text Fusion Drive override: if the description explicitly mentions "fusion"
    # (e.g. "Fusion Drive"), trust that over a title like "512SSD" which sellers often get wrong
    if specs.storage_type != "fusion" and re.search(r"fusion\s*drive?", full_text, re.IGNORECASE):
        logger.info(f"Overriding storage_type '{specs.storage_type}' → 'fusion' (description mentions Fusion Drive)")
        specs.storage_type = "fusion"

    # GPU
    gpu_match = re.search(r"(radeon\s*pro?\s*\d+[xX]?|intel\s*iris|intel\s*hd|amd\s*\w+|nvidia\s*\w+)", full_text, re.IGNORECASE)
    if gpu_match:
        specs.gpu_model = gpu_match.group(1).strip()

    gpu_vram_match = re.search(r"(\d+)\s*gb\s*(?:vram|video|graphics|gpu)", full_text, re.IGNORECASE)
    if gpu_vram_match:
        specs.gpu_vram_gb = int(gpu_vram_match.group(1))

    # Max macOS estimation
    if specs.model_year and not specs.max_macos:
        specs.max_macos = MAX_MACOS_BY_YEAR.get(specs.model_year)

    # Accessories detection
    box_words = ["doos", "box", "verpakking", "original box"]
    specs.has_box = any(w in full_text for w in box_words)

    # Keyboard/mouse only relevant for iMac (desktops ship without peripherals)
    if specs.product_type == "imac":
        keyboard_words = ["toetsenbord", "keyboard", "magic keyboard"]
        mouse_words = ["muis", "mouse", "magic mouse", "trackpad"]
        specs.has_keyboard = any(w in full_text for w in keyboard_words)
        specs.has_mouse = any(w in full_text for w in mouse_words)

    # Warranty
    warranty_words = ["garantie", "warranty", "applecare"]
    specs.has_warranty = any(w in full_text for w in warranty_words)

    # Battery (MacBooks)
    battery_match = re.search(r"(?:battery|batterij|accu)\s*(?:health|gezondheid|capaciteit)?\s*:?\s*(\d{1,3})\s*%", full_text, re.IGNORECASE)
    if battery_match:
        specs.battery_health = int(battery_match.group(1))

    cycles_match = re.search(r"(\d{1,4})\s*(?:cycles?|cycli|laadcycli)", full_text, re.IGNORECASE)
    if cycles_match:
        specs.charge_cycles = int(cycles_match.group(1))

    # Serial number
    serial_match = re.search(r"\b([A-Z0-9]{10,12})\b", f"{listing.title} {listing.description}")
    if serial_match:
        candidate = serial_match.group(1)
        # Basic validation: Apple serials are alphanumeric, 10-12 chars
        if len(candidate) >= 10 and not candidate.isdigit():
            specs.serial_number = candidate

    # Fusion Drive assumption: pre-2020 iMacs without explicit SSD mention almost always have Fusion Drives
    if specs.storage_type in (None, "unknown") and specs.product_type == "imac" and specs.model_year and specs.model_year <= 2019:
        specs.storage_type = "fusion"
        specs.storage_gb = specs.storage_gb or 1024  # Default assumption: 1TB Fusion
        logger.info(f"Assumed Fusion Drive for iMac {specs.model_year} (no storage type in listing)")

    found = {k: v for k, v in specs.model_dump().items() if v is not None}
    missing = [k for k, v in specs.model_dump().items() if v is None]
    logger.info(f"Spec extraction: {len(found)}/{len(found)+len(missing)} fields found")
    logger.debug(f"Found: {found}")
    logger.debug(f"Missing: {missing}")

    return specs


async def extract_specs_from_screenshot(image_bytes: bytes) -> ExtractedSpecs:
    """Send About This Mac screenshot to Claude Vision API for OCR."""
    import anthropic
    import json

    logger.info(f"OCR: sending {len(image_bytes)} bytes to Claude Vision")
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

    import base64
    image_b64 = base64.b64encode(image_bytes).decode("utf-8")

    message = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1024,
        messages=[{
            "role": "user",
            "content": [
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": "image/png",
                        "data": image_b64,
                    },
                },
                {
                    "type": "text",
                    "text": """Extract the following from this macOS About This Mac screenshot:
- Model name and year
- Processor (chip, speed, cores)
- Memory (GB, speed, type)
- Graphics/GPU
- Serial number
- macOS version
- Storage (if visible: type and capacity)

Return as JSON with these keys:
{
  "product_type": "imac" or "macbook_pro" or "macbook_air" or "mac_mini",
  "model_year": integer,
  "screen_size": float or null,
  "cpu_type": "i5" or "i7" or "M1" etc,
  "cpu_speed": "3.4 GHz" or null,
  "cpu_cores": integer or null,
  "ram_gb": integer,
  "gpu_model": string or null,
  "gpu_vram_gb": integer or null,
  "max_macos": string or null,
  "serial_number": string or null,
  "storage_type": "ssd" or "fusion" or "hdd" or null,
  "storage_gb": integer or null
}"""
                },
            ],
        }],
    )

    response_text = message.content[0].text
    logger.debug(f"OCR response: {response_text[:200]}")
    # Extract JSON from response
    json_match = re.search(r"\{[^{}]+\}", response_text, re.DOTALL)
    if json_match:
        data = json.loads(json_match.group(0))
        result = ExtractedSpecs(**{k: v for k, v in data.items() if v is not None})
        logger.info(f"OCR extracted: {sum(1 for v in result.model_dump().values() if v is not None)} fields")
        return result

    logger.warning("OCR: no JSON found in response")
    return ExtractedSpecs()


async def extract_specs_from_photos(
    photo_urls: list[str],
    max_photos: int = 5,
    extra_images: list[tuple[str, bytes]] | None = None,
) -> PhotoAnalysis:
    """Analyze listing photos with Claude Vision to extract specs and detect defects.

    Downloads listing photos and sends them to Claude Vision to:
    1. Extract model details visible in photos (model name, year, RAM, serial, battery condition)
    2. Detect visible defects (scratches, dents, screen damage, etc.)

    Args:
        photo_urls: URLs of listing photos to download.
        max_photos: Max photos to download from URLs.
        extra_images: Additional user-uploaded images as (content_type, bytes) tuples.
    """
    import anthropic
    import json
    import base64
    import httpx

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        logger.warning("Photo analysis skipped: ANTHROPIC_API_KEY not configured")
        return PhotoAnalysis()

    if not photo_urls and not extra_images:
        return PhotoAnalysis()

    # Download photos from URLs
    images = []
    if photo_urls:
        async with httpx.AsyncClient(timeout=10.0) as client:
            for url in photo_urls[:max_photos]:
                try:
                    resp = await client.get(url)
                    if resp.status_code == 200:
                        ct = resp.headers.get("content-type", "image/jpeg")
                        images.append((ct, resp.content))
                except Exception as e:
                    logger.debug(f"Failed to download photo {url}: {e}")

    # Add user-uploaded images
    if extra_images:
        images.extend(extra_images)
        logger.info(f"Added {len(extra_images)} user-uploaded images to photo analysis")

    if not images:
        logger.warning("Photo analysis: no images downloaded")
        return PhotoAnalysis()

    logger.info(f"Photo analysis: sending {len(images)} images to Claude Vision")

    try:
        client = anthropic.AsyncAnthropic(api_key=api_key)

        content = []
        for ct, img_bytes in images:
            b64 = base64.b64encode(img_bytes).decode("utf-8")
            content.append({
                "type": "image",
                "source": {"type": "base64", "media_type": ct, "data": b64},
            })

        content.append({
            "type": "text",
            "text": """You are analyzing photos of a second-hand Apple Mac listing. Examine ALL photos carefully.

## Task 1: Extract visible specs
Look for any visible information about the Mac in the photos (About This Mac screens, stickers, labels, system info):
- Model name (e.g. "MacBook Pro", "iMac")
- Model year
- RAM (GB)
- Serial number
- Battery condition/health percentage
- Storage info
- CPU info

Only include specs you can actually READ from the photos. Do not guess.

## Task 2: Detect defects
Look carefully at ALL photos for any visible damage or wear:
- Scratches, dents, or dings on the body
- Screen damage (cracks, dead pixels, discoloration, bright spots)
- Keyboard wear or missing keys
- Port damage
- Stains, yellowing, or discoloration
- Missing parts or components
- Signs of liquid damage
- Worn rubber feet or base

## Task 3: Condition notes
General observations about the Mac's condition based on photos.

Respond with ONLY valid JSON:
{
  "specs": {
    "product_type": "imac" or "macbook_pro" or "macbook_air" or "mac_mini" or null,
    "model_year": integer or null,
    "ram_gb": integer or null,
    "serial_number": "string" or null,
    "battery_health": integer (percentage) or null,
    "cpu_type": "string" or null,
    "storage_gb": integer or null,
    "storage_type": "ssd" or "fusion" or "hdd" or null,
    "screen_size": float or null
  },
  "defects": ["list of specific defects found"],
  "condition_notes": ["list of general condition observations"]
}

If no specs are visible, return empty specs. If no defects found, return empty defects list."""
        })

        message = await client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1024,
            messages=[{"role": "user", "content": content}],
        )

        response_text = message.content[0].text
        logger.debug(f"Photo analysis response: {response_text[:300]}")

        json_match = re.search(r"\{[\s\S]*\}", response_text)
        if json_match:
            data = json.loads(json_match.group(0))
            specs = {k: v for k, v in data.get("specs", {}).items() if v is not None}
            defects = data.get("defects", [])
            condition = data.get("condition_notes", [])

            logger.info(
                f"Photo analysis: {len(specs)} specs extracted, "
                f"{len(defects)} defects, {len(condition)} condition notes"
            )
            return PhotoAnalysis(
                specs_extracted=specs,
                defects_detected=defects,
                condition_notes=condition,
                photos_analyzed=len(images),
            )

        logger.warning("Photo analysis: no JSON found in response")
        return PhotoAnalysis(photos_analyzed=len(images))

    except Exception as e:
        logger.error(f"Photo analysis failed: {e}")
        return PhotoAnalysis()
