//+------------------------------------------------------------------+
//|  ForexSignalBot_EA.mq4                                          |
//|  Expert Advisor para MT4 — recibe señales via ZeroMQ            |
//|  Requiere: ZeroMQ for MQL4 (https://github.com/dingmaotu/mql-zmq)|
//+------------------------------------------------------------------+
#property copyright "ForexSignalBot"
#property version   "1.00"
#property strict

#include <Zmq/Zmq.mqh>

// ── Parámetros de entrada ──────────────────────────────────────
input string   ZMQ_HOST       = "localhost";
input int      ZMQ_PORT_PULL  = 32768;    // Recibe órdenes de Python
input int      ZMQ_PORT_PUSH  = 32769;    // Envía confirmaciones a Python
input int      MAGIC          = 20240101;
input int      SLIPPAGE       = 3;
input bool     LOG_ENABLED    = true;
input double   MAX_LOT        = 0.10;

// ── Variables globales ─────────────────────────────────────────
Context   ctx;
Socket    pull_sock(ctx, ZMQ_PULL);
Socket    push_sock(ctx, ZMQ_PUSH);
bool      zmq_connected = false;


//+------------------------------------------------------------------+
//| Inicialización                                                   |
//+------------------------------------------------------------------+
int OnInit() {
   // Conectar sockets ZMQ
   pull_sock.setReceiveHighWaterMark(1000);
   pull_sock.bind("tcp://" + ZMQ_HOST + ":" + IntegerToString(ZMQ_PORT_PULL));

   push_sock.setSendHighWaterMark(1000);
   push_sock.connect("tcp://" + ZMQ_HOST + ":" + IntegerToString(ZMQ_PORT_PUSH));

   zmq_connected = true;
   Print("✅ ForexSignalBot EA iniciado | ZMQ PULL:", ZMQ_PORT_PULL, " PUSH:", ZMQ_PORT_PUSH);

   EventSetMillisecondTimer(100);  // Revisar mensajes cada 100ms
   return INIT_SUCCEEDED;
}


//+------------------------------------------------------------------+
//| Timer — procesar mensajes entrantes                              |
//+------------------------------------------------------------------+
void OnTimer() {
   if (!zmq_connected) return;

   ZmqMsg message;
   // Revisar hasta 10 mensajes por tick
   for (int i = 0; i < 10; i++) {
      pull_sock.recv(message, ZMQ_NOBLOCK);
      if (message.size() == 0) break;

      string raw = message.getData();
      if (LOG_ENABLED) Print("📩 Recibido: ", raw);
      ProcessCommand(raw);
   }
}


//+------------------------------------------------------------------+
//| Procesar comando JSON recibido de Python                         |
//+------------------------------------------------------------------+
void ProcessCommand(string raw) {
   // Parsing manual de JSON (MT4 no tiene librería JSON nativa)
   string action   = GetJsonString(raw, "action");
   string symbol   = GetJsonString(raw, "symbol");
   string order_id = GetJsonString(raw, "id");
   double lot      = GetJsonDouble(raw, "lot");
   double entry    = GetJsonDouble(raw, "entry");
   double sl       = GetJsonDouble(raw, "sl");
   double tp       = GetJsonDouble(raw, "tp");
   double tp2      = GetJsonDouble(raw, "tp2");

   // Validaciones básicas
   if (lot <= 0) lot = 0.01;
   if (lot > MAX_LOT) lot = MAX_LOT;
   if (symbol == "") { SendError(order_id, 0, "Symbol vacío"); return; }

   // ── Ejecutar acción ────────────────────────────────────────
   if (action == "BUY") {
      OpenOrder(symbol, OP_BUY, lot, entry, sl, tp, tp2, order_id);
   }
   else if (action == "SELL") {
      OpenOrder(symbol, OP_SELL, lot, entry, sl, tp, tp2, order_id);
   }
   else if (action == "CLOSE") {
      CloseAllOrders(symbol, order_id);
   }
   else if (action == "CLOSE_ALL") {
      CloseAllOrders("", order_id);
   }
   else if (action == "PING") {
      SendConfirmation(order_id, 0, "PONG", symbol, action, 0, 0);
   }
   else {
      SendError(order_id, 0, "Acción desconocida: " + action);
   }
}


