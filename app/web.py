#!/usr/bin/env python3
"""Web dashboard for the Silksong save share server (stdlib only)."""
from __future__ import annotations

import base64
import hmac
import json
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import config as cfg
from . import sync

HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>丝之歌 · 存档共享</title>
<link rel="icon" href="/static/favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="32x32" href="/static/favicon-32x32.png">
<link rel="apple-touch-icon" sizes="180x180" href="/static/apple-touch-icon.png">
<link rel="manifest" href="/static/manifest.json">
<meta name="theme-color" content="#0f1419">
<style>
:root{--bg:#0f1419;--card:#1a2129;--line:#2b3640;--fg:#e6edf3;--mut:#8b98a5;--ok:#3fb950;--warn:#d29922;--err:#f85149;--acc:#58a6ff}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
.wrap{max-width:1200px;margin:0 auto;padding:20px}h1{font-size:20px;margin:0 0 4px}
.sub{color:var(--mut);font-size:12px;margin-bottom:18px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px;margin-bottom:16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px}
.card h2{font-size:12px;color:var(--mut);margin:0 0 8px;text-transform:uppercase;letter-spacing:.05em}
.big{font-size:21px;font-weight:600}.pill{display:inline-block;padding:2px 8px;border-radius:99px;font-size:11px;margin-left:6px}
.pill.on{background:#238636;color:#fff}.pill.off{background:#30363d;color:var(--mut)}
.row{display:flex;justify-content:space-between;gap:10px;padding:2px 0}.row span:last-child{color:var(--mut)}
button{background:#21262d;color:var(--fg);border:1px solid var(--line);border-radius:6px;padding:7px 11px;cursor:pointer;font-size:13px;margin:3px 3px 3px 0}
button:hover{border-color:var(--acc)}button.primary{background:var(--acc);color:#06121f;border-color:var(--acc);font-weight:600}
button.danger{color:var(--err)}.prio button.sel{background:#1f6feb;color:#fff;border-color:#1f6feb}
button.paused{background:#6e4020;color:#ffd9a8;border-color:#a86a2e}
pre{background:#0b0f13;border:1px solid var(--line);border-radius:8px;padding:12px;height:280px;overflow:auto;font:12px/1.5 ui-monospace,Menlo,monospace;white-space:pre-wrap}
table{width:100%;border-collapse:collapse;font-size:12px}td,th{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line)}
.msg{color:var(--warn);min-height:20px;margin:8px 0;font-size:13px}
.hero{position:relative;border:1px solid var(--line);border-radius:12px;overflow:hidden;margin-bottom:18px;background:#0b0f13}
.hero img.banner{display:block;width:100%;height:150px;object-fit:cover;object-position:center 35%;opacity:.62}
.hero .poster{position:absolute;right:16px;bottom:-46px;width:96px;height:144px;object-fit:cover;border:2px solid #d4af6a;border-radius:8px;box-shadow:0 6px 24px #000a}
.hero .txt{position:absolute;left:20px;bottom:14px;text-shadow:0 2px 8px #000}
.hero .txt h1{font-size:26px;margin:0;letter-spacing:.02em}
.hero .txt .sub{color:#dfe7ee;font-size:12px;margin:2px 0 0;text-shadow:0 1px 5px #000}
.badge{display:inline-block;background:#b8863b;color:#1a1206;font-weight:700;font-size:11px;padding:2px 8px;border-radius:5px;margin-left:8px;vertical-align:middle}
</style>
</head>
<body>
<div class="wrap">
<div class="hero">
<img class="banner" src="/static/silksong-header.jpg" alt="Hollow Knight: Silksong">
<img class="poster" src="/static/silksong-poster.jpg" alt="Silksong">
<div class="txt"><h1>丝之歌 · 存档共享<span class="badge">SILKSONG</span></h1>
<div class="sub">PC / Switch / nx2android · 三端同步 · <span id="clock"></span></div></div>
</div>
<div class="msg" id="msg"></div>
<div class="grid" id="cards"></div>
<div class="card" style="margin-bottom:16px">
<h2>操作 <span id="pause-state" class="pill on">自动同步中</span></h2>
<button class="primary" id="btn-sync">立即同步</button>
<button id="btn-pause">暂停自动同步</button>
<button id="btn-reconnect">重新连接设备</button>
<div style="margin-top:10px">
<b>强制同步：</b>
<select id="src"></select> → <select id="dst"></select>
<button id="btn-force">覆盖</button>
</div>
<div style="margin-top:12px"><h2>优先级（影响自动同步）</h2><div class="prio" id="prio">
<button data-p="latest">最新优先</button><button data-p="pc-first">PC 优先</button>
<button data-p="phone-first">手机优先</button><button data-p="switch-first">Switch 优先</button>
</div></div>
</div>
<div class="grid" style="grid-template-columns:1fr">
<div class="card"><h2>实时日志 <button onclick="loadLog()" style="float:right;padding:2px 8px">刷新</button></h2><pre id="log"></pre></div>
<div class="card"><h2>备份快照 <button onclick="loadBackups()" style="float:right;padding:2px 8px">刷新</button></h2><table id="bk"><thead><tr><th>文件</th><th>时间</th><th>大小</th><th>恢复到</th></tr></thead><tbody></tbody></table></div>
</div>
</div>
<script>
const $=id=>document.getElementById(id);
function fmt(v){if(v==null)return '—';return (v/3600).toFixed(2)+' h';}
async function api(path,opt){const r=await fetch(path,opt);if(r.status===401){location.reload();throw new Error('auth');}const j=await r.json();if(!r.ok)throw new Error(j.error||r.statusText);return j;}
async function loadStatus(){
 try{const s=await api('/api/status');const box=$('cards');box.innerHTML='';
  for(const [name,ep] of Object.entries(s.endpoints||{})){
   const slot=(ep.files||{})['__SLOT__']||{};
   const card=document.createElement('div');card.className='card';
   card.innerHTML='<h2>'+name+' <span class="pill '+(ep.reachable?'on':'off')+'">'+(ep.reachable?'在线':'离线')+'</span><span class="pill '+(ep.running?'on':'off')+'">'+(ep.running?'游戏中':'已停止')+'</span></h2>'+
    '<div class="big">'+fmt(slot.playTime)+'</div>'+
    '<div class="row"><span>版本</span><span>'+(slot.version||'—')+'</span></div>'+
    '<div class="row"><span>槽位</span><span>'+(slot.slot||'—')+'</span></div>'+
    '<div class="row"><span>格式</span><span>'+(slot.fmt||'—')+'</span></div>'+
    '<div class="row"><span>端点</span><span>'+(ep.label||'')+'</span></div>';
   box.appendChild(card);
  }
  const ps=$('pause-state'),pb=$('btn-pause');
  if(s.paused){ps.textContent='已暂停';ps.className='pill off';pb.textContent='恢复自动同步';pb.className='paused';}
  else{ps.textContent='自动同步中';ps.className='pill on';pb.textContent='暂停自动同步';pb.className='';}
  [...$('prio').children].forEach(b=>b.classList.toggle('sel',b.dataset.p===s.priority));
  const names=Object.keys(s.endpoints||{});
  if($('src').options.length!==names.length){$('src').innerHTML=names.map(n=>'<option>'+n+'</option>').join('');$('dst').innerHTML=names.map(n=>'<option>'+n+'</option>').join('');if(names[1])$('dst').selectedIndex=1;}
  $('last-sync')&&($('last-sync').textContent=s.last_cycle||'—');
 }catch(e){}
}
async function loadLog(){try{const j=await api('/api/log?lines=200');$('log').textContent=j.log;}catch(e){}}
async function loadBackups(){try{const j=await api('/api/backups');const tb=$('bk').querySelector('tbody');tb.innerHTML='';j.backups.forEach(b=>{const tr=document.createElement('tr');tr.innerHTML='<td>'+b.name+'</td><td>'+b.time+'</td><td>'+b.size+'</td>'+
 '<td><button onclick="restore(\''+b.name+'\',\'pc\')">PC</button><button onclick="restore(\''+b.name+'\',\'phone\')">手机</button><button onclick="restore(\''+b.name+'\',\'switch\')">Switch</button></td>';tb.appendChild(tr);});}catch(e){}}
async function act(path,body,msg){$('msg').textContent=msg||'处理中…';try{await api(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{})});$('msg').textContent='已提交';await loadStatus();await loadLog();await loadBackups();}catch(e){$('msg').textContent='失败：'+e.message;}}
function force(){const s=$('src').value,d=$('dst').value;if(s===d)return alert('源和目标不能相同');if(!confirm('确认强制 '+s+' → '+d+' 覆盖？游戏运行时仍会拒绝写入。'))return;act('/api/force',{source:s,dest:d},'强制同步中…');}
function restore(name,target){if(!confirm('确认恢复 '+name+' 到 '+target+'？'))return;act('/api/restore',{filename:name,target:target},'恢复中…');}
$('btn-sync').onclick=()=>act('/api/sync',{},'同步中…');
$('btn-pause').onclick=()=>{const now=$('pause-state').textContent==='已暂停';act('/api/pause',{paused:!now},now?'恢复中…':'暂停中…');};
$('btn-force').onclick=force;
$('btn-reconnect').onclick=()=>act('/api/connect',{},'重连中…');
[...$('prio').children].forEach(b=>b.onclick=()=>act('/api/priority',{priority:b.dataset.p},'保存策略中…'));
setInterval(()=>{$('clock').textContent=new Date().toLocaleString('zh-CN');},1000);
setInterval(loadStatus,5000);setInterval(loadLog,5000);
loadStatus();loadLog();loadBackups();$('clock').textContent=new Date().toLocaleString('zh-CN');
</script>
</body>
</html>""".replace("__SLOT__", cfg.SLOT_FILE)


def check_auth(handler):
    header = handler.headers.get("Authorization", "")
    if not header.startswith("Basic "):
        return False
    try:
        raw = base64.b64decode(header[6:]).decode("utf-8")
        user, password = raw.split(":", 1)
        return user == cfg.PANEL_USER and hmac.compare_digest(password, cfg.PANEL_PASSWORD)
    except Exception:
        return False


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _auth(self):
        if check_auth(self):
            return True
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="Silksong Save Share"')
        self.send_header("Content-Length", "0")
        self.end_headers()
        return False

    STATIC_TYPES = {
        ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
        ".ico": "image/x-icon", ".svg": "image/svg+xml", ".webp": "image/webp",
        ".css": "text/css; charset=utf-8", ".js": "application/javascript; charset=utf-8",
        ".json": "application/manifest+json; charset=utf-8",
    }

    def _static(self, path):
        name = Path(path).name
        if name == "favicon.ico" and path == "/favicon.ico":
            name = "favicon.ico"
        elif not path.startswith("/static/"):
            self._send(404, {"error": "asset not found"})
            return
        asset = (Path(__file__).parent / "static" / name).resolve()
        if asset.parent != (Path(__file__).parent / "static").resolve():
            self._send(404, {"error": "asset not found"})
            return
        try:
            body = asset.read_bytes()
        except OSError:
            self._send(404, {"error": "asset not found"})
            return
        self.send_response(200)
        self.send_header("Content-Type", self.STATIC_TYPES.get(asset.suffix.lower(), "application/octet-stream"))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "public, max-age=86400")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/favicon.ico" or path.startswith("/static/"):
            self._static(path)
            return
        if not self._auth():
            return
        if path in ("/", "/index.html"):
            self._send(200, HTML, "text/html; charset=utf-8")
        elif path == "/api/status":
            state = sync.load_state()
            self._send(200, {
                "endpoints": sync.endpoints_status(),
                "priority": sync.load_config()["priority"],
                "paused": sync.is_paused(),
                "last_cycle": state.get("last_cycle"),
            })
        elif path == "/api/log":
            n = int(parse_qs(urlparse(self.path).query).get("lines", ["200"])[0])
            try:
                lines = cfg.LOG_FILE.read_text(encoding="utf-8", errors="replace").splitlines()
                text = "\n".join(lines[-n:])
            except OSError:
                text = ""
            self._send(200, {"log": text})
        elif path == "/api/backups":
            items = []
            for p in sorted(cfg.BACKUP_DIR.glob("*.dat"), key=lambda x: x.stat().st_mtime, reverse=True):
                st = p.stat()
                items.append({
                    "name": p.name,
                    "time": datetime.fromtimestamp(st.st_mtime).strftime("%m-%d %H:%M"),
                    "size": f"{st.st_size // 1024}KB",
                })
            self._send(200, {"backups": items})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        if not self._auth():
            return
        path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length", "0"))
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
        except ValueError:
            body = {}
        try:
            if path == "/api/sync":
                threading.Thread(target=_safe,
                                 args=(lambda: sync.run_cycle(manual=True),),
                                 daemon=True).start()
            elif path == "/api/pause":
                paused = bool(body.get("paused", True))
                sync.set_paused(paused)
            elif path == "/api/connect":
                threading.Thread(target=_reconnect, daemon=True).start()
            elif path == "/api/force":
                source, dest = body.get("source"), body.get("dest")
                if not source or not dest:
                    raise ValueError("source and dest required")
                threading.Thread(target=_safe,
                                 args=(lambda: sync.force_sync(source, dest),),
                                 daemon=True).start()
            elif path == "/api/priority":
                priority = body.get("priority")
                if priority not in ("latest", "pc-first", "phone-first", "switch-first"):
                    raise ValueError("invalid priority")
                value = sync.load_config()
                value["priority"] = priority
                sync.save_config(value)
                sync.log(f"[panel] priority={priority}")
            elif path == "/api/restore":
                filename, target = body.get("filename"), body.get("target")
                if not filename or not target:
                    raise ValueError("invalid restore request")
                threading.Thread(target=_safe,
                                 args=(lambda: sync.restore_backup(filename, target),),
                                 daemon=True).start()
            else:
                self._send(404, {"error": "not found"})
                return
            self._send(200, {"ok": True, "queued": True})
        except Exception as exc:
            self._send(400, {"error": str(exc)})

    def log_message(self, fmt, *args):
        pass


def _reconnect():
    for ep in sync.build_endpoints():
        try:
            ep.check()
            sync.log(f"[panel] reconnect {ep.name}: {'OK' if ep.check() else 'FAIL'}")
        except Exception as exc:
            sync.log(f"[panel] reconnect {ep.name} error: {exc}")


def _safe(fn):
    try:
        fn()
    except Exception as exc:
        sync.log(f"[panel] ERROR {type(exc).__name__}: {exc}")


def main():
    server = ThreadingHTTPServer(("0.0.0.0", cfg.PANEL_PORT), Handler)
    sync.log(f"web panel listening 0.0.0.0:{cfg.PANEL_PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
