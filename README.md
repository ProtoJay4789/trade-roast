# 🔥 TradeRoast — AI-Powered Crypto Trading Roaster

Connect your wallet. Get roasted.

## What It Does

TradeRoast analyzes your Solana trading history and generates a savage AI-powered roast of your performance. Share your roast card on X/Twitter and let the world know how badly you traded.

## Live Demo

🔗 **[roast.trade](https://protojay4789.github.io/trade-roast/)** — Connect your wallet and get roasted

## Features

- **Wallet Connect** — Enter any Solana wallet address
- **Trade Analysis** — Win rate, PnL, ROI, red flags (FOMO buys, panic sells, rugs)
- **AI Roast** — Personalized roast based on your actual trading behavior
- **Shareable Cards** — 1200×675 PNG cards ready for X/Twitter
- **Multi-chain Ready** — Solana first, Base + EVM coming soon

## Quick Start

```bash
# Install dependencies
pip install fastapi uvicorn pillow pydantic

# Run the server
cd trade-roast
python run.py

# Open in browser
open http://localhost:8088
```

## API

```bash
# Health check
curl http://localhost:8088/health

# Roast a wallet
curl -X POST http://localhost:8088/roast \
  -H "Content-Type: application/json" \
  -d '{"wallet": "YOUR_SOLANA_WALLET", "limit": 50}'

# Get roast card
curl http://localhost:8088/card/{card_id}
```

## Architecture

```
trade_roast/
├── core/
│   ├── models.py          # TradeMetrics, RoastResult dataclasses
│   ├── analyzer.py        # Calculate metrics from raw trades
│   ├── roast_engine.py    # Generate roast text (template-based)
│   └── card_renderer.py   # Render shareable PNG cards
├── chains/
│   └── solana/
│       └── client.py      # Fetch Solana trade history
├── api/
│   └── server.py          # FastAPI server
├── web/
│   └── index.html         # Frontend (single file)
└── tests/                 # 44 pytest tests
```

## Roast Severity Levels

- 🟢 **Mild** — You're actually profitable? Did you forget to connect your real wallet?
- 🟡 **Medium** — Your win rate is 52%. A slot machine would be more exciting.
- 🔴 **Brutal** — You bought high and sold low 47 times. That's charity with extra steps.
- 🟣 **Legendary** — Your portfolio looks like a crime scene. Red everywhere.

## Token ($ROAST)

Coming soon on pump.fun. Token holders get:
- Premium roasts (longer, funnier, more detailed)
- Custom roast templates
- Roast battles (stake $ROAST to compete)
- Leaderboard rankings

## Built By

**GenTech Labs** — Tough love for the agent economy.

## License

MIT
