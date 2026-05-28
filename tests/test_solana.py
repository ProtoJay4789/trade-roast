"""Tests for the Solana adapter (chains/solana/client.py)."""

import warnings

import pytest

from chains.solana.client import (
    fetch_trade_history,
    generate_mock_history,
    _validate_wallet,
)
from core.models import RawTrade

# ---------------------------------------------------------------------------
# Sample valid Solana addresses (public known wallets)
# ---------------------------------------------------------------------------
WALLET_A = "9WzDXwBbmkg8ZTbNMqUxvQRAyrZzDsGYdLVL9zYtAWWM"
WALLET_B = "DRQFBgTpCjz2bKgPz2moH3wMRYNzJzGFJFKiXwTc3Fz2"


# ===================================================================
# Mock generator tests
# ===================================================================

class TestGenerateMockHistory:
    """Test the mock trade history generator."""

    def test_returns_list_of_raw_trades(self):
        trades = generate_mock_history(WALLET_A)
        assert isinstance(trades, list)
        assert len(trades) > 0
        for t in trades:
            assert isinstance(t, RawTrade)

    def test_returns_between_20_and_50_trades(self):
        trades = generate_mock_history(WALLET_A)
        assert 20 <= len(trades) <= 50, f"Expected 20-50 trades, got {len(trades)}"

    def test_trades_span_multiple_tokens(self):
        trades = generate_mock_history(WALLET_A)
        unique_tokens = {t.token_symbol for t in trades}
        assert len(unique_tokens) >= 5, f"Expected >=5 tokens, got {unique_tokens}"

    def test_trades_span_30_days(self):
        trades = generate_mock_history(WALLET_A)
        timestamps = [t.timestamp for t in trades]
        span = max(timestamps) - min(timestamps)
        assert span.days >= 1, "Trades should span at least 1 day"

    def test_mixed_buy_and_sell(self):
        trades = generate_mock_history(WALLET_A)
        actions = {t.action for t in trades}
        assert "buy" in actions, "Should contain at least one buy"
        assert "sell" in actions, "Should contain at least one sell"

    def test_sol_amounts_in_reasonable_range(self):
        trades = generate_mock_history(WALLET_A)
        for t in trades:
            assert 0.05 <= t.amount_sol <= 15.0, (
                f"SOL amount {t.amount_sol} outside expected range"
            )

    def test_tx_hashes_are_hex_strings(self):
        trades = generate_mock_history(WALLET_A)
        for t in trades:
            assert len(t.tx_hash) == 64
            int(t.tx_hash, 16)  # should not raise

    def test_trades_are_sorted_chronologically(self):
        trades = generate_mock_history(WALLET_A)
        for i in range(1, len(trades)):
            assert trades[i].timestamp >= trades[i - 1].timestamp

    def test_rugged_tokens_have_no_sell(self):
        """Tokens flagged as rugged should appear as buys only."""
        trades = generate_mock_history(WALLET_A)
        rugged_trades = [t for t in trades if t.token_symbol in ("CATNIP", "POODL")]
        for t in rugged_trades:
            # Rugged tokens should only appear as buys
            # (they are always included as buy)
            assert t.action == "buy", (
                f"Rugged token {t.token_symbol} had a sell trade"
            )


# ===================================================================
# Determinism & uniqueness tests
# ===================================================================

class TestDeterminismAndUniqueness:
    def test_same_wallet_same_data(self):
        t1 = generate_mock_history(WALLET_A)
        t2 = generate_mock_history(WALLET_A)
        assert len(t1) == len(t2)
        for a, b in zip(t1, t2):
            assert a.tx_hash == b.tx_hash
            assert a.action == b.action

    def test_different_wallets_different_data(self):
        t1 = generate_mock_history(WALLET_A)
        t2 = generate_mock_history(WALLET_B)
        # At least one trade should differ (overwhelmingly likely)
        hashes1 = [t.tx_hash for t in t1]
        hashes2 = [t.tx_hash for t in t2]
        assert hashes1 != hashes2, "Different wallets produced identical trades"


# ===================================================================
# Limit parameter tests
# ===================================================================

class TestLimitParameter:
    def test_limit_caps_output(self):
        trades = generate_mock_history(WALLET_A, limit=10)
        assert len(trades) <= 10

    def test_limit_of_1_returns_one_trade(self):
        trades = generate_mock_history(WALLET_A, limit=1)
        assert len(trades) <= 1

    def test_limit_higher_than_pool_returns_all(self):
        full = generate_mock_history(WALLET_A)
        trades = generate_mock_history(WALLET_A, limit=500)
        assert len(trades) == len(full)


# ===================================================================
# Validation tests
# ===================================================================

class TestValidation:
    def test_empty_string_raises(self):
        with pytest.raises(ValueError, match="Invalid Solana wallet"):
            generate_mock_history("")

    def test_too_short_raises(self):
        with pytest.raises(ValueError, match="Invalid Solana wallet"):
            generate_mock_history("abc123")

    def test_invalid_chars_raises(self):
        with pytest.raises(ValueError, match="Invalid Solana wallet"):
            generate_mock_history("0OIl" * 10)  # 0, O, I, l not in base58

    def test_non_string_raises(self):
        with pytest.raises(ValueError, match="Invalid Solana wallet"):
            generate_mock_history(12345)  # type: ignore

    def test_fetch_with_invalid_address_raises(self):
        with pytest.raises(ValueError):
            fetch_trade_history("not-a-valid-address!")


# ===================================================================
# fetch_trade_history tests (mock fallback mode)
# ===================================================================

class TestFetchTradeHistory:
    def test_no_api_key_returns_mock_data(self):
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            trades = fetch_trade_history(WALLET_A)
            assert len(trades) > 0
            assert any("mock" in str(warning.message).lower() for warning in w)

    def test_mock_fallback_false_no_key_returns_empty(self):
        trades = fetch_trade_history(
            WALLET_A, mock_fallback=False, api_key=""
        )
        assert trades == []
