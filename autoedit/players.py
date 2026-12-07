"""Đếm/định vị người chơi trong sân bằng YOLO + calib (CourtMap)."""
import subprocess, numpy as np, cv2
from . import court_fit

_model = None
def model(name="yolo11m.pt"):
    global _model
    if _model is None:
        from ultralytics import YOLO
        _model = YOLO(name)
    return _model

def grab_frame(tl, t, width=1920):
    """Lấy 1 frame tại thời gian toàn cục t (giây) từ timeline; trả về ảnh BGR rộng `width`, và hệ số phóng so với khung gốc."""
    for f, o, d in zip(tl.files, tl.offs, tl.durs):
        if o <= t < o + d or f is tl.files[-1]:
            lt = max(0.0, min(t - o, d - 0.05)); break
    p = subprocess.run(["ffmpeg","-v","error","-ss",f"{lt:.3f}","-i",str(f),"-frames:v","1","-vf",f"scale={width}:-2",
                        "-f","image2pipe","-vcodec","png","-"], capture_output=True)
    img = cv2.imdecode(np.frombuffer(p.stdout, np.uint8), cv2.IMREAD_COLOR)
    return img

def detect_people(img, conf=0.3, imgsz=1280):
    r = model().predict(img, classes=[0], conf=conf, imgsz=imgsz, verbose=False, device=0)[0]
    return [(float((b[0]+b[2])/2), float(b[3]), float(b[1]), float(b[2]-b[0]), float(c)) for b, c in zip(r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy())]   # (cx, foot_y, top_y, w, conf)

def people_on_court(cm, img_w_scale, dets, xr=(-0.6, 6.7), yr=(-7.4, 7.4)):
    """Chuyển điểm chân sang toạ độ sân; trả về list (X, Y) của người nằm trong sân (+lề)."""
    if not dets: return []
    px = np.array([[d[0]*img_w_scale, d[1]*img_w_scale] for d in dets]); xy = cm.to_court(px)
    return [(float(x), float(y)) for x, y in xy if xr[0] <= x <= xr[1] and yr[0] <= y <= yr[1]]


def grab_frames(tl, t0, t1, step=1.5, width=1920, max_n=10):
    """Giải mã MỘT lượt từ t0 đến t1 (trong 1 file) và lấy mỗi `step` giây 1 frame. Trả về (list thời gian, list ảnh BGR)."""
    for f, o, d in zip(tl.files, tl.offs, tl.durs):
        if o <= t0 < o + d or f is tl.files[-1]: break
    a = max(0.0, t0 - o); b = min(t1 - o, d - 0.05); n = int(max(0, b - a) // step) + 1; n = min(n, max_n)
    h = int(round(width * 9 / 16 / 2) * 2)
    p = subprocess.Popen(["ffmpeg","-v","error","-ss",f"{a:.3f}","-t",f"{b-a+0.1:.3f}","-i",str(f),"-vf",f"fps=1/{step},scale={width}:{h}",
                          "-frames:v",str(n),"-f","rawvideo","-pix_fmt","bgr24","-"], stdout=subprocess.PIPE)
    ims, sz = [], width*h*3
    while len(ims) < n:
        buf = p.stdout.read(sz)
        if len(buf) < sz: break
        ims.append(np.frombuffer(buf, np.uint8).reshape(h, width, 3).copy())
    p.stdout.close(); p.wait()
    return [t0 + i*step for i in range(len(ims))], ims

def rally_stats(tl, cm, first, last, step=1.5, k=2.0, max_n=10):
    """Số người trong sân (trung vị) và thống kê tốc độ di chuyển (m/s) của người chơi trong 1 pha."""
    ts, ims = grab_frames(tl, first, last, step=step, max_n=max_n)
    P = []
    for im in ims:
        P.append(np.array(people_on_court(cm, k, detect_people(im))).reshape(-1, 2))
    counts = [len(p) for p in P]; sp = []
    for a, b in zip(P[:-1], P[1:]):
        if len(a) == 0 or len(b) == 0: continue
        used = set()
        for p in a:
            dd = np.linalg.norm(b - p, axis=1); j = int(dd.argmin())
            if j not in used and dd[j] < 4.0: used.add(j); sp.append(dd[j] / step)
    sp = np.array(sp)
    return {"counts": counts, "n_steps": int(len(sp)), "speed_mean": float(sp.mean()) if len(sp) else None,
            "speed_p90": float(np.percentile(sp, 90)) if len(sp) else None}
