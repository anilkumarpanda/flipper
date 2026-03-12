"""Seed price reference data for FlipRadar."""

from database import SessionLocal, PriceReference, init_db

SEED_DATA = [
    # iMac 21.5" models
    ("imac", 2015, 21.5, "i5", 8, "hdd", 1024, 120, 180),
    ("imac", 2015, 21.5, "i5", 8, "ssd", 256, 180, 250),
    ("imac", 2015, 21.5, "i7", 16, "ssd", 512, 220, 300),
    ("imac", 2017, 21.5, "i5", 8, "fusion", 1024, 200, 280),
    ("imac", 2017, 21.5, "i5", 8, "ssd", 256, 250, 340),
    ("imac", 2017, 21.5, "i7", 16, "ssd", 512, 300, 400),
    ("imac", 2019, 21.5, "i5", 8, "fusion", 1024, 300, 400),
    ("imac", 2019, 21.5, "i5", 8, "ssd", 256, 350, 460),
    ("imac", 2019, 21.5, "i7", 16, "ssd", 512, 400, 520),

    # iMac 27" models
    ("imac", 2015, 27, "i5", 8, "fusion", 1024, 250, 350),
    ("imac", 2015, 27, "i5", 8, "ssd", 256, 300, 400),
    ("imac", 2015, 27, "i7", 16, "ssd", 512, 350, 470),
    ("imac", 2015, 27, "i7", 32, "ssd", 512, 400, 520),
    ("imac", 2017, 27, "i5", 8, "fusion", 1024, 320, 430),
    ("imac", 2017, 27, "i5", 8, "ssd", 512, 400, 530),
    ("imac", 2017, 27, "i7", 16, "fusion", 1024, 380, 500),
    ("imac", 2017, 27, "i7", 16, "ssd", 512, 450, 600),
    ("imac", 2017, 27, "i7", 32, "ssd", 512, 500, 650),
    ("imac", 2017, 27, "i7", 32, "ssd", 1024, 550, 700),
    ("imac", 2019, 27, "i5", 8, "fusion", 1024, 420, 550),
    ("imac", 2019, 27, "i5", 8, "ssd", 256, 460, 600),
    ("imac", 2019, 27, "i7", 16, "ssd", 512, 550, 720),
    ("imac", 2019, 27, "i7", 32, "ssd", 512, 600, 780),
    ("imac", 2019, 27, "i9", 32, "ssd", 1024, 700, 900),
    ("imac", 2020, 27, "i5", 8, "ssd", 256, 520, 680),
    ("imac", 2020, 27, "i5", 8, "ssd", 512, 560, 720),
    ("imac", 2020, 27, "i7", 16, "ssd", 512, 620, 800),
    ("imac", 2020, 27, "i7", 32, "ssd", 1024, 700, 900),
    ("imac", 2020, 27, "i9", 32, "ssd", 1024, 800, 1020),

    # iMac 24" Apple Silicon
    ("imac", 2021, 24, "M1", 8, "ssd", 256, 600, 780),
    ("imac", 2021, 24, "M1", 8, "ssd", 512, 680, 860),
    ("imac", 2021, 24, "M1", 16, "ssd", 512, 750, 950),
    ("imac", 2021, 24, "M1", 16, "ssd", 1024, 800, 1000),
    ("imac", 2023, 24, "M3", 8, "ssd", 256, 850, 1050),
    ("imac", 2023, 24, "M3", 8, "ssd", 512, 950, 1150),
    ("imac", 2023, 24, "M3", 16, "ssd", 512, 1050, 1280),
    ("imac", 2023, 24, "M3", 24, "ssd", 1024, 1200, 1450),

    # MacBook Air
    ("macbook_air", 2017, 13, "i5", 8, "ssd", 128, 150, 220),
    ("macbook_air", 2017, 13, "i5", 8, "ssd", 256, 180, 260),
    ("macbook_air", 2018, 13, "i5", 8, "ssd", 128, 200, 290),
    ("macbook_air", 2018, 13, "i5", 8, "ssd", 256, 240, 340),
    ("macbook_air", 2019, 13, "i5", 8, "ssd", 128, 230, 320),
    ("macbook_air", 2019, 13, "i5", 8, "ssd", 256, 270, 370),
    ("macbook_air", 2020, 13, "i5", 8, "ssd", 256, 350, 460),
    ("macbook_air", 2020, 13, "i5", 8, "ssd", 512, 400, 520),
    ("macbook_air", 2020, 13, "M1", 8, "ssd", 256, 480, 620),
    ("macbook_air", 2020, 13, "M1", 8, "ssd", 512, 550, 700),
    ("macbook_air", 2020, 13, "M1", 16, "ssd", 512, 620, 780),
    ("macbook_air", 2022, 13, "M2", 8, "ssd", 256, 680, 850),
    ("macbook_air", 2022, 13, "M2", 8, "ssd", 512, 750, 930),
    ("macbook_air", 2022, 13, "M2", 16, "ssd", 512, 820, 1000),
    ("macbook_air", 2024, 13, "M3", 8, "ssd", 256, 850, 1050),
    ("macbook_air", 2024, 13, "M3", 16, "ssd", 512, 1000, 1200),
    ("macbook_air", 2024, 15, "M3", 8, "ssd", 256, 950, 1150),
    ("macbook_air", 2024, 15, "M3", 16, "ssd", 512, 1100, 1320),

    # MacBook Pro 13"
    ("macbook_pro", 2015, 13, "i5", 8, "ssd", 128, 150, 230),
    ("macbook_pro", 2015, 13, "i5", 8, "ssd", 256, 180, 270),
    ("macbook_pro", 2016, 13, "i5", 8, "ssd", 256, 180, 280),
    ("macbook_pro", 2017, 13, "i5", 8, "ssd", 128, 190, 280),
    ("macbook_pro", 2017, 13, "i5", 8, "ssd", 256, 220, 330),
    ("macbook_pro", 2018, 13, "i5", 8, "ssd", 256, 300, 420),
    ("macbook_pro", 2018, 13, "i7", 16, "ssd", 512, 400, 530),
    ("macbook_pro", 2019, 13, "i5", 8, "ssd", 128, 320, 430),
    ("macbook_pro", 2019, 13, "i5", 8, "ssd", 256, 350, 470),
    ("macbook_pro", 2020, 13, "M1", 8, "ssd", 256, 500, 650),
    ("macbook_pro", 2020, 13, "M1", 8, "ssd", 512, 560, 720),
    ("macbook_pro", 2020, 13, "M1", 16, "ssd", 512, 620, 790),
    ("macbook_pro", 2022, 13, "M2", 8, "ssd", 256, 620, 800),
    ("macbook_pro", 2022, 13, "M2", 8, "ssd", 512, 680, 860),

    # MacBook Pro 15"/16"
    ("macbook_pro", 2015, 15, "i7", 16, "ssd", 256, 230, 340),
    ("macbook_pro", 2015, 15, "i7", 16, "ssd", 512, 280, 400),
    ("macbook_pro", 2016, 15, "i7", 16, "ssd", 256, 260, 370),
    ("macbook_pro", 2016, 15, "i7", 16, "ssd", 512, 300, 430),
    ("macbook_pro", 2017, 15, "i7", 16, "ssd", 256, 300, 420),
    ("macbook_pro", 2017, 15, "i7", 16, "ssd", 512, 340, 470),
    ("macbook_pro", 2018, 15, "i7", 16, "ssd", 256, 380, 510),
    ("macbook_pro", 2018, 15, "i7", 16, "ssd", 512, 430, 570),
    ("macbook_pro", 2018, 15, "i7", 32, "ssd", 512, 500, 650),
    ("macbook_pro", 2019, 16, "i7", 16, "ssd", 512, 500, 680),
    ("macbook_pro", 2019, 16, "i9", 32, "ssd", 1024, 650, 850),

    # MacBook Pro 14"/16" Apple Silicon
    ("macbook_pro", 2021, 14, "M1 Pro", 16, "ssd", 512, 900, 1150),
    ("macbook_pro", 2021, 14, "M1 Pro", 16, "ssd", 1024, 1000, 1280),
    ("macbook_pro", 2021, 14, "M1 Max", 32, "ssd", 1024, 1200, 1500),
    ("macbook_pro", 2021, 16, "M1 Pro", 16, "ssd", 512, 1050, 1350),
    ("macbook_pro", 2021, 16, "M1 Max", 32, "ssd", 1024, 1300, 1650),
    ("macbook_pro", 2023, 14, "M2 Pro", 16, "ssd", 512, 1150, 1450),
    ("macbook_pro", 2023, 14, "M2 Max", 32, "ssd", 1024, 1500, 1850),
    ("macbook_pro", 2023, 16, "M2 Pro", 16, "ssd", 512, 1350, 1700),
    ("macbook_pro", 2023, 16, "M2 Max", 32, "ssd", 1024, 1700, 2100),
    ("macbook_pro", 2023, 14, "M3", 8, "ssd", 512, 1100, 1350),
    ("macbook_pro", 2023, 14, "M3 Pro", 18, "ssd", 512, 1300, 1600),
    ("macbook_pro", 2023, 16, "M3 Pro", 18, "ssd", 512, 1500, 1850),
    ("macbook_pro", 2023, 16, "M3 Max", 36, "ssd", 1024, 2000, 2500),

    # Mac Mini
    ("mac_mini", 2018, None, "i3", 8, "ssd", 128, 180, 260),
    ("mac_mini", 2018, None, "i5", 8, "ssd", 256, 220, 320),
    ("mac_mini", 2018, None, "i7", 16, "ssd", 512, 300, 420),
    ("mac_mini", 2020, None, "M1", 8, "ssd", 256, 350, 470),
    ("mac_mini", 2020, None, "M1", 8, "ssd", 512, 400, 530),
    ("mac_mini", 2020, None, "M1", 16, "ssd", 512, 450, 580),
    ("mac_mini", 2023, None, "M2", 8, "ssd", 256, 400, 530),
    ("mac_mini", 2023, None, "M2", 8, "ssd", 512, 460, 600),
    ("mac_mini", 2023, None, "M2 Pro", 16, "ssd", 512, 600, 780),
]


