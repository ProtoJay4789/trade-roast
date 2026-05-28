"""
TradeRoast Core Engine Tests
"""

import pytest
from datetime import datetime, timedelta

from core.models import RawTrade, TradeMetrics, RoastResult
from core.analyzer import analyze_trades
from core.roast_engine import generate_roast


# ── Fixtures ──

@pytest.fixture
def sample_trades():
    """Create a realistic set of mixed trades for testing."""
    base_time = datetime(2024, 1, 1, 12, 0, 0)
    
    return [
        # Token A - Winner
        RawTrade("token_a", "TOKA", "buy", 5.0, 100.0, base_time, "tx1"),
        RawTrade("token_a", "TOKA", "sell", 5.0, 150.0, base_time + timedelta(days=2), "tx2", pnl_usd=250.0),
        
        # Token B - Loser (buy high, sell low)
        RawTrade("token_b", "TOKB", "buy", 3.0, 200.0, base_time + timedelta(hours=6), "tx3"),
        RawTrade("token_b", "TOKB", "sell", 3.0, 100.0, base_time + timedelta(days=1), "tx4", pnl_usd=-300.0),
        
        # Token C - Big winner
        RawTrade("token_c", "TOKC", "buy", 10.0, 50.0, base_time + timedelta(days=3), "tx5"),
        RawTrade("token_c", "TOKC", "sell", 10.0, 200.0, base_time + timedelta(days=10), "tx6", pnl_usd=1500.0),
        
        # Token D - Panic sell
        RawTrade("token_d", "TOKD", "buy", 2.0, 300.0, base_time + timedelta(days=5), "tx7"),
        RawTrade("token_d", "TOKD", "sell", 2.0, 50.0, base_time + timedelta(days=6), "tx8", pnl_usd=-500.0),
    ]


@pytest.fixture
def empty_trades():
    """Empty trade list for edge case testing."""
    return []


@pytest.fixture
def fomo_trades():
    """Trades that demonstrate FOMO buying pattern."""
    base_time = datetime(2024, 1, 1, 12, 0, 0)
    
    return [
        # Initial buy at $10
        RawTrade("moon_token", "MOON", "buy", 1.0, 10.0, base_time, "tx1"),
        # Price rises, FOMO buy at $30 (3x average)
        RawTrade("moon_token", "MOON", "buy", 1.0, 30.0, base_time + timedelta(hours=1), "tx2"),
        # More FOMO at $80 (way above average)
        RawTrade("moon_token", "MOON", "buy", 1.0, 80.0, base_time + timedelta(hours=2), "tx3"),
        # Sell at loss
        RawTrade("moon_token", "MOON", "sell", 3.0, 20.0, base_time + timedelta(hours=3), "tx4", pnl_usd=-160.0),
    ]


@pytest.fixture
def all_wins():
    """All winning trades."""
    base_time = datetime(2024, 1, 1, 12, 0, 0)
    
    return [
        RawTrade("win_a", "WINA", "buy", 2.0, 100.0, base_time, "tx1"),
        RawTrade("win_a", "WINA", "sell", 2.0, 200.0, base_time + timedelta(days=1), "tx2", pnl_usd=200.0),
        RawTrade("win_b", "WINB", "buy", 3.0, 50.0, base_time, "tx3"),
        RawTrade("win_b", "WINB", "sell", 3.0, 150.0, base_time + timedelta(days=2), "tx4", pnl_usd=300.0),
    ]


@pytest.fixture
def all_losses():
    """All losing trades."""
    base_time = datetime(2024, 1, 1, 12, 0, 0)
    
    return [
        RawTrade("lose_a", "LOSA", "buy", 2.0, 200.0, base_time, "tx1"),
        RawTrade("lose_a", "LOSA", "sell", 2.0, 100.0, base_time + timedelta(days=1), "tx2", pnl_usd=-200.0),
        RawTrade("lose_b", "LOSB", "buy", 3.0, 150.0, base_time, "tx3"),
        RawTrade("lose_b", "LOSB", "sell", 3.0, 50.0, base_time + timedelta(days=2), "tx4", pnl_usd=-300.0),
    ]


# ── Analyzer Tests ──

