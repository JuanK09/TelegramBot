"""
signal_parser.py — v4
Fix: regex de TP no consume dígitos del precio
"""

import re
import logging
from dataclasses import dataclass, field
from typing import Optional, List, Tuple
from config import ALLOWED_PAIRS, REQUIRE_SL, REQUIRE_TP

logger = logging.getLogger("SignalParser")


@dataclass
class ForexSignal:
    pair:        str
    action:      str
    entry:       Optional[float]  = None
    entry_high:  Optional[float]  = None
    sl:          Optional[float]  = None
    tp:          List[float]      = field(default_factory=list)
    lot_size:    Optional[float]  = None
    raw_text:    str              = ""
    confidence:  float            = 1.0

    def is_valid(self) -> Tuple[bool, str]:
        if not self.pair:
            return False, "Par no identificado"
        if ALLOWED_PAIRS and self.pair not in ALLOWED_PAIRS:
            return False, f"Par {self.pair} no permitido"
        if self.action not in ("BUY", "SELL", "CLOSE", "MODIFY"):
            return False, f"Acción inválida: {self.action}"
        if REQUIRE_SL and self.sl is None:
            return False, "Señal sin Stop Loss"
        if REQUIRE_TP and not self.tp:
            return False, "Señal sin Take Profit"
        return True, "OK"

    def to_dict(self) -> dict:
        return {
            "pair": self.pair, "action": self.action,
            "entry": self.entry, "entry_high": self.entry_high,
            "sl": self.sl, "tp": self.tp,
            "lot_size": self.lot_size, "confidence": self.confidence,
        }

    def get_entry_price(self) -> Optional[float]:
        if self.entry and self.entry_high:
            return round((self.entry + self.entry_high) / 2, 2)
        return self.entry

    def __str__(self):
        entry_str = f"{self.entry_high}-{self.entry}" if self.entry_high else (str(self.entry) if self.entry else "MARKET")
        tp_str = " / ".join(str(t) for t in self.tp) if self.tp else "sin TP"
        return (f"[{self.action}] {self.pair} | Entry: {entry_str} | "
                f"SL: {self.sl or '—'} | TPs: {tp_str} | "
                f"Operaciones a abrir: {len(self.tp) or 1}")


PAIR_ALIASES = {
    "GOLD": "XAUUSD", "XAU": "XAUUSD", "GOLD/USD": "XAUUSD", "XAU/USD": "XAUUSD",
    "SILVER": "XAGUSD", "XAG": "XAGUSD",
    "OIL": "USOIL", "CRUDE": "USOIL", "WTI": "USOIL",
    "DOW": "US30", "DJ30": "US30",
    "NASDAQ": "NAS100", "NAS": "NAS100",
    "SPX": "SPX500", "SP500": "SPX500", "DAX": "GER40",
}

FOREX_PAIRS = [
    "EURUSD","GBPUSD","USDJPY","USDCHF","AUDUSD","USDCAD","NZDUSD",
    "EURGBP","EURJPY","GBPJPY","AUDJPY","CADJPY","CHFJPY","EURAUD",
    "EURCHF","GBPAUD","GBPCAD","GBPCHF","AUDCAD","AUDCHF","AUDNZD",
    "CADCHF","NZDCAD","NZDJPY","EURCAD","EURNZD","GBPNZD",
    "XAUUSD","XAGUSD","XAUEUR","BTCUSD","ETHUSD","LTCUSD",
    "US30","NAS100","SPX500","GER40","USOIL","UKOIL",
]

BUY_KEYWORDS  = ["buy","long","bullish","compra","alcista","call"]
SELL_KEYWORDS = ["sell","short","bearish","venta","bajista","put"]
CLOSE_KEYWORDS = ["close","cerrar","exit","salir","close all","cerrar todo","closed"]


