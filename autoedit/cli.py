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
    ap.add_argument("--review-flagged", action="store_true", help="chỉ render các pha bị gắn nhãn nghi (1v1?/dạo?) vào out/<tên>_flagged.mp4 để người dùng duyệt")
    ap.add_argument("--warm-near", type=float, default=90, help="giây: pha nghi dạo cầu chỉ bị loại nếu nằm gần pha dạo cầu chắc chắn")
    ap.add_argument("--keep-warmup", action="store_true", help="không loại pha nghi dạo cầu (di chuyển ít)")
    ap.add_argument("--matches", nargs="?", const="", help="render từng trận đã đánh dấu (mặc định work/<tên>/matches.json từ autoedit.match_tool), giữ nguyên liền mạch")
    a = ap.parse_args()
    files = timeline.expand(a.inputs); tl = timeline.Timeline(files)
    name = files[0].stem + (f"+{len(files)-1}" if len(files) > 1 else "")
    work = Path("work")/name; work.mkdir(parents=True, exist_ok=True)
    print(f"{len(files)} file, tổng {tl.total:.1f}s")
    if a.matches is not None:
        # chế độ theo trận do người dùng đánh dấu (autoedit.match_tool): giữ nguyên liền mạch từng trận, KHÔNG cắt từng pha
        mf = Path(a.matches) if a.matches else work/"matches.json"
        ms = [m for m in json.loads(mf.read_text())["matches"] if m.get("end") is not None]
        if not ms: raise SystemExit(f"{mf}: chưa có trận nào có đủ bắt đầu và kết thúc")
        for n, m in enumerate(ms, 1):
            out = Path(a.output).with_name(f"{Path(a.output).stem}_match{n:02d}.mp4") if a.output else Path(f"out/{name}_match{n:02d}.mp4")
            print(f"trận {n}: {m['start']/60:.1f}-{m['end']/60:.1f} phút ({(m['end']-m['start'])/60:.1f} phút) -> {out}")
            render.render_cut(tl, [{"start": m["start"], "end": m["end"]}], out, height=a.height)
        return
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
            if key not in cache or "speed_p90" not in cache[key]:
                cache[key] = players.rally_stats(tl, cm, r["first"], r["last"], k=k); cache_f.write_text(json.dumps(cache))
            s = cache[key]; r["players"] = float(np.median(s["counts"])) if s["counts"] else 0.0
            r["speed"] = s["speed_mean"]; r["speed_p90"] = s["speed_p90"]
            if not a.singles and r["players"] < a.min_players: r["kind"] = "1v1?"
            if r["last"] - r["first"] > 30: r["kind"] += " dài>30s"
            print(f"\r[players] {i+1}/{len(rallies)}", end="", flush=True)
        print()
        if not a.keep_warmup:
            # dạo cầu diễn ra thành từng đợt: 'mốc' = rất ít di chuyển; 'có vẻ' chỉ bị loại khi gần (<= warm_near giây) một mốc/đã loại
            def stat(r): return cache[f"{r['first']:.2f}-{r['last']:.2f}"]
            def ok(r): s = stat(r); return len(s["counts"]) >= 5 and s["n_steps"] >= 4 and s["speed_mean"] is not None and not r["kind"].startswith("1v1")
            strong = {i for i, r in enumerate(rallies) if ok(r) and stat(r)["speed_mean"] < 0.35 and stat(r)["speed_p90"] < 0.55}
            loose = {i for i, r in enumerate(rallies) if ok(r) and stat(r)["speed_mean"] < 0.45 and stat(r)["speed_p90"] < 0.9}
            warm = set(strong); changed = True
            while changed:
                changed = False
                for i in loose - warm:
                    if any(j in warm and (rallies[i]["first"] - rallies[j]["last"] <= a.warm_near and rallies[i]["first"] >= rallies[j]["last"]
                                          or rallies[j]["first"] - rallies[i]["last"] <= a.warm_near and rallies[j]["first"] >= rallies[i]["last"]) for j in range(len(rallies))):
                        warm.add(i); changed = True
            for i in warm: rallies[i]["kind"] = "dạo?" + rallies[i]["kind"][5:]
    (work/"rallies.json").write_text(json.dumps(rallies, indent=1))
    with open(work/"rallies.csv","w",newline="") as f:
        w = csv.writer(f); w.writerow(["start","end","duration","hits","players","speed_mps","kind"])
        for r in rallies: w.writerow([f"{r['start']:.2f}",f"{r['end']:.2f}",f"{r['end']-r['start']:.2f}",r["hits"],r.get("players",""),"" if r.get("speed") is None else f"{r['speed']:.2f}",r["kind"]])
    drop = ("1v1?", "dạo?")
    if a.review_flagged:
        fl = [r for r in rallies if r["kind"].startswith("dạo")]
        for n, r in enumerate(fl, 1): print(f"  #{n:2d} nguồn {int(r['first']//60)}:{r['first']%60:04.1f}  {r['kind']}")
        render.render_cut(tl, fl, a.output or f"out/{name}_flagged.mp4", height=a.height or 720); print("-> reel duyệt"); return
    dropped = [r for r in rallies if r["kind"].split(" ")[0] in drop]
    if dropped: print(f"loại {len(dropped)} pha nghi 1v1/dạo cầu (xem cột kind trong rallies.csv)")
    rallies = [r for r in rallies if r["kind"].split(" ")[0] not in drop]
    kept = sum(r["end"]-r["start"] for r in rallies)
    print(f"{len(hits)} cú mạnh/{len(weak)} cú yếu -> {len(rallies)} pha, giữ {kept:.1f}s / {tl.total:.1f}s")
    if a.no_render: return
    if a.range:
        lo, hi = map(float, a.range.split("-")); rallies = [r for r in rallies if r["end"] > lo and r["start"] < hi]
        print(f"--range {a.range}: {len(rallies)} pha")
    out = a.output or f"out/{name}_edited.mp4"
    render.render_cut(tl, rallies, out, height=a.height); print("->", out)

if __name__ == "__main__": main()
