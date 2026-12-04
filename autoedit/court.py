"""Hiệu chỉnh sân: homography ảnh -> sân thật (mét). Gốc (0,0) = góc lưới-trái; x ngang 0..6.10, y từ lưới 0..6.70 (đường cuối gần camera)."""
import json, numpy as np, cv2
W, L = 6.10, 6.70
SINGLES = 0.46
def court_lines():
    s = SINGLES
    return [((0,0),(W,0)),((0,L),(W,L)),((0,0),(0,L)),((W,0),(W,L)),   # net, baseline, doubles sides
            ((s,0),(s,L)),((W-s,0),(W-s,L)),                           # singles sides
            ((0,1.98),(W,1.98)),((0,L-0.76),(W,L-0.76)),((W/2,1.98),(W/2,L))]
def homography(img_pts):
    """img_pts = [NL, NR, BR, BL] (px)."""
    world = np.float32([[0,0],[W,0],[W,L],[0,L]])
    return cv2.getPerspectiveTransform(np.float32(img_pts), world)
def to_court(H, pts):
    p = np.float32(pts).reshape(-1,1,2)
    return cv2.perspectiveTransform(p, H).reshape(-1,2)
def draw_model(img, H, color=(0,0,255)):
    Hi = np.linalg.inv(H)
    for a,b in court_lines():
        pts = np.float32([[a],[b]]); 
        seg = np.stack([np.linspace(a[i],b[i],40) for i in (0,1)],1).astype(np.float32).reshape(-1,1,2)
        q = cv2.perspectiveTransform(seg,Hi).reshape(-1,2).astype(np.int32)
        cv2.polylines(img,[q],False,color,2)
def order_corners(pts):
    """Sắp 4 điểm bất kể thứ tự click -> [NL, NR, BR, BL] (2 điểm y nhỏ = lưới, 2 điểm y lớn = đường cuối)."""
    p = sorted((tuple(map(float, q)) for q in pts), key=lambda q: q[1])
    NL, NR = sorted(p[:2]); BL, BR = sorted(p[2:])
    return [NL, NR, BR, BL]
def load(path):
    d = json.load(open(path)); return order_corners(d["image_points_NL_NR_BR_BL"]), d["frame_size"]
def save(path, img_pts, size):
    img_pts = order_corners(img_pts)
    json.dump({"image_points_NL_NR_BR_BL": np.asarray(img_pts).tolist(), "frame_size": size,
               "court_m": [W, L]}, open(path,"w"), indent=1)
