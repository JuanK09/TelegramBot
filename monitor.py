"""
monitor.py v2 — Panel con gestión de canales integrada
"""
import json, os, logging
from datetime import datetime
from flask import Flask, jsonify, render_template_string, request

from config import MONITOR_HOST, MONITOR_PORT, SIGNALS_FILE, LOG_FILE

logger = logging.getLogger("Monitor")

DASHBOARD_HTML = r"""
<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>🤖 Forex Signal Bot</title>
<style>
:root{--bg:#0d1117;--card:#161b22;--border:#30363d;--green:#3fb950;--red:#f85149;--blue:#58a6ff;--yellow:#e3b341;--text:#c9d1d9;--muted:#8b949e;--purple:#bc8cff}
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--bg);color:var(--text);font-family:monospace;font-size:14px}
header{background:var(--card);border-bottom:1px solid var(--border);padding:14px 24px;display:flex;align-items:center;gap:12px}
header h1{font-size:18px;color:var(--blue)}
.dot{width:10px;height:10px;border-radius:50%;background:var(--green);animation:pulse 2s infinite}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.4}}
.tabs{display:flex;gap:0;padding:0 24px;border-bottom:1px solid var(--border);background:var(--card)}
.tab{padding:12px 20px;cursor:pointer;color:var(--muted);border-bottom:2px solid transparent;font-size:13px}
.tab.active{color:var(--blue);border-bottom-color:var(--blue)}
.tab-content{display:none;padding:24px}
.tab-content.active{display:block}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:16px;margin-bottom:24px}
.card{background:var(--card);border:1px solid var(--border);border-radius:8px;padding:16px}
.card h3{color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:1px;margin-bottom:8px}
.card .val{font-size:28px;font-weight:bold}
.green{color:var(--green)}.red{color:var(--red)}.blue{color:var(--blue)}.yellow{color:var(--yellow)}.purple{color:var(--purple)}
table{width:100%;border-collapse:collapse;background:var(--card);border-radius:8px;overflow:hidden}
th{background:#1c2128;color:var(--muted);font-size:11px;text-transform:uppercase;padding:10px 14px;text-align:left}
td{padding:10px 14px;border-top:1px solid var(--border);font-size:13px;vertical-align:middle}
.badge{display:inline-block;padding:2px 8px;border-radius:4px;font-size:11px;font-weight:bold}
.badge.buy{background:#1a3a2a;color:var(--green)}
.badge.sell{background:#3a1a1a;color:var(--red)}
.badge.close{background:#3a2e0a;color:var(--yellow)}
.badge.on{background:#1a3a2a;color:var(--green)}
.badge.off{background:#2a1a1a;color:var(--muted)}
.badge.now{background:#1a2a3a;color:var(--blue)}
.log-box{background:var(--card);border:1px solid var(--border);border-radius:8px;padding:16px;height:320px;overflow-y:auto;font-size:12px;line-height:1.7}
.log-line.error{color:var(--red)}.log-line.warn{color:var(--yellow)}.log-line.info{color:var(--text)}.log-line.debug{color:var(--muted)}

/* Channel cards */
.ch-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:16px}
.ch-card{background:var(--card);border:1px solid var(--border);border-radius:8px;padding:18px}
.ch-card.inactive{border-color:#3a2a2a;opacity:.7}
.ch-card.active-now{border-color:#1a4a2a}
.ch-header{display:flex;justify-content:space-between;align-items:center;margin-bottom:12px}
.ch-name{font-size:15px;font-weight:bold}
.ch-id{color:var(--muted);font-size:11px;margin-top:2px}
.ch-detail{color:var(--muted);font-size:12px;margin:4px 0}
.ch-actions{display:flex;gap:8px;margin-top:12px;flex-wrap:wrap}
btn, .btn{background:none;border:1px solid var(--border);color:var(--text);padding:5px 12px;border-radius:5px;cursor:pointer;font-size:12px;font-family:monospace}
.btn:hover{background:#1c2128}
.btn.green{border-color:var(--green);color:var(--green)}
.btn.red{border-color:var(--red);color:var(--red)}
.btn.blue{border-color:var(--blue);color:var(--blue)}

/* Modal */
.modal-bg{display:none;position:fixed;inset:0;background:rgba(0,0,0,.7);z-index:100;align-items:center;justify-content:center}
.modal-bg.open{display:flex}
.modal{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:24px;width:480px;max-width:95vw}
.modal h2{margin-bottom:18px;color:var(--blue)}
.form-group{margin-bottom:14px}
.form-group label{display:block;color:var(--muted);font-size:11px;margin-bottom:5px;text-transform:uppercase}
.form-group input,.form-group select,.form-group textarea{width:100%;background:#0d1117;border:1px solid var(--border);color:var(--text);padding:8px 10px;border-radius:5px;font-family:monospace;font-size:13px}
.form-group input[type=checkbox]{width:auto}
.form-row{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.day-btns{display:flex;gap:6px;flex-wrap:wrap}
.day-btn{padding:4px 10px;border-radius:4px;border:1px solid var(--border);cursor:pointer;font-size:12px;background:none;color:var(--muted);font-family:monospace}
.day-btn.selected{background:#1a2a4a;color:var(--blue);border-color:var(--blue)}
.modal-footer{display:flex;justify-content:flex-end;gap:10px;margin-top:18px}
h2.section-title{font-size:13px;color:var(--muted);text-transform:uppercase;letter-spacing:1px;margin-bottom:14px}
</style>
</head>
<body>
<header>
  <div class="dot"></div>
  <h1>🤖 Forex Signal Bot</h1>
  <span style="margin-left:auto;color:var(--muted);font-size:11px" id="ts"></span>
</header>

<div class="tabs">
  <div class="tab active" onclick="showTab('dashboard')">📊 Dashboard</div>
  <div class="tab" onclick="showTab('channels')">📡 Canales</div>
  <div class="tab" onclick="showTab('logs')">📜 Logs</div>
</div>

<!-- DASHBOARD TAB -->
<div class="tab-content active" id="tab-dashboard">
  <div class="grid">
    <div class="card"><h3>Mensajes Recibidos</h3><div class="val blue" id="s-msg">—</div></div>
    <div class="card"><h3>Señales Detectadas</h3><div class="val yellow" id="s-det">—</div></div>
    <div class="card"><h3>Señales Enviadas</h3><div class="val green" id="s-sent">—</div></div>
    <div class="card"><h3>Rechazadas</h3><div class="val red" id="s-rej">—</div></div>
    <div class="card"><h3>EA MT5</h3><div class="val" id="s-ea">—</div></div>
    <div class="card"><h3>Canales Activos</h3><div class="val purple" id="s-ch">—</div></div>
  </div>
  <h2 class="section-title">📋 Últimas Señales</h2>
  <table>
    <thead><tr><th>Hora</th><th>Canal</th><th>Par</th><th>Acción</th><th>Entry</th><th>SL</th><th>TP</th><th>Confianza</th></tr></thead>
    <tbody id="signals-table"><tr><td colspan="8" style="text-align:center;color:var(--muted);padding:20px">Sin señales aún</td></tr></tbody>
  </table>
</div>

<!-- CHANNELS TAB -->
<div class="tab-content" id="tab-channels">
  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:18px">
    <h2 class="section-title" style="margin:0">📡 Gestión de Canales</h2>
    <button class="btn blue" onclick="openAddModal()">+ Agregar Canal</button>
  </div>
  <div class="ch-grid" id="ch-grid">
    <div style="color:var(--muted);padding:20px">Cargando canales...</div>
  </div>
</div>

<!-- LOGS TAB -->
<div class="tab-content" id="tab-logs">
  <h2 class="section-title">📜 Log en Vivo</h2>
  <div class="log-box" id="log-box">Cargando...</div>
</div>

<!-- MODAL AGREGAR/EDITAR CANAL -->
<div class="modal-bg" id="modal">
  <div class="modal">
    <h2 id="modal-title">Agregar Canal</h2>
    <input type="hidden" id="edit-id">
    <div class="form-group">
      <label>ID del Canal</label>
      <input type="text" id="f-id" placeholder="@username o -1001234567890">
    </div>
    <div class="form-group">
      <label>Nombre descriptivo</label>
      <input type="text" id="f-name" placeholder="Ej: GTMO VIP (Madrugada)">
    </div>
    <div class="form-group">
      <label>Notas</label>
      <input type="text" id="f-notes" placeholder="Opera solo en madrugada, señales de oro...">
    </div>
    <div class="form-group">
      <label>Lote específico (vacío = usar el default)</label>
      <input type="number" id="f-lot" placeholder="0.01" step="0.01" min="0.01">
    </div>
    <div class="form-group">
      <label><input type="checkbox" id="f-always" onchange="toggleSchedule(this.checked)" checked> Activo siempre (sin restricción horaria)</label>
    </div>
    <div id="schedule-section" style="display:none">
      <div class="form-group">
        <label>Días activos</label>
        <div class="day-btns" id="day-btns">
          <button class="day-btn selected" data-d="0">Lun</button>
          <button class="day-btn selected" data-d="1">Mar</button>
          <button class="day-btn selected" data-d="2">Mié</button>
          <button class="day-btn selected" data-d="3">Jue</button>
          <button class="day-btn selected" data-d="4">Vie</button>
          <button class="day-btn selected" data-d="5">Sáb</button>
          <button class="day-btn selected" data-d="6">Dom</button>
        </div>
      </div>
      <div class="form-row">
        <div class="form-group">
          <label>Hora inicio (0-23)</label>
          <input type="number" id="f-hstart" value="0" min="0" max="23">
        </div>
        <div class="form-group">
          <label>Hora fin (0-23)</label>
          <input type="number" id="f-hend" value="23" min="0" max="23">
        </div>
      </div>
      <div style="color:var(--muted);font-size:11px;margin-top:-8px">
        Tip: Para madrugada (10pm-6am) pon inicio=22, fin=6
      </div>
    </div>
    <div class="modal-footer">
      <button class="btn" onclick="closeModal()">Cancelar</button>
      <button class="btn green" onclick="saveChannel()">Guardar</button>
    </div>
  </div>
</div>

<script>
const DAYS = ['Lun','Mar','Mié','Jue','Vie','Sáb','Dom'];

function showTab(name) {
  document.querySelectorAll('.tab').forEach((t,i)=>t.classList.remove('active'));
  document.querySelectorAll('.tab-content').forEach(t=>t.classList.remove('active'));
  const idx = ['dashboard','channels','logs'].indexOf(name);
  document.querySelectorAll('.tab')[idx].classList.add('active');
  document.getElementById('tab-'+name).classList.add('active');
  if (name==='channels') refreshChannels();
  if (name==='logs') refreshLogs();
}

function toggleSchedule(always) {
  document.getElementById('schedule-section').style.display = always ? 'none' : 'block';
}

document.querySelectorAll('.day-btn').forEach(btn => {
  btn.addEventListener('click', () => btn.classList.toggle('selected'));
});

function openAddModal() {
  document.getElementById('modal-title').textContent = 'Agregar Canal';
  document.getElementById('edit-id').value = '';
  document.getElementById('f-id').value = '';
  document.getElementById('f-id').disabled = false;
  document.getElementById('f-name').value = '';
  document.getElementById('f-notes').value = '';
  document.getElementById('f-lot').value = '';
  document.getElementById('f-always').checked = true;
  document.getElementById('f-hstart').value = 0;
  document.getElementById('f-hend').value = 23;
  document.querySelectorAll('.day-btn').forEach(b=>b.classList.add('selected'));
  toggleSchedule(true);
  document.getElementById('modal').classList.add('open');
}

function openEditModal(ch) {
  document.getElementById('modal-title').textContent = 'Editar Canal';
  document.getElementById('edit-id').value = ch.id;
  document.getElementById('f-id').value = ch.id;
  document.getElementById('f-id').disabled = true;
  document.getElementById('f-name').value = ch.name || '';
  document.getElementById('f-notes').value = ch.notes || '';
  document.getElementById('f-lot').value = ch.lot_override || '';
  const always = ch.schedule?.always !== false;
  document.getElementById('f-always').checked = always;
  toggleSchedule(always);
  document.getElementById('f-hstart').value = ch.schedule?.hour_start ?? 0;
  document.getElementById('f-hend').value = ch.schedule?.hour_end ?? 23;
  const days = ch.schedule?.days ?? [0,1,2,3,4,5,6];
  document.querySelectorAll('.day-btn').forEach(b=>{
    b.classList.toggle('selected', days.includes(parseInt(b.dataset.d)));
  });
  document.getElementById('modal').classList.add('open');
}

function closeModal() {
  document.getElementById('modal').classList.remove('open');
}

async function saveChannel() {
  const editId  = document.getElementById('edit-id').value;
  const chId    = document.getElementById('f-id').value.trim();
  const name    = document.getElementById('f-name').value.trim();
  const notes   = document.getElementById('f-notes').value.trim();
  const lotRaw  = document.getElementById('f-lot').value;
  const always  = document.getElementById('f-always').checked;
  const hstart  = parseInt(document.getElementById('f-hstart').value);
  const hend    = parseInt(document.getElementById('f-hend').value);
  const days    = [...document.querySelectorAll('.day-btn.selected')].map(b=>parseInt(b.dataset.d));
  if (!chId) { alert('El ID del canal es obligatorio'); return; }
  const payload = {
    id: chId, name, notes,
    lot_override: lotRaw ? parseFloat(lotRaw) : null,
    schedule: { always, days, hour_start: hstart, hour_end: hend }
  };
  const url = editId ? `/api/channels/${encodeURIComponent(editId)}` : '/api/channels';
  const method = editId ? 'PUT' : 'POST';
  await fetch(url, { method, headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload) });
  closeModal();
  refreshChannels();
}

async function toggleChannel(id) {
  await fetch(`/api/channels/${encodeURIComponent(id)}/toggle`, {method:'POST'});
  refreshChannels();
}

async function deleteChannel(id) {
  if (!confirm(`¿Eliminar el canal ${id}?`)) return;
  await fetch(`/api/channels/${encodeURIComponent(id)}`, {method:'DELETE'});
  refreshChannels();
}

function scheduleText(ch) {
  const s = ch.schedule;
  if (!s || s.always) return '🕐 Siempre activo';
  const dayNames = (s.days||[]).map(d=>DAYS[d]).join(', ');
  return `🕐 ${dayNames} | ${s.hour_start}:00 – ${s.hour_end}:00`;
}

async function refreshChannels() {
  const res = await fetch('/api/channels');
  const channels = await res.json();
  const grid = document.getElementById('ch-grid');
  if (!channels.length) {
    grid.innerHTML = '<div style="color:var(--muted);padding:20px">No hay canales configurados. Haz click en "+ Agregar Canal"</div>';
    return;
  }
  grid.innerHTML = channels.map(ch => {
    const isOn = ch.enabled;
    const isNow = ch.active_now;
    const cardClass = !isOn ? 'inactive' : isNow ? 'active-now' : '';
    const statusBadge = !isOn
      ? '<span class="badge off">⏸ Desactivado</span>'
      : isNow
        ? '<span class="badge now">🟢 Activo ahora</span>'
        : '<span class="badge off">⏰ Fuera de horario</span>';
    const lot = ch.lot_override ? `Lote: ${ch.lot_override}` : 'Lote: default';
    return `<div class="ch-card ${cardClass}">
      <div class="ch-header">
        <div>
          <div class="ch-name">${ch.name || ch.id}</div>
          <div class="ch-id">${ch.id}</div>
        </div>
        ${statusBadge}
      </div>
      <div class="ch-detail">${scheduleText(ch)}</div>
      <div class="ch-detail" style="color:var(--muted)">${lot}${ch.notes ? ' · ' + ch.notes : ''}</div>
      <div class="ch-actions">
        <button class="btn ${isOn?'red':'green'}" onclick="toggleChannel('${ch.id}')">
          ${isOn ? '⏸ Pausar' : '▶ Activar'}
        </button>
        <button class="btn" onclick='openEditModal(${JSON.stringify(ch)})'>✏️ Editar</button>
        <button class="btn red" onclick="deleteChannel('${ch.id}')">🗑 Eliminar</button>
      </div>
    </div>`;
  }).join('');
}

async function refreshLogs() {
  const logs = await fetch('/api/logs').then(r=>r.json());
  const box = document.getElementById('log-box');
  box.innerHTML = logs.slice(-150).reverse().map(line=>{
    let cls='info';
    if(line.includes('ERROR'))cls='error';
    else if(line.includes('WARNING'))cls='warn';
    return `<div class="log-line ${cls}">${line}</div>`;
  }).join('');
}

async function refreshDashboard() {
  try {
    const [stats, signals] = await Promise.all([
      fetch('/api/stats').then(r=>r.json()),
      fetch('/api/signals').then(r=>r.json()),
    ]);
    document.getElementById('s-msg').textContent  = stats.messages_received ?? '—';
    document.getElementById('s-det').textContent  = stats.signals_detected  ?? '—';
    document.getElementById('s-sent').textContent = stats.signals_sent      ?? '—';
    document.getElementById('s-rej').textContent  = stats.signals_rejected  ?? '—';
    const ea = document.getElementById('s-ea');
    if(stats.ea_connected){ea.textContent='✅ Conectado';ea.className='val green';}
    else{ea.textContent='❌ Desconectado';ea.className='val red';}
    document.getElementById('s-ch').textContent = stats.active_channels ?? '—';
    document.getElementById('ts').textContent = 'Actualizado: '+new Date().toLocaleTimeString();

    const tbody = document.getElementById('signals-table');
    if(!signals.length){
      tbody.innerHTML='<tr><td colspan="8" style="text-align:center;color:var(--muted);padding:20px">Sin señales aún</td></tr>';
    } else {
      tbody.innerHTML = signals.slice(-30).reverse().map(s=>{
        const sig=s.signal, action=(sig.action||'').toLowerCase();
        const tp=sig.tp?.join(' / ')||'—';
        const conf=((sig.confidence||0)*100).toFixed(0)+'%';
        const hora=new Date(s.timestamp).toLocaleTimeString();
        const entry=sig.entry_high ? `${sig.entry}–${sig.entry_high}` : (sig.entry||'MARKET');
        return `<tr>
          <td>${hora}</td><td>${s.channel}</td><td><b>${sig.pair}</b></td>
          <td><span class="badge ${action}">${sig.action}</span></td>
          <td>${entry}</td><td>${sig.sl||'—'}</td><td>${tp}</td><td>${conf}</td>
        </tr>`;
      }).join('');
    }
  } catch(e) { console.error(e); }
}

// Refresh automático
refreshDashboard();
setInterval(refreshDashboard, 3000);
setInterval(()=>{ if(document.getElementById('tab-logs').classList.contains('active')) refreshLogs(); }, 3000);
setInterval(()=>{ if(document.getElementById('tab-channels').classList.contains('active')) refreshChannels(); }, 5000);
</script>
</body>
</html>
"""

