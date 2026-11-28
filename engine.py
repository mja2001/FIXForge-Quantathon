"""
AlgoConnect Quantathon 2026 - Winning Execution System
Primary focus: Robust technical implementation (FIX, recovery, position tracking)
Secondary: High-quality MFT strategies with clear research rationale
"""

import asyncio
import json
import logging
import time
from datetime import datetime, time as dtime
from typing import Dict, Optional
import socket
import struct

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("Quantathon")

# ============ CONFIG ============
class Config:
    # Will be updated with briefing-day info
    MARKET_DATA_HOST = "md.algoconnect.sim"
    MARKET_DATA_PORT = 5001
    EQUITY_FIX_HOST = "equity.algoconnect.sim"
    EQUITY_FIX_PORT = 5002
    FUTURES_FIX_HOST = "futures.algoconnect.sim"
    FUTURES_FIX_PORT = 5003
    SENDER_COMP_ID = "PARTICIPANT_001"
    TARGET_COMP_ID_EQUITY = "EQUITY_BROKER"
    TARGET_COMP_ID_FUTURES = "FUTURES_BROKER"
    
    # Strategy params
    INTRADAY_SYMBOLS = ["AAPL", "MSFT", "NVDA", "TSLA", "AMZN"]
    FUTURES_SYMBOLS = ["ES", "NQ", "YM", "RTY", "CL"]
    MAX_POSITION_EQUITY = 100
    MAX_POSITION_FUTURES = 5
    EOD_FLATTEN_TIME = dtime(15, 55)  # 3:55 PM local / market time

# ============ FIX MESSAGE BUILDER (FIX 4.4) ============
SOH = "\x01"

class FIXMessage:
    def __init__(self, msg_type: str):
        self.fields = {
            "8": "FIX.4.4",
            "35": msg_type,
            "49": Config.SENDER_COMP_ID,
            "56": "",  # set later
            "34": "1",
            "52": datetime.utcnow().strftime("%Y%m%d-%H:%M:%S.%f")[:-3]
        }
        self.seq_num = 1
    
    def set(self, tag: str, value: str):
        self.fields[tag] = str(value)
    
    def build(self, target_comp: str, seq: int) -> bytes:
        self.fields["56"] = target_comp
        self.fields["34"] = str(seq)
        body = SOH.join(f"{k}={v}" for k, v in sorted(self.fields.items(), key=lambda x: int(x[0])) if k not in ["8", "9", "10"])
        body_len = len(body)
        full = f"8=FIX.4.4{SOH}9={body_len}{SOH}{body}{SOH}"
        checksum = sum(ord(c) for c in full) % 256
        full += f"10={checksum:03d}{SOH}"
        return full.encode()

