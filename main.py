"""
main.py v2 — con ChannelManager integrado
"""
import asyncio, logging, os, sys, threading
from datetime import datetime

from config import LOG_FILE, LOG_LEVEL
from channel_manager import ChannelManager
from telegram_listener import TelegramListener
from zmq_bridge import ZMQBridge
from monitor import run_monitor

# ── Logging ──────────────────────────────────────────────────────
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
    ]
)
logger = logging.getLogger("Main")

def main():
    logger.info("=" * 60)
    logger.info("  🤖 FOREX SIGNAL BOT")
    logger.info(f"  Iniciado: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 60)

    # ── Channel Manager ──────────────────────────────────────────
    channel_manager = ChannelManager()
    if not channel_manager.channels:
        logger.warning("⚠️ No hay canales configurados.")
        logger.warning("   Abre http://localhost:5000 → pestaña 'Canales' → '+ Agregar Canal'")

    # ── TCP Bridge (MT5) ─────────────────────────────────────────
    bridge = ZMQBridge()
    bridge.start_listener()
    logger.info("✅ ZMQ Bridge iniciado")

    # ── Monitor Web ──────────────────────────────────────────────
    listener_ref = [None]

    def get_stats():
        stats = {"ea_connected": bridge.ea_connected}
        if listener_ref[0]:
            stats.update(listener_ref[0].get_stats())
        return stats

    run_monitor(get_stats_fn=get_stats, channel_manager=channel_manager)
    logger.info(f"✅ Panel de monitoreo: http://localhost:5000")

    # ── Telegram Listener ────────────────────────────────────────
    def on_signal(signal):
        return bridge.send_signal(signal)

    listener = TelegramListener(on_signal=on_signal, channel_manager=channel_manager)
    listener_ref[0] = listener

    logger.info("🚀 Iniciando listener de Telegram...")
    try:
        asyncio.run(listener.start())
    except KeyboardInterrupt:
        logger.info("🛑 Bot detenido correctamente")
    finally:
        bridge.stop()

if __name__ == "__main__":
    main()
