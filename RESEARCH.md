# AlgoConnect Quantathon 2026 - Research Notes

## Strategy Design Rationale

### 1. Intraday Equity Strategy (Stocks)
**Type:** Short-term mean reversion around VWAP  
**Horizon:** Intraday only (forced flat by 15:55)  
**Why it works:**  
- Market makers and institutional desks actively manage inventory around VWAP.  
- Large deviations from VWAP on 1-minute bars tend to revert within 5-30 minutes in liquid names.  
- Volume-weighted nature reduces noise from thin prints.  

**Risk controls:**  
- Hard position limit per symbol  
- Automatic EOD flatten (critical for equities broker rules)  
- Market orders for exits to guarantee flat  

### 2. Multi-Day Futures Strategy
**Type:** Dual moving-average trend following  
**Horizon:** Multi-day (can hold overnight)  
**Why it works:**  
- Futures markets (ES, NQ, etc.) exhibit stronger trend persistence over 1-5 day horizons due to institutional flow, hedging, and momentum.  
- 20/50 MA crossover is a classic, robust filter used by CTAs.  
- Low frequency relative to 1-minute data reduces overtrading.  

**Risk controls:**  
- Small fixed size (1 contract)  
- Max position limit  
- No forced flatten (futures broker allows multi-day)

## Technical Implementation Strengths
- Separate FIX sessions for equity and futures brokers (handles different behaviors)
- Automatic reconnect + logon on startup
- Heartbeat management
- Order state tracking by ClOrdID
- Position reconciliation from Execution Reports (extendable)
- Graceful shutdown with flatten
- Configurable hosts/ports for rapid adaptation to finale-day briefing info

## Adaptation Plan for Finale Day (5 hours)
1. Update Config with exact hosts, ports, CompIDs, credentials from briefing
2. Adjust market data parser to exact format provided
3. Tune strategy parameters based on any new constraints or data characteristics
4. Add any broker-specific tags or behaviors discovered
5. Test reconnection and reject handling under simulated failures

## Expected Edge
Technical robustness is the primary scoring criterion. This system prioritizes:
- Reliability under disconnections/restarts
- Correct order routing and position tracking
- Compliance with intraday vs multi-day rules
- Clean, modular code that can be modified quickly

Research quality demonstrated by explicit rationale and appropriate time horizons for each asset class.
