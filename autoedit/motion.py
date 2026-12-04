"""Mức chuyển động trong vùng sân (từ calib.json). Đọc video qua ffmpeg pipe ở độ phân giải thấp -> RAM cố định."""
import json, subprocess, numpy as np, cv2
from . import court

def court_roi_mask(calib_path, size, margin=1.0):
    """Mặt nạ vùng sân (cả 2 nửa + lề) trên ảnh `size`=(w,h), suy từ H ảnh->sân trong calib.json."""
    d = json.load(open(calib_path)); H = np.array(d["H_image_to_court"]); fw, fh = d["frame_size"]
    Hi = np.linalg.inv(H)
    W, L = court.W, court.L
    poly_w = np.float32([[-margin,-L-margin],[W+margin,-L-margin],[W+margin,L+margin],[-margin,L+margin]])
    poly = cv2.perspectiveTransform(poly_w.reshape(-1,1,2), Hi).reshape(-1,2)
    poly *= [size[0]/fw, size[1]/fh]
    m = np.zeros((size[1], size[0]), np.uint8); cv2.fillPoly(m, [poly.astype(np.int32)], 1)
    return m

def motion_series(video, calib_path, fps=10, size=(480,270)):
    """Trả về (t, motion): motion[i] = độ lệch tuyệt đối trung bình giữa 2 frame liên tiếp trong ROI."""
    mask = court_roi_mask(calib_path, size).astype(bool)
    cmd = ["ffmpeg","-v","error","-i",str(video),"-vf",f"fps={fps},scale={size[0]}:{size[1]}","-pix_fmt","gray","-f","rawvideo","-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE); n = size[0]*size[1]; prev = None; out = []
    while True:
        b = p.stdout.read(n)
        if len(b) < n: break
        f = cv2.GaussianBlur(np.frombuffer(b, np.uint8).reshape(size[1], size[0]), (5,5), 0).astype(np.int16)
        out.append(0.0 if prev is None else float(np.abs(f-prev)[mask].mean())); prev = f
    p.wait(); out = np.array(out)
    return np.arange(len(out))/fps, out