def seed_prices():
    """Insert price references, skipping duplicates."""
    db = SessionLocal()
    added = 0
    try:
        for row in SEED_DATA:
            product_type, model_year, screen_size, cpu_type, ram_gb, storage_type, storage_gb, fair_low, fair_high = row

            existing = db.query(PriceReference).filter(
                PriceReference.product_type == product_type,
                PriceReference.model_year == model_year,
                PriceReference.screen_size == screen_size,
                PriceReference.cpu_type == cpu_type,
                PriceReference.ram_gb == ram_gb,
                PriceReference.storage_type == storage_type,
                PriceReference.storage_gb == storage_gb,
            ).first()

            if existing:
                existing.fair_value_low = fair_low
                existing.fair_value_high = fair_high
            else:
                db.add(PriceReference(
                    product_type=product_type,
                    model_year=model_year,
                    screen_size=screen_size,
                    cpu_type=cpu_type,
                    ram_gb=ram_gb,
                    storage_type=storage_type,
                    storage_gb=storage_gb,
                    fair_value_low=fair_low,
                    fair_value_high=fair_high,
                    source="manual",
                ))
                added += 1

        db.commit()
        print(f"Seeded {added} new price references ({len(SEED_DATA)} total entries)")
    finally:
        db.close()


if __name__ == "__main__":
    init_db()
    seed_prices()
