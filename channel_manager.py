"""
channel_manager.py — Gestión de canales con horarios
"""
import json, os, logging
from datetime import datetime
from typing import Optional

logger = logging.getLogger("ChannelManager")
CHANNELS_FILE = "channels.json"

DEFAULT_CHANNEL = {
    "id": "", "name": "", "enabled": True,
    "schedule": {"always": True, "days": [0,1,2,3,4,5,6], "hour_start": 0, "hour_end": 23},
    "lot_override": None, "notes": ""
}

class ChannelManager:
    def __init__(self):
        self.channels = {}
        self._load()

    def _load(self):
        if os.path.exists(CHANNELS_FILE):
            try:
                with open(CHANNELS_FILE) as f:
                    self.channels = json.load(f)
                logger.info(f"📋 {len(self.channels)} canales cargados")
            except Exception as e:
                logger.error(f"Error cargando canales: {e}")
        else:
            self._import_from_config()

    def _import_from_config(self):
        try:
            from config import CHANNELS
            for ch in CHANNELS:
                ch_id = str(ch)
                self.channels[ch_id] = {**DEFAULT_CHANNEL, "id": ch_id, "name": ch_id}
            self._save()
        except Exception as e:
            logger.error(f"Error importando config: {e}")

    def _save(self):
        with open(CHANNELS_FILE, "w") as f:
            json.dump(self.channels, f, indent=2)

    def is_active(self, channel_id: str) -> bool:
        ch = self.channels.get(str(channel_id))
        if not ch:
            return True
        if not ch.get("enabled", True):
            return False
        sched = ch.get("schedule", {})
        if sched.get("always", True):
            return True
        now = datetime.now()
        if now.weekday() not in sched.get("days", list(range(7))):
            return False
        h_start = sched.get("hour_start", 0)
        h_end   = sched.get("hour_end", 23)
        h = now.hour
        if h_start <= h_end:
            return h_start <= h <= h_end
        return h >= h_start or h <= h_end  # cruza medianoche

    def get_lot_override(self, channel_id: str) -> Optional[float]:
        ch = self.channels.get(str(channel_id))
        return ch.get("lot_override") if ch else None

    def add_channel(self, channel_id: str, name: str = "", always: bool = True,
                    hour_start: int = 0, hour_end: int = 23, days: list = None) -> dict:
        ch_id = str(channel_id)
        ch = {**DEFAULT_CHANNEL, "id": ch_id, "name": name or ch_id,
              "schedule": {"always": always, "days": days or list(range(7)),
                           "hour_start": hour_start, "hour_end": hour_end}}
        self.channels[ch_id] = ch
        self._save()
        return ch

    def update_channel(self, channel_id: str, data: dict) -> bool:
        ch_id = str(channel_id)
        if ch_id not in self.channels:
            return False
        ch = self.channels[ch_id]
        if "name" in data:        ch["name"]        = data["name"]
        if "enabled" in data:     ch["enabled"]     = data["enabled"]
        if "notes" in data:       ch["notes"]       = data["notes"]
        if "lot_override" in data:ch["lot_override"] = data["lot_override"]
        if "schedule" in data:
            s = data["schedule"]
            if "always"     in s: ch["schedule"]["always"]     = s["always"]
            if "hour_start" in s: ch["schedule"]["hour_start"] = s["hour_start"]
            if "hour_end"   in s: ch["schedule"]["hour_end"]   = s["hour_end"]
            if "days"       in s: ch["schedule"]["days"]       = s["days"]
        self._save()
        return True

    def remove_channel(self, channel_id: str) -> bool:
        ch_id = str(channel_id)
        if ch_id in self.channels:
            del self.channels[ch_id]
            self._save()
            return True
        return False

    def toggle(self, channel_id: str) -> bool:
        ch_id = str(channel_id)
        if ch_id in self.channels:
            self.channels[ch_id]["enabled"] = not self.channels[ch_id]["enabled"]
            self._save()
            return self.channels[ch_id]["enabled"]
        return False

    def get_all_with_status(self) -> list:
        result = []
        for ch_id, ch in self.channels.items():
            result.append({**ch, "active_now": self.is_active(ch_id)})
        return result

    def get_telethon_channels(self) -> list:
        channels = []
        for ch_id in self.channels:
            try:    channels.append(int(ch_id))
            except: channels.append(ch_id)
        return channels