//+------------------------------------------------------------------+
//| Abrir orden (market o pending)                                   |
//+------------------------------------------------------------------+
void OpenOrder(string sym, int type, double lot, double entry,
               double sl, double tp, double tp2, string order_id) {

   // Normalizar símbolo
   if (SymbolInfoDouble(sym, SYMBOL_BID) == 0) {
      SendError(order_id, 0, "Símbolo no encontrado: " + sym);
      return;
   }

   double price;
   int    op_type = type;

   // Market order si entry = 0 o muy cercano al precio actual
   if (entry == 0) {
      price = (type == OP_BUY) ? MarketInfo(sym, MODE_ASK) : MarketInfo(sym, MODE_BID);
   }
   else {
      double current = (type == OP_BUY) ? MarketInfo(sym, MODE_ASK) : MarketInfo(sym, MODE_BID);
      double diff = entry - current;
      double point = MarketInfo(sym, MODE_POINT);

      if (type == OP_BUY) {
         op_type = (entry < current - 5*point) ? OP_BUYLIMIT : OP_BUYSTOP;
      } else {
         op_type = (entry > current + 5*point) ? OP_SELLLIMIT : OP_SELLSTOP;
      }
      price = entry;
   }

   // Normalizar precios
   int digits = (int)MarketInfo(sym, MODE_DIGITS);
   price = NormalizeDouble(price, digits);
   if (sl > 0) sl = NormalizeDouble(sl, digits);
   if (tp > 0) tp = NormalizeDouble(tp, digits);

   // Colocar primera orden
   int ticket = OrderSend(sym, op_type, lot, price, SLIPPAGE, sl, tp,
                          "ForexBot|" + order_id, MAGIC, 0, clrGreen);

   if (ticket < 0) {
      int err = GetLastError();
      SendError(order_id, err, "OrderSend failed: " + ErrorDescription(err));
      return;
   }

   Print("✅ Orden abierta Ticket#", ticket, " | ", sym, " ", (type==OP_BUY?"BUY":"SELL"),
         " lot=", lot, " entry=", price, " SL=", sl, " TP=", tp);
   SendConfirmation(order_id, ticket, "OPENED", sym, (type==OP_BUY?"BUY":"SELL"), price, 0);

   // Segunda orden con TP2 (si viene)
   if (tp2 > 0 && lot >= 0.02) {
      double half_lot = NormalizeDouble(lot / 2, 2);
      // Ajustar primera orden
      // Abrir segunda con TP2
      int ticket2 = OrderSend(sym, op_type, half_lot, price, SLIPPAGE, sl, NormalizeDouble(tp2, digits),
                              "ForexBot|TP2|" + order_id, MAGIC, 0, clrBlue);
      if (ticket2 > 0)
         Print("✅ Orden TP2 abierta Ticket#", ticket2);
   }
}


//+------------------------------------------------------------------+
//| Cerrar todas las órdenes (o de un símbolo específico)            |
//+------------------------------------------------------------------+
void CloseAllOrders(string sym, string order_id) {
   int closed = 0;
   for (int i = OrdersTotal() - 1; i >= 0; i--) {
      if (!OrderSelect(i, SELECT_BY_POS, MODE_TRADES)) continue;
      if (OrderMagicNumber() != MAGIC) continue;
      if (sym != "" && OrderSymbol() != sym) continue;

      double price = (OrderType() == OP_BUY)
         ? MarketInfo(OrderSymbol(), MODE_BID)
         : MarketInfo(OrderSymbol(), MODE_ASK);

      bool ok = OrderClose(OrderTicket(), OrderLots(), price, SLIPPAGE, clrRed);
      if (ok) {
         Print("🔒 Cerrada orden #", OrderTicket(), " PnL=", OrderProfit());
         closed++;
      }
   }
   Print("Órdenes cerradas: ", closed);
   SendConfirmation(order_id, 0, "CLOSED", sym, "CLOSE", 0, closed);
}


//+------------------------------------------------------------------+
//| Enviar confirmación a Python                                     |
//+------------------------------------------------------------------+
void SendConfirmation(string order_id, int ticket, string status,
                      string symbol, string action, double price, double profit) {
   string json = StringFormat(
      "{\"status\":\"%s\",\"order_id\":\"%s\",\"ticket\":%d,"
      "\"symbol\":\"%s\",\"action\":\"%s\",\"price\":%.5f,\"profit\":%.2f}",
      status, order_id, ticket, symbol, action, price, profit
   );
   ZmqMsg reply(json);
   push_sock.send(reply);
}

void SendError(string order_id, int err_code, string err_msg) {
   string json = StringFormat(
      "{\"status\":\"ERROR\",\"order_id\":\"%s\",\"error_code\":%d,\"error_msg\":\"%s\"}",
      order_id, err_code, err_msg
   );
   ZmqMsg reply(json);
   push_sock.send(reply);
   Print("❌ Error: ", err_msg);
}


//+------------------------------------------------------------------+
//| Helpers de parsing JSON manual                                   |
//+------------------------------------------------------------------+
string GetJsonString(string json, string key) {
   string search = "\"" + key + "\":\"";
   int pos = StringFind(json, search);
   if (pos < 0) return "";
   pos += StringLen(search);
   int end = StringFind(json, "\"", pos);
   if (end < 0) return "";
   return StringSubstr(json, pos, end - pos);
}

double GetJsonDouble(string json, string key) {
   string search = "\"" + key + "\":";
   int pos = StringFind(json, search);
   if (pos < 0) return 0;
   pos += StringLen(search);
   string rest = StringSubstr(json, pos, 20);
   return StringToDouble(rest);
}


//+------------------------------------------------------------------+
//| Desinicialización                                                |
//+------------------------------------------------------------------+
void OnDeinit(const int reason) {
   EventKillTimer();
   pull_sock.unbind("tcp://" + ZMQ_HOST + ":" + IntegerToString(ZMQ_PORT_PULL));
   push_sock.disconnect("tcp://" + ZMQ_HOST + ":" + IntegerToString(ZMQ_PORT_PUSH));
   ctx.destroy(0);
   Print("ForexSignalBot EA detenido");
}
