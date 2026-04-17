"""
Flask web server — HTML is embedded directly so NO templates/ folder is needed.
Upload only: app.py, bot.py, requirements.txt, Dockerfile, railway.json
"""

import os
import logging
from flask import Flask, jsonify, request, Response
from flask_cors import CORS
from bot import PolymarketBot

logging.basicConfig(level=logging.INFO)
app = Flask(__name__)
CORS(app)
bot = PolymarketBot()

# ── Embedded UI ────────────────────────────────────────────────────────────────
HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover"/>
<meta name="apple-mobile-web-app-capable" content="yes"/>
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent"/>
<title>PolyBot</title>
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');
:root{--bg:#0a0c10;--surface:#111318;--card:#171b23;--border:#252b38;--accent:#00e5a0;--accent2:#7c3aed;--red:#ff4d6d;--yellow:#fbbf24;--text:#e8eaf0;--muted:#6b7280;--radius:16px;--font:'Space Grotesk',sans-serif;--mono:'JetBrains Mono',monospace;}
*{margin:0;padding:0;box-sizing:border-box;-webkit-tap-highlight-color:transparent;}
body{font-family:var(--font);background:var(--bg);color:var(--text);min-height:100vh;padding:env(safe-area-inset-top) env(safe-area-inset-right) env(safe-area-inset-bottom) env(safe-area-inset-left);overflow-x:hidden;}
.shell{max-width:900px;margin:0 auto;padding:24px 20px 48px;}
.header{display:flex;align-items:center;justify-content:space-between;margin-bottom:32px;gap:12px;}
.logo{display:flex;align-items:center;gap:12px;}
.logo-icon{width:44px;height:44px;background:linear-gradient(135deg,var(--accent),var(--accent2));border-radius:12px;display:grid;place-items:center;font-size:22px;}
.logo-text h1{font-size:20px;font-weight:700;letter-spacing:-0.5px;}
.logo-text span{font-size:12px;color:var(--muted);}
.status-pill{display:flex;align-items:center;gap:8px;padding:8px 16px;border-radius:100px;font-size:13px;font-weight:600;border:1px solid var(--border);background:var(--surface);}
.status-pill .dot{width:8px;height:8px;border-radius:50%;background:var(--muted);transition:background .3s;}
.status-pill.running .dot{background:var(--accent);box-shadow:0 0 8px var(--accent);animation:pulse 2s infinite;}
.status-pill.error .dot{background:var(--red);}
.status-pill.analyzing .dot{background:var(--yellow);}
.status-pill.trading .dot{background:var(--accent2);animation:pulse 1s infinite;}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.4}}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin-bottom:16px;}
.stat{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:16px;text-align:center;}
.stat-val{font-size:26px;font-weight:700;font-family:var(--mono);color:var(--accent);line-height:1;}
.stat-lbl{font-size:11px;color:var(--muted);margin-top:4px;}
.card{background:var(--card);border:1px solid var(--border);border-radius:var(--radius);padding:24px;margin-bottom:16px;}
.card-title{font-size:11px;font-weight:600;letter-spacing:1.5px;text-transform:uppercase;color:var(--muted);margin-bottom:16px;}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;padding:0 24px;height:52px;border-radius:12px;border:none;cursor:pointer;font-family:var(--font);font-size:15px;font-weight:600;transition:transform .15s;-webkit-user-select:none;flex:1;}
.btn:active{transform:scale(.96);}
.btn-green{background:var(--accent);color:#000;}
.btn-red{background:var(--red);color:#fff;}
.btn-ghost{background:var(--surface);border:1px solid var(--border);color:var(--text);}
.btn:disabled{opacity:.4;pointer-events:none;}
.btn-row{display:flex;gap:10px;}
.field-label{font-size:12px;color:var(--muted);font-weight:500;margin-bottom:6px;display:block;}
.field{width:100%;background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:14px 16px;font-family:var(--mono);font-size:13px;color:var(--text);outline:none;transition:border-color .2s;-webkit-appearance:none;}
.field:focus{border-color:var(--accent);}
.field-row{margin-bottom:12px;}
.alert{padding:12px 16px;border-radius:10px;font-size:13px;line-height:1.5;margin-bottom:12px;display:none;}
.alert.error{background:rgba(255,77,109,.12);border:1px solid rgba(255,77,109,.3);color:var(--red);}
.alert.success{background:rgba(0,229,160,.10);border:1px solid rgba(0,229,160,.3);color:var(--accent);}
.alert.show{display:block;}
.tabs{display:flex;gap:4px;background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:4px;margin-bottom:16px;}
.tab{flex:1;padding:10px;border-radius:8px;background:none;border:none;font-family:var(--font);font-size:13px;font-weight:500;color:var(--muted);cursor:pointer;transition:all .2s;}
.tab.active{background:var(--card);color:var(--text);}
.tab-panel{display:none;}
.tab-panel.active{display:block;}
.list-item{display:flex;align-items:center;gap:12px;padding:12px 0;border-bottom:1px solid var(--border);}
.list-item:last-child{border-bottom:none;}
.list-item-main{flex:1;min-width:0;}
.list-item-title{font-size:13px;font-weight:500;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.list-item-sub{font-size:11px;color:var(--muted);margin-top:2px;font-family:var(--mono);}
.badge{padding:4px 10px;border-radius:6px;font-size:11px;font-weight:600;font-family:var(--mono);flex-shrink:0;}
.badge-green{background:rgba(0,229,160,.15);color:var(--accent);}
.badge-red{background:rgba(255,77,109,.15);color:var(--red);}
.badge-purple{background:rgba(124,58,237,.2);color:#a78bfa;}
.settings-grid{display:grid;grid-template-columns:1fr 1fr;gap:12px;}
@media(max-width:480px){.settings-grid,.stats{grid-template-columns:1fr 1fr;}}
.empty{text-align:center;padding:32px 0;color:var(--muted);font-size:13px;}
.empty-icon{font-size:36px;margin-bottom:8px;}
.wallet-addr{font-family:var(--mono);font-size:11px;color:var(--muted);word-break:break-all;padding:10px 14px;background:var(--surface);border-radius:8px;border:1px solid var(--border);margin-top:8px;}
.spinner{width:16px;height:16px;border:2px solid rgba(255,255,255,.2);border-top-color:currentColor;border-radius:50%;animation:spin .6s linear infinite;display:none;}
@keyframes spin{to{transform:rotate(360deg)}}
.status-msg{font-size:12px;color:var(--muted);margin-top:8px;text-align:center;}
.security-note{background:rgba(251,191,36,.08);border:1px solid rgba(251,191,36,.25);border-radius:10px;padding:12px 16px;font-size:12px;color:var(--yellow);line-height:1.6;margin-bottom:12px;}
</style>
</head>
<body>
<div class="shell">
  <div class="header">
    <div class="logo">
      <div class="logo-icon">&#9889;</div>
      <div class="logo-text"><h1>PolyBot</h1><span>Polymarket Copy Trader</span></div>
    </div>
    <div class="status-pill" id="statusPill"><span class="dot"></span><span id="statusLabel">Stopped</span></div>
  </div>
  <div class="stats">
    <div class="stat"><div class="stat-val" id="balVal">&#8212;</div><div class="stat-lbl">USDC Balance</div></div>
    <div class="stat"><div class="stat-val" id="posVal">&#8212;</div><div class="stat-lbl">Open Positions</div></div>
    <div class="stat"><div class="stat-val" id="traderVal">&#8212;</div><div class="stat-lbl">Traders Tracked</div></div>
  </div>
  <div class="card">
    <div class="card-title">Bot Control</div>
    <div class="btn-row" style="margin-bottom:12px">
      <button class="btn btn-green" id="btnStart" onclick="startBot()">&#9654; Start Bot</button>
      <button class="btn btn-red" id="btnStop" onclick="stopBot()" disabled>&#9632; Stop Bot</button>
    </div>
    <div class="btn-row">
      <button class="btn btn-ghost" onclick="runNow()">&#9889; Run Cycle Now</button>
      <button class="btn btn-ghost" onclick="refreshData()">&#8635; Refresh</button>
    </div>
    <div class="status-msg" id="statusMsg">Configure your wallet below to get started.</div>
  </div>
  <div class="tabs">
    <button class="tab active" onclick="switchTab('setup',this)">Setup</button>
    <button class="tab" onclick="switchTab('positions',this)">Positions</button>
    <button class="tab" onclick="switchTab('trades',this)">Trades</button>
    <button class="tab" onclick="switchTab('traders',this)">Traders</button>
    <button class="tab" onclick="switchTab('settings',this)">Settings</button>
  </div>
  <div class="tab-panel active" id="tab-setup">
    <div class="card">
      <div class="card-title">Wallet Configuration</div>
      <div class="security-note"><b>&#128274; Security:</b> Your private key is sent only to this server (which you control) and is never stored on disk. It lives only in memory while the bot runs. Use a dedicated trading wallet.</div>
      <div class="alert" id="cfgAlert"></div>
      <div class="field-row">
        <label class="field-label">Private Key (0x&#8230;)</label>
        <input class="field" type="password" id="pkField" placeholder="0x…" autocomplete="off" autocorrect="off" spellcheck="false"/>
      </div>
      <button class="btn btn-green" style="width:100%;margin-top:4px" onclick="configure()">
        <span class="spinner" id="cfgSpinner"></span>Connect Wallet
      </button>
      <div class="wallet-addr" id="walletAddr">Wallet: not connected</div>
    </div>
  </div>
  <div class="tab-panel" id="tab-positions">
    <div class="card"><div class="card-title">Open Positions</div>
      <div id="positionsList"><div class="empty"><div class="empty-icon">&#128235;</div>No open positions</div></div>
    </div>
  </div>
  <div class="tab-panel" id="tab-trades">
    <div class="card"><div class="card-title">Trade History</div>
      <div id="tradesList"><div class="empty"><div class="empty-icon">&#128203;</div>No trades yet</div></div>
    </div>
  </div>
  <div class="tab-panel" id="tab-traders">
    <div class="card"><div class="card-title">Top Traders Being Followed</div>
      <div id="tradersList"><div class="empty"><div class="empty-icon">&#128100;</div>Start the bot or tap Run Cycle Now</div></div>
    </div>
  </div>
  <div class="tab-panel" id="tab-settings">
    <div class="card"><div class="card-title">Strategy Settings</div>
      <div class="alert" id="settingsAlert"></div>
      <div class="settings-grid" id="settingsGrid"></div>
      <button class="btn btn-green" style="width:100%;margin-top:16px" onclick="saveSettings()">Save Settings</button>
    </div>
  </div>
</div>
<script>
let state={};
const SM=[
  {key:"top_traders_count",label:"Traders to Follow",type:"int",min:1,max:20},
  {key:"min_trader_profit",label:"Min Trader Profit (USDC)",type:"int",min:100,max:100000},
  {key:"max_positions",label:"Max Simultaneous Positions",type:"int",min:1,max:20},
  {key:"max_position_pct",label:"Max Position % of Portfolio",type:"pct",min:0.01,max:0.5},
  {key:"max_position_usdc",label:"Max Position Size (USDC)",type:"float",min:5,max:500},
  {key:"min_position_usdc",label:"Min Position Size (USDC)",type:"float",min:1,max:100},
  {key:"min_consensus",label:"Min Trader Consensus",type:"pct",min:0.5,max:1.0},
  {key:"check_interval_sec",label:"Check Interval (seconds)",type:"int",min:60,max:3600},
];
async function api(p,m,b){const o={method:m||'GET',headers:{'Content-Type':'application/json'}};if(b)o.body=JSON.stringify(b);return(await fetch(p,o)).json();}
async function refreshData(){try{state=await api('/api/state');renderAll();}catch(e){console.error(e);}}
setInterval(refreshData,10000);refreshData();
function renderAll(){rHeader();rStats();rPositions();rTrades();rTraders();rSettings();}
function rHeader(){
  const s=state.status||'stopped';
  document.getElementById('statusPill').className='status-pill '+s;
  document.getElementById('statusLabel').textContent=s[0].toUpperCase()+s.slice(1);
  document.getElementById('statusMsg').textContent=state.status_message||'';
  document.getElementById('btnStart').disabled=state.running||!state.configured;
  document.getElementById('btnStop').disabled=!state.running;
  document.getElementById('walletAddr').textContent=state.configured?'Wallet: '+state.wallet_address:'Wallet: not connected';
  if(state.last_cycle){const m=document.getElementById('statusMsg');m.textContent+=(m.textContent?' · ':'')+' Last: '+state.last_cycle;}
}
function rStats(){
  document.getElementById('balVal').textContent=state.portfolio_value!=null?'$'+state.portfolio_value:'—';
  document.getElementById('posVal').textContent=state.positions?.length??'—';
  document.getElementById('traderVal').textContent=state.top_traders?.length??'—';
}
function rPositions(){
  const el=document.getElementById('positionsList'),pos=state.positions||[];
  if(!pos.length){el.innerHTML='<div class="empty"><div class="empty-icon">&#128235;</div>No open positions</div>';return;}
  el.innerHTML=pos.map(p=>{const q=p.title||p.market?.question||'Unknown';const side=(p.outcome||'').toUpperCase()||'?';const val=p.currentValue!=null?'$'+parseFloat(p.currentValue).toFixed(2):'';return'<div class="list-item"><div class="list-item-main"><div class="list-item-title">'+esc(q)+'</div>'+(val?'<div class="list-item-sub">'+val+'</div>':'')+'</div><span class="badge '+(side==='YES'?'badge-green':'badge-red')+'">'+esc(side)+'</span></div>';}).join('');
}
function rTrades(){
  const el=document.getElementById('tradesList'),tr=state.trades||[];
  if(!tr.length){el.innerHTML='<div class="empty"><div class="empty-icon">&#128203;</div>No trades yet</div>';return;}
  el.innerHTML=tr.map(t=>{const f=t.status?.startsWith('FAILED');return'<div class="list-item"><div class="list-item-main"><div class="list-item-title">'+esc(t.token_id)+'</div><div class="list-item-sub">'+esc(t.time)+' · $'+t.size_usdc+' · '+(f?'FAILED':'OK')+' '+esc(t.status)+'</div></div><span class="badge '+(t.side==='YES'?'badge-green':t.side==='NO'?'badge-red':'badge-purple')+'">'+esc(t.side||'?')+'</span></div>';}).join('');
}
function rTraders(){
  const el=document.getElementById('tradersList'),tr=state.top_traders||[];
  if(!tr.length){el.innerHTML='<div class="empty"><div class="empty-icon">&#128100;</div>Start the bot or tap Run Cycle Now</div>';return;}
  el.innerHTML=tr.map((t,i)=>{const a=t.proxyWallet||t.address||'?';const p=t.profit!=null?'+$'+parseFloat(t.profit).toFixed(0)+' profit (30d)':'';return'<div class="list-item"><div class="list-item-main"><div class="list-item-title">#'+(i+1)+' · '+a.slice(0,6)+'…'+a.slice(-4)+'</div>'+(p?'<div class="list-item-sub">'+p+'</div>':'')+'</div><span class="badge badge-green">Following</span></div>';}).join('');
}
function rSettings(){
  const g=document.getElementById('settingsGrid');if(g.querySelector('input'))return;
  const s=state.settings||{};
  g.innerHTML=SM.map(m=>{let v=s[m.key]??'';if(m.type==='pct'&&v!=='')v=Math.round(v*100);return'<div><label class="field-label">'+m.label+'</label><input class="field" type="number" id="s_'+m.key+'" value="'+v+'" min="'+(m.type==='pct'?m.min*100:m.min)+'" max="'+(m.type==='pct'?m.max*100:m.max)+'" step="'+(m.type==='float'||m.type==='pct'?'0.1':'1')+'"/></div>';}).join('');
}
function switchTab(n,b){document.querySelectorAll('.tab-panel').forEach(p=>p.classList.remove('active'));document.querySelectorAll('.tab').forEach(x=>x.classList.remove('active'));document.getElementById('tab-'+n).classList.add('active');b.classList.add('active');}
async function startBot(){const r=await api('/api/start','POST');showAlert('cfgAlert',r.success,r.message);if(r.success)setTimeout(refreshData,500);}
async function stopBot(){const r=await api('/api/stop','POST');showAlert('cfgAlert',r.success,r.message);setTimeout(refreshData,500);}
async function runNow(){const r=await api('/api/run_now','POST');document.getElementById('statusMsg').textContent=r.message;setTimeout(refreshData,2000);}
async function configure(){
  const pk=document.getElementById('pkField').value.trim();
  if(!pk){showAlert('cfgAlert',false,'Please enter your private key');return;}
  document.getElementById('cfgSpinner').style.display='block';
  const r=await api('/api/configure','POST',{private_key:pk});
  document.getElementById('cfgSpinner').style.display='none';
  showAlert('cfgAlert',r.success,r.success?'Connected: '+r.address:r.message);
  if(r.success){document.getElementById('pkField').value='';setTimeout(refreshData,500);}
}
async function saveSettings(){
  const b={};SM.forEach(m=>{const el=document.getElementById('s_'+m.key);if(!el)return;let v=parseFloat(el.value);if(isNaN(v))return;if(m.type==='pct')v=v/100;if(m.type==='int')v=Math.round(v);b[m.key]=v;});
  const r=await api('/api/settings','POST',b);showAlert('settingsAlert',r.success,r.success?'Settings saved!':r.message||'Error');
}
function showAlert(id,ok,msg){const el=document.getElementById(id);if(!el)return;el.className='alert '+(ok?'success':'error')+' show';el.textContent=msg;setTimeout(()=>el.classList.remove('show'),5000);}
function esc(s){return String(s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');}
</script>
</body>
</html>"""

# ── Routes ─────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return Response(HTML, mimetype="text/html")

@app.route("/api/state")
def api_state():
    return jsonify(bot.get_state())

@app.route("/api/configure", methods=["POST"])
def api_configure():
    data = request.get_json(force=True)
    pk = data.get("private_key", "").strip()
    if not pk:
        return jsonify({"success": False, "message": "private_key required"}), 400
    return jsonify(bot.configure(pk))

@app.route("/api/start", methods=["POST"])
def api_start():
    return jsonify(bot.start())

@app.route("/api/stop", methods=["POST"])
def api_stop():
    return jsonify(bot.stop())

@app.route("/api/run_now", methods=["POST"])
def api_run_now():
    return jsonify(bot.run_now())

@app.route("/api/settings", methods=["POST"])
def api_settings():
    data = request.get_json(force=True)
    parsed = {}
    for k in ["max_position_pct","max_positions","top_traders_count","min_trader_profit",
              "min_consensus","check_interval_sec","max_position_usdc","min_position_usdc"]:
        if k in data:
            try:
                parsed[k] = float(data[k]) if "." in str(data[k]) else int(data[k])
            except (ValueError, TypeError):
                pass
    return jsonify(bot.update_settings(parsed))

@app.route("/api/balance")
def api_balance():
    return jsonify({"balance": round(bot.get_usdc_balance(), 2)})

if __name__ == "__main__":
    port = int(os.getenv("PORT", 8080))
    app.run(host="0.0.0.0", port=port, debug=False)
