"""
TradeRoast Engine - Generates savage roasts based on trading metrics.
"""

import random
from typing import List

from .models import RoastResult, TradeMetrics


# ── Roast Templates by Category ──

ROAST_TEMPLATES = {
    "fomo_king": [
        "You bought every top. {fomo_buys} times. It's almost impressive how consistently wrong you are.",
        "{fomo_buys} FOMO buys. You're not trading, you're providing exit liquidity with extra steps.",
        "Your buy button has a magnet pointing to local maxima. {fomo_buys} times you proved it.",
        "Someone call Guinness — you've set the world record for buying the exact top {fomo_buys} times.",
        "You have a PhD in FOMO. {fomo_buys} dissertations on buying high and hoping higher.",
        "Every pump has your fingerprints on the buy side. {fomo_buys} times you bought the absolute top.",
    ],
    
    "rug_magnet": [
        "You've been rugged {rug_count} times. At this point, check if YOU'RE the honeypot.",
        "{rug_count} rugs? You're not investing, you're speedrunning getting scammed.",
        "Rug pullers see your wallet and throw a party. {rug_count} times you've funded their vacations.",
        "You have a sixth sense for finding rugs. {rug_count} times. That's not luck — that's a superpower nobody wants.",
        "{rug_count} rugged tokens in your portfolio. Your wallet is basically a rug museum.",
    ],
    
    "paper_hands": [
        "You sold at a {panic_sells}% loss and called it 'cutting losses'. That's called panic-selling, sweetie.",
        "{panic_sells} panic sells. Your hands are so paper they make origami jealous.",
        "You hold nothing longer than your morning coffee. {panic_sells} times you paper-handed to zero.",
        "Your sell button has PTSD from how fast you press it. {panic_sells} times you folded like a lawn chair.",
        "Diamond hands? More like paper hands. {panic_sells} panic sells. You couldn't hold a bag of groceries.",
    ],
    
    "diamond_hands": [
        "You held {diamond_hands_count} tokens for over 7 days. That's not diamond hands — that's a coma.",
        "{diamond_hands_count} diamond hands positions. You're not patient, you forgot you had a portfolio.",
        "You held through {diamond_hands_count} massive drops. Your patience is impressive, your returns are not.",
        "Diamond hands on {diamond_hands_count} tokens while they went to zero. That's not conviction — that's denial.",
        "{diamond_hands_count} tokens held forever. At this point your portfolio is a museum of dead coins.",
    ],
    
    "paper_trader": [
        "You made {total_trades} trades and your biggest win was ${biggest_win_usd:.2f}. Your broker is laughing.",
        "{total_trades} trades, {win_rate:.0f}% win rate. You're basically burning money with extra steps.",
        "With stats like these, you should invest in index funds. Actually, don't — you'd probably find a way to lose.",
        "{total_trades} trades and you're still net negative. That's dedication to losing.",
    ],
    
    "general": [
        "Your portfolio is down {total_pnl_usd:.2f}%. At least you're consistent — consistently wrong.",
        "Win rate: {win_rate:.1f}%. You'd do better flipping a coin. Actually, the coin would feel insulted.",
        "You've traded {unique_tokens} tokens and somehow found the worst entry on each one.",
        "Your strategy is chaos, your execution is worse, and your results speak for themselves — loudly.",
        "{buy_high_sell_low_count} buy-high-sell-low trades. That's not trading, that's charity with extra steps.",
        "You turned ${total_volume_usd:.2f} of volume into ${total_pnl_usd:.2f} PnL. Impressive, but not the way you wanted.",
        "Your trading history reads like a cautionary tale. Every trade is a lesson in what NOT to do.",
    ],
}


