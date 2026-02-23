"""
telegram_listener.py v3
Fix: deduplicación de señales (ignora EDIT si ya procesamos el mismo mensaje)
"""
import asyncio, logging, json, os, time
from datetime import datetime
from telethon import TelegramClient, events
from config import (TELEGRAM_API_ID, TELEGRAM_API_HASH, TELEGRAM_PHONE,
                    SIGNALS_FILE, MAX_SIGNALS_HISTORY)
from signal_parser import SignalParser
from channel_manager import ChannelManager

logger = logging.getLogger("TelegramListener")

class TelegramListener:
    def __init__(self, on_signal=None, channel_manager: ChannelManager = None):
        self.client          = TelegramClient("forex_bot", TELEGRAM_API_ID, TELEGRAM_API_HASH)
        self.parser          = SignalParser()
        self.on_signal       = on_signal
        self.channel_manager = channel_manager or ChannelManager()
        self.stats           = {"messages": 0, "detected": 0, "sent": 0, "rejected": 0}
        # Deduplicación: guarda (chat_id, message_id) de mensajes ya procesados
        # con timestamp para limpiarlos después de 5 minutos
        self._processed = {}   # {(chat_id, msg_id): timestamp}

    def _already_processed(self, chat_id: int, msg_id: int) -> bool:
        key = (chat_id, msg_id)
        # Limpiar entradas viejas (> 5 min)
        now = time.time()
        self._processed = {k: v for k, v in self._processed.items() if now - v < 300}
        if key in self._processed:
            return True
        self._processed[key] = now
        return False

    async def start(self):
        await self.client.start(phone=TELEGRAM_PHONE)
        me = await self.client.get_me()
        logger.info(f"✅ Conectado como: {me.first_name} (@{me.username})")

        channels = self.channel_manager.get_telethon_channels()
        if not channels:
            logger.error("❌ No hay canales. Agrega canales en http://localhost:5000")
            return

        @self.client.on(events.NewMessage(chats=channels))
        async def on_new(event):
            await self._handle_message(event, edited=False)

        @self.client.on(events.MessageEdited(chats=channels))
        async def on_edit(event):
            await self._handle_message(event, edited=True)

        for ch_id in channels:
            try:
                entity = await self.client.get_entity(ch_id)
                name = getattr(entity, 'title', str(ch_id))
                ch_str = str(ch_id)
                if ch_str in self.channel_manager.channels:
                    if self.channel_manager.channels[ch_str]["name"] in (ch_str, ""):
                        self.channel_manager.channels[ch_str]["name"] = name
                        self.channel_manager._save()
                logger.info(f"📡 Escuchando canal: {name}")
            except Exception as e:
                logger.error(f"❌ Canal {ch_id}: {e}")

        logger.info("👂 Escuchando señales... (Ctrl+C para detener)")
        await self.client.run_until_disconnected()

    async def _handle_message(self, event, edited=False):
        self.stats["messages"] += 1
        try:
            chat    = await event.get_chat()
            ch_id   = str(event.chat_id)
            ch_name = getattr(chat, 'title', ch_id)
        except:
            ch_id, ch_name = str(event.chat_id), str(event.chat_id)

        prefix = "✏️ [EDIT]" if edited else "📨"
        text = event.text or ""
        logger.info(f"{prefix} Mensaje de [{ch_name}] ID#{event.id}: {text[:80]}")

        # ── Verificar horario del canal ───────────────────────────
        if not self.channel_manager.is_active(ch_id):
            logger.debug(f"Canal {ch_name} inactivo — ignorando")
            return

        if not text.strip():
            return

        # ── Parsear señal ─────────────────────────────────────────
        signal = self.parser.parse(text)
        if not signal:
            return

        # ── Deduplicación ─────────────────────────────────────────
        # Si ya procesamos este mensaje (nuevo o edit), no volver a abrir órdenes
        if self._already_processed(event.chat_id, event.id):
            logger.info(f"⏭️ Señal duplicada (ID#{event.id}) — ignorada")
            return

        self.stats["detected"] += 1
        logger.info(f"🎯 Señal detectada: {signal}")
        logger.info(f"🎯 Confianza: {signal.confidence:.0%}")

        lot_override = self.channel_manager.get_lot_override(ch_id)
        if lot_override:
            signal.lot_size = lot_override

        valid, reason = signal.is_valid()
        if not valid:
            self.stats["rejected"] += 1
            logger.warning(f"❌ Señal rechazada: {reason}")
            return

        self._save_signal(signal, ch_name)

        if self.on_signal:
            success = self.on_signal(signal)
            if success:
                self.stats["sent"] += 1
                logger.info(f"✅ Señal enviada a MT4/MT5")
            else:
                self.stats["rejected"] += 1
                logger.error(f"❌ Error enviando señal al EA")

    def _save_signal(self, signal, channel_name: str):
        history = []
        if os.path.exists(SIGNALS_FILE):
            try:
                with open(SIGNALS_FILE) as f:
                    history = json.load(f)
            except:
                pass
        history.append({
            "timestamp": datetime.now().isoformat(),
            "channel":   channel_name,
            "signal":    signal.to_dict(),
        })
        history = history[-MAX_SIGNALS_HISTORY:]
        with open(SIGNALS_FILE, "w") as f:
            json.dump(history, f, indent=2)

    def get_stats(self) -> dict:
        return {
            "messages_received": self.stats["messages"],
            "signals_detected":  self.stats["detected"],
            "signals_sent":      self.stats["sent"],
            "signals_rejected":  self.stats["rejected"],
        }