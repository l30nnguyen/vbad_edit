"""Công cụ click chọn các MỐC trên vạch sân (không cần thấy góc sân).
Chạy: python -m autoedit.calib_tool samples/sample.mp4 [--t 40] [--port 8765]
Mở http://localhost:PORT, click 4 góc theo thứ tự, kéo chỉnh, bấm Lưu -> work/<video>/calib.json"""
import argparse, json, subprocess, http.server, threading
from pathlib import Path
from . import court

HTML = r"""<!doctype html><meta charset=utf-8><title>Hiệu chỉnh sân (mốc)</title>
<style>body{margin:0;background:#111;color:#eee;font:15px sans-serif}#bar{padding:8px 12px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}
button,select{padding:5px 10px;font-size:15px}canvas{display:block;margin:0 auto;cursor:crosshair}#msg{color:#7f7}#list{padding:0 12px 8px;font-size:13px;color:#aaa}</style>
<div id=bar><b>Mốc đang chọn:</b><select id=lm></select>
<button id=undo>Hoàn tác</button><button id=reset>Làm lại</button>
<label><input type=checkbox id=model checked> hiện mô hình sân</label><button id=save disabled>Lưu calib.json</button><span id=msg></span></div>
<div id=list>Chọn tên mốc trong danh sách rồi click ĐÚNG giao điểm đó trên ảnh (vạch trắng). Tối thiểu 4 điểm không thẳng hàng; càng nhiều, rải càng rộng (cả nửa xa) càng chính xác. Kéo điểm để chỉnh; chuột phải = xoá điểm.</div>
<canvas id=c></canvas>
<script>
const W=6.10,L=6.70,S=0.46;
const XN=[["biên-trái(đôi)",0],["biên-trái(đơn)",S],["giữa",W/2],["biên-phải(đơn)",W-S],["biên-phải(đôi)",W]];
const YN=[["lưới",0],["giao ngắn gần",1.98],["giao dài gần",L-.76],["cuối gần",L],["giao ngắn xa",-1.98],["giao dài xa",-(L-.76)],["cuối xa",-L]];
const LM=[];for(const[yn,y]of YN)for(const[xn,x]of XN)LM.push({name:yn+" × "+xn,X:x,Y:y});
const sel=document.getElementById("lm");LM.forEach((m,i)=>{const o=document.createElement("option");o.value=i;o.textContent=m.name;sel.appendChild(o)});
const PAD=0.12,img=new Image();img.src="frame.jpg";const c=document.getElementById("c"),g=c.getContext("2d");
let pts=[],drag=-1,scale=1,ox=0,oy=0;
img.onload=()=>{const vw=Math.min(innerWidth,1500);scale=vw/(img.width*(1+2*PAD));ox=img.width*PAD;oy=img.height*PAD;c.width=vw;c.height=img.height*(1+2*PAD)*scale;draw()};
const toS=p=>[(p[0]+ox)*scale,(p[1]+oy)*scale],toI=(x,y)=>[x/scale-ox,y/scale-oy];
function solve(A,b){const n=b.length;for(let i=0;i<n;i++){let m=i;for(let r=i+1;r<n;r++)if(Math.abs(A[r][i])>Math.abs(A[m][i]))m=r;[A[i],A[m]]=[A[m],A[i]];[b[i],b[m]]=[b[m],b[i]];
 for(let r=i+1;r<n;r++){const f=A[r][i]/A[i][i];for(let k=i;k<n;k++)A[r][k]-=f*A[i][k];b[r]-=f*b[i]}}
 const x=Array(n).fill(0);for(let i=n-1;i>=0;i--){let s=b[i];for(let k=i+1;k<n;k++)s-=A[i][k]*x[k];x[i]=s/A[i][i]}return x}
function homog(world,image){const A=[],b=[];for(let i=0;i<world.length;i++){const[X,Y]=world[i],[u,v]=image[i];
 A.push([X,Y,1,0,0,0,-u*X,-u*Y]);b.push(u);A.push([0,0,0,X,Y,1,-v*X,-v*Y]);b.push(v)}
 const AtA=Array.from({length:8},()=>Array(8).fill(0)),Atb=Array(8).fill(0);
 for(let r=0;r<A.length;r++)for(let i=0;i<8;i++){Atb[i]+=A[r][i]*b[r];for(let j=0;j<8;j++)AtA[i][j]+=A[r][i]*A[r][j]}
 return[...solve(AtA,Atb),1]}
const proj=(h,X,Y)=>{const w=h[6]*X+h[7]*Y+h[8];return[(h[0]*X+h[1]*Y+h[2])/w,(h[3]*X+h[4]*Y+h[5])/w]};
function draw(){g.fillStyle="#222";g.fillRect(0,0,c.width,c.height);g.drawImage(img,ox*scale,oy*scale,img.width*scale,img.height*scale);
 if(pts.length>=4&&document.getElementById("model").checked){
  const h=homog(pts.map(p=>[LM[p.k].X,LM[p.k].Y]),pts.map(p=>p.p));
  const ls=[];for(const y of [0,1.98,L-.76,L,-1.98,-(L-.76),-L])ls.push([[0,y],[W,y]]);
  for(const x of [0,S,W/2,W-S,W])ls.push([[x,-L],[x,L]]);
  g.lineWidth=2;for(const[a,b]of ls){g.strokeStyle="rgba(255,40,40,.9)";g.beginPath();let first=true;
   for(let i=0;i<=40;i++){const t=i/40,q=proj(h,a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t),p=toS(q);first?g.moveTo(...p):g.lineTo(...p);first=false}g.stroke()}}
 pts.forEach((p,i)=>{const[x,y]=toS(p.p);g.fillStyle="#ff0";g.beginPath();g.arc(x,y,6,0,7);g.fill();g.fillStyle="#fff";g.font="13px sans-serif";g.fillText(LM[p.k].name,x+9,y-8)});
 document.getElementById("save").disabled=pts.length<4;
 document.getElementById("msg").textContent=pts.length+" mốc"+(pts.length<4?" (cần ≥4)":"")}
const pos=e=>{const r=c.getBoundingClientRect();return[(e.clientX-r.left)*c.width/r.width,(e.clientY-r.top)*c.height/r.height]};
const near=(x,y)=>pts.findIndex(p=>{const s=toS(p.p);return Math.hypot(s[0]-x,s[1]-y)<14});
c.oncontextmenu=e=>{e.preventDefault();const[x,y]=pos(e),k=near(x,y);if(k>=0){pts.splice(k,1);draw()}};
c.onmousedown=e=>{if(e.button)return;const[x,y]=pos(e),k=near(x,y);if(k>=0)drag=k;else{pts.push({k:+sel.value,p:toI(x,y)});if(sel.selectedIndex<LM.length-1)sel.selectedIndex++;draw()}};
c.onmousemove=e=>{if(drag>=0){const[x,y]=pos(e);pts[drag].p=toI(x,y);draw()}};onmouseup=()=>drag=-1;
document.getElementById("undo").onclick=()=>{pts.pop();draw()};document.getElementById("reset").onclick=()=>{pts=[];draw()};document.getElementById("model").onchange=draw;
document.getElementById("save").onclick=async()=>{const body=JSON.stringify({img:pts.map(p=>p.p.map(v=>Math.round(v*10)/10)),world:pts.map(p=>[LM[p.k].X,LM[p.k].Y]),names:pts.map(p=>LM[p.k].name),size:[img.width,img.height]});
 const r=await fetch("save",{method:"POST",body}),m=document.getElementById("msg");if(r.ok)m.textContent="Đã lưu: "+await r.text();else m.textContent="Lưu lỗi"};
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
            err = court.save_landmarks(calib, d["img"], d["world"], d["size"], d.get("names")); msg = f"{calib} (sai số TB {err*100:.0f} cm)".encode()
            self.send_response(200); self.send_header("Content-Length",str(len(msg))); self.end_headers(); self.wfile.write(msg)
            print("Đã lưu", calib); threading.Thread(target=self.server.shutdown).start()
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", a.port), H)
    print(f"Mở http://localhost:{a.port}  (click 4 góc, bấm Lưu; Ctrl+C để thoát)")
    srv.serve_forever()

if __name__ == "__main__": main()