def generate_roast(metrics: TradeMetrics) -> RoastResult:
    """
    Generate a savage roast based on trading metrics.
    
    Args:
        metrics: Computed trade metrics.
        
    Returns:
        RoastResult with text, severity, and category.
    """
    # Handle empty metrics gracefully
    if metrics.total_trades == 0:
        return RoastResult(
            metrics=metrics,
            roast_text="Zero trades? You're so risk-averse you won't even risk opening the app.",
            severity="mild",
            category="zero_trader",
        )
    
    # Determine severity based on win rate
    severity = _determine_severity(metrics)
    
    # Determine category based on dominant behavior
    category = _determine_category(metrics)
    
    # Select and format roast
    roast_text = _select_roast(category, metrics)
    
    # Upgrade severity if extreme stats
    severity = _maybe_upgrade_severity(severity, metrics)
    
    return RoastResult(
        metrics=metrics,
        roast_text=roast_text,
        severity=severity,
        category=category,
    )


def _determine_severity(metrics: TradeMetrics) -> str:
    """Map win rate to severity level."""
    if metrics.win_rate > 60:
        return "mild"
    elif metrics.win_rate >= 40:
        return "medium"
    elif metrics.win_rate >= 20:
        return "brutal"
    else:
        return "legendary"


def _determine_category(metrics: TradeMetrics) -> str:
    """Select category based on most prominent behavior."""
    # Check for zero trades (handled separately, but just in case)
    if metrics.total_trades == 0:
        return "zero_trader"
    
    # Score each category
    scores = {
        "fomo_king": metrics.fomo_buys * 3,
        "rug_magnet": metrics.rug_count * 4,
        "paper_hands": metrics.panic_sells * 3,
        "diamond_hands": metrics.diamond_hands_count * 2,
        "paper_trader": max(0, 10 - metrics.win_rate),
        "general": 1,  # fallback
    }
    
    # Boost scores for high buy-high-sell-low count
    if metrics.buy_high_sell_low_count > 5:
        scores["paper_hands"] += metrics.buy_high_sell_low_count * 2
    
    # Return highest scoring category
    return max(scores, key=lambda k: scores[k])


def _select_roast(category: str, metrics: TradeMetrics) -> str:
    """Select a roast template and fill in the metrics."""
    templates = ROAST_TEMPLATES.get(category, ROAST_TEMPLATES["general"])
    template = random.choice(templates)
    
    # Fill in template variables
    try:
        return template.format(
            fomo_buys=metrics.fomo_buys,
            rug_count=metrics.rug_count,
            panic_sells=metrics.panic_sells,
            diamond_hands_count=metrics.diamond_hands_count,
            total_trades=metrics.total_trades,
            win_rate=metrics.win_rate,
            total_pnl_usd=metrics.total_pnl_usd,
            total_volume_usd=metrics.total_volume_usd,
            biggest_win_usd=metrics.biggest_win_usd,
            unique_tokens=metrics.unique_tokens,
            buy_high_sell_low_count=metrics.buy_high_sell_low_count,
        )
    except (KeyError, IndexError):
        # Fallback to a safe template
        return templates[0].format(
            fomo_buys=metrics.fomo_buys,
            rug_count=metrics.rug_count,
            panic_sells=metrics.panic_sells,
            diamond_hands_count=metrics.diamond_hands_count,
            total_trades=metrics.total_trades,
            win_rate=metrics.win_rate,
            total_pnl_usd=metrics.total_pnl_usd,
            total_volume_usd=metrics.total_volume_usd,
            biggest_win_usd=metrics.biggest_win_usd,
            unique_tokens=metrics.unique_tokens,
            buy_high_sell_low_count=metrics.buy_high_sell_low_count,
        )


def _maybe_upgrade_severity(severity: str, metrics: TradeMetrics) -> str:
    """Upgrade severity for extreme stats."""
    severity_order = ["mild", "medium", "brutal", "legendary"]
    current_idx = severity_order.index(severity)
    
    # Extreme FOMO
    if metrics.fomo_buys > 20:
        current_idx = min(current_idx + 1, 3)
    
    # Extreme losses
    if metrics.total_pnl_usd < -10000:
        current_idx = min(current_idx + 1, 3)
    
    # Perfect storm: low win rate + high losses + FOMO
    if (metrics.win_rate < 30 and 
        metrics.fomo_buys > 10 and 
        metrics.panic_sells > 5):
        current_idx = 3  # Legendary
    
    return severity_order[current_idx]
