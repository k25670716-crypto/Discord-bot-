LOGIN_HTML = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>HanuBot · Login</title>
<style>
*{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;background:#090b14;color:#f5f6ff;font:16px system-ui}
.card{width:min(92vw,390px);padding:32px;border:1px solid #292d43;border-radius:22px;background:#121627;box-shadow:0 20px 70px #0008}
h1{margin:0 0 8px;color:#b9a3ff}p{color:#a7adc5}input,button{width:100%;padding:13px;border-radius:11px;margin-top:12px}
input{border:1px solid #343a56;background:#0b1020;color:white}button{border:0;background:#8065ef;color:white;font-weight:700;cursor:pointer}
</style></head><body><form class="card" method="post" action="/login">
<h1>HANUBOT 👑</h1><p>Ultimate Dashboard · Secure Login</p>
<input type="password" name="password" placeholder="Dashboard password" required autocomplete="current-password">
<button type="submit">Sign in</button></form></body></html>'''

DASHBOARD_HTML = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>HanuBot Ultimate</title>
<style>
:root{color-scheme:dark;--bg:#090b14;--panel:#121627;--line:#282d45;--muted:#9da5c0;--accent:#8b70f5}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:#f5f6ff;font:15px system-ui}
.layout{min-height:100vh;display:grid;grid-template-columns:245px 1fr}.side{padding:24px 16px;background:#0e1220;border-right:1px solid var(--line)}
.brand{font-size:22px;font-weight:850;color:#c1b1ff;padding:0 12px 26px}.nav a{display:block;padding:12px;border-radius:10px;color:var(--muted);text-decoration:none;margin:4px 0}.nav a.active,.nav a:hover{background:#24203d;color:white}
main{padding:30px;min-width:0}.top{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
h1{margin:0;font-size:28px}.muted{color:var(--muted)}.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;margin-top:24px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:20px;min-width:0}.value{font-size:30px;font-weight:800;margin-top:8px}
.features{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin-top:16px}
button{border:0;border-radius:10px;padding:10px 14px;background:var(--accent);color:white;font-weight:700;cursor:pointer}
@media(max-width:850px){.layout{grid-template-columns:1fr}.side{border-right:0;border-bottom:1px solid var(--line);padding:12px}.brand{padding:6px 8px 12px}.nav{display:flex;overflow:auto}.nav a{white-space:nowrap}main{padding:20px}.grid{grid-template-columns:1fr 1fr}}
@media(max-width:520px){.grid,.features{grid-template-columns:1fr}h1{font-size:23px}}
</style></head><body><div class="layout">
<aside class="side"><div class="brand">HANUBOT 👑</div><nav class="nav">
<a class="active" href="/">Overview</a><a href="#security">Security Center</a><a href="#music">Telugu Music</a><a href="#community">Community</a><a href="#games">Games</a>
</nav></aside>
<main><div class="top"><div><h1>Welcome, Owner 👑</h1><div class="muted">Your Discord Bot Control Center</div></div>
<form method="post" action="/logout"><input type="hidden" name="csrf" value="__CSRF__"><button>Logout</button></form></div>
<section class="grid">
<div class="card"><div class="muted">Bot Status</div><div class="value" id="status">Checking...</div></div>
<div class="card"><div class="muted">Discord Servers</div><div class="value" id="servers">—</div><div class="muted">Connected servers</div></div>
<div class="card"><div class="muted">Total Members</div><div class="value" id="members">—</div><div class="muted">Approximate total</div></div>
</section>
<section class="features">
<div class="card"><h3>AFK Control</h3><p id="afk">Loading...</p><button onclick="setAfk(true)">AFK ON</button> <button onclick="setAfk(false)">AFK OFF</button></div>
<div class="card" id="security"><h3>Security Center</h3><p class="muted">Enable protections below. Anti-Raid and Anti-Nuke send alerts only; Anti-Spam removes rapid repeated messages.</p>
<label><input id="anti_spam" type="checkbox" onchange="setSecurity('anti_spam',this.checked)"> Anti-Spam</label><br>
<label><input id="anti_raid" type="checkbox" onchange="setSecurity('anti_raid',this.checked)"> Anti-Raid Alerts</label><br>
<label><input id="anti_nuke" type="checkbox" onchange="setSecurity('anti_nuke',this.checked)"> Anti-Nuke Alerts</label>
<p class="muted" id="security-result">Loading security settings...</p></div>
<div class="card" id="music"><h3>Telugu Music</h3><p class="muted">Search and queue a track. The bot must already be in a voice channel (/vc-join).</p><input id="song-query" placeholder="Song name or supported URL" style="width:100%;padding:11px;border-radius:9px;background:#0b1020;color:white;border:1px solid var(--line)"><button onclick="musicAction('play')">Add to Queue</button><div style="margin-top:12px"><button onclick="musicAction('pause')">Pause</button> <button onclick="musicAction('resume')">Resume</button> <button onclick="musicAction('skip')">Next</button> <button onclick="musicAction('stop')">Stop</button></div><p class="muted" id="music-result">Music controls ready.</p><p class="muted">Slash commands: /play, /pause, /resume, /skip, /stop, /queue, /volume.</p></div>
<div class="card" id="community"><h3>Community Management</h3><p class="muted">Available server commands: /welcome-set, /announce, /clear. Set welcome channel and manage messages with Discord permissions.</p></div>
<div class="card" id="games"><h3>Games & Entertainment</h3><p class="muted">Available commands: /poll (two-option reaction poll) and /rank (message XP level).</p></div>
</section><p class="muted">HanuBot Ultimate · Created by Hanuma Chaitanya Yadav</p></main></div>
<script>
const csrf = "__CSRF__";
async function loadSecurity(){try{const r=await fetch('/api/security');if(!r.ok)throw Error();const d=await r.json();for(const k of ['anti_spam','anti_raid','anti_nuke'])document.getElementById(k).checked=!!d[k];document.getElementById('security-result').textContent='Settings loaded';}catch(e){document.getElementById('security-result').textContent='Security settings unavailable';}}
async function setSecurity(key,enabled){try{const r=await fetch('/api/security',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify({[key]:enabled})});if(!r.ok)throw Error();document.getElementById('security-result').textContent='Saved';}catch(e){document.getElementById(key).checked=!enabled;document.getElementById('security-result').textContent='Could not save setting';}}
async function musicAction(action){const payload={action};if(action==='play')payload.query=document.getElementById('song-query').value;try{const r=await fetch('/api/music',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify(payload)});const d=await r.json();if(!r.ok)throw Error(d.error||'Music action failed');document.getElementById('music-result').textContent=d.message||('Done. Current: '+(d.current||'none')+' · Queue: '+(d.queued??0));}catch(e){document.getElementById('music-result').textContent=e.message;}}
async function loadStatus(){try{const r=await fetch('/api/status');if(!r.ok)throw Error();const d=await r.json();
document.getElementById('status').textContent=d.online?'Online':'Offline';document.getElementById('servers').textContent=d.servers;document.getElementById('members').textContent=d.members;document.getElementById('afk').textContent=d.afk?'ON':'OFF';
}catch(e){document.getElementById('status').textContent='Unavailable';}}
async function setAfk(enabled){const r=await fetch('/api/afk',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify({enabled})});if(r.ok)loadStatus();else alert('Unable to update AFK mode.');}
loadStatus();loadSecurity();setInterval(loadStatus,15000);setInterval(loadSecurity,30000);
</script></body></html>'''
