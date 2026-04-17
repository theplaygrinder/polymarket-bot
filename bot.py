"""
Polymarket Copy Trading Bot
Automatically mirrors positions from top-performing traders.
"""

import os
import json
import time
import logging
import threading
from datetime import datetime
from typing import Optional, List, Dict
import requests

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

# ── Polymarket API endpoints ──────────────────────────────────────────────────
CLOB_API  = "https://clob.polymarket.com"
GAMMA_API = "https://gamma-api.polymarket.com"
DATA_API  = "https://data-api.polymarket.com"
POLYGON_RPC = "https://polygon-rpc.com"
USDC_CONTRACT = "0x2791Bca1f2de4661ED88A30C99A7a9449Aa84174"  # USDC on Polygon


class PolymarketBot:
    def __init__(self):
        self.private_key: Optional[str] = os.getenv("PRIVATE_KEY", "").strip()
        self.wallet_address: Optional[str] = os.getenv("WALLET_ADDRESS", "").strip()
        self.running = False
        self._thread: Optional[threading.Thread] = None
        self.status = "stopped"          # stopped | running | analyzing | trading | error
        self.status_message = ""
        self.positions: List[Dict] = []
        self.trades: List[Dict] = []
        self.top_traders: List[Dict] = []
        self.portfolio_value: float = 0.0
        self.last_cycle: Optional[str] = None
        self.next_cycle: Optional[str] = None
        self.client = None

        self.settings: Dict = {
            "max_position_pct":    0.10,   # max % of portfolio per trade
            "max_positions":       5,       # max simultaneous open positions
            "top_traders_count":   5,       # how many top traders to follow
            "min_trader_profit":   500,     # min USDC profit to follow a trader
            "min_consensus":       0.60,    # min fraction of traders agreeing
            "check_interval_sec":  300,     # seconds between trading cycles
            "max_position_usdc":   50.0,    # hard cap per position in USDC
            "min_position_usdc":   5.0,     # minimum order size in USDC
        }

        if self.private_key:
            self._init_client()

    # ── Initialisation ─────────────────────────────────────────────────────────

    def configure(self, private_key: str, settings: Optional[Dict] = None) -> Dict:
        """Set private key and optionally update settings."""
        self.private_key = private_key.strip()
        if settings:
            self.settings.update(settings)
        return self._init_client()

    def update_settings(self, settings: Dict) -> Dict:
        self.settings.update(settings)
        return {"success": True, "settings": self.settings}

    def _init_client(self) -> Dict:
        if not self.private_key:
            return {"success": False, "message": "No private key provided"}
        try:
            from py_clob_client.client import ClobClient
            from eth_account import Account

            account = Account.from_key(self.private_key)
            self.wallet_address = account.address

            self.client = ClobClient(
                host=CLOB_API,
                chain_id=137,
                key=self.private_key,
                signature_type=0,
                funder=self.wallet_address,
            )
            self.client.set_api_creds(self.client.create_or_derive_api_creds())
            logger.info("Client initialised for %s", self.wallet_address)
            self.portfolio_value = self.get_usdc_balance()
            return {"success": True, "address": self.wallet_address}
        except ImportError:
            return {"success": False, "message": "py-clob-client not installed. Run: pip install py-clob-client"}
        except Exception as e:
            logger.error("Client init failed: %s", e)
            return {"success": False, "message": str(e)}

    # ── Balance & positions ────────────────────────────────────────────────────

    def get_usdc_balance(self) -> float:
        """Query USDC balance on Polygon via RPC."""
        if not self.wallet_address:
            return 0.0
        try:
            addr_padded = self.wallet_address[2:].lower().zfill(64)
            payload = {
                "jsonrpc": "2.0", "method": "eth_call",
                "params": [{"to": USDC_CONTRACT,
                            "data": f"0x70a08231000000000000000000000000{addr_padded}"}, "latest"],
                "id": 1,
            }
            r = requests.post(POLYGON_RPC, json=payload, timeout=10)
            if r.status_code == 200:
                balance = int(r.json().get("result", "0x0"), 16) / 1e6
                self.portfolio_value = balance
                return balance
        except Exception as e:
            logger.error("Balance check failed: %s", e)
        return self.portfolio_value

    def get_my_positions(self) -> List[Dict]:
        if not self.wallet_address:
            return []
        try:
            r = requests.get(f"{DATA_API}/positions",
                             params={"user": self.wallet_address, "sizeThreshold": "1"},
                             timeout=10)
            if r.status_code == 200:
                data = r.json()
                self.positions = data if isinstance(data, list) else data.get("data", [])
                return self.positions
        except Exception as e:
            logger.error("My positions failed: %s", e)
        return []

    # ── Top-trader discovery ───────────────────────────────────────────────────

    def get_top_traders(self) -> List[Dict]:
        limit = self.settings["top_traders_count"] * 3  # oversample, then filter
        try:
            r = requests.get(f"{DATA_API}/leaderboard",
                             params={"window": "1m", "limit": limit},
                             timeout=10)
            if r.status_code == 200:
                data = r.json()
                traders = data if isinstance(data, list) else data.get("data", [])
                # Filter by minimum profit
                min_p = self.settings["min_trader_profit"]
                filtered = [t for t in traders if float(t.get("profit", 0) or 0) >= min_p]
                self.top_traders = filtered[: self.settings["top_traders_count"]]
                return self.top_traders
        except Exception as e:
            logger.error("Leaderboard failed: %s", e)
        return []

    def get_trader_positions(self, address: str) -> List[Dict]:
        try:
            r = requests.get(f"{DATA_API}/positions",
                             params={"user": address, "sizeThreshold": "10"},
                             timeout=10)
            if r.status_code == 200:
                data = r.json()
                return data if isinstance(data, list) else data.get("data", [])
        except Exception as e:
            logger.error("Positions for %s failed: %s", address, e)
        return []

    # ── Signal generation ──────────────────────────────────────────────────────

    def build_trade_signals(self) -> List[Dict]:
        """
        For each market where top traders hold positions, calculate weighted
        consensus. Return markets where ≥ min_consensus agree on a direction.
        """
        traders = self.get_top_traders()
        if not traders:
            self._log("No top traders found")
            return []

        votes: Dict[str, Dict] = {}

        for trader in traders:
            address = trader.get("proxyWallet") or trader.get("address", "")
            profit  = float(trader.get("profit", 0) or 0)
            weight  = max(profit, 1.0)

            for pos in self.get_trader_positions(address):
                token_id = pos.get("asset_id") or pos.get("conditionId") or ""
                if not token_id:
                    continue
                outcome = str(pos.get("outcome", "yes")).lower()
                size    = float(pos.get("size", 0) or pos.get("currentValue", 0) or 0)

                if token_id not in votes:
                    votes[token_id] = {
                        "token_id": token_id,
                        "question": (pos.get("title")
                                     or pos.get("market", {}).get("question", "Unknown market")),
                        "yes_w": 0.0, "no_w": 0.0,
                        "trader_count": 0,
                    }

                if outcome in ("yes", "1", "true"):
                    votes[token_id]["yes_w"] += weight * size
                else:
                    votes[token_id]["no_w"] += weight * size
                votes[token_id]["trader_count"] += 1

        signals = []
        threshold = self.settings["min_consensus"]
        for v in votes.values():
            total = v["yes_w"] + v["no_w"]
            if total == 0:
                continue
            yes_pct = v["yes_w"] / total
            no_pct  = v["no_w"]  / total
            if yes_pct >= threshold:
                signals.append({**v, "side": "YES", "confidence": round(yes_pct, 3)})
            elif no_pct >= threshold:
                signals.append({**v, "side": "NO",  "confidence": round(no_pct, 3)})

        signals.sort(key=lambda x: x["confidence"], reverse=True)
        self._log(f"Generated {len(signals)} trade signals from {len(traders)} traders")
        return signals

    # ── Order execution ────────────────────────────────────────────────────────

    def _get_token_price(self, token_id: str) -> Optional[Dict]:
        try:
            r = requests.get(f"{CLOB_API}/book", params={"token_id": token_id}, timeout=10)
            if r.status_code == 200:
                return r.json()
        except:
            pass
        return None

    def place_order(self, token_id: str, side: str, size_usdc: float) -> Optional[Dict]:
        if not self.client:
            return None
        try:
            from py_clob_client.clob_types import MarketOrderArgs

            order_args = MarketOrderArgs(token_id=token_id, amount=size_usdc)
            signed = self.client.create_market_order(order_args)
            result = self.client.post_order(signed)

            record = {
                "time":       datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
                "token_id":   token_id[:12] + "…",
                "side":       side,
                "size_usdc":  round(size_usdc, 2),
                "order_id":   result.get("orderID", "—"),
                "status":     result.get("status", "placed"),
            }
            self.trades.insert(0, record)
            self.trades = self.trades[:50]
            logger.info("Order placed: %s %s $%.2f", side, token_id[:10], size_usdc)
            return result
        except Exception as e:
            logger.error("Order failed: %s", e)
            self._record_failed_trade(token_id, side, size_usdc, str(e))
            return None

    def _record_failed_trade(self, token_id, side, size, error):
        self.trades.insert(0, {
            "time":      datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
            "token_id":  token_id[:12] + "…",
            "side":      side,
            "size_usdc": round(size, 2),
            "order_id":  "—",
            "status":    f"FAILED: {error[:60]}",
        })
        self.trades = self.trades[:50]

    # ── Trading cycle ──────────────────────────────────────────────────────────

    def run_cycle(self):
        self.last_cycle = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
        self._set_status("analyzing", "Checking top traders…")

        balance = self.get_usdc_balance()
        if balance < self.settings["min_position_usdc"] * 2:
            self._set_status("running", f"Balance too low ({balance:.2f} USDC). Waiting.")
            return

        my_positions    = self.get_my_positions()
        my_token_ids    = {p.get("asset_id") or p.get("conditionId", "") for p in my_positions}
        open_count      = len(my_positions)
        max_pos         = self.settings["max_positions"]
        available_slots = max(0, max_pos - open_count)

        if available_slots == 0:
            self._set_status("running", f"Max positions ({max_pos}) reached. Monitoring.")
            return

        signals = self.build_trade_signals()
        new_signals = [s for s in signals if s["token_id"] not in my_token_ids]

        if not new_signals:
            self._set_status("running", "No new signals. Waiting for next cycle.")
            return

        # Position sizing: equal-weight among available slots, capped
        per_trade = balance / max(available_slots, 1)
        per_trade = min(per_trade, self.settings["max_position_usdc"])
        per_trade = min(per_trade, balance * self.settings["max_position_pct"])
        per_trade = max(per_trade, self.settings["min_position_usdc"])

        trades_placed = 0
        for signal in new_signals[:available_slots]:
            if per_trade > self.get_usdc_balance() * 0.95:
                break
            self._set_status("trading", f"Placing {signal['side']} on: {signal['question'][:50]}")
            result = self.place_order(signal["token_id"], signal["side"], per_trade)
            if result:
                trades_placed += 1
            time.sleep(2)

        self._set_status("running", f"Cycle done. {trades_placed} new trade(s) placed.")

    def _run_loop(self):
        while self.running:
            try:
                self.run_cycle()
            except Exception as e:
                logger.exception("Unhandled error in cycle")
                self._set_status("error", str(e))
                time.sleep(30)
                if self.running:
                    self._set_status("running", "Recovered from error")

            interval = self.settings["check_interval_sec"]
            self.next_cycle = datetime.utcnow().strftime(
                f"Next check in {interval // 60} min"
            )
            for _ in range(interval):
                if not self.running:
                    break
                time.sleep(1)

    # ── Public control API ─────────────────────────────────────────────────────

    def start(self) -> Dict:
        if self.running:
            return {"success": False, "message": "Bot is already running"}
        if not self.client:
            return {"success": False, "message": "Configure your private key first"}
        self.running = True
        self._set_status("running", "Bot started")
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        return {"success": True, "message": "Bot started successfully"}

    def stop(self) -> Dict:
        self.running = False
        self._set_status("stopped", "Bot stopped by user")
        return {"success": True, "message": "Bot stopped"}

    def run_now(self) -> Dict:
        """Trigger an immediate cycle without waiting."""
        if not self.client:
            return {"success": False, "message": "Configure your private key first"}
        t = threading.Thread(target=self.run_cycle, daemon=True)
        t.start()
        return {"success": True, "message": "Manual cycle started"}

    def get_state(self) -> Dict:
        return {
            "status":          self.status,
            "status_message":  self.status_message,
            "running":         self.running,
            "configured":      bool(self.client),
            "wallet_address":  self.wallet_address or "Not configured",
            "portfolio_value": round(self.portfolio_value, 2),
            "positions":       self.positions[:20],
            "trades":          self.trades[:20],
            "top_traders":     self.top_traders[:10],
            "settings":        self.settings,
            "last_cycle":      self.last_cycle,
            "next_cycle":      self.next_cycle,
        }

    # ── Helpers ────────────────────────────────────────────────────────────────

    def _set_status(self, status: str, message: str = ""):
        self.status = status
        self.status_message = message
        logger.info("[%s] %s", status.upper(), message)

    def _log(self, msg: str):
        logger.info(msg)
