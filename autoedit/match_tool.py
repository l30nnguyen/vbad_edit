"""Công cụ web đánh dấu BẮT ĐẦU / KẾT THÚC từng trận trên timeline nối nhiều file.
Chạy:  python -m autoedit.match_tool /media/leon/UDISK/DCIM/100MEDIA [--port 8780]
- Tự tạo video proxy 360p ở nền (work/<tên>/proxy/) để xem mượt trong trình duyệt.
- Thanh thời gian có mật độ tiếng đánh (chỗ đậm = đang chơi) để tìm nhanh.
- Kết quả: work/<tên>/matches.json (giây trên timeline nối + thời gian trong từng file). Tự lưu mỗi lần sửa."""
import argparse, json, re, threading, time, http.server
from pathlib import Path
import numpy as np
from . import timeline, proxy

PAGE = r"""<!doctype html><meta charset=utf-8><title>Đánh dấu trận</title>
<style>
html,body{margin:0;background:#111;color:#eee;font:14px sans-serif}
#wrap{max-width:1500px;margin:0 auto;padding:8px}
video{width:100%;max-height:52vh;background:#000;display:block}
#bar{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:8px 0}
button,select{padding:6px 10px;font-size:14px;cursor:pointer}
button.s{background:#1b5e20;color:#fff;border:0}button.e{background:#b71c1c;color:#fff;border:0}
#tl{width:100%;height:120px;display:block;background:#1a1a1a;cursor:pointer}
#time{font:bold 16px monospace}#msg{color:#7f7}#warn{color:#fc6}
table{border-collapse:collapse;margin-top:8px}td,th{padding:3px 8px;border-bottom:1px solid #333;text-align:left}
kbd{background:#333;padding:0 4px;border-radius:3px}.in{color:#7f7;font-weight:bold}
</style>
<div id=wrap>
<video id=v controls=false playsinline></video>
<div id=bar>
 <button id=play>▶/⏸ (Space)</button>
 <select id=spd><option>1</option><option>2</option><option>4</option><option>8</option><option>16</option></select>×
 <span id=time></span> <span id=inm></span>
 <button class=s id=bs>[S] BẮT ĐẦU trận</button><button class=e id=be>[E] KẾT THÚC trận</button>
 <span id=msg></span><span id=warn></span>
</div>
<canvas id=tl></canvas>
<div style="color:#999;margin-top:4px"><kbd>Space</kbd> phát/dừng · <kbd>←</kbd><kbd>→</kbd> ±5s · <kbd>Shift</kbd>+mũi tên ±30s · <kbd>Alt</kbd>+mũi tên ±1s · <kbd>S</kbd> bắt đầu trận · <kbd>E</kbd> kết thúc trận ·
 click/kéo thanh = tua · lăn chuột = zoom thanh · kéo chuột phải (hoặc Shift+kéo) = di chuyển thanh · cột đậm = nhiều tiếng đánh (đang chơi)</div>
<table id=tb></table>
</div>
<script>
const $=id=>document.getElementById(id);
let info=null,matches=[],fi=0,v=$("v"),view=[0,1],drag=null,pan=null,wantPlay=false,saveT=null;
const fmt=t=>{t=Math.max(0,t);const h=Math.floor(t/3600),m=Math.floor(t%3600/60),s=t%60;return (h?h+":":"")+String(m).padStart(h?2:1,"0")+":"+s.toFixed(1).padStart(4,"0")};
function loc(g){let i=0;for(let k=0;k<info.files.length;k++)if(g>=info.files[k].off)i=k;return[i,Math.min(g-info.files[i].off,info.files[i].dur-0.05)]}
const gtime=()=>info.files[fi].off+v.currentTime;
function loadFile(i,t,play){fi=i;const f=info.files[i];$("warn").textContent="";v.src="proxy/"+i+"?"+Date.now()%1;v.onloadedmetadata=()=>{v.currentTime=t;if(play)v.play()};v.onerror=()=>{$("warn").textContent="Proxy file "+(i+1)+" chưa tạo xong (đang tạo nền, thử lại sau ít phút)."}}
function seek(g,keepPlay=true){g=Math.max(0,Math.min(info.total-0.1,g));const[i,t]=loc(g);if(i!==fi||!v.src){loadFile(i,t,keepPlay&&!v.paused)}else v.currentTime=t;draw()}
v.onended=()=>{if(fi+1<info.files.length)loadFile(fi+1,0,true)};v.ontimeupdate=draw;
$("play").onclick=()=>{v.paused?v.play():v.pause()};$("spd").onchange=()=>{v.playbackRate=+$("spd").value};
v.onplay=()=>{v.playbackRate=+$("spd").value};
function inMatch(g){return matches.findIndex(m=>g>=m.start&&(m.end==null||g<=m.end))}
function setMark(kind){const g=gtime();
 if(kind==="S"){const last=matches[matches.length-1];if(last&&last.end==null)last.start=g;else matches.push({start:g,end:null})}
 else{let m=matches[matches.length-1];if(m&&m.end==null){if(g<=m.start){$("warn").textContent="Kết thúc phải sau bắt đầu";return}m.end=g}
  else{const k=inMatch(g);if(k>=0){matches[k].end=g}else{$("warn").textContent="Chưa có trận đang mở: bấm S trước";return}}}
 $("warn").textContent="";matches.sort((a,b)=>a.start-b.start);changed()}
function changed(){draw();table();clearTimeout(saveT);saveT=setTimeout(save,300)}
async function save(){const r=await fetch("save",{method:"POST",body:JSON.stringify({matches})});$("msg").textContent=r.ok?"✔ đã lưu "+new Date().toLocaleTimeString():"✖ lưu lỗi"}
$("bs").onclick=()=>setMark("S");$("be").onclick=()=>setMark("E");
function table(){let h="<tr><th>#<th>Bắt đầu<th>Kết thúc<th>Dài<th><th></tr>";
 matches.forEach((m,i)=>{h+=`<tr><td>${i+1}<td>${fmt(m.start)} <button onclick="seek(${m.start})">đi tới</button><td>${m.end==null?"<i>chưa kết thúc</i>":fmt(m.end)+` <button onclick="seek(${m.end})">đi tới</button>`}<td>${m.end==null?"":fmt(m.end-m.start)}<td><button onclick="matches.splice(${i},1);changed()">xóa</button></tr>`});
 $("tb").innerHTML=h}
const c=$("tl"),g=c.getContext("2d");
function resize(){c.width=c.clientWidth*devicePixelRatio;c.height=c.clientHeight*devicePixelRatio;draw()}addEventListener("resize",resize);
const X=t=>(t-view[0])/(view[1]-view[0])*c.width,T=x=>view[0]+x/c.width*(view[1]-view[0]);
function draw(){if(!info)return;const W=c.width,H=c.height,dp=devicePixelRatio;g.fillStyle="#1a1a1a";g.fillRect(0,0,W,H);
 const a=info.act,mx=info.actmax||1;g.fillStyle="#4a90d9";
 for(let s=Math.max(0,Math.floor(view[0]));s<Math.min(a.length,Math.ceil(view[1]));s++){const x0=X(s),x1=X(s+1),h=Math.min(1,a[s]/mx)*(H-24);g.fillRect(x0,H-18-h,Math.max(1,x1-x0),h)}
 for(const m of matches){const e=m.end==null?gtime():m.end;g.fillStyle=m.end==null?"rgba(255,200,0,.25)":"rgba(46,204,113,.28)";g.fillRect(X(m.start),0,X(e)-X(m.start),H);
  g.fillStyle="#2ecc71";g.fillRect(X(m.start)-1,0,3,H);if(m.end!=null){g.fillStyle="#e74c3c";g.fillRect(X(m.end)-1,0,3,H)}}
 g.strokeStyle="#666";g.fillStyle="#999";g.font=11*dp+"px sans-serif";
 for(const f of info.files){const x=X(f.off);if(x>=0&&x<=W){g.beginPath();g.moveTo(x,0);g.lineTo(x,H);g.stroke();g.fillText(f.name.replace(".mp4",""),x+3,12*dp)}}
 const span=view[1]-view[0],steps=[1,2,5,10,30,60,120,300,600,1200],st=steps.find(s=>span/s<14)||1200;
 for(let t=Math.ceil(view[0]/st)*st;t<view[1];t+=st){const x=X(t);g.fillStyle="#bbb";g.fillRect(x,H-18,1,6);g.fillText(fmt(t),x+2,H-4)}
 if(info.files.length){const p=X(gtime());g.fillStyle="#ff3b30";g.fillRect(p-1,0,2,H)}
 const gt=gtime();$("time").textContent=fmt(gt)+" / "+fmt(info.total)+"  ("+info.files[fi].name+" "+fmt(v.currentTime||0)+")";
 const k=inMatch(gt);$("inm").innerHTML=k>=0?`<span class=in>● trong trận #${k+1}</span>`:""}
function pos(e){const r=c.getBoundingClientRect();return(e.clientX-r.left)*c.width/r.width}
c.oncontextmenu=e=>e.preventDefault();
c.onmousedown=e=>{if(e.button!==0||e.shiftKey){pan={x:pos(e),v:[...view]};return}drag=true;seek(T(pos(e)))};
addEventListener("mousemove",e=>{if(drag)seek(T(pos(e)));if(pan){const dx=(pos(e)-pan.x)/c.width*(pan.v[1]-pan.v[0]);let a=pan.v[0]-dx,b=pan.v[1]-dx;if(a<0){b-=a;a=0}view=[a,b];draw()}});
addEventListener("mouseup",()=>{drag=null;pan=null});
c.onwheel=e=>{e.preventDefault();const t=T(pos(e)),f=e.deltaY<0?0.8:1.25;let a=t-(t-view[0])*f,b=t+(view[1]-t)*f;a=Math.max(0,a);b=Math.min(info.total,b);if(b-a<20)return;view=[a,b];draw()};
addEventListener("keydown",e=>{if(e.target.tagName==="SELECT")return;const step=e.shiftKey?30:e.altKey?1:5;
 if(e.code==="Space"){e.preventDefault();$("play").click()}else if(e.key==="ArrowRight"){e.preventDefault();seek(gtime()+step)}else if(e.key==="ArrowLeft"){e.preventDefault();seek(gtime()-step)}
 else if(e.key==="s"||e.key==="S")setMark("S");else if(e.key==="e"||e.key==="E")setMark("E")});
(async()=>{info=await (await fetch("info")).json();matches=info.matches;view=[0,info.total];resize();table();loadFile(0,0,false);setInterval(async()=>{const r=await (await fetch("info")).json();info.files.forEach((f,i)=>f.ready=r.files[i].ready);const n=info.files.filter(f=>f.ready).length;if(n<info.files.length)$("msg").textContent="proxy: "+n+"/"+info.files.length+" file sẵn sàng";},5000)})();
</script>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("--port", type=int, default=8780)
    ap.add_argument("--delta", type=float, default=0.7, help="độ nhạy tiếng đánh cho thanh mật độ")
    a = ap.parse_args()
    files = timeline.expand(a.inputs)
    tl = timeline.Timeline(files)
    name = files[0].stem + (f"+{len(files)-1}" if len(files) > 1 else "")
    work = Path("work") / name
    pdir = work / "proxy"
    work.mkdir(parents=True, exist_ok=True)
    pdir.mkdir(exist_ok=True)
    pfile = lambda i: pdir / f"{i:02d}_{files[i].stem}.mp4"
    mfile = work / "matches.json"
    state = {"act": [], "actmax": 1}

    def bg_proxy():
        for i, f in enumerate(files):
            try:
                proxy.make_proxy(f, pfile(i))
            except Exception as ex:
                print("[proxy lỗi]", f.name, ex, flush=True)

    def bg_activity():
        from . import audio
        cache = work / "activity.json"
        if cache.exists():
            d = json.loads(cache.read_text())
        else:
            sig = audio.timeline_audio(tl, work)
            h = audio.detect_hits(sig, delta=a.delta)
            cnt = np.bincount(np.minimum(h.astype(int), int(tl.total)), minlength=int(tl.total) + 1)
            k = np.ones(5)
            sm = np.convolve(cnt, k, mode="same")
            d = {"act": sm.tolist()}
            cache.write_text(json.dumps(d))
        state["act"] = d["act"]
        state["actmax"] = float(np.percentile(d["act"], 99)) or 1.0

    threading.Thread(target=bg_proxy, daemon=True).start()
    threading.Thread(target=bg_activity, daemon=True).start()

    def info():
        ms = json.loads(mfile.read_text())["matches"] if mfile.exists() else []
        return {"files": [{"name": f.name, "off": o, "dur": d, "ready": pfile(i).exists()}
                          for i, (f, o, d) in enumerate(zip(tl.files, tl.offs, tl.durs))],
                "total": tl.total, "act": state["act"], "actmax": state["actmax"],
                "matches": [{"start": m["start"], "end": m["end"]} for m in ms]}

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *x):
            pass

        def _send(self, body, ct, code=200, extra=None):
            self.send_response(code)
            self.send_header("Content-Type", ct)
            self.send_header("Content-Length", str(len(body)))
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path.startswith("/info"):
                self._send(json.dumps(info()).encode(), "application/json")
            elif self.path.startswith("/proxy/"):
                i = int(re.match(r"/proxy/(\d+)", self.path).group(1))
                p = pfile(i)
                if not p.exists():
                    self._send(b"proxy chua san sang", "text/plain", 404)
                    return
                size = p.stat().st_size
                rng = self.headers.get("Range")
                s, e = 0, size - 1
                if rng:
                    mm = re.match(r"bytes=(\d*)-(\d*)", rng)
                    if mm.group(1):
                        s = int(mm.group(1))
                    if mm.group(2):
                        e = min(int(mm.group(2)), size - 1)
                    if not mm.group(1) and mm.group(2):
                        s = max(0, size - int(mm.group(2)))
                        e = size - 1
                n = e - s + 1
                self.send_response(206 if rng else 200)
                self.send_header("Content-Type", "video/mp4")
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", str(n))
                if rng:
                    self.send_header("Content-Range", f"bytes {s}-{e}/{size}")
                self.end_headers()
                try:
                    with open(p, "rb") as fh:
                        fh.seek(s)
                        left = n
                        while left > 0:
                            buf = fh.read(min(1 << 20, left))
                            if not buf:
                                break
                            self.wfile.write(buf)
                            left -= len(buf)
                except (BrokenPipeError, ConnectionResetError):
                    pass
            else:
                self._send(PAGE.encode(), "text/html; charset=utf-8")

        def do_POST(self):
            d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            out = []
            for m in d["matches"]:
                row = {"start": m["start"], "end": m["end"]}
                for k in ("start", "end"):
                    if m[k] is not None:
                        for f, o, du in zip(tl.files, tl.offs, tl.durs):
                            if o <= m[k] < o + du:
                                row[k + "_file"] = [f.name, round(m[k] - o, 2)]
                out.append(row)
            mfile.write_text(json.dumps({"inputs": [str(f) for f in files], "matches": out}, indent=1, ensure_ascii=False))
            self._send(b"ok", "text/plain")

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", a.port), H)
    print(f"Mở http://localhost:{a.port}   (proxy đang tạo nền; Ctrl+C để thoát)", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