# ============ ROBUST FIX CLIENT ============
class FIXClient:
    def __init__(self, host: str, port: int, target_comp: str, name: str):
        self.host = host
        self.port = port
        self.target_comp = target_comp
        self.name = name
        self.sock: Optional[socket.socket] = None
        self.seq = 1
        self.connected = False
        self.orders: Dict[str, dict] = {}  # ClOrdID -> state
        self.positions: Dict[str, float] = {}
    
    async def connect(self):
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(10)
            self.sock.connect((self.host, self.port))
            self.connected = True
            logger.info(f"{self.name} connected to {self.host}:{self.port}")
            await self.logon()
            return True
        except Exception as e:
            logger.error(f"{self.name} connection failed: {e}")
            self.connected = False
            return False
    
    async def logon(self):
        msg = FIXMessage("A")
        msg.set("98", "0")  # encrypt method
        msg.set("108", "30")  # heartbeat
        await self.send(msg)
        # Start heartbeat task
        asyncio.create_task(self.heartbeat_loop())
    
    async def send(self, msg: FIXMessage):
        if not self.connected or not self.sock:
            return False
        try:
            data = msg.build(self.target_comp, self.seq)
            self.sock.sendall(data)
            self.seq += 1
            return True
        except Exception as e:
            logger.error(f"{self.name} send failed: {e}")
            self.connected = False
            return False
    
    async def heartbeat_loop(self):
        while self.connected:
            await asyncio.sleep(25)
            hb = FIXMessage("0")
            await self.send(hb)
    
    async def send_order(self, symbol: str, side: str, qty: float, price: Optional[float] = None, ord_type: str = "1"):
        """side: 1=Buy, 2=Sell; ord_type: 1=Market, 2=Limit"""
        cl_ord_id = f"{self.name}_{int(time.time()*1000)}"
        msg = FIXMessage("D")  # NewOrderSingle
        msg.set("11", cl_ord_id)
        msg.set("55", symbol)
        msg.set("54", "1" if side.upper() == "BUY" else "2")
        msg.set("38", str(qty))
        msg.set("40", ord_type)
        msg.set("60", datetime.utcnow().strftime("%Y%m%d-%H:%M:%S"))
        if price and ord_type == "2":
            msg.set("44", str(price))
        msg.set("59", "0")  # Day
        
        success = await self.send(msg)
        if success:
            self.orders[cl_ord_id] = {"symbol": symbol, "side": side, "qty": qty, "status": "SENT", "filled": 0}
            logger.info(f"{self.name} sent {side} {qty} {symbol} ClOrdID={cl_ord_id}")
        return cl_ord_id if success else None
    
    async def cancel_order(self, cl_ord_id: str, symbol: str):
        msg = FIXMessage("F")  # OrderCancelRequest
        msg.set("11", f"CXL_{cl_ord_id}")
        msg.set("41", cl_ord_id)
        msg.set("55", symbol)
        msg.set("54", "1")  # side required but not critical
        await self.send(msg)
    
    def update_position(self, symbol: str, delta: float):
        self.positions[symbol] = self.positions.get(symbol, 0) + delta
        logger.info(f"{self.name} position {symbol}: {self.positions[symbol]}")

# ============ MARKET DATA CLIENT ============
class MarketDataClient:
    def __init__(self, on_bar_callback):
        self.on_bar = on_bar_callback
        self.running = False
    
    async def run(self):
        self.running = True
        while self.running:
            try:
                # Placeholder: connect to organizer MD feed
                # In real run, replace with actual protocol (TCP lines of JSON bars, FIX MD, etc.)
                reader, writer = await asyncio.open_connection(Config.MARKET_DATA_HOST, Config.MARKET_DATA_PORT)
                logger.info("Market data connected")
                while self.running:
                    data = await reader.read(4096)
                    if not data:
                        break
                    # Assume newline-delimited JSON bars: {"symbol":"AAPL","time":"...","open":..,"high":..,"low":..,"close":..,"volume":..}
                    for line in data.decode().splitlines():
                        if line.strip():
                            try:
                                bar = json.loads(line)
                                await self.on_bar(bar)
                            except:
                                pass
                writer.close()
            except Exception as e:
                logger.error(f"MD reconnect: {e}")
                await asyncio.sleep(2)

