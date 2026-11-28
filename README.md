# AlgoConnect Quantathon 2026

**Individual entry system focused on winning via technical robustness + research quality.**

## Requirements Satisfied
- Intraday MFT stock strategy (flat by EOD)
- Multi-day MFT futures strategy
- Automated execution system
- FIX protocol to two simulated brokers
- Market data ingestion (1-minute bars)
- Order tracking, position management
- Handles rejections, disconnections, restarts
- Local execution (no server deploy)

## Quick Start
```bash
cd algoconnect_quantathon_2026
python -m venv venv
source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements.txt
python src/engine.py
```

## Configuration
Edit `src/engine.py` → `Config` class with hosts, ports, and CompIDs provided at the in-person briefing.

## Architecture
- `src/engine.py` — Main engine, FIX clients, strategies, market data loop
- Strategies are fully modular and can be swapped in <5 minutes
- Position and order state is tracked independently per broker

## Finale Day Adaptation
The 5-hour window after briefing is designed for exactly this architecture:
1. Drop in the real connection details
2. Match the market data format
3. Tune parameters or add filters based on new information
4. Stress-test reconnect and reject paths

**Goal:** Demonstrate production-grade execution reliability while showing thoughtful strategy design.
