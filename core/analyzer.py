"""
TradeRoast Analyzer - Computes metrics from raw trade data.
"""

from collections import defaultdict
from datetime import datetime, timedelta
from typing import List, Optional, Tuple

from .models import RawTrade, TradeMetrics


def analyze_trades(trades: List[RawTrade]) -> TradeMetrics:
    """
    Analyze a list of raw trades and compute comprehensive metrics.
    
    Args:
        trades: List of RawTrade objects to analyze.
        
    Returns:
        TradeMetrics with computed statistics.
    """
    metrics = TradeMetrics()
    
    if not trades:
        return metrics
    
    # ── Volume & Activity ──
    metrics.total_trades = len(trades)
    metrics.total_volume_usd = sum(t.amount_sol * t.price_usd for t in trades)
    timestamps = [t.timestamp for t in trades]
    metrics.first_trade_date = min(timestamps)
    metrics.last_trade_date = max(timestamps)
    
    # ── Token Analysis ──
    token_trades: dict[str, List[RawTrade]] = defaultdict(list)
    for t in trades:
        token_trades[t.token].append(t)
    
    metrics.unique_tokens = len(token_trades)
    
    # Most traded token
    metrics.most_traded_token = max(
        token_trades.keys(),
        key=lambda tk: len(token_trades[tk])
    ) if token_trades else ''
    
    # ── Win/Loss Analysis ──
    sells = [t for t in trades if t.action == 'sell']
    total_sells = len(sells)
    
    if total_sells > 0:
        winning_sells = [t for t in sells if t.pnl_usd > 0]
        metrics.win_rate = (len(winning_sells) / total_sells) * 100
    
    # ── PnL & ROI ──
    metrics.total_pnl_usd = sum(t.pnl_usd for t in sells)
    
    total_buy_volume = sum(t.amount_sol * t.price_usd for t in trades if t.action == 'buy')
    if total_buy_volume > 0:
        metrics.roi_percentage = (metrics.total_pnl_usd / total_buy_volume) * 100
    
    # ── Biggest Win/Loss ──
    if sells:
        metrics.biggest_win_usd = max(s.pnl_usd for s in sells)
        metrics.biggest_loss_usd = min(s.pnl_usd for s in sells)
    
    # ── Token Profitability ──
    token_pnl: dict[str, float] = defaultdict(float)
    for t in sells:
        token_pnl[t.token] += t.pnl_usd
    
    if token_pnl:
        metrics.most_profitable_token = max(token_pnl.keys(), key=lambda tk: token_pnl[tk])
        metrics.least_profitable_token = min(token_pnl.keys(), key=lambda tk: token_pnl[tk])
    
    # ── Red Flags Detection ──
    _detect_red_flags(trades, token_trades, metrics)
    
    # ── Green Flags Detection ──
    _detect_green_flags(trades, token_trades, metrics)
    
    # ── Hold Time ──
    metrics.avg_hold_time_hours = _calc_avg_hold_time(token_trades)
    
    return metrics


def _detect_red_flags(
    trades: List[RawTrade],
    token_trades: dict[str, List[RawTrade]],
    metrics: TradeMetrics
) -> None:
    """Detect problematic trading patterns."""
    
    # Buy High, Sell Low detection
    buys_by_token: dict[str, List[Tuple[datetime, float]]] = defaultdict(list)
    
    for t in trades:
        if t.action == 'buy':
            buys_by_token[t.token].append((t.timestamp, t.price_usd))
        elif t.action == 'sell':
            # Check if any previous buy for this token was at a higher price
            for buy_time, buy_price in buys_by_token[t.token]:
                if buy_price > t.price_usd:
                    metrics.buy_high_sell_low_count += 1
                    break
    
    # FOMO Buys: buy where price > 2x average of previous buys for same token
    token_price_history: dict[str, List[float]] = defaultdict(list)
    for t in trades:
        if t.action == 'buy':
            if token_price_history[t.token]:
                avg_price = sum(token_price_history[t.token]) / len(token_price_history[t.token])
                if t.price_usd > avg_price * 2:
                    metrics.fomo_buys += 1
            token_price_history[t.token].append(t.price_usd)
    
    # Panic Sells: sells where pnl < -50%
    for t in trades:
        if t.action == 'sell' and t.pnl_usd < 0:
            # Estimate original cost (simplified: assume equal buy amounts)
            buys_for_token = [x for x in trades if x.token == t.token and x.action == 'buy']
            if buys_for_token:
                avg_buy_price = sum(x.price_usd for x in buys_for_token) / len(buys_for_token)
                if avg_buy_price > 0 and (t.price_usd / avg_buy_price) < 0.5:
                    metrics.panic_sells += 1
    
    # Overleveraged: trades where SOL amount > 10 SOL
    for t in trades:
        if t.amount_sol > 10:
            metrics.overleveraged_count += 1


def _detect_green_flags(
    trades: List[RawTrade],
    token_trades: dict[str, List[RawTrade]],
    metrics: TradeMetrics
) -> None:
    """Detect impressive trading patterns."""
    
    HOLD_TIME_THRESHOLD = timedelta(days=7)
    HOURS_PER_DAY = 24
    
    for token, token_trade_list in token_trades.items():
        buys = [t for t in token_trade_list if t.action == 'buy']
        sells = [t for t in token_trade_list if t.action == 'sell']
        
        if buys and sells:
            earliest_buy = min(t.timestamp for t in buys)
            latest_sell = max(t.timestamp for t in sells)
            hold_duration = latest_sell - earliest_buy
            
            if hold_duration > HOLD_TIME_THRESHOLD:
                metrics.diamond_hands_count += 1
    
    # Perfect Timing: buy at bottom 10% and sell at top 10% of price range
    for token, token_trade_list in token_trades.items():
        prices = [t.price_usd for t in token_trade_list]
        if len(prices) < 3:
            continue
            
        min_price = min(prices)
        max_price = max(prices)
        price_range = max_price - min_price
        
        if price_range == 0:
            continue
            
        bottom_10 = min_price + price_range * 0.1
        top_10 = max_price - price_range * 0.1
        
        buys = [t for t in token_trade_list if t.action == 'buy']
        sells = [t for t in token_trade_list if t.action == 'sell']
        
        bought_at_bottom = any(t.price_usd <= bottom_10 for t in buys)
        sold_at_top = any(t.price_usd >= top_10 for t in sells)
        
        if bought_at_bottom and sold_at_top:
            metrics.perfect_timings += 1


def _calc_avg_hold_time(token_trades: dict[str, List[RawTrade]]) -> float:
    """Calculate average hold time in hours across all tokens."""
    hold_times = []
    
    for token, trade_list in token_trades.items():
        buys = [t for t in trade_list if t.action == 'buy']
        sells = [t for t in trade_list if t.action == 'sell']
        
        if buys and sells:
            earliest_buy = min(t.timestamp for t in buys)
            latest_sell = max(t.timestamp for t in sells)
            hold_hours = (latest_sell - earliest_buy).total_seconds() / 3600
            if hold_hours > 0:
                hold_times.append(hold_hours)
    
    if hold_times:
        return sum(hold_times) / len(hold_times)
    return 0.0
