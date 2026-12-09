"""Công cụ web: duyệt từng cú giao cầu của MỘT game và bấm bên giao (A gần / B xa), X = không thấy cú giao trong đoạn này.
Chạy:  python -m autoedit.serve_tool /media/leon/UDISK/DCIM/100MEDIA --start 3340.8 --end 3656.2 --expected 6-21 [--port 8781]
- Mỗi pha tìm bằng tiếng đánh; đoạn phát = [tiếng đánh đầu - 3s, +1.5s]. Bên thắng pha N = bên giao pha N+1.
- Pha bị sót: tua tới chỗ đó, bấm + (thêm pha tại vị trí hiện tại). Pha thừa: bấm D.
- --expected A-B (gần-xa): tổng A+B = số pha đúng; tool báo khớp/lệch. Nhãn lưu vào work/<tên>/serve_<start>.json (tự lưu)."""
import argparse, json, re, http.server
from pathlib import Path
from . import timeline, audio

PAGE = r"""<!doctype html><meta charset=utf-8><title>Bấm giao cầu</title>
<style>
html,body{margin:0;background:#111;color:#eee;font:15px sans-serif}#w{max-width:1300px;margin:0 auto;padding:8px}
video{width:100%;max-height:56vh;background:#000;display:block}
button{padding:7px 12px;font-size:15px;cursor:pointer;margin-right:4px}
.A{background:#1e88e5;color:#fff;border:0}.B{background:#f57c00;color:#fff;border:0}.X{background:#757575;color:#fff;border:0}
#st{font:bold 18px monospace;margin:8px 0}#chk{font-size:16px;margin:6px 0}
table{border-collapse:collapse;margin-top:6px;font-size:13px}td,th{padding:2px 8px;border-bottom:1px solid #333}
tr.cur{background:#2a3a2a}kbd{background:#333;padding:0 4px;border-radius:3px}
.ok{color:#7f7}.bad{color:#f88}
</style><div id=w>
<video id=v playsinline muted></video>
<div id=st></div>
<div><button class=A id=bA>[A] bên GẦN giao</button><button class=B id=bB>[B] bên XA giao</button><button class=X id=bX>[X] không thấy cú giao</button>
<button id=bR>[R] xem lại</button><button id=bP>[Space] phát/dừng</button><button id=bAdd>[+] thêm pha tại đây</button><button id=bD>[D] xóa pha này</button></div>
<div id=chk></div>
<div style="color:#999;margin:4px 0"><kbd>A</kbd>/<kbd>B</kbd>/<kbd>X</kbd> gán rồi tự sang pha sau · <kbd>Backspace</kbd> quay lại · <kbd>←</kbd><kbd>→</kbd> pha trước/sau · <kbd>,</kbd><kbd>.</kbd> tua ±1s · <kbd>Shift</kbd>+<kbd>,</kbd><kbd>.</kbd> ±10s · <kbd>R</kbd> xem lại · <kbd>+</kbd> thêm pha · <kbd>D</kbd> xóa pha · Cú giao thường ở gần cuối đoạn phát (khoảng giây thứ 3)</div>
<table id=tb></table></div>
<script>
const $=id=>document.getElementById(id);let info,cues=[],i=0,fi=-1,v=$("v"),stop=0,saveT;
const fmt=t=>{const m=Math.floor(t/60),s=t%60;return m+":"+s.toFixed(1).padStart(4,"0")};
const loc=g=>{let k=0;for(let j=0;j<info.files.length;j++)if(g>=info.files[j].off)k=j;return[k,g-info.files[k].off]};
function playRange(t0,t1){const[k,s]=loc(t0);stop=t1-info.files[k].off;const go=()=>{v.currentTime=s;v.play()};
 if(k!==fi){fi=k;v.src="proxy/"+k;v.onloadedmetadata=go}else go()}
v.ontimeupdate=()=>{if(stop&&v.currentTime>=stop){v.pause();stop=0}};
const gnow=()=>info.files[fi].off+v.currentTime;
function show(replay=true){if(!cues.length)return;i=Math.max(0,Math.min(cues.length-1,i));const c=cues[i];if(replay)playRange(c.t-3,c.t+1.5);render()}
function setSide(s){cues[i].side=s;changed();if(i<cues.length-1){i++;show()}else render()}
function changed(){clearTimeout(saveT);saveT=setTimeout(save,300)}
async function save(){await fetch("save",{method:"POST",body:JSON.stringify({cues})})}
function derive(){// bên thắng pha n = bên giao pha n+1 (bỏ qua X)
 let a=0,b=0,lab=0,x=0;const seq=cues.filter(c=>c.side==="A"||c.side==="B");
 for(const c of cues){if(c.side==="X")x++;else if(c.side)lab++}
 for(let k=0;k+1<seq.length;k++){if(seq[k+1].side==="A")a++;else b++}
 return{a,b,lab,x,seq}}
function render(){const d=derive(),n=cues.length;
 $("st").textContent=`pha ${i+1}/${n}  |  giao: ${cues[i]?.side||"-"}  |  mốc ${fmt(cues[i]?.t||0)}  |  đã gán ${d.lab}, X=${d.x}`;
 let msg=`Điểm suy ra từ bên giao (chưa tính pha cuối): gần ${d.a} - xa ${d.b} · số pha hiện có: ${n}`;
 if(info.expected){const[ea,eb]=info.expected,tot=ea+eb;msg+=` · đáp án ${ea}-${eb} (${tot} pha) → ${n===tot?'<span class=ok>số pha KHỚP</span>':'<span class=bad>số pha lệch '+(n-tot>0?'+':'')+(n-tot)+'</span>'}`;
  const last=d.seq.length?d.seq[d.seq.length-1]:null;
  // pha cuối thắng bên nào = bên còn thiếu để ra đáp án
  if(d.lab===n&&d.x===0){const fa=d.a+(ea-d.a===1?1:0),fb=d.b+(eb-d.b===1?1:0);msg+=` · cuối: ${fa}-${fb} ${fa===ea&&fb===eb?'<span class=ok>KHỚP đáp án</span>':'<span class=bad>LỆCH đáp án</span>'}`}}
 $("chk").innerHTML=msg;
 let h="<tr><th>#<th>mốc<th>giao<th></tr>";cues.forEach((c,k)=>h+=`<tr class="${k===i?'cur':''}" onclick="i=${k};show()"><td>${k+1}<td>${fmt(c.t)}${c.manual?' (thêm tay)':''}<td>${c.side||''}</tr>`);$("tb").innerHTML=h}
$("bA").onclick=()=>setSide("A");$("bB").onclick=()=>setSide("B");$("bX").onclick=()=>setSide("X");$("bR").onclick=()=>show();
$("bP").onclick=()=>{v.paused?v.play():v.pause()};
$("bAdd").onclick=()=>{const t=gnow()+0.0;cues.push({t,side:null,manual:true});cues.sort((a,b)=>a.t-b.t);i=cues.findIndex(c=>c.t===t);changed();render()};
$("bD").onclick=()=>{cues.splice(i,1);changed();i=Math.min(i,cues.length-1);show()};
addEventListener("keydown",e=>{const k=e.key;
 if(k==="a"||k==="A")setSide("A");else if(k==="b"||k==="B")setSide("B");else if(k==="x"||k==="X")setSide("X");
 else if(k==="r"||k==="R")show();else if(k==="d"||k==="D"){$("bD").click()}else if(k==="+"||k==="=")$("bAdd").click();
 else if(k==="Backspace"){e.preventDefault();i--;show()}else if(k==="ArrowRight"){i++;show()}else if(k==="ArrowLeft"){i--;show()}
 else if(k===" "){e.preventDefault();$("bP").click()}
 else if(k===","||k==="<"){stop=0;v.currentTime-=e.shiftKey?10:1}else if(k==="."||k===">"){stop=0;v.currentTime+=e.shiftKey?10:1}});
(async()=>{info=await (await fetch("info")).json();cues=info.cues;i=Math.max(0,cues.findIndex(c=>!c.side));show()})();
</script>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("--start", type=float, required=True, help="giây trên timeline nối: đầu game")
    ap.add_argument("--end", type=float, required=True, help="giây trên timeline nối: cuối game")
    ap.add_argument("--expected", help="tỉ số cuối gần-xa, ví dụ 6-21")
    ap.add_argument("--delta", type=float, default=0.45)
    ap.add_argument("--gap", type=float, default=2.5)
    ap.add_argument("--port", type=int, default=8781)
    a = ap.parse_args()
    files = timeline.expand(a.inputs)
    tl = timeline.Timeline(files)
    name = files[0].stem + (f"+{len(files)-1}" if len(files) > 1 else "")
    work = Path("work") / name
    pdir = work / "proxy"
    sfile = work / f"serve_{int(a.start)}.json"
    hits = audio.detect_hits(audio.timeline_audio(tl, work), delta=a.delta)
    R = audio.group_rallies(hits, weak=hits, max_gap=a.gap, min_hits=2, min_dur=1.0, pre=0, post=0, total=tl.total)
    auto = [{"t": round(float(r["first"]), 2), "side": None, "manual": False, "hits": int(r["hits"])}
            for r in R if a.start <= r["first"] <= a.end]
    cues = json.loads(sfile.read_text())["cues"] if sfile.exists() else auto
    exp = [int(x) for x in a.expected.split("-")] if a.expected else None
    print(f"{len(auto)} pha tự phát hiện trong game ({a.start:.0f}-{a.end:.0f}s)" + (f", đáp án {sum(exp)} pha" if exp else ""))
    pfile = lambda i: pdir / f"{i:02d}_{files[i].stem}.mp4"

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *x):
            pass

        def _send(self, body, ct, code=200):
            self.send_response(code)
            self.send_header("Content-Type", ct)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path.startswith("/info"):
                self._send(json.dumps({"files": [{"off": o, "dur": d} for o, d in zip(tl.offs, tl.durs)],
                                       "cues": cues, "expected": exp}).encode(), "application/json")
            elif self.path.startswith("/proxy/"):
                p = pfile(int(re.match(r"/proxy/(\d+)", self.path).group(1)))
                size = p.stat().st_size
                rng = self.headers.get("Range")
                s, e = 0, size - 1
                if rng:
                    mm = re.match(r"bytes=(\d*)-(\d*)", rng)
                    if mm.group(1):
                        s = int(mm.group(1))
                    if mm.group(2):
                        e = min(int(mm.group(2)), size - 1)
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
            cues[:] = d["cues"]
            sfile.write_text(json.dumps({"start": a.start, "end": a.end, "expected": exp, "cues": cues}, indent=1))
            self._send(b"ok", "text/plain")

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", a.port), H)
    print(f"Mở http://localhost:{a.port}  (Ctrl+C để thoát)", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
