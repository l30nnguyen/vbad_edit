"""Vị trí người chơi trong sân theo thời gian (YOLO + CourtMap) để tìm khoảnh khắc 'đứng im trước cú giao'.
python -m autoedit.stillness <thư mục/file> --calib work/REC-0001-A/calib_fit.json --start S --end E [--fps 3] -> work/<tên>/pos_<S>.json"""
import argparse, json, subprocess, time
from pathlib import Path
import numpy as np
from . import timeline, players, court_fit


def track_positions(tl, cm, t0, t1, fps=3, width=1920):
    k = cm.fs[0] / 1920
    for f, o, d in zip(tl.files, tl.offs, tl.durs):
        if o <= t0 < o + d:
            break
    assert t1 <= o + d + 0.01, "đoạn vắt qua 2 file, chia nhỏ ra"
    h = int(round(width * 9 / 16 / 2) * 2)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{t0 - o:.3f}", "-t", f"{t1 - t0:.3f}", "-i", str(f), "-vf",
                          f"fps={fps},scale={width}:{h}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    out, sz, n, t_start = [], width * h * 3, 0, time.time()
    while True:
        buf = p.stdout.read(sz)
        if len(buf) < sz:
            break
        im = np.frombuffer(buf, np.uint8).reshape(h, width, 3)
        pts = np.array(players.people_on_court(cm, k, players.detect_people(im))).reshape(-1, 2)
        out.append({"t": round(t0 + n / fps, 3), "p": np.round(pts, 3).tolist()})
        n += 1
        if n % 30 == 0:
            print(f"\r[pos] {n} frame, {n/(time.time()-t_start):.1f} fps", end="", flush=True)
    p.stdout.close()
    p.wait()
    print()
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("--calib", required=True)
    ap.add_argument("--start", type=float, required=True)
    ap.add_argument("--end", type=float, required=True)
    ap.add_argument("--fps", type=float, default=3)
    a = ap.parse_args()
    files = timeline.expand(a.inputs)
    tl = timeline.Timeline(files)
    name = files[0].stem + (f"+{len(files)-1}" if len(files) > 1 else "")
    res = track_positions(tl, court_fit.CourtMap(a.calib), a.start, a.end, fps=a.fps)
    dst = Path("work") / name / f"pos_{int(a.start)}.json"
    dst.write_text(json.dumps({"fps": a.fps, "frames": res}))
    print("->", dst, len(res), "frame")
