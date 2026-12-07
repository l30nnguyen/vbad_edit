"""Công cụ hiệu chỉnh sân: sơ đồ sân + click giao điểm trên ảnh + dự đoán các giao điểm còn lại để chỉnh.
Chạy: python -m autoedit.calib_tool <video.mp4> [--t 60] [--port 8765]
Quy trình: (1) click >=4 giao điểm theo gợi ý trên sơ đồ (Space = bỏ qua điểm không thấy);
(2) tool dự đoán các giao điểm còn lại (vòng rỗng cam) -> kéo từng vòng vào đúng giao điểm; (3) 'Khớp vạch tự động' (có méo ống kính); (4) Lưu."""
import argparse, json, subprocess, http.server, threading, time
from pathlib import Path
import numpy as np, cv2
from . import court, court_fit

def landmarks():
    out = []
    for yn, y in court.YS.items():
        for xn, x in court.XS.items():
            if yn == "lưới" and xn == "giữa": continue        # giữa lưới không có giao điểm vạch
            out.append({"id": len(out), "name": f"{yn} × {xn}", "X": x, "Y": y})
    return out

LM = landmarks()
PAGE = r"""<!doctype html><meta charset=utf-8><title>Hiệu chỉnh sân</title>
<style>
html,body{margin:0;height:100%;background:#111;color:#eee;font:14px sans-serif;overflow:hidden}
#top{height:44px;display:flex;gap:8px;align-items:center;padding:0 10px;background:#1b1b1b}
button{padding:5px 10px;font-size:14px;cursor:pointer}
#main{display:flex;height:calc(100% - 44px)}
#left{width:330px;background:#181818;padding:6px;box-sizing:border-box}
#sch{width:318px;background:#0f3d24;border:1px solid #444;display:block}
#info{font-size:13px;line-height:1.5;padding:6px 2px;color:#bbb}
#right{flex:1;position:relative}
#c{position:absolute;left:0;top:0;cursor:crosshair}
#loupe{position:absolute;right:10px;top:10px;border:2px solid #fc0;background:#000;pointer-events:none}
#msg{color:#7f7;margin-left:6px}
kbd{background:#333;padding:0 4px;border-radius:3px}
</style>
<div id=top><b id=cur></b><button id=skip>Bỏ qua (Space)</button><button id=undo>Hoàn tác (Z)</button>
<button id=pred>Dự đoán nhanh</button><button id=fit>Khớp vạch tự động</button><button id=save>Lưu</button>
<label><input type=checkbox id=ov checked> đường mô hình</label><span id=msg></span></div>
<div id=main><div id=left><canvas id=sch width=318 height=560></canvas><div id=info></div></div>
<div id=right><canvas id=c></canvas><canvas id=loupe width=200 height=200></canvas></div></div>
<script>
const $=id=>document.getElementById(id);
let LM=[],img=new Image(),P={},lines=[],cur=0,view={s:1,tx:0,ty:0},mouse=null,drag=null,pan=null,busy=false,order=[];
const c=$("c"),g=c.getContext("2d"),sch=$("sch"),sg=sch.getContext("2d"),lp=$("loupe"),lg=lp.getContext("2d");
async function init(){LM=await (await fetch("landmarks")).json();order=LM.map(m=>m.id);img.src="frame.jpg";img.onload=()=>{resize();fitView();draw();drawSch()}}
function resize(){const r=$("right").getBoundingClientRect();c.width=r.width;c.height=r.height}
addEventListener("resize",()=>{resize();draw()});
function fitView(){view.s=Math.min(c.width/img.width,c.height/img.height);view.tx=(c.width-img.width*view.s)/2;view.ty=(c.height-img.height*view.s)/2}
const toS=(x,y,v=view)=>[x*v.s+v.tx,y*v.s+v.ty], toI=(x,y,v=view)=>[(x-v.tx)/v.s,(y-v.ty)/v.s];
function render(ctx,v,W,H,handles=true){
 ctx.fillStyle="#222";ctx.fillRect(0,0,W,H);ctx.drawImage(img,v.tx,v.ty,img.width*v.s,img.height*v.s);
 if($("ov").checked&&lines.length){ctx.save();ctx.beginPath();ctx.rect(v.tx,v.ty,img.width*v.s,img.height*v.s);ctx.clip();ctx.strokeStyle="rgba(255,30,30,.95)";ctx.lineWidth=1.4;for(const ln of lines){ctx.beginPath();ln.forEach((p,i)=>{const[x,y]=toS(p[0],p[1],v);i?ctx.lineTo(x,y):ctx.moveTo(x,y)});ctx.stroke()}ctx.restore()}
 if(handles)for(const m of LM){const p=P[m.id];if(!p)continue;const[x,y]=toS(p.x,p.y,v);ctx.lineWidth=2;
  if(p.conf){ctx.fillStyle="#ff0";ctx.beginPath();ctx.arc(x,y,4,0,7);ctx.fill()}else{ctx.strokeStyle="#fa0";ctx.beginPath();ctx.arc(x,y,9,0,7);ctx.stroke()}
  if(m.id===cur){ctx.strokeStyle="#f33";ctx.beginPath();ctx.arc(x,y,13,0,7);ctx.stroke()}}}
function draw(){render(g,view,c.width,c.height);lp.style.display=mouse?"block":"none";
 if(mouse){const v={s:view.s*0,tx:0,ty:0};const Z=Math.max(6,view.s*0+6);const[ix,iy]=toI(mouse[0],mouse[1]);const vv={s:Z,tx:100-ix*Z,ty:100-iy*Z};render(lg,vv,200,200);
  lg.strokeStyle="#0ff";lg.lineWidth=1;lg.beginPath();lg.moveTo(100,80);lg.lineTo(100,120);lg.moveTo(80,100);lg.lineTo(120,100);lg.stroke()}}
function drawSch(){const w=sch.width,h=sch.height,m=24,Wm=6.1,Lm=6.7,sx=(w-2*m)/Wm,sy=(h-2*m)/(2*Lm);
 const X=x=>m+x*sx,Y=y=>m+(y+Lm)*sy;sg.fillStyle="#0f3d24";sg.fillRect(0,0,w,h);sg.strokeStyle="#fff";sg.lineWidth=1.5;
 const seg=(a,b,c2,d)=>{sg.beginPath();sg.moveTo(X(a),Y(b));sg.lineTo(X(c2),Y(d));sg.stroke()};
 for(const y of [-6.7,-5.94,-1.98,1.98,5.94,6.7])seg(0,y,6.1,y);for(const x of [0,.46,5.64,6.1])seg(x,-6.7,x,6.7);seg(3.05,1.98,3.05,6.7);seg(3.05,-1.98,3.05,-6.7);
 sg.strokeStyle="#ccc";sg.lineWidth=4;seg(-.2,0,6.3,0);sg.fillStyle="#ccc";sg.font="11px sans-serif";sg.fillText("LƯỚI",w-44,Y(0)-4);sg.fillText("xa camera ↑",6,14);sg.fillText("gần camera ↓",6,h-6);
 for(const mm of LM){const p=P[mm.id];sg.beginPath();sg.arc(X(mm.X),Y(mm.Y),mm.id===cur?8:5,0,7);
  sg.fillStyle=mm.id===cur?"#f33":p?(p.conf?"#ff0":"#fa0"):"#777";sg.fill();sg.strokeStyle="#000";sg.lineWidth=1;sg.stroke()}
 sch._m={X,Y};const conf=Object.values(P).filter(p=>p.conf).length;
 $("cur").textContent=LM[cur]?("Click: "+LM[cur].name):"Đã duyệt hết";
 $("info").innerHTML=`Đã chọn: <b>${conf}</b> điểm (cần ≥4).<br>Cam rỗng = dự đoán, kéo vào đúng giao điểm.<br><kbd>Space</kbd> bỏ qua · <kbd>Z</kbd> hoàn tác · <kbd>X</kbd> xoá điểm dưới chuột<br>Lăn chuột = zoom · giữ chuột giữa/phải kéo = di chuyển<br>Click chấm trên sơ đồ để chọn điểm cần đặt.`}
sch.onclick=e=>{const r=sch.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top,{X,Y}=sch._m;let best=-1,bd=14;for(const m of LM){const d=Math.hypot(X(m.X)-x,Y(m.Y)-y);if(d<bd){bd=d;best=m.id}}if(best>=0){cur=best;drawSch();draw()}};
function nextCur(){for(let k=1;k<=LM.length;k++){const i=(cur+k)%LM.length;if(!P[i]||!P[i].conf){cur=i;return}}}
const pos=e=>{const r=c.getBoundingClientRect();return[e.clientX-r.left,e.clientY-r.top]};
function hit(x,y){let b=-1,bd=14;for(const m of LM){const p=P[m.id];if(!p)continue;const s=toS(p.x,p.y),d=Math.hypot(s[0]-x,s[1]-y);if(d<bd){bd=d;b=m.id}}return b}
c.oncontextmenu=e=>e.preventDefault();
c.onmousedown=e=>{const[x,y]=pos(e);if(e.button!==0){pan={x,y,tx:view.tx,ty:view.ty};return}const h=hit(x,y);
 if(h>=0){drag=h;cur=h}else{const[ix,iy]=toI(x,y);P[cur]={x:ix,y:iy,conf:true};nextCur();autoPredict()}drawSch();draw()};
c.onmousemove=e=>{const[x,y]=pos(e);mouse=[x,y];if(drag!==null){const[ix,iy]=toI(x,y);P[drag]={x:ix,y:iy,conf:true}}
 if(pan){view.tx=pan.tx+x-pan.x;view.ty=pan.ty+y-pan.y}draw()};
addEventListener("mouseup",()=>{if(drag!==null){drag=null;autoPredict();drawSch()}pan=null});
c.onwheel=e=>{e.preventDefault();const[x,y]=pos(e),[ix,iy]=toI(x,y),f=e.deltaY<0?1.25:0.8;view.s=Math.max(0.05,Math.min(40,view.s*f));view.tx=x-ix*view.s;view.ty=y-iy*view.s;draw()};
c.onmouseleave=()=>{mouse=null;draw()};
addEventListener("keydown",e=>{if(e.code==="Space"){e.preventDefault();$("skip").click()}else if(e.key==="z"||e.key==="Z")$("undo").click();
 else if((e.key==="x"||e.key==="X")&&mouse){const h=hit(mouse[0],mouse[1]);if(h>=0){delete P[h];autoPredict();drawSch();draw()}}});
$("skip").onclick=()=>{nextCur();drawSch();draw()};
let hist=[];$("undo").onclick=()=>{const ks=Object.keys(P).filter(k=>P[k].conf);if(!ks.length)return;const k=ks[ks.length-1];cur=+k;delete P[k];autoPredict();drawSch();draw()};
$("ov").onchange=draw;
const confPts=()=>LM.filter(m=>P[m.id]&&P[m.id].conf).map(m=>({id:m.id,x:P[m.id].x,y:P[m.id].y}));
async function call(path,body){const r=await fetch(path,{method:"POST",body:JSON.stringify(body)});if(!r.ok)throw new Error(await r.text());return r.json()}
function apply(res){lines=res.lines;for(const h of res.handles){if(!P[h.id]||!P[h.id].conf)P[h.id]={x:h.x,y:h.y,conf:false}}
 for(const k of Object.keys(P)){if(!P[k].conf&&!res.handles.find(h=>h.id==k))delete P[k]}
 $("msg").textContent=res.msg||"";drawSch();draw()}
let t0=null;function autoPredict(){clearTimeout(t0);t0=setTimeout(async()=>{if(confPts().length<4){lines=[];for(const k of Object.keys(P))if(!P[k].conf)delete P[k];draw();return}
 try{apply(await call("predict",{mode:"h",pts:confPts()}))}catch(e){$("msg").textContent=e.message}},120)}
$("pred").onclick=autoPredict;
$("fit").onclick=async()=>{if(busy||confPts().length<4)return;busy=true;$("msg").textContent="Đang khớp vạch (có thể mất ~1 phút)...";
 try{apply(await call("predict",{mode:"fit",pts:confPts()}))}catch(e){$("msg").textContent=e.message}busy=false};
$("save").onclick=async()=>{if(busy||confPts().length<4)return;busy=true;$("msg").textContent="Đang khớp và lưu...";
 try{const r=await call("save",{pts:confPts()});$("msg").textContent="Đã lưu: "+r.msg;apply(r)}catch(e){$("msg").textContent=e.message}busy=false};
init().then(()=>fetch("existing")).then(r=>r.json()).then(d=>{for(const p of d)P[p.id]={x:p.x,y:p.y,conf:true};if(d.length){cur=nextFree();autoPredict()}});
function nextFree(){for(const m of LM)if(!P[m.id])return m.id;return 0}
</script>"""

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("video"); ap.add_argument("--t", type=float, default=60)
    ap.add_argument("--port", type=int, default=8765); ap.add_argument("--out", help="thư mục lưu calib (mặc định work/<tên video>)")
    a = ap.parse_args()
    v = Path(a.video); work = Path(a.out) if a.out else Path("work")/v.stem; work.mkdir(parents=True, exist_ok=True)
    frame = work/"calib_frame.jpg"
    subprocess.run(["ffmpeg","-v","error","-y","-ss",str(a.t),"-i",str(v),"-frames:v","1","-q:v","2",str(frame)],check=True)
    img = cv2.imread(str(frame)); H_, W_ = img.shape[:2]
    state = {"z": None, "scale": None}
    wp_all = np.float32([[m["X"], m["Y"]] for m in LM])

    def result(ip_ids, ip, wp, mode):
        """Tính homography / khớp vạch từ các mốc đã xác nhận và trả về (handles, lines, msg)."""
        if mode == "fit":
            x, sc = court_fit.fit_landmarks(img, ip, wp, verbose=False)
            z, sc2 = court_fit.refine(img, x, ip, wp, verbose=False); state["z"], state["scale"] = z, sc2
            proj = lambda w: court_fit.project(z, np.asarray(w, float).reshape(-1,2), (W_*sc2, H_*sc2)) / sc2
            me, md, _ = court_fit.line_error(img, z, sc2); msg = f"khớp vạch: sai số tới vạch trắng trung vị {md:.1f}px, TB {me:.1f}px (ảnh {W_}px)"
        else:
            Hm = cv2.findHomography(np.float32(wp), np.float32(ip), 0)[0]
            if Hm is None: raise ValueError("các mốc thẳng hàng, thêm điểm khác hàng")
            state["z"] = None
            def proj(w):
                w = np.asarray(w, float).reshape(-1,2); q = np.c_[w, np.ones(len(w))] @ Hm.T; return q[:,:2]/q[:,2:3]
            e = np.sqrt(((proj(wp) - np.float32(ip))**2).sum(1)).mean(); msg = f"homography nhanh: sai số mốc TB {e:.1f}px"
        hp = proj(wp_all); handles = [{"id": m["id"], "x": float(p[0]), "y": float(p[1])} for m, p in zip(LM, hp)
                                      if 0 <= p[0] < W_ and 0 <= p[1] < H_]
        lines = []
        for s_, e_ in court_fit.all_lines():
            t = np.linspace(0, 1, 120)[:, None]; w = np.array(s_, float)*(1-t) + np.array(e_, float)*t
            q = proj(w); ok = (np.abs(q[:,0]-W_/2) < 3*W_) & (np.abs(q[:,1]-H_/2) < 3*H_)
            if ok.sum() > 1: lines.append(q[ok].round(1).tolist())
        return {"handles": handles, "lines": lines, "msg": msg}

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def _send(self, body, ct, code=200):
            self.send_response(code); self.send_header("Content-Type", ct); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
        def do_GET(self):
            if self.path.startswith("/frame.jpg"): self._send(frame.read_bytes(), "image/jpeg")
            elif self.path.startswith("/existing"):   # nạp các mốc từ calib.json đã lưu trước đó (nếu có) để chỉnh tiếp
                dj = work/"calib.json"; pts = []
                if dj.exists():
                    names = {m["name"]: m["id"] for m in LM}; dd = json.loads(dj.read_text())
                    for n, (ip_, _) in zip(dd["names"], dd["correspondences"]):
                        if n in names: pts.append({"id": names[n], "x": ip_[0], "y": ip_[1]})
                self._send(json.dumps(pts).encode(), "application/json")
            elif self.path.startswith("/landmarks"): self._send(json.dumps(LM).encode(), "application/json")
            else: self._send(PAGE.encode(), "text/html; charset=utf-8")
        def do_POST(self):
            try:
                d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                pts = d["pts"]; ip = [[p["x"], p["y"]] for p in pts]; wp = [[LM[p["id"]]["X"], LM[p["id"]]["Y"]] for p in pts]
                if self.path == "/predict":
                    out = result(None, ip, wp, d["mode"])
                else:                                           # /save
                    out = result(None, ip, wp, "fit")
                    court.save_landmarks(work/"calib.json", ip, wp, [W_, H_], [LM[p["id"]]["name"] for p in pts])
                    court_fit.save_fit(work/"calib_fit.json", state["z"], state["scale"], (W_, H_), {"n_landmarks": len(pts)})
                    out["msg"] = f"{work}/calib_fit.json ({out['msg']})"; print("Đã lưu", work)
                    threading.Thread(target=lambda: (time.sleep(1), self.server.shutdown())).start()
                self._send(json.dumps(out).encode(), "application/json")
            except Exception as e:
                self._send(str(e).encode(), "text/plain", 400)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", a.port), H)
    print(f"Mở http://localhost:{a.port}   (Ctrl+C để thoát)"); srv.serve_forever()

if __name__ == "__main__": main()
