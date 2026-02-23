"""
zmq_bridge.py — v6: opción para forzar órdenes a mercado
"""

import socket
import json
import logging
import threading
import time
from datetime import datetime
from typing import Optional, Callable

from config import ZMQ_HOST, ZMQ_PORT_PUSH, DEFAULT_LOT_SIZE, MAX_LOT_SIZE
from signal_parser import ForexSignal

logger = logging.getLogger("TCPBridge")

def compact_json(obj: dict) -> str:
    return json.dumps(obj, separators=(',', ':'))


class ZMQBridge:

    def __init__(self, on_confirmation: Optional[Callable] = None):
        self.on_confirmation = on_confirmation
        self._running        = False
        self.confirmations   = []
        self._client_sock    = None
        self._client_lock    = threading.Lock()

        self._server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._server.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        self._server.bind((ZMQ_HOST, ZMQ_PORT_PUSH))
        self._server.listen(1)
        self._server.settimeout(1.0)
        logger.info(f"🔌 Servidor TCP en {ZMQ_HOST}:{ZMQ_PORT_PUSH}")

    def start_listener(self):
        self._running = True
        threading.Thread(target=self._accept_loop, daemon=True).start()
        logger.info("🔊 TCP Bridge iniciado")

    def _accept_loop(self):
        while self._running:
            try:
                client, addr = self._server.accept()
                client.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
                logger.info(f"✅ EA de MT5 conectado desde {addr}")
                with self._client_lock:
                    if self._client_sock:
                        try: self._client_sock.close()
                        except: pass
                    self._client_sock = client
                threading.Thread(target=self._read_loop, args=(client,), daemon=True).start()
            except socket.timeout:
                continue
            except Exception as e:
                if self._running:
                    logger.error(f"Error accept: {e}")

    def _read_loop(self, client: socket.socket):
        buffer = ""
        last_heartbeat = time.time()
        client.settimeout(1.0)
        try:
            while self._running:
                if time.time() - last_heartbeat > 60:
                    try:
                        client.sendall((compact_json({"action":"PING","id":"hb"}) + "\n").encode())
                        last_heartbeat = time.time()
                    except Exception as e:
                        logger.warning(f"Heartbeat falló: {e}")
                        break
                try:
                    data = client.recv(4096).decode("utf-8", errors="ignore")
                    if not data:
                        break
                    buffer += data
                    while "\n" in buffer:
                        line, buffer = buffer.split("\n", 1)
                        line = line.strip()
                        if line:
                            self._process_confirmation(line)
                except socket.timeout:
                    continue
        except Exception as e:
            logger.warning(f"Read loop: {e}")
        finally:
            with self._client_lock:
                if self._client_sock == client:
                    self._client_sock = None
            try: client.close()
            except: pass
            logger.info("⚠️ EA desconectado — esperando reconexión...")

    def _process_confirmation(self, raw: str):
        try:
            data = json.loads(raw)
            status = data.get("status", "")
            if status == "EA_CONNECTED":
                t = data.get("type", "")
                logger.info(f"🤝 EA MT5 | #{data.get('account')} | {t} | "
                            f"{data.get('broker','')} | "
                            f"Balance: {data.get('currency','')} {data.get('balance')} | "
                            f"Equity: {data.get('equity')}")
            elif status == "OPENED":
                logger.info(f"✅ Orden ABIERTA — #{data.get('ticket')} | "
                            f"{data.get('symbol')} {data.get('action')} @ {data.get('price')}")
            elif status == "CLOSED":
                logger.info(f"🔒 Cerradas: {data.get('closed')} posiciones")
            elif status == "PONG":
                pass
            elif status == "ERROR":
                logger.error(f"❌ EA Error — código {data.get('error_code')}: {data.get('error_msg')}")
            else:
                logger.info(f"📨 EA: {data}")

            if status not in ("PONG",):
                self.confirmations.append({"timestamp": datetime.now().isoformat(), **data})
                self.confirmations = self.confirmations[-200:]
                if self.on_confirmation:
                    self.on_confirmation(data)
        except json.JSONDecodeError:
            logger.warning(f"Respuesta inválida: {raw[:100]}")

    def send_signal(self, signal: ForexSignal) -> bool:
        lot        = min(signal.lot_size or DEFAULT_LOT_SIZE, MAX_LOT_SIZE)
        tp_targets = signal.tp if signal.tp else [0]
        n          = len(tp_targets)

        # ── Decidir entry ──────────────────────────────────────────
        # Si FORCE_MARKET_ORDER = True en config → siempre a mercado (entry=0)
        try:
            from config import FORCE_MARKET_ORDER
            force_market = FORCE_MARKET_ORDER
        except ImportError:
            force_market = False

        if force_market:
            entry = 0  # Mercado inmediato
            logger.info(f"📤 MARKET ORDER — {signal.pair} {signal.action} | {n} orden(es)")
        else:
            entry = signal.get_entry_price() if hasattr(signal, 'get_entry_price') else (signal.entry or 0)
            logger.info(f"📤 {n} orden(es) — {signal.pair} {signal.action} | "
                        f"Entry: {entry or 'MARKET'} | TPs: {signal.tp or 'sin TP'}")

        success = 0
        for i, tp in enumerate(tp_targets):
            order = {
                "action":    signal.action,
                "symbol":    signal.pair,
                "lot":       lot,
                "entry":     entry,
                "sl":        signal.sl or 0,
                "tp":        tp,
                "comment":   f"ForexBot|TP{i+1}",
                "timestamp": datetime.now().isoformat(),
                "id":        self._generate_order_id(),
            }
            if self._send_raw(compact_json(order) + "\n"):
                success += 1
                logger.info(f"  ✅ Orden {i+1}/{n} — TP: {tp or 'sin TP'}")
            else:
                logger.error(f"  ❌ Falló orden {i+1}/{n}")
            time.sleep(0.2)

        return success > 0

    def close_all(self, symbol: Optional[str] = None):
        cmd = {"action":"CLOSE_ALL","symbol":symbol or "","id":self._generate_order_id()}
        return self._send_raw(compact_json(cmd) + "\n")

    def _send_raw(self, msg: str) -> bool:
        with self._client_lock:
            if not self._client_sock:
                logger.warning("⚠️ EA no conectado — señal perdida")
                return False
            try:
                self._client_sock.sendall(msg.encode("utf-8"))
                return True
            except Exception as e:
                logger.error(f"❌ Error enviando: {e}")
                self._client_sock = None
                return False

    def _generate_order_id(self) -> str:
        return f"FB_{int(time.time()*1000)}"

    @property
    def ea_connected(self) -> bool:
        with self._client_lock:
            return self._client_sock is not None

    def stop(self):
        self._running = False
        with self._client_lock:
            if self._client_sock:
                try: self._client_sock.close()
                except: pass
        try: self._server.close()
        except: pass
        logger.info("TCP Bridge detenido")