"""SQLAlchemy models and database setup for FlipRadar."""

import os
from sqlalchemy import (
    create_engine, Column, Integer, Text, Float, Boolean, ForeignKey
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///data/flipradar.db")

# Handle sqlite:/// prefix properly
if DATABASE_URL.startswith("sqlite:///") and not DATABASE_URL.startswith("sqlite:////"):
    db_path = DATABASE_URL.replace("sqlite:///", "")
    os.makedirs(os.path.dirname(db_path) if os.path.dirname(db_path) else ".", exist_ok=True)

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


class Deal(Base):
    __tablename__ = "deals"

    id = Column(Integer, primary_key=True, autoincrement=True)
    marktplaats_id = Column(Text, unique=True)
    url = Column(Text, nullable=False)
    title = Column(Text)

    # Listing metadata
    asking_price = Column(Float)
    price_type = Column(Text)
    listing_date = Column(Text)
    view_count = Column(Integer)
    save_count = Column(Integer)
    seller_name = Column(Text)
    seller_years = Column(Integer)
    location = Column(Text)
    condition = Column(Text)
    description = Column(Text)
    photos_json = Column(Text)

    # Extracted specs
    product_type = Column(Text)
    model_year = Column(Integer)
    screen_size = Column(Float)
    cpu_type = Column(Text)
    cpu_speed = Column(Text)
    cpu_cores = Column(Integer)
    ram_gb = Column(Integer)
    ram_upgradeable = Column(Boolean)
    storage_type = Column(Text)
    storage_gb = Column(Integer)
    gpu_model = Column(Text)
    gpu_vram_gb = Column(Integer)
    max_macos = Column(Text)
    has_keyboard = Column(Boolean)
    has_mouse = Column(Boolean)
    has_box = Column(Boolean)
    has_warranty = Column(Boolean)
    warranty_until = Column(Text)
    battery_health = Column(Integer)
    charge_cycles = Column(Integer)
    serial_number = Column(Text)

    # Analysis results
    deal_score = Column(Float)
    verdict = Column(Text)
    lazy_seller_index = Column(Integer)
    fair_value_low = Column(Float)
    fair_value_high = Column(Float)
    buy_target = Column(Float)
    max_bid = Column(Float)
    estimated_profit_low = Column(Float)
    estimated_profit_high = Column(Float)
    travel_minutes = Column(Integer)

    # Red flags
    red_flags_json = Column(Text)

    # User-provided context
    additional_context = Column(Text)
    user_overrides = Column(Text)

    # AI evaluation (stored for re-evaluation)
    ai_evaluation_json = Column(Text)

    # Pipeline state
    state = Column(Text, default="evaluating")
    bid_amount = Column(Float)
    buy_price = Column(Float)
    sell_price = Column(Float)
    actual_profit = Column(Float)
    notes = Column(Text)

    # Timestamps
    created_at = Column(Text, server_default="(datetime('now'))")
    updated_at = Column(Text, server_default="(datetime('now'))")
    state_changed_at = Column(Text, server_default="(datetime('now'))")
    bought_at = Column(Text)
    sold_at = Column(Text)

    messages = relationship("Message", back_populates="deal", cascade="all, delete-orphan")


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    deal_id = Column(Integer, ForeignKey("deals.id"))
    direction = Column(Text)
    content = Column(Text)
    language = Column(Text, default="nl")
    created_at = Column(Text, server_default="(datetime('now'))")

    deal = relationship("Deal", back_populates="messages")


class SearchMonitor(Base):
    __tablename__ = "search_monitors"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(Text, nullable=False)
    query = Column(Text, nullable=False)
    max_price = Column(Float)
    min_score = Column(Float, default=6.0)
    enabled = Column(Boolean, default=True)
    last_checked_at = Column(Text)
    created_at = Column(Text, server_default="(datetime('now'))")


class SeenListing(Base):
    __tablename__ = "seen_listings"

    marktplaats_id = Column(Text, primary_key=True)
    first_seen_at = Column(Text, server_default="(datetime('now'))")


class PriceReference(Base):
    __tablename__ = "price_references"

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_type = Column(Text)
    model_year = Column(Integer)
    screen_size = Column(Float)
    cpu_type = Column(Text)
    ram_gb = Column(Integer)
    storage_type = Column(Text)
    storage_gb = Column(Integer)
    fair_value_low = Column(Float)
    fair_value_high = Column(Float)
    source = Column(Text)
    updated_at = Column(Text, server_default="(datetime('now'))")


def init_db():
    Base.metadata.create_all(engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
