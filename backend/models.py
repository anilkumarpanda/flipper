"""Pydantic models for FlipRadar API."""

from pydantic import BaseModel
from typing import Optional


class AnalyzeRequest(BaseModel):
    url: str
    additional_context: Optional[str] = None


class DealUpdate(BaseModel):
    state: Optional[str] = None
    bid_amount: Optional[float] = None
    buy_price: Optional[float] = None
    sell_price: Optional[float] = None
    actual_profit: Optional[float] = None
    notes: Optional[str] = None
    bought_at: Optional[str] = None
    sold_at: Optional[str] = None


class MessageRequest(BaseModel):
    template: str = "opening_bid_low"
    language: str = "nl"
    bid_amount: Optional[float] = None


class MonitorCreate(BaseModel):
    name: str
    query: str
    max_price: Optional[float] = None
    min_score: float = 6.0


class MonitorUpdate(BaseModel):
    name: Optional[str] = None
    query: Optional[str] = None
    max_price: Optional[float] = None
    min_score: Optional[float] = None
    enabled: Optional[bool] = None


class ExtractedSpecs(BaseModel):
    product_type: Optional[str] = None
    model_year: Optional[int] = None
    screen_size: Optional[float] = None
    cpu_type: Optional[str] = None
    cpu_speed: Optional[str] = None
    cpu_cores: Optional[int] = None
    ram_gb: Optional[int] = None
    ram_upgradeable: Optional[bool] = None
    storage_type: Optional[str] = None
    storage_gb: Optional[int] = None
    gpu_model: Optional[str] = None
    gpu_vram_gb: Optional[int] = None
    max_macos: Optional[str] = None
    has_keyboard: Optional[bool] = None
    has_mouse: Optional[bool] = None
    has_box: Optional[bool] = None
    has_warranty: Optional[bool] = None
    battery_health: Optional[int] = None
    charge_cycles: Optional[int] = None
    serial_number: Optional[str] = None


class PriceEstimate(BaseModel):
    fair_value_low: float
    fair_value_high: float
    buy_target: float
    sweet_spot: float
    max_bid: float
    estimated_profit_low: float
    estimated_profit_high: float
    warnings: list[str] = []


class ListingData(BaseModel):
    marktplaats_id: str
    url: str
    title: str
    description: str
    asking_price: Optional[float] = None
    price_type: str = "fixed"
    listing_date: Optional[str] = None
    view_count: int = 0
    save_count: int = 0
    seller_name: str = ""
    seller_years: int = 0
    location: str = ""
    condition: str = ""
    attributes: dict = {}
    photo_urls: list[str] = []
    price_reduced: bool = False
    shipping_available: bool = False
    listing_category: str = ""


# --- Reasoning models ---

class PricingReasoning(BaseModel):
    base_price_source: str = ""
    base_price_key: str = ""
    base_low: float = 0
    base_high: float = 0
    modifiers_applied: list[dict] = []
    macos_multiplier: Optional[float] = None
    macos_version: Optional[str] = None
    final_low: float = 0
    final_high: float = 0
    buy_target_formula: str = ""
    sweet_spot_formula: str = ""
    max_bid_formula: str = ""
    profit_formula: str = ""


class ScoreReasoning(BaseModel):
    margin_score: float = 0
    margin_weight: float = 0.35
    margin_detail: str = ""
    spec_score: float = 0
    spec_weight: float = 0.15
    spec_detail: str = ""
    lazy_score: float = 0
    lazy_weight: float = 0.20
    lazy_detail: str = ""
    timing_score: float = 0
    timing_weight: float = 0.10
    timing_detail: str = ""
    convenience_score: float = 0
    convenience_weight: float = 0.10
    convenience_detail: str = ""
    velocity_score: float = 0
    velocity_weight: float = 0.10
    velocity_detail: str = ""
    total_formula: str = ""


class VerdictReasoning(BaseModel):
    decision_path: str = ""
    checks: list[dict] = []


class LazySellerReasoning(BaseModel):
    components: list[dict] = []
    total: int = 0


class RedFlagReasoning(BaseModel):
    checks_performed: list[dict] = []


class TimingAnalysis(BaseModel):
    """Listing timing/freshness analysis."""
    days_old: Optional[int] = None
    view_count: int = 0
    timing_label: str = "unknown"
    score: float = 5.0
    detail: str = ""


class PhotoAnalysis(BaseModel):
    """Results from AI vision analysis of listing photos."""
    specs_extracted: dict = {}  # Any specs found in photos (model, year, RAM, serial, battery)
    defects_detected: list[str] = []  # Visible defects (scratches, dents, screen issues, etc.)
    condition_notes: list[str] = []  # General condition observations
    photos_analyzed: int = 0


class FullReasoning(BaseModel):
    pricing: PricingReasoning = PricingReasoning()
    score: ScoreReasoning = ScoreReasoning()
    verdict: VerdictReasoning = VerdictReasoning()
    lazy_seller: LazySellerReasoning = LazySellerReasoning()
    red_flags: RedFlagReasoning = RedFlagReasoning()
    timing: TimingAnalysis = TimingAnalysis()
    photo_analysis: Optional[PhotoAnalysis] = None


# --- AI Evaluation models ---

class ModelEvaluation(BaseModel):
    model_name: str = ""
    fair_value_low: float = 0
    fair_value_high: float = 0
    buy_target: float = 0
    estimated_profit_low: float = 0
    estimated_profit_high: float = 0
    confidence: float = 0
    verdict: str = ""
    red_flags: list[str] = []
    reasoning: str = ""
    strengths: list[str] = []
    risks: list[str] = []
    listing_timing: Optional[str] = None
    estimated_flip_days: Optional[int] = None
    seller_motivation_score: Optional[float] = None
    response_time_ms: int = 0
    success: bool = False
    error: Optional[str] = None


class AggregatedEvaluation(BaseModel):
    model_evaluations: list[ModelEvaluation] = []
    consensus_fair_value_low: float = 0
    consensus_fair_value_high: float = 0
    consensus_buy_target: float = 0
    consensus_verdict: str = ""
    agreement_level: str = ""
    areas_of_agreement: list[str] = []
    areas_of_disagreement: list[str] = []
    models_succeeded: int = 0
    models_failed: int = 0


class ChallengerResponse(BaseModel):
    challenges: list[dict] = []
    missed_risks: list[str] = []
    overconfident_claims: list[str] = []
    final_recommendation: str = ""
    adjusted_verdict: Optional[str] = None
    adjusted_buy_target: Optional[float] = None
    category_scores: Optional[dict] = None


class FinalRecommendation(BaseModel):
    """Unified final recommendation combining rule-based and AI evaluation."""
    decision: str = "NO"  # "YES" or "NO"
    buying_price_low: Optional[float] = None  # Only when YES
    buying_price_high: Optional[float] = None  # Only when YES
    reason: str = ""


class FullAIEvaluation(BaseModel):
    aggregated: AggregatedEvaluation = AggregatedEvaluation()
    challenger: ChallengerResponse = ChallengerResponse()
    final_recommendation: FinalRecommendation = FinalRecommendation()
    total_time_ms: int = 0
