"""Timeline chung cho nhiều file mp4 (action camera tự cắt file). Thời gian toàn cục = cộng dồn thời lượng các file."""
import glob, subprocess
from pathlib import Path

def expand(inputs):
    files = []
    for i in inputs:
        p = Path(i)
        if p.is_dir(): files += sorted(p.glob("*.mp4")) + sorted(p.glob("*.MP4"))
        elif any(c in i for c in "*?["): files += [Path(x) for x in sorted(glob.glob(i))]
        else: files.append(p)
    files = [f for f in files if not f.name.startswith(".")]        # bỏ file ẩn/AppleDouble (._REC-*.mp4) không phải video
    files = sorted(set(files), key=lambda f: f.name)       # tên file action cam tăng theo thời gian quay
    if not files: raise SystemExit("Không tìm thấy file mp4 nào")
    return files

def duration(f):
    return float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",str(f)]).decode())

class Timeline:
    def __init__(self, files):
        self.files, self.durs, self.offs = list(files), [], []
        t = 0.0
        for f in self.files:
            d = duration(f); self.offs.append(t); self.durs.append(d); t += d
        self.total = t
    def pieces(self, start, end):
        """Đoạn toàn cục [start,end] -> list (file, t0, t1) theo thời gian trong từng file (cắt ở ranh giới file)."""
        out = []
        for f, o, d in zip(self.files, self.offs, self.durs):
            a, b = max(start, o), min(end, o + d)
            if b - a > 0.05: out.append((f, a - o, b - o))
        return out
