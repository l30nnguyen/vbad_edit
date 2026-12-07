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