def create_monitor_app(get_stats_fn=None, channel_manager=None):
    app = Flask(__name__)
    logging.getLogger("werkzeug").setLevel(logging.ERROR)

    @app.route("/")
    def index():
        return render_template_string(DASHBOARD_HTML)

    @app.route("/api/stats")
    def api_stats():
        base = {"messages_received":0,"signals_detected":0,"signals_sent":0,
                "signals_rejected":0,"ea_connected":False,"active_channels":0}
        if get_stats_fn:
            base.update(get_stats_fn())
        if channel_manager:
            base["active_channels"] = len([c for c in channel_manager.get_all_with_status() if c.get("active_now")])
        return jsonify(base)

    @app.route("/api/signals")
    def api_signals():
        if not os.path.exists(SIGNALS_FILE):
            return jsonify([])
        try:
            with open(SIGNALS_FILE) as f:
                return jsonify(json.load(f))
        except:
            return jsonify([])

    @app.route("/api/logs")
    def api_logs():
        if not os.path.exists(LOG_FILE):
            return jsonify([])
        try:
            with open(LOG_FILE) as f:
                return jsonify([l.rstrip() for l in f.readlines()[-200:]])
        except:
            return jsonify([])

    # ── API de Canales ──────────────────────────────────────────
    @app.route("/api/channels", methods=["GET"])
    def api_channels_get():
        if not channel_manager:
            return jsonify([])
        return jsonify(channel_manager.get_all_with_status())

    @app.route("/api/channels", methods=["POST"])
    def api_channels_add():
        if not channel_manager:
            return jsonify({"error":"no manager"}), 500
        data = request.json
        ch = channel_manager.add_channel(
            data["id"], name=data.get("name",""),
            always=data.get("schedule",{}).get("always",True),
            hour_start=data.get("schedule",{}).get("hour_start",0),
            hour_end=data.get("schedule",{}).get("hour_end",23),
            days=data.get("schedule",{}).get("days",list(range(7)))
        )
        if "lot_override" in data: ch["lot_override"] = data["lot_override"]
        if "notes" in data: ch["notes"] = data["notes"]
        channel_manager._save()
        return jsonify(ch)

    @app.route("/api/channels/<ch_id>", methods=["PUT"])
    def api_channels_update(ch_id):
        if not channel_manager:
            return jsonify({"error":"no manager"}), 500
        ok = channel_manager.update_channel(ch_id, request.json)
        return jsonify({"ok": ok})

    @app.route("/api/channels/<ch_id>", methods=["DELETE"])
    def api_channels_delete(ch_id):
        if not channel_manager:
            return jsonify({"error":"no manager"}), 500
        ok = channel_manager.remove_channel(ch_id)
        return jsonify({"ok": ok})

    @app.route("/api/channels/<ch_id>/toggle", methods=["POST"])
    def api_channels_toggle(ch_id):
        if not channel_manager:
            return jsonify({"error":"no manager"}), 500
        enabled = channel_manager.toggle(ch_id)
        return jsonify({"enabled": enabled})

    return app


def run_monitor(get_stats_fn=None, channel_manager=None):
    import threading
    app = create_monitor_app(get_stats_fn, channel_manager)
    def _run():
        logger.info(f"🌐 Panel de monitoreo: http://localhost:{MONITOR_PORT}")
        app.run(host=MONITOR_HOST, port=MONITOR_PORT, debug=False, use_reloader=False)
    threading.Thread(target=_run, daemon=True).start()
