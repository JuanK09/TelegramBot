//+------------------------------------------------------------------+
//|  ForexSignalBot_MT5.mq5                                         |
//|  EA para MT5 — usa sockets NATIVOS (sin ZMQ, sin DLL)           |
//|  Requiere MT5 build 2485 o superior                             |
//+------------------------------------------------------------------+
#property copyright "ForexSignalBot"
#property version   "2.00"
#property description "Recibe señales de Forex via socket TCP nativo"

#include <Trade\Trade.mqh>
#include <Trade\PositionInfo.mqh>

//── Parámetros ──────────────────────────────────────────────────
input string   SERVER_HOST    = "127.0.0.1";
input int      SERVER_PORT    = 32768;
input ulong    MAGIC          = 20240101;
input uint     SLIPPAGE_PTS   = 30;
input double   MAX_LOT        = 0.10;
input int      CONNECT_TIMEOUT= 5000;
input bool     LOG_ENABLED    = true;

//── Variables globales ───────────────────────────────────────────
CTrade        trade;
CPositionInfo posInfo;
int           server_socket  = INVALID_HANDLE;
bool          is_connected   = false;
string        recv_buffer    = "";

//+------------------------------------------------------------------+
int OnInit() {
   trade.SetExpertMagicNumber(MAGIC);
   trade.SetDeviationInPoints(SLIPPAGE_PTS);
   trade.SetTypeFilling(ORDER_FILLING_IOK);
   ConnectToServer();
   EventSetMillisecondTimer(200);
   Log("✅ ForexSignalBot MT5 v2.0 iniciado (sockets nativos, sin DLL)");
   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
void OnTimer() {
   if (!is_connected) {
      static datetime last_try = 0;
      if (TimeCurrent() - last_try > 5) {
         last_try = TimeCurrent();
         ConnectToServer();
      }
      return;
   }

   string data = SocketRead(server_socket, 0);
   if (data == "" || data == NULL) return;
   recv_buffer += data;

   int pos;
   while ((pos = StringFind(recv_buffer, "\n")) >= 0) {
      string line = StringSubstr(recv_buffer, 0, pos);
      recv_buffer = StringSubstr(recv_buffer, pos + 1);
      line = StringTrimLeft(StringTrimRight(line));
      if (StringLen(line) > 5) ProcessCommand(line);
   }
}

//+------------------------------------------------------------------+
void ConnectToServer() {
   if (server_socket != INVALID_HANDLE) {
      SocketClose(server_socket);
      server_socket = INVALID_HANDLE;
   }
   server_socket = SocketCreate();
   if (server_socket == INVALID_HANDLE) {
      Log("❌ Error creando socket: " + IntegerToString(GetLastError()));
      is_connected = false;
      return;
   }
   if (SocketConnect(server_socket, SERVER_HOST, SERVER_PORT, CONNECT_TIMEOUT)) {
      is_connected = true;
      Log("✅ Conectado al servidor Python " + SERVER_HOST + ":" + IntegerToString(SERVER_PORT));
      SendReply("{\"status\":\"EA_CONNECTED\",\"platform\":\"MT5\"}\n");
   } else {
      is_connected = false;
      SocketClose(server_socket);
      server_socket = INVALID_HANDLE;
      Log("⚠️ Esperando servidor Python en puerto " + IntegerToString(SERVER_PORT) + "...");
   }
}

//+------------------------------------------------------------------+
void ProcessCommand(string raw) {
   if (LOG_ENABLED) Log("📩 " + raw);
   string action   = GetJsonString(raw, "action");
   string symbol   = GetJsonString(raw, "symbol");
   string order_id = GetJsonString(raw, "id");
   double lot      = GetJsonDouble(raw, "lot");
   double entry    = GetJsonDouble(raw, "entry");
   double sl       = GetJsonDouble(raw, "sl");
   double tp       = GetJsonDouble(raw, "tp");
   double tp2      = GetJsonDouble(raw, "tp2");

   if (lot <= 0) lot = 0.01;
   if (lot > MAX_LOT) lot = MAX_LOT;

   if      (action == "BUY")       OpenTrade(symbol, ORDER_TYPE_BUY,  lot, entry, sl, tp, tp2, order_id);
   else if (action == "SELL")      OpenTrade(symbol, ORDER_TYPE_SELL, lot, entry, sl, tp, tp2, order_id);
   else if (action == "CLOSE")     ClosePositions(symbol, order_id);
   else if (action == "CLOSE_ALL") ClosePositions("", order_id);
   else if (action == "PING")      SendReply("{\"status\":\"PONG\",\"order_id\":\"" + order_id + "\"}\n");
   else                            SendError(order_id, 0, "Accion desconocida: " + action);
}

//+------------------------------------------------------------------+
void OpenTrade(string sym, ENUM_ORDER_TYPE type, double lot,
               double entry, double sl, double tp, double tp2, string order_id) {
   if (!SymbolSelect(sym, true)) { SendError(order_id, 0, "Simbolo no disponible: " + sym); return; }

   int    digits = (int)SymbolInfoInteger(sym, SYMBOL_DIGITS);
   double ask    = SymbolInfoDouble(sym, SYMBOL_ASK);
   double bid    = SymbolInfoDouble(sym, SYMBOL_BID);

   if (sl  > 0) sl  = NormalizeDouble(sl,  digits);
   if (tp  > 0) tp  = NormalizeDouble(tp,  digits);
   if (tp2 > 0) tp2 = NormalizeDouble(tp2, digits);

   bool   success = false;
   string comment = "ForexBot|" + order_id;

   if (entry == 0) {
      success = (type == ORDER_TYPE_BUY)
         ? trade.Buy(lot,  sym, ask, sl, tp, comment)
         : trade.Sell(lot, sym, bid, sl, tp, comment);
   } else {
      entry = NormalizeDouble(entry, digits);
      ENUM_ORDER_TYPE ptype;
      if (type == ORDER_TYPE_BUY)  ptype = (entry < ask) ? ORDER_TYPE_BUY_LIMIT  : ORDER_TYPE_BUY_STOP;
      else                          ptype = (entry > bid) ? ORDER_TYPE_SELL_LIMIT : ORDER_TYPE_SELL_STOP;
      success = trade.OrderOpen(sym, ptype, lot, 0, entry, sl, tp, 0, 0, comment);
   }

   if (!success) { SendError(order_id, (int)trade.ResultRetcode(), trade.ResultComment()); return; }

   ulong  ticket = trade.ResultOrder();
   double price  = trade.ResultPrice();
   Log("✅ Trade #" + IntegerToString(ticket) + " | " + sym + " " + (type==ORDER_TYPE_BUY?"BUY":"SELL") + " lot=" + DoubleToString(lot,2));
   SendReply("{\"status\":\"OPENED\",\"order_id\":\"" + order_id + "\",\"ticket\":" + IntegerToString(ticket) +
             ",\"symbol\":\"" + sym + "\",\"action\":\"" + (type==ORDER_TYPE_BUY?"BUY":"SELL") +
             "\",\"price\":" + DoubleToString(price, digits) + "}\n");

   if (tp2 > 0 && lot >= 0.02) {
      double half = NormalizeDouble(lot/2, 2);
      if (type == ORDER_TYPE_BUY) trade.Buy(half, sym, ask, sl, tp2, "ForexBot|TP2|"+order_id);
      else                         trade.Sell(half, sym, bid, sl, tp2, "ForexBot|TP2|"+order_id);
   }
}

//+------------------------------------------------------------------+
void ClosePositions(string sym, string order_id) {
   int closed = 0;
   for (int i = PositionsTotal()-1; i >= 0; i--) {
      if (!posInfo.SelectByIndex(i))    continue;
      if (posInfo.Magic() != MAGIC)     continue;
      if (sym != "" && posInfo.Symbol() != sym) continue;
      if (trade.PositionClose(posInfo.Ticket(), SLIPPAGE_PTS)) closed++;
   }
   Log("🔒 Posiciones cerradas: " + IntegerToString(closed));
   SendReply("{\"status\":\"CLOSED\",\"order_id\":\"" + order_id + "\",\"closed\":" + IntegerToString(closed) + "}\n");
}

//+------------------------------------------------------------------+
void SendReply(string msg) {
   if (!is_connected || server_socket == INVALID_HANDLE) return;
   uchar data[];
   StringToCharArray(msg, data, 0, StringLen(msg));
   if (SocketSend(server_socket, data, ArraySize(data)) < 0) {
      is_connected = false;
      Log("❌ Error enviando — reconectando...");
   }
}

void SendError(string order_id, int code, string msg) {
   Log("❌ " + msg);
   SendReply("{\"status\":\"ERROR\",\"order_id\":\"" + order_id + "\",\"error_code\":" +
             IntegerToString(code) + ",\"error_msg\":\"" + msg + "\"}\n");
}

void Log(string msg) { if (LOG_ENABLED) Print(msg); }

//── Helpers JSON ────────────────────────────────────────────────
string GetJsonString(string json, string key) {
   string s = "\"" + key + "\":\"";
   int p = StringFind(json, s);
   if (p < 0) return "";
   p += StringLen(s);
   int e = StringFind(json, "\"", p);
   return (e < 0) ? "" : StringSubstr(json, p, e-p);
}
double GetJsonDouble(string json, string key) {
   string s = "\"" + key + "\":";
   int p = StringFind(json, s);
   if (p < 0) return 0;
   return StringToDouble(StringSubstr(json, p+StringLen(s), 20));
}

//+------------------------------------------------------------------+
void OnDeinit(const int reason) {
   EventKillTimer();
   if (server_socket != INVALID_HANDLE) { SocketClose(server_socket); server_socket = INVALID_HANDLE; }
   Print("ForexSignalBot MT5 detenido");
}