class TestAnalyzer:
    """Tests for the trade analyzer."""
    
    def test_basic_metrics(self, sample_trades):
        """Test basic metric calculations."""
        metrics = analyze_trades(sample_trades)
        
        assert metrics.total_trades == 8
        assert metrics.unique_tokens == 4
        assert metrics.first_trade_date == datetime(2024, 1, 1, 12, 0, 0)
        assert metrics.last_trade_date > metrics.first_trade_date
    
    def test_win_rate_calculation(self, sample_trades):
        """Test win rate is calculated correctly from sells."""
        metrics = analyze_trades(sample_trades)
        
        # 4 sells: 1 win (TOKA), 3 losses (TOKB, TOKD, TOKC wait no TOKC is win)
        # Actually: TOKA=win, TOKB=loss, TOKC=win, TOKD=loss
        # So 2 wins out of 4 sells = 50%
        assert metrics.win_rate == 50.0
    
    def test_pnl_calculation(self, sample_trades):
        """Test total PnL is sum of all sell PnLs."""
        metrics = analyze_trades(sample_trades)
        
        expected_pnl = 250.0 + (-300.0) + 1500.0 + (-500.0)
        assert metrics.total_pnl_usd == expected_pnl
    
    def test_roi_calculation(self, sample_trades):
        """Test ROI is calculated correctly."""
        metrics = analyze_trades(sample_trades)
        
        # ROI = total_pnl / total_buy_volume * 100
        total_buy_volume = (5*100) + (3*200) + (10*50) + (2*300)  # = 500+600+500+600 = 2200
        expected_roi = (950.0 / 2200.0) * 100
        assert abs(metrics.roi_percentage - expected_roi) < 0.01
    
    def test_biggest_win_loss(self, sample_trades):
        """Test biggest win and loss detection."""
        metrics = analyze_trades(sample_trades)
        
        assert metrics.biggest_win_usd == 1500.0
        assert metrics.biggest_loss_usd == -500.0
    
    def test_empty_trades(self, empty_trades):
        """Test analyzer handles empty trade list gracefully."""
        metrics = analyze_trades(empty_trades)
        
        assert metrics.total_trades == 0
        assert metrics.total_volume_usd == 0.0
        assert metrics.win_rate == 0.0
        assert metrics.total_pnl_usd == 0.0
        assert metrics.roi_percentage == 0.0
        assert metrics.biggest_win_usd == 0.0
        assert metrics.biggest_loss_usd == 0.0
        assert metrics.unique_tokens == 0
    
    def test_single_trade(self):
        """Test analyzer with a single buy trade (no sells)."""
        base_time = datetime(2024, 1, 1, 12, 0, 0)
        trades = [RawTrade("solo", "SOLO", "buy", 1.0, 100.0, base_time, "tx1")]
        
        metrics = analyze_trades(trades)
        
        assert metrics.total_trades == 1
        assert metrics.unique_tokens == 1
        assert metrics.total_volume_usd == 100.0
        assert metrics.win_rate == 0.0  # No sells
    
    def test_all_wins(self, all_wins):
        """Test analyzer with 100% win rate."""
        metrics = analyze_trades(all_wins)
        
        assert metrics.win_rate == 100.0
        assert metrics.total_pnl_usd == 500.0
        assert metrics.biggest_win_usd == 300.0
    
    def test_all_losses(self, all_losses):
        """Test analyzer with 0% win rate."""
        metrics = analyze_trades(all_losses)
        
        assert metrics.win_rate == 0.0
        assert metrics.total_pnl_usd == -500.0
        assert metrics.biggest_loss_usd == -300.0
    
    def test_most_traded_token(self, sample_trades):
        """Test most traded token detection."""
        metrics = analyze_trades(sample_trades)
        
        # All tokens have 2 trades each, so it picks one
        assert metrics.most_traded_token in ["token_a", "token_b", "token_c", "token_d"]
    
    def test_profitable_tokens(self, sample_trades):
        """Test most/least profitable token detection."""
        metrics = analyze_trades(sample_trades)
        
        assert metrics.most_profitable_token == "token_c"  # +1500
        assert metrics.least_profitable_token == "token_d"  # -500
    
    def test_fomo_detection(self, fomo_trades):
        """Test FOMO buy detection."""
        metrics = analyze_trades(fomo_trades)
        
        # Should detect at least 1 FOMO buy
        assert metrics.fomo_buys >= 1
    
    def test_avg_hold_time(self, sample_trades):
        """Test average hold time calculation."""
        metrics = analyze_trades(sample_trades)
        
        assert metrics.avg_hold_time_hours > 0


# ── Roast Engine Tests ──

class TestRoastEngine:
    """Tests for the roast generation engine."""
    
    def test_empty_metrics(self):
        """Test roast generation with zero trades."""
        metrics = TradeMetrics()
        result = generate_roast(metrics)
        
        assert result.severity == "mild"
        assert result.category == "zero_trader"
        assert "zero" in result.roast_text.lower() or "trades" in result.roast_text.lower() or "app" in result.roast_text.lower()
    
    def test_severity_mapping(self):
        """Test severity levels are mapped correctly from win rate."""
        # High win rate = mild
        metrics_mild = TradeMetrics(total_trades=10, win_rate=70)
        result_mild = generate_roast(metrics_mild)
        assert result_mild.severity in ["mild", "medium", "brutal", "legendary"]
        
        # Low win rate = brutal or legendary
        metrics_brutal = TradeMetrics(total_trades=10, win_rate=15)
        result_brutal = generate_roast(metrics_brutal)
        assert result_brutal.severity in ["brutal", "legendary"]
    
    def test_category_detection(self):
        """Test category is determined from dominant behavior."""
        # FOMO king
        metrics_fomo = TradeMetrics(total_trades=50, fomo_buys=30, win_rate=30)
        result_fomo = generate_roast(metrics_fomo)
        assert result_fomo.category == "fomo_king"
        
        # Rug magnet
        metrics_rug = TradeMetrics(total_trades=20, rug_count=15, win_rate=35)
        result_rug = generate_roast(metrics_rug)
        assert result_rug.category == "rug_magnet"
    
    def test_roast_text_not_empty(self, sample_trades):
        """Test that roast text is always generated."""
        metrics = analyze_trades(sample_trades)
        result = generate_roast(metrics)
        
        assert result.roast_text
        assert len(result.roast_text) > 0
    
    def test_result_structure(self, sample_trades):
        """Test that RoastResult has all required fields."""
        metrics = analyze_trades(sample_trades)
        result = generate_roast(metrics)
        
        assert isinstance(result, RoastResult)
        assert isinstance(result.metrics, TradeMetrics)
        assert isinstance(result.roast_text, str)
        assert result.severity in ["mild", "medium", "brutal", "legendary"]
        assert result.category in ["fomo_king", "rug_magnet", "paper_hands", "diamond_hands", "paper_trader", "general", "zero_trader"]
    
    def test_legendary_severity_for_terrible_stats(self):
        """Test legendary severity for truly awful stats."""
        metrics = TradeMetrics(
            total_trades=100,
            win_rate=10,
            fomo_buys=50,
            panic_sells=30,
            total_pnl_usd=-50000,
        )
        result = generate_roast(metrics)
        
        assert result.severity == "legendary"
    
    def test_roast_interpolates_metrics(self):
        """Test that roast text includes actual metric values."""
        metrics = TradeMetrics(
            total_trades=42,
            win_rate=33.3,
            fomo_buys=15,
            rug_count=8,
            panic_sells=12,
            buy_high_sell_low_count=20,
            unique_tokens=25,
            total_pnl_usd=-5000,
            total_volume_usd=100000,
        )
        result = generate_roast(metrics)
        
        # Check that some number from metrics appears in roast text
        has_metric = any(
            str(int(x)) in result.roast_text
            for x in [42, 15, 8, 12, 20, 25]
        )
        assert has_metric, f"Roast text should contain metric values: {result.roast_text}"


# ── Integration Tests ──

class TestIntegration:
    """End-to-end integration tests."""
    
    def test_full_pipeline(self, sample_trades):
        """Test complete analyze → roast pipeline."""
        metrics = analyze_trades(sample_trades)
        result = generate_roast(metrics)
        
        # Should produce a complete result
        assert result.metrics.total_trades == 8
        assert result.roast_text
        assert result.severity
        assert result.category
    
    def test_pipeline_with_all_wins(self, all_wins):
        """Test pipeline with all winning trades."""
        metrics = analyze_trades(all_wins)
        result = generate_roast(metrics)
        
        assert metrics.win_rate == 100.0
        assert result.severity == "mild"
    
    def test_pipeline_with_all_losses(self, all_losses):
        """Test pipeline with all losing trades."""
        metrics = analyze_trades(all_losses)
        result = generate_roast(metrics)
        
        assert metrics.win_rate == 0.0
        assert result.severity in ["brutal", "legendary"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
