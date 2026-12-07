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
    ap.add_argument("--calib", help="calib_fit.json của lần quay này -> đếm người trong sân (YOLO) để loại dạo cầu 1v1")
    ap.add_argument("--singles", action="store_true", help="buổi đánh đơn: không loại pha ít người")
    ap.add_argument("--min-players", type=int, default=3, help="pha có số người trong sân (trung vị) < số này bị coi là dạo cầu 1v1 (mặc định 3; đôi=4)")
    a = ap.parse_args()
    files = timeline.expand(a.inputs); tl = timeline.Timeline(files)
    name = files[0].stem + (f"+{len(files)-1}" if len(files) > 1 else "")
    work = Path("work")/name; work.mkdir(parents=True, exist_ok=True)
    print(f"{len(files)} file, tổng {tl.total:.1f}s")
    sig = audio.timeline_audio(tl, work)
    hits = audio.detect_hits(sig, delta=a.delta_strong)
    weak = audio.detect_hits(sig, delta=a.delta_weak)
    rallies = audio.group_rallies(hits, weak=weak, pre=a.pre, post=a.post, total=tl.total)
    for r in rallies: r["kind"] = "rally"
    if a.calib:
        import numpy as np
        from . import players, court_fit
        cm = court_fit.CourtMap(a.calib); k = cm.fs[0] / 1920; cache_f = work/"players.json"
        cache = json.loads(cache_f.read_text()) if cache_f.exists() else {}
        for i, r in enumerate(rallies):
            key = f"{r['first']:.2f}-{r['last']:.2f}"
            if key not in cache:
                cache[key] = [len(players.people_on_court(cm, k, players.detect_people(players.grab_frame(tl, float(t)))))
                              for t in np.linspace(r["first"], r["last"], 5)]
                cache_f.write_text(json.dumps(cache))
            r["players"] = float(np.median(cache[key]))
            if not a.singles and r["players"] < a.min_players: r["kind"] = "1v1?"
            if r["last"] - r["first"] > 30: r["kind"] += " dài>30s"
            print(f"\r[players] {i+1}/{len(rallies)}", end="", flush=True)
        print()
    (work/"rallies.json").write_text(json.dumps(rallies, indent=1))
    with open(work/"rallies.csv","w",newline="") as f:
        w = csv.writer(f); w.writerow(["start","end","duration","hits","players","kind"])
        for r in rallies: w.writerow([f"{r['start']:.2f}",f"{r['end']:.2f}",f"{r['end']-r['start']:.2f}",r["hits"],r.get("players",""),r["kind"]])
    dropped = [r for r in rallies if r["kind"].startswith("1v1")]
    if dropped: print(f"loại {len(dropped)} pha nghi 1v1 (xem cột kind trong rallies.csv)")
    rallies = [r for r in rallies if not r["kind"].startswith("1v1")]
    kept = sum(r["end"]-r["start"] for r in rallies)
    print(f"{len(hits)} cú mạnh/{len(weak)} cú yếu -> {len(rallies)} pha, giữ {kept:.1f}s / {tl.total:.1f}s")
    if a.no_render: return
    if a.range:
        lo, hi = map(float, a.range.split("-")); rallies = [r for r in rallies if r["end"] > lo and r["start"] < hi]
        print(f"--range {a.range}: {len(rallies)} pha")
    out = a.output or f"out/{name}_edited.mp4"
    render.render_cut(tl, rallies, out, height=a.height); print("->", out)

if __name__ == "__main__": main()
