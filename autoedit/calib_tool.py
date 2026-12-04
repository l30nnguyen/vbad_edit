"""Công cụ click chọn 4 góc nửa sân gần camera.
Chạy: python -m autoedit.calib_tool samples/sample.mp4 [--t 40] [--port 8765]
Mở http://localhost:PORT, click 4 góc theo thứ tự, kéo chỉnh, bấm Lưu -> work/<video>/calib.json"""
import argparse, json, subprocess, http.server, threading
from pathlib import Path
from . import court

HTML = r"""<!doctype html><meta charset=utf-8><title>Hiệu chỉnh sân</title>
<style>body{margin:0;background:#111;color:#eee;font:15px sans-serif}#bar{padding:8px 12px;display:flex;gap:12px;align-items:center;flex-wrap:wrap}
button{padding:6px 14px;font-size:15px;cursor:pointer}canvas{display:block;margin:0 auto;cursor:crosshair}#msg{color:#7f7}</style>
<div id=bar><b id=step></b><button id=undo>Hoàn tác</button><button id=reset>Làm lại</button>
<label><input type=checkbox id=model checked> hiện mô hình sân</label><button id=save disabled>Lưu calib.json</button><span id=msg></span></div>
<canvas id=c></canvas>
<script>
const NAMES=["① góc LƯỚI–TRÁI","② góc LƯỚI–PHẢI","③ góc ĐƯỜNG CUỐI–PHẢI (gần camera)","④ góc ĐƯỜNG CUỐI–TRÁI (gần camera)"];
const W=6.10,L=6.70,S=0.46,PAD=0.12;
const img=new Image();img.src="frame.jpg";const c=document.getElementById("c"),g=c.getContext("2d");
let pts=[],drag=-1,scale=1,ox=0,oy=0;
img.onload=()=>{const vw=Math.min(innerWidth,1500);scale=vw/(img.width*(1+2*PAD));ox=img.width*PAD;oy=img.height*PAD;
 c.width=vw;c.height=img.height*(1+2*PAD)*scale;draw()};
const toS=p=>[(p[0]+ox)*scale,(p[1]+oy)*scale], toI=(x,y)=>[x/scale-ox,y/scale-oy];
function solve(A,b){const n=b.length;for(let i=0;i<n;i++){let m=i;for(let r=i+1;r<n;r++)if(Math.abs(A[r][i])>Math.abs(A[m][i]))m=r;
 [A[i],A[m]]=[A[m],A[i]];[b[i],b[m]]=[b[m],b[i]];for(let r=i+1;r<n;r++){const f=A[r][i]/A[i][i];for(let k=i;k<n;k++)A[r][k]-=f*A[i][k];b[r]-=f*b[i]}}
 const x=Array(n).fill(0);for(let i=n-1;i>=0;i--){let s=b[i];for(let k=i+1;k<n;k++)s-=A[i][k]*x[k];x[i]=s/A[i][i]}return x}
function homog(world,image){const A=[],b=[];for(let i=0;i<4;i++){const[X,Y]=world[i],[u,v]=image[i];
 A.push([X,Y,1,0,0,0,-u*X,-u*Y]);b.push(u);A.push([0,0,0,X,Y,1,-v*X,-v*Y]);b.push(v)}const h=solve(A,b);return[...h,1]}
const proj=(h,X,Y)=>{const w=h[6]*X+h[7]*Y+h[8];return[(h[0]*X+h[1]*Y+h[2])/w,(h[3]*X+h[4]*Y+h[5])/w]};
function draw(){g.fillStyle="#222";g.fillRect(0,0,c.width,c.height);g.drawImage(img,ox*scale,oy*scale,img.width*scale,img.height*scale);
 if(pts.length==4&&document.getElementById("model").checked){
  const h=homog([[0,0],[W,0],[W,L],[0,L]],pts);
  const lines=[[[0,0],[W,0]],[[0,L],[W,L]],[[0,0],[0,L]],[[W,0],[W,L]],[[S,0],[S,L]],[[W-S,0],[W-S,L]],[[0,1.98],[W,1.98]],[[0,L-.76],[W,L-.76]],[[W/2,1.98],[W/2,L]]];
  g.strokeStyle="rgba(255,40,40,.95)";g.lineWidth=2;
  for(const[a,b]of lines){g.beginPath();for(let i=0;i<=30;i++){const t=i/30,p=toS(proj(h,a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t));i?g.lineTo(...p):g.moveTo(...p)}g.stroke()}}
 pts.forEach((p,i)=>{const[x,y]=toS(p);g.fillStyle="#ff0";g.beginPath();g.arc(x,y,6,0,7);g.fill();g.fillStyle="#fff";g.font="bold 16px sans-serif";g.fillText(i+1,x+9,y-9)});
 document.getElementById("step").textContent=pts.length<4?"Click: "+NAMES[pts.length]:"Đủ 4 góc — kéo điểm để chỉnh cho mô hình đỏ khớp vạch trắng";
 document.getElementById("save").disabled=pts.length<4}
const pos=e=>{const r=c.getBoundingClientRect();return[(e.clientX-r.left)*c.width/r.width,(e.clientY-r.top)*c.height/r.height]};
c.onmousedown=e=>{const[x,y]=pos(e);let k=pts.findIndex(p=>{const s=toS(p);return Math.hypot(s[0]-x,s[1]-y)<14});
 if(k>=0)drag=k;else if(pts.length<4){pts.push(toI(x,y));draw()}};
c.onmousemove=e=>{if(drag>=0){const[x,y]=pos(e);pts[drag]=toI(x,y);draw()}};
onmouseup=()=>drag=-1;
document.getElementById("undo").onclick=()=>{pts.pop();draw()};document.getElementById("reset").onclick=()=>{pts=[];draw()};
document.getElementById("model").onchange=draw;
document.getElementById("save").onclick=async()=>{const body=JSON.stringify({points:pts.map(p=>p.map(v=>Math.round(v*10)/10)),size:[img.width,img.height]});
 const r=await fetch("save",{method:"POST",body});const m=document.getElementById("msg");
 if(r.ok)m.textContent="Đã lưu: "+await r.text();else{m.textContent="Lưu trên server lỗi, tải file về";
  const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([body]));a.download="calib_raw.json";a.click()}};
</script>"""

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("video"); ap.add_argument("--t", type=float, default=40)
    ap.add_argument("--port", type=int, default=8765); a = ap.parse_args()
    v = Path(a.video); work = Path("work")/v.stem; work.mkdir(parents=True, exist_ok=True)
    frame = work/"calib_frame.jpg"
    subprocess.run(["ffmpeg","-v","error","-y","-ss",str(a.t),"-i",str(v),"-frames:v","1","-q:v","2",str(frame)],check=True)
    calib = work/"calib.json"

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self,*a): pass
        def do_GET(self):
            if self.path.startswith("/frame.jpg"): body, ct = frame.read_bytes(), "image/jpeg"
            else: body, ct = HTML.encode(), "text/html; charset=utf-8"
            self.send_response(200); self.send_header("Content-Type",ct); self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
        def do_POST(self):
            d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            court.save(calib, d["points"], d["size"]); msg = str(calib).encode()
            self.send_response(200); self.send_header("Content-Length",str(len(msg))); self.end_headers(); self.wfile.write(msg)
            print("Đã lưu", calib, d["points"]); threading.Thread(target=self.server.shutdown).start()
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", a.port), H)
    print(f"Mở http://localhost:{a.port}  (click 4 góc, bấm Lưu; Ctrl+C để thoát)")
    srv.serve_forever()

if __name__ == "__main__": main()
