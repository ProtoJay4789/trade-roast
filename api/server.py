"""
TradeRoast API Server — FastAPI backend for crypto trading roasts.
"""

import hashlib
import os
import re
import sys
from dataclasses import asdict
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

# Add parent directory to path for sibling imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.models import TradeMetrics, RoastResult
from core.analyzer import analyze_trades
from core.roast_engine import generate_roast
from core.card_renderer import render_card
from chains.solana.client import fetch_trade_history

# ── App setup ─────────────────────────────────────────────────────────────

app = FastAPI(title="TradeRoast API", version="0.1.0")

# CORS — allow everything for MVP
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Cards output directory
CARDS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cards"
)
os.makedirs(CARDS_DIR, exist_ok=True)

# Solana address regex (base58, 32-44 chars)
_WALLET_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")


# ── Request / Response models ─────────────────────────────────────────────

class RoastRequest(BaseModel):
    wallet: str
    limit: int = 50


class RoastResponse(BaseModel):
    wallet: str
    roast: dict
    metrics: dict
    card_url: str


# ── Helpers ───────────────────────────────────────────────────────────────

def _card_id_from_wallet(wallet: str) -> str:
    """Deterministic short hash from wallet address for card filenames."""
    return hashlib.sha256(wallet.encode()).hexdigest()[:16]


def _metrics_to_dict(m: TradeMetrics) -> dict:
    """Convert TradeMetrics dataclass to a clean JSON-serializable dict."""
    d = asdict(m)
    # Remove non-JSON-serializable date objects
    for key in ("first_trade_date", "last_trade_date"):
        if d.get(key) is not None:
            d[key] = d[key].isoformat() if hasattr(d[key], "isoformat") else str(d[key])
        else:
            d[key] = None
    return d


def _roast_to_dict(r: RoastResult) -> dict:
    """Extract only the roast-relevant fields (no nested metrics)."""
    return {
        "text": r.roast_text,
        "severity": r.severity,
        "category": r.category,
    }


# ── Routes ────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok", "version": "0.1.0"}


@app.get("/")
async def index():
    """Serve the frontend HTML."""
    html_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "web",
        "index.html",
    )
    if os.path.exists(html_path):
        return FileResponse(html_path, media_type="text/html")
    return JSONResponse(
        status_code=404,
        content={"detail": "Frontend not found"},
    )


@app.post("/roast", response_model=RoastResponse)
async def roast(req: RoastRequest):
    """
    Main roast endpoint.

    1. Validate wallet address
    2. Fetch trade history from Solana
    3. Analyze trades → metrics
    4. Generate roast from metrics
    5. Render shareable PNG card
    6. Return JSON with roast text, severity, category, metrics, card URL
    """
    # Validate wallet address
    if not isinstance(req.wallet, str) or not _WALLET_RE.match(req.wallet):
        raise HTTPException(
            status_code=400,
            detail="Invalid Solana wallet address. Expected 32-44 base58 characters.",
        )

    # 1. Fetch trade history
    try:
        trades = fetch_trade_history(req.wallet, limit=req.limit)
    except Exception as e:
        raise HTTPException(
            status_code=502,
            detail=f"Failed to fetch trade history: {str(e)}",
        )

    if not trades:
        raise HTTPException(
            status_code=404,
            detail=f"No trades found for wallet {req.wallet}",
        )

    # 2. Analyze trades
    metrics = analyze_trades(trades)

    # 3. Generate roast
    roast_result = generate_roast(metrics)

    # 4. Render card
    card_id = _card_id_from_wallet(req.wallet)
    card_filename = f"{card_id}.png"
    card_path = os.path.join(CARDS_DIR, card_filename)

    try:
        render_card(metrics, roast_result, card_path)
    except Exception as e:
        # Card rendering is non-critical — log but don't fail the request
        print(f"Warning: Card rendering failed: {e}")
        card_filename = None

    # 5. Build response
    card_url = f"/card/{card_id}" if card_filename else ""

    return RoastResponse(
        wallet=req.wallet,
        roast=_roast_to_dict(roast_result),
        metrics=_metrics_to_dict(metrics),
        card_url=card_url,
    )


@app.get("/card/{card_id}")
async def get_card(card_id: str):
    """Serve a rendered roast card PNG by its ID."""
    # Sanitize card_id — only allow hex chars
    if not re.match(r"^[0-9a-f]{16}$", card_id):
        raise HTTPException(status_code=400, detail="Invalid card ID format")

    card_path = os.path.join(CARDS_DIR, f"{card_id}.png")
    if not os.path.exists(card_path):
        raise HTTPException(status_code=404, detail="Card not found")

    return FileResponse(card_path, media_type="image/png")
