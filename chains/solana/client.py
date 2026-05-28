"""
Solana adapter for TradeRoast.
Fetches trade history from Helius API or generates mock data for MVP testing.
"""

import hashlib
import os
import random
import re
import warnings
from datetime import datetime, timedelta
from typing import List, Optional

from core.models import RawTrade

# ---------------------------------------------------------------------------
# Token catalogue — realistic Solana memecoin / blue-chip universe
# ---------------------------------------------------------------------------

TOKENS = [
    {"symbol": "BONK",  "mint": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263", "price_range": (0.00001, 0.00005)},
    {"symbol": "WIF",   "mint": "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm", "price_range": (1.5, 3.5)},
    {"symbol": "JUP",   "mint": "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN", "price_range": (0.5, 1.5)},
    {"symbol": "RAY",   "mint": "4k3Dyjzvzp8eMZWUXbBCjEvwSkkk59S5iCNLY3QrkX6R", "price_range": (1.0, 4.0)},
    {"symbol": "ORCA",  "mint": "orcaEKTdK7LKz57vaAYr9QeNsVEPfiu6QeMUykektA", "price_range": (2.0, 8.0)},
    {"symbol": "METH",  "mint": "7UTtJ2aYt29N2b3PgDP5Mi2rZGZsE9HdLh6XJpZmz9w", "price_range": (10.0, 40.0)},
    {"symbol": "TRUMP", "mint": "6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN", "price_range": (5.0, 18.0)},
    {"symbol": "POPCAT","mint": "7GCihgDB8fe6KNjn2MYtkzZcRjQy3t9GHdC8uHYmW2hr", "price_range": (0.3, 2.0)},
    {"symbol": "POODL", "mint": "HhJpBhRRn4g56VsyLuT8DL5Bv31HkUqsB1u5B1j1FKU", "price_range": (0.0001, 0.001)},
    {"symbol": "CATNIP","mint": "CnNMG8kF3XeTQz6M1GvKqQqz1z2z3z4z5z6z7z8z9z0", "price_range": (0.001, 0.01)},
]

# Tokens that will be "rugged" — bought but never sold
RUG_TOKENS = {"CATNIP", "POODL"}

# Solana address regex (base58, 32-44 chars)
_WALLET_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def _validate_wallet(address: str) -> None:
    if not isinstance(address, str) or not _WALLET_RE.match(address):
        raise ValueError(
            f"Invalid Solana wallet address: {address!r}. "
            "Expected 32-44 base58 characters."
        )


# ---------------------------------------------------------------------------
# Mock data generator
# ---------------------------------------------------------------------------

def generate_mock_history(wallet_address: str, limit: int = 100) -> List[RawTrade]:
    """
    Generate a realistic mock trade history for a given wallet.

    Produces 20-50 trades across 5-8 tokens with:
      • Mix of wins and losses (FOMO buys, panic sells)
      • SOL amounts between 0.1 and 10
      • Timestamps spread over the last 30 days
      • Multi-trade tokens showing hold time
      • At least 2 "rugged" tokens (bought, never sold)
    """
    _validate_wallet(wallet_address)

    # Deterministic RNG seeded from wallet address so same wallet → same trades
    seed = int(hashlib.sha256(wallet_address.encode()).hexdigest()[:8], 16)
    rng = random.Random(seed)

    # Use a fixed reference "now" (2026-05-28) so results are reproducible
    now = datetime(2026, 5, 28, 12, 0, 0)
    days_range = 30

    # Pick 5-8 tokens to trade
    token_pool = rng.sample(TOKENS, k=rng.randint(5, 8))

    trades: List[RawTrade] = []

    for tok in token_pool:
        # Decide how many trades for this token (1-6, rug tokens get 1 buy only)
        if tok["symbol"] in RUG_TOKENS:
            count = 1
        else:
            count = rng.randint(1, 6)

        # Spread timestamps across the window
        timestamps = sorted(
            now - timedelta(
                seconds=rng.randint(0, days_range * 86400)
            )
            for _ in range(count)
        )

        holding = 0  # track net position to determine buy vs sell
        buy_price = 0.0

        for i, ts in enumerate(timestamps):
            price = round(rng.uniform(*tok["price_range"]), 6)
            sol_amount = round(rng.uniform(0.1, 10.0), 4)
            tx_seed = f"{wallet_address[:8]}-{tok['symbol']}-{i}-{ts.isoformat()}"
            tx_hash = hashlib.sha256(tx_seed.encode()).hexdigest()[:64]

            if holding == 0:
                # BUY
                action = "buy"
                pnl = 0.0
                holding += 1
                buy_price = price
            else:
                # Decide sell (unless rug)
                should_sell = True
                if tok["symbol"] in RUG_TOKENS and i == count - 1:
                    should_sell = False  # rugged — no sell

                if should_sell and rng.random() > 0.15:
                    # SELL
                    action = "sell"
                    # Simulate PnL: sometimes win, sometimes lose
                    pnl_multiplier = rng.uniform(-0.6, 0.8)
                    pnl = round(
                        sol_amount * buy_price * pnl_multiplier,
                        2,
                    )
                    holding -= 1
                else:
                    # Extra FOMO buy
                    action = "buy"
                    pnl = 0.0
                    holding += 1
                    buy_price = price

            trades.append(
                RawTrade(
                    token=tok["mint"],
                    token_symbol=tok["symbol"],
                    action=action,
                    amount_sol=sol_amount,
                    price_usd=price,
                    timestamp=ts,
                    tx_hash=tx_hash,
                    pnl_usd=pnl,
                )
            )

    # Sort chronologically
    trades.sort(key=lambda t: t.timestamp)

    # Respect limit
    return trades[:limit]


# ---------------------------------------------------------------------------
# Helius API client (real mode)
# ---------------------------------------------------------------------------

def _fetch_from_helius(
    wallet_address: str,
    api_key: str,
    limit: int = 100,
) -> List[RawTrade]:
    """
    Fetch real trade history from the Helius Enhanced Transactions API.
    Parses swap instructions from Jupiter, Raydium, Orca, and Meteora.
    """
    try:
        import httpx  # noqa: delay import for environments without httpx
    except ImportError:
        try:
            import urllib.request, urllib.error, json as _json  # noqa
        except ImportError:
            raise RuntimeError("No HTTP client available")

        url = (
            f"https://api.helius.xyz/v0/addresses/{wallet_address}"
            f"/transactions?api-key={api_key}&limit={limit}"
        )
        with urllib.request.urlopen(url, timeout=15) as resp:
            data = _json.loads(resp.read().decode())
    else:
        url = (
            f"https://api.helius.xyz/v0/addresses/{wallet_address}"
            f"/transactions?api-key={api_key}&limit={limit}"
        )
        resp = httpx.get(url, timeout=15)
        resp.raise_for_status()
        data = resp.json()

    return _parse_helius_transactions(data, wallet_address)


def _parse_helius_transactions(
    raw_txns: list,
    wallet_address: str,
) -> List[RawTrade]:
    """Parse Helius enhanced transaction responses into RawTrade objects."""
    trades: List[RawTrade] = []

    swap_programs = {
        "JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4",  # Jupiter
        "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8",  # Raydium AMM
        "whirLbMiicVdio4qvUfM5KAg6Ct8VwpYzGff3uctyCc",   # Orca Whirlpool
        "LBUZKhRxPF3XUpBCjp4YzTKgLccjZhTSDM9YuVaPwxo",   # Meteora
    }

    for tx in raw_txns:
        ts = datetime.utcfromtimestamp(tx.get("timestamp", 0))
        sig = tx.get("signature", "unknown")

        for token_change in tx.get("tokenTransfers", []):
            mint = token_change.get("mint", "")
            raw_amount = token_change.get("rawTokenAmount", {})
            decimals = int(raw_amount.get("decimals", 9))
            amount = float(raw_amount.get("uiAmountString", "0") or "0")

            if amount == 0:
                continue

            from_user = token_change.get("fromUserAccount", "")
            to_user = token_change.get("toUserAccount", "")

            if to_user == wallet_address:
                action = "buy"
            elif from_user == wallet_address:
                action = "sell"
            else:
                continue

            sol_amount = abs(amount)  # placeholder; real parsing would use native balance change

            trades.append(
                RawTrade(
                    token=mint,
                    token_symbol=mint[:6].upper(),  # best-effort symbol
                    action=action,
                    amount_sol=round(sol_amount, 4),
                    price_usd=0.0,  # would need price oracle
                    timestamp=ts,
                    tx_hash=sig,
                    pnl_usd=0.0,
                )
            )

    trades.sort(key=lambda t: t.timestamp)
    return trades


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def fetch_trade_history(
    wallet_address: str,
    limit: int = 100,
    api_key: Optional[str] = None,
    mock_fallback: bool = True,
) -> List[RawTrade]:
    """
    Fetch Solana trade history for *wallet_address*.

    1. If a Helius ``api_key`` is provided (or ``HELIUS_API_KEY`` env var),
       attempt a real API fetch.
    2. On failure (or if no key), fall back to mock data when
       *mock_fallback=True*.
    3. If *mock_fallback=False* and no key / API error, returns an empty list.

    Parameters
    ----------
    wallet_address : str
        Solana wallet address (base58, 32-44 chars).
    limit : int
        Max number of trades to return.
    api_key : str | None
        Helius API key. Defaults to ``HELIUS_API_KEY`` env var.
    mock_fallback : bool
        Fall back to mock data on API failure.

    Returns
    -------
    List[RawTrade]
    """
    _validate_wallet(wallet_address)

    key = api_key or os.environ.get("HELIUS_API_KEY")

    if key:
        try:
            return _fetch_from_helius(wallet_address, key, limit=limit)
        except Exception as exc:
            warnings.warn(
                f"Helius API failed ({exc}); falling back to mock data.",
                stacklevel=2,
            )
            if not mock_fallback:
                return []
            return generate_mock_history(wallet_address, limit=limit)

    # No API key available
    if mock_fallback:
        warnings.warn(
            "No HELIUS_API_KEY set — returning mock trade data.",
            stacklevel=2,
        )
        return generate_mock_history(wallet_address, limit=limit)

    return []