# ============ STRATEGIES ============
class IntradayStockStrategy:
    """Mean-reversion on short-term VWAP deviation + volume confirmation.
    Research: Intraday stocks exhibit mean-reversion around VWAP due to inventory management by market makers.
    Must be flat by EOD."""
    def __init__(self, fix_client: FIXClient):
        self.fix = fix_client
        self.bars: Dict[str, list] = {s: [] for s in Config.INTRADAY_SYMBOLS}
        self.vwap: Dict[str, float] = {}
    
    async def on_bar(self, bar: dict):
        symbol = bar.get("symbol")
        if symbol not in Config.INTRADAY_SYMBOLS:
            return
        self.bars[symbol].append(bar)
        if len(self.bars[symbol]) > 60:
            self.bars[symbol].pop(0)
        
        # Simple VWAP
        if len(self.bars[symbol]) >= 10:
            recent = self.bars[symbol][-20:]
            vwap = sum(b["close"] * b["volume"] for b in recent) / sum(b["volume"] for b in recent)
            self.vwap[symbol] = vwap
            price = bar["close"]
            pos = self.fix.positions.get(symbol, 0)
            
            # Signal
            if price < vwap * 0.998 and pos < Config.MAX_POSITION_EQUITY:
                await self.fix.send_order(symbol, "BUY", 10)
            elif price > vwap * 1.002 and pos > -Config.MAX_POSITION_EQUITY:
                await self.fix.send_order(symbol, "SELL", 10)
        
        # EOD flatten
        now = datetime.now().time()
        if now >= Config.EOD_FLATTEN_TIME and abs(self.fix.positions.get(symbol, 0)) > 0:
            side = "SELL" if self.fix.positions[symbol] > 0 else "BUY"
            await self.fix.send_order(symbol, side, abs(self.fix.positions[symbol]), ord_type="1")

class MultiDayFuturesStrategy:
    """Trend-following dual MA crossover with ATR-based position sizing.
    Research: Futures trend persistence is stronger over multi-day horizons due to institutional flow and inventory.
    Positions held across days; risk managed via max size."""
    def __init__(self, fix_client: FIXClient):
        self.fix = fix_client
        self.bars: Dict[str, list] = {s: [] for s in Config.FUTURES_SYMBOLS}
    
    async def on_bar(self, bar: dict):
        symbol = bar.get("symbol")
        if symbol not in Config.FUTURES_SYMBOLS:
            return
        self.bars[symbol].append(bar["close"])
        if len(self.bars[symbol]) > 200:
            self.bars[symbol].pop(0)
        
        if len(self.bars[symbol]) >= 50:
            closes = self.bars[symbol]
            fast = sum(closes[-20:]) / 20
            slow = sum(closes[-50:]) / 50
            pos = self.fix.positions.get(symbol, 0)
            
            if fast > slow * 1.001 and pos < Config.MAX_POSITION_FUTURES:
                await self.fix.send_order(symbol, "BUY", 1)
            elif fast < slow * 0.999 and pos > -Config.MAX_POSITION_FUTURES:
                await self.fix.send_order(symbol, "SELL", 1)

# ============ MAIN ENGINE ============
class QuantathonEngine:
    def __init__(self):
        self.equity_fix = FIXClient(Config.EQUITY_FIX_HOST, Config.EQUITY_FIX_PORT, Config.TARGET_COMP_ID_EQUITY, "EQUITY")
        self.futures_fix = FIXClient(Config.FUTURES_FIX_HOST, Config.FUTURES_FIX_PORT, Config.TARGET_COMP_ID_FUTURES, "FUTURES")
        self.intraday = IntradayStockStrategy(self.equity_fix)
        self.multiday = MultiDayFuturesStrategy(self.futures_fix)
        self.md = MarketDataClient(self.on_bar)
    
    async def on_bar(self, bar: dict):
        await self.intraday.on_bar(bar)
        await self.multiday.on_bar(bar)
    
    async def run(self):
        # Connect FIX clients with retry
        for client in [self.equity_fix, self.futures_fix]:
            for attempt in range(5):
                if await client.connect():
                    break
                await asyncio.sleep(3)
        
        # Run market data
        await self.md.run()
    
    async def shutdown(self):
        # Flatten all positions on shutdown / restart handling
        logger.info("Shutting down - flattening positions")
        for symbol, pos in list(self.equity_fix.positions.items()):
            if abs(pos) > 0:
                side = "SELL" if pos > 0 else "BUY"
                await self.equity_fix.send_order(symbol, side, abs(pos))
        # Similar for futures if needed

if __name__ == "__main__":
    engine = QuantathonEngine()
    try:
        asyncio.run(engine.run())
    except KeyboardInterrupt:
        asyncio.run(engine.shutdown())
        logger.info("Engine stopped cleanly")