class SignalParser:

    def parse(self, text: str) -> Optional[ForexSignal]:
        if not text or len(text.strip()) < 4:
            return None
        text_clean = text.strip()
        text_lower = text_clean.lower()

        if any(kw in text_lower for kw in CLOSE_KEYWORDS):
            pair = self._extract_pair(text_clean)
            if pair:
                return ForexSignal(pair=pair, action="CLOSE", raw_text=text_clean)

        pair = self._extract_pair(text_clean)
        if not pair:
            return None

        action = self._extract_action(text_lower)
        if not action:
            return None

        entry, entry_high = self._extract_entry_range(text_clean)
        sl                = self._extract_sl(text_clean)
        tp_list           = self._extract_tp(text_clean)
        lot               = self._extract_lot(text_clean)
        confidence        = self._calc_confidence(entry, sl, tp_list)

        signal = ForexSignal(
            pair=pair, action=action,
            entry=entry, entry_high=entry_high,
            sl=sl, tp=tp_list,
            lot_size=lot, raw_text=text_clean, confidence=confidence
        )

        valid, reason = signal.is_valid()
        if not valid:
            logger.warning(f"Señal rechazada — {reason}: {text_clean[:80]}")
            return None

        logger.info(f"✅ Señal: {signal}")
        return signal

    def _extract_pair(self, text: str) -> Optional[str]:
        upper = text.upper()
        for alias, pair in PAIR_ALIASES.items():
            if re.search(r'\b' + re.escape(alias) + r'\b', upper):
                return pair
        for pair in sorted(FOREX_PAIRS, key=len, reverse=True):
            if re.search(r'\b' + pair + r'\b', upper):
                return pair
            if (pair[:3] + "/" + pair[3:]) in upper:
                return pair
        return None

    def _extract_action(self, text_lower: str) -> Optional[str]:
        for kw in SELL_KEYWORDS:
            if re.search(r'\b' + kw + r'\b', text_lower):
                return "SELL"
        for kw in BUY_KEYWORDS:
            if re.search(r'\b' + kw + r'\b', text_lower):
                return "BUY"
        return None

    def _extract_entry_range(self, text: str) -> Tuple[Optional[float], Optional[float]]:
        # Rango con guión: "4921 - 4918" o "4995_92" (guión bajo = rango comprimido)
        # Rango normal
        m = re.search(
            r'(?:entry|enter|price|@|now)?\s*[:\s]?\s*([\d]{3,6}\.?[\d]*)\s*[-–—]\s*([\d]{3,6}\.?[\d]*)',
            text, re.IGNORECASE
        )
        if m:
            v1, v2 = float(m.group(1)), float(m.group(2))
            return min(v1, v2), max(v1, v2)

        # Formato "4995_92" → precio base 4995, segundo nivel 4992
        m = re.search(r'\b([\d]{3,5})_([\d]{2,3})\b', text)
        if m:
            base = float(m.group(1))
            suffix = m.group(2)
            # Construir segundo precio: reemplazar últimos dígitos
            base_str = str(int(base))
            second = float(base_str[:-len(suffix)] + suffix)
            return min(base, second), max(base, second)

        # Precio único con keyword
        for pat in [
            r'(?:entry|enter|@|entrada|precio)\s*[:\-]?\s*([\d]+\.?[\d]+)',
            r'(?:buy|sell)\s+(?:limit|stop|now|at)?\s*@?\s*([\d]{3,6}\.?[\d]*)',
        ]:
            m = re.search(pat, text, re.IGNORECASE)
            if m:
                return float(m.group(1)), None

        return None, None

    def _extract_sl(self, text: str) -> Optional[float]:
        # SL puede tener asteriscos o caracteres especiales después: "4975**"
        for pat in [
            r'(?:sl|stop\s*loss|stoploss|stop)\s*[:\-]?\s*([\d]+\.?[\d]*)',
            r's\.?l\.?\s*[:\-]?\s*([\d]+\.?[\d]*)',
        ]:
            m = re.search(pat, text, re.IGNORECASE)
            if m:
                val = float(m.group(1))
                if val > 0:
                    return val
        return None

    def _extract_tp(self, text: str) -> List[float]:
        """
        Extrae TPs numéricos.
        Soporta: TP 4998 / TP1 4982 / TP1: 4982 / TP: 4923 / TP: open (ignorado)
        FIX: requiere separador no-numérico entre keyword y precio
             para evitar que \d* consuma dígitos del precio.
        """
        tp_list = []
        pattern = re.compile(
            r'\b(?:tp|take\s*profit|target)\s*(?:[1-9](?!\d))?\s*[:\-]?\s+(\d{3,6}(?:\.\d+)?)',
            re.IGNORECASE
        )
        for m in pattern.finditer(text):
            try:
                val = float(m.group(1))
                if val >= 100 and val not in tp_list:  # Precio real >= 100
                    tp_list.append(val)
            except ValueError:
                continue
        return tp_list

    def _extract_lot(self, text: str) -> Optional[float]:
        m = re.search(r'(?:lot|lote|lots?)\s*[:\-]?\s*([\d]+\.?[\d]*)', text, re.IGNORECASE)
        if m:
            val = float(m.group(1))
            if 0.01 <= val <= 100:
                return val
        return None

    def _calc_confidence(self, entry, sl, tp_list) -> float:
        score = 0.4
        if entry:   score += 0.2
        if sl:      score += 0.2
        if tp_list: score += 0.1 * min(len(tp_list), 2)
        return min(score, 1.0)