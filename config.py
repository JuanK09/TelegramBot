# ============================================================
#  FOREX SIGNAL BOT — CONFIGURACIÓN CENTRAL
# ============================================================
# Llena estos valores antes de ejecutar el bot

# ── TELEGRAM API ─────────────────────────────────────────────
# Obtén estas credenciales en: https://my.telegram.org/apps
TELEGRAM_API_ID     = 31736586           # Número entero  (ej: 12345678)
TELEGRAM_API_HASH   = "fe3fd963ad20205a6d5fb82497841e90"          # String          (ej: "abc123...")
TELEGRAM_PHONE      = "+13058128819"          # Tu número con código de país (ej: "+521234567890")
SESSION_NAME        = "forex_bot" # Nombre del archivo de sesión (.session)

# ── CANALES A MONITOREAR ──────────────────────────────────────
# Puedes poner múltiples canales/grupos
# Usa el @username, el enlace, o el ID numérico del canal
CHANNELS = [
    -1001640332422,          # Reemplaza con el canal real
    # "@otro_canal",              # Agrega más si necesitas
]

# ── ZeroMQ BRIDGE (comunicación con MT4/MT5) ──────────────────
ZMQ_HOST            = "localhost"
ZMQ_PORT_PUSH       = 32768       # Python → MT4/MT5 (envía órdenes)
ZMQ_PORT_PULL       = 32769       # MT4/MT5 → Python (confirmaciones)
ZMQ_PORT_MONITOR    = 32770       # Panel de monitoreo

# ── GESTIÓN DE RIESGO ─────────────────────────────────────────
DEFAULT_LOT_SIZE    = 0.01        # Tamaño de lote por defecto
MAX_LOT_SIZE        = 0.10        # Máximo lote permitido
RISK_PERCENT        = 1.0         # % del balance a arriesgar por trade
USE_RISK_PERCENT    = False       # True = calcular lote por %, False = usar DEFAULT_LOT_SIZE
MAX_OPEN_TRADES     = 5           # Máximo de trades simultáneos
MAGIC_NUMBER        = 20240101    # ID único para identificar trades del bot

# ── FILTROS DE SEÑALES ────────────────────────────────────────
ALLOWED_PAIRS = [                 # Deja vacío [] para aceptar todos los pares
    "EURUSD", "GBPUSD", "USDJPY",
    "AUDUSD", "USDCAD", "XAUUSD",
    "GBPJPY", "EURJPY", "USDCHF",
]
REQUIRE_SL          = True        # Rechazar señales sin Stop Loss
REQUIRE_TP          = False       # Rechazar señales sin Take Profit
MIN_SL_PIPS         = 5           # SL mínimo en pips (evita SL muy ajustados)
MAX_SL_PIPS         = 500         # SL máximo en pips

# ── PANEL DE MONITOREO ────────────────────────────────────────
MONITOR_HOST        = "0.0.0.0"
MONITOR_PORT        = 5000        # Accede en: http://localhost:5000
LOG_FILE            = "logs/bot.log"
LOG_LEVEL           = "INFO"
SIGNALS_FILE        = "signals/history.json"
MAX_SIGNALS_HISTORY = 500

# ── PLATAFORMA ────────────────────────────────────────────────
PLATFORM            = "MT5"       # "MT4" o "MT5"

# ── MODO DE EJECUCIÓN ─────────────────────────────────────────────
# True  = siempre abre a precio de mercado (inmediato, ignora el entry del mensaje)
# False = usa el entry del mensaje como orden pendiente (limit/stop)
FORCE_MARKET_ORDER  = True   # Recomendado True para señales de telegram