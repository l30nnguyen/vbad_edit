import argparse, csv, json
from pathlib import Path
from . import audio, render, timeline

def main():
    ap = argparse.ArgumentParser(prog="autoedit")
    ap.add_argument("inputs", nargs="+", help="file mp4, thư mục hoặc glob (nhiều file = 1 timeline liên tục)")
    ap.add_argument("-o", "--output")
    a = ap.parse_args()
    files = timeline.expand(a.inputs); tl = timeline.Timeline(files)
    name = files[0].stem + (f"+{len(files)-1}" if len(files) > 1 else "")
    work = Path("work")/name; work.mkdir(parents=True, exist_ok=True)
    print(f"{len(files)} file, tổng {tl.total:.1f}s")
    sig = audio.timeline_audio(tl, work)
    hits = audio.detect_hits(sig)
    rallies = audio.group_rallies(hits, total=tl.total)
    (work/"rallies.json").write_text(json.dumps(rallies, indent=1))
    with open(work/"rallies.csv","w",newline="") as f:
        w = csv.writer(f); w.writerow(["start","end","duration","hits"])
        for r in rallies: w.writerow([f"{r['start']:.2f}",f"{r['end']:.2f}",f"{r['end']-r['start']:.2f}",r["hits"]])
    kept = sum(r["end"]-r["start"] for r in rallies)
    print(f"{len(hits)} onset -> {len(rallies)} pha, giữ {kept:.1f}s / {tl.total:.1f}s")
    out = a.output or f"out/{name}_edited.mp4"
    render.render_cut(tl, rallies, out); print("->", out)

if __name__ == "__main__": main()
