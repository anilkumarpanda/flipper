"""Pre-purchase verification checklist for FlipRadar.

Generates a context-aware checklist based on extracted specs and listing data.
Each item has a priority level and automated verification status where possible.
"""

import logging
from models import ExtractedSpecs, ListingData

logger = logging.getLogger(__name__)


def generate_checklist(specs: ExtractedSpecs, listing: ListingData) -> list[dict]:
    """Generate a pre-purchase verification checklist based on specs.

    Returns list of:
    {
        "category": str,       # identity, condition, functionality, accessories, seller
        "item": str,           # What to check
        "priority": str,       # critical, important, nice_to_have
        "how": str,            # How to verify
        "automated": bool,     # Can be verified from listing data
        "status": str,         # pass, fail, unknown
    }
    """
    checks = []

    # --- IDENTITY CHECKS (critical) ---
    checks.append({
        "category": "identity",
        "item": "Verify serial number matches About This Mac",
        "priority": "critical",
        "how": "Ask seller for About This Mac screenshot. Compare serial to listing.",
        "automated": specs.serial_number is not None,
        "status": "pass" if specs.serial_number else "unknown",
    })
    checks.append({
        "category": "identity",
        "item": "Check serial on checkcoverage.apple.com",
        "priority": "critical",
        "how": "Enter serial at checkcoverage.apple.com to verify model, warranty, and activation lock status.",
        "automated": False,
        "status": "unknown",
    })
    checks.append({
        "category": "identity",
        "item": "Verify no Activation Lock / iCloud lock",
        "priority": "critical",
        "how": "Ensure iCloud is signed out. System Preferences > Apple ID should show sign-in option.",
        "automated": False,
        "status": "unknown",
    })

    # --- CONDITION CHECKS ---
    if specs.product_type in ("macbook_pro", "macbook_air"):
        checks.append({
            "category": "condition",
            "item": "Check battery health percentage",
            "priority": "critical",
            "how": "System Information > Power > Battery Health. Must be > 80%.",
            "automated": specs.battery_health is not None,
            "status": "pass" if specs.battery_health and specs.battery_health >= 80
                    else "fail" if specs.battery_health else "unknown",
        })
        checks.append({
            "category": "condition",
            "item": "Check battery cycle count",
            "priority": "important",
            "how": "System Information > Power > Cycle Count. Under 500 preferred.",
            "automated": specs.charge_cycles is not None,
            "status": "pass" if specs.charge_cycles and specs.charge_cycles <= 500
                    else "fail" if specs.charge_cycles else "unknown",
        })

    checks.append({
        "category": "condition",
        "item": "Inspect screen for dead pixels, scratches, delamination",
        "priority": "critical",
        "how": "Open white image full-screen, look for dark spots. Check edges for delamination.",
        "automated": False,
        "status": "unknown",
    })

    # Cosmetic check
    checks.append({
        "category": "condition",
        "item": "Inspect case for dents, scratches, and discoloration",
        "priority": "important",
        "how": "Check all sides, bottom, and hinge (MacBooks). Note any damage for resale pricing.",
        "automated": False,
        "status": "unknown",
    })

    # --- FUNCTIONALITY CHECKS ---
    checks.append({
        "category": "functionality",
        "item": "Test all USB/Thunderbolt ports",
        "priority": "important",
        "how": "Plug USB drive into each port, verify recognition.",
        "automated": False,
        "status": "unknown",
    })
    checks.append({
        "category": "functionality",
        "item": "Test WiFi and Bluetooth",
        "priority": "important",
        "how": "Connect to WiFi, pair a Bluetooth device.",
        "automated": False,
        "status": "unknown",
    })
    checks.append({
        "category": "functionality",
        "item": "Test speakers and microphone",
        "priority": "nice_to_have",
        "how": "Play audio, record voice memo.",
        "automated": False,
        "status": "unknown",
    })

    # Storage verification — critical for Fusion Drive risk
    if specs.storage_type in ("fusion", "unknown", None):
        checks.append({
            "category": "functionality",
            "item": "VERIFY storage type is SSD (not Fusion Drive)",
            "priority": "critical",
            "how": "System Information > Storage. Check if disk shows as 'APPLE SSD' (pure SSD) or 'Fusion Drive'.",
            "automated": False,
            "status": "unknown",
        })

    # Keyboard check for butterfly era
    if specs.product_type in ("macbook_pro", "macbook_air") and specs.model_year and 2016 <= specs.model_year <= 2019:
        checks.append({
            "category": "functionality",
            "item": "Test ALL keyboard keys thoroughly (butterfly keyboard era)",
            "priority": "critical",
            "how": "Type long text, check for sticky/double/missing keystrokes. Known failure model.",
            "automated": False,
            "status": "unknown",
        })

    # --- ACCESSORIES ---
    if specs.product_type == "imac":
        checks.append({
            "category": "accessories",
            "item": "Verify Apple keyboard included and working",
            "priority": "important",
            "how": "Check keyboard model, pair via Bluetooth, test all keys.",
            "automated": specs.has_keyboard is True,
            "status": "pass" if specs.has_keyboard else "unknown",
        })
        checks.append({
            "category": "accessories",
            "item": "Verify Apple mouse/trackpad included",
            "priority": "important",
            "how": "Check mouse model, pair, test tracking and click.",
            "automated": specs.has_mouse is True,
            "status": "pass" if specs.has_mouse else "unknown",
        })

    checks.append({
        "category": "accessories",
        "item": "Verify power cable/adapter included",
        "priority": "critical",
        "how": "Check for original power cable. Third-party adapters reduce value.",
        "automated": False,
        "status": "unknown",
    })

    if specs.has_box:
        checks.append({
            "category": "accessories",
            "item": "Verify original box present",
            "priority": "nice_to_have",
            "how": "Check serial on box matches device. Original box adds EUR30 resale value.",
            "automated": True,
            "status": "pass",
        })

    # --- SELLER VERIFICATION ---
    checks.append({
        "category": "seller",
        "item": "Ask reason for selling",
        "priority": "nice_to_have",
        "how": "Ask casually. 'Upgrade', 'moving', 'clearing out' are good. 'It's slow' or 'crashes' are bad.",
        "automated": False,
        "status": "unknown",
    })

    # Summary
    critical_count = sum(1 for c in checks if c["priority"] == "critical")
    unknown_count = sum(1 for c in checks if c["status"] == "unknown")
    logger.info(f"Generated checklist: {len(checks)} items, {critical_count} critical, {unknown_count} unknown")

    return checks
