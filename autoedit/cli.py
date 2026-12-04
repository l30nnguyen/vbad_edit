import argparse, csv, json, subprocess
from pathlib import Path
from . import audio, render

def probe_duration(v):
    return float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration",
                 "-of","csv=p=0",str(v)]).decode())

def main():
    ap = argparse.ArgumentParser(prog="autoedit")
    ap.add_argument("inputs", nargs="+", help="một hoặc nhiều file mp4")
    ap.add_argument("-o", "--output")
    a = ap.parse_args()
    if len(a.inputs) > 1:
        raise SystemExit("TODO: nhiều file chưa hỗ trợ (MVP chỉ 1 file)")
    v = Path(a.inputs[0]); work = Path("work")/v.stem; work.mkdir(parents=True, exist_ok=True)
    wav = work/"audio.wav"
    if not wav.exists(): audio.extract_audio(v, wav)
    hits = audio.detect_hits(wav)
    rallies = audio.group_rallies(hits, total=probe_duration(v))
    (work/"rallies.json").write_text(json.dumps(rallies, indent=1))
    with open(work/"rallies.csv","w",newline="") as f:
        w = csv.writer(f); w.writerow(["start","end","duration","hits"])
        for r in rallies: w.writerow([f"{r['start']:.2f}",f"{r['end']:.2f}",f"{r['end']-r['start']:.2f}",r["hits"]])
    kept = sum(r["end"]-r["start"] for r in rallies)
    print(f"{len(hits)} onset -> {len(rallies)} pha, giữ {kept:.1f}s / {probe_duration(v):.1f}s")
    out = a.output or f"out/{v.stem}_edited.mp4"
    render.render_cut(v, rallies, out); print("->", out)

if __name__ == "__main__": main()
