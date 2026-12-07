import argparse, csv, json
from pathlib import Path
from . import audio, render, timeline

def main():
    ap = argparse.ArgumentParser(prog="autoedit")
    ap.add_argument("inputs", nargs="+", help="file mp4, thư mục hoặc glob (nhiều file = 1 timeline liên tục)")
    ap.add_argument("-o", "--output")
    ap.add_argument("--pre", type=float, default=3.0, help="giây giữ trước tiếng đánh đầu (người chơi vào tư thế giao cầu)")
    ap.add_argument("--post", type=float, default=3.0, help="giây giữ sau tiếng đánh cuối")
    ap.add_argument("--no-render", action="store_true", help="chỉ phát hiện pha, ghi rallies.csv/json")
    ap.add_argument("--height", type=int, help="co ảnh ra chiều cao này (vd 1080); mặc định giữ nguyên")
    ap.add_argument("--range", help="chỉ render các pha trong khoảng giây toàn cục START-END (vd 0-600) để xem thử")
    ap.add_argument("--delta-strong", type=float, default=0.7, help="ngưỡng cú mạnh (xác định lõi pha)")
    ap.add_argument("--delta-weak", type=float, default=0.7, help="ngưỡng cú yếu (kéo dài/nối pha)")
    a = ap.parse_args()
    files = timeline.expand(a.inputs); tl = timeline.Timeline(files)
    name = files[0].stem + (f"+{len(files)-1}" if len(files) > 1 else "")
    work = Path("work")/name; work.mkdir(parents=True, exist_ok=True)
    print(f"{len(files)} file, tổng {tl.total:.1f}s")
    sig = audio.timeline_audio(tl, work)
    hits = audio.detect_hits(sig, delta=a.delta_strong)
    weak = audio.detect_hits(sig, delta=a.delta_weak)
    rallies = audio.group_rallies(hits, weak=weak, pre=a.pre, post=a.post, total=tl.total)
    (work/"rallies.json").write_text(json.dumps(rallies, indent=1))
    with open(work/"rallies.csv","w",newline="") as f:
        w = csv.writer(f); w.writerow(["start","end","duration","hits"])
        for r in rallies: w.writerow([f"{r['start']:.2f}",f"{r['end']:.2f}",f"{r['end']-r['start']:.2f}",r["hits"]])
    kept = sum(r["end"]-r["start"] for r in rallies)
    print(f"{len(hits)} cú mạnh/{len(weak)} cú yếu -> {len(rallies)} pha, giữ {kept:.1f}s / {tl.total:.1f}s")
    if a.no_render: return
    if a.range:
        lo, hi = map(float, a.range.split("-")); rallies = [r for r in rallies if r["end"] > lo and r["start"] < hi]
        print(f"--range {a.range}: {len(rallies)} pha")
    out = a.output or f"out/{name}_edited.mp4"
    render.render_cut(tl, rallies, out, height=a.height); print("->", out)

if __name__ == "__main__": main()
