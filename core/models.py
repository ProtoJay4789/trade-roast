from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional


@dataclass
class RawTrade:
    token: str
    token_symbol: str
    action: str  # 'buy' or 'sell'
    amount_sol: float
    price_usd: float
    timestamp: datetime
    tx_hash: str
    pnl_usd: float = 0.0  # realized PnL if sell


@dataclass
class TradeMetrics:
    # Volume & Activity
    total_trades: int = 0
    total_volume_usd: float = 0.0
    first_trade_date: Optional[datetime] = None
    last_trade_date: Optional[datetime] = None

    # Performance
    win_rate: float = 0.0
    total_pnl_usd: float = 0.0
    roi_percentage: float = 0.0

    # Behavior
    avg_hold_time_hours: float = 0.0
    biggest_win_usd: float = 0.0
    biggest_loss_usd: float = 0.0
    biggest_win_pct: float = 0.0
    biggest_loss_pct: float = 0.0

    # Red Flags (roast fuel)
    buy_high_sell_low_count: int = 0
    rug_count: int = 0
    overleveraged_count: int = 0
    fomo_buys: int = 0
    panic_sells: int = 0

    # Green Flags (sarcastic roast fuel)
    diamond_hands_count: int = 0
    perfect_timings: int = 0

    # Token Diversity
    unique_tokens: int = 0
    most_traded_token: str = ''
    least_profitable_token: str = ''
    most_profitable_token: str = ''


@dataclass
class RoastResult:
    metrics: TradeMetrics
    roast_text: str
    severity: str  # 'mild', 'medium', 'brutal', 'legendary'
    category: str  # 'diamond_hands', 'paper_hands', 'fomo_king', 'rug_magnet', 'zero_trader', 'general'
    shareable_card_url: str = ''
