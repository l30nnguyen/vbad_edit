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


# ---- hiệu chỉnh bằng mốc bất kỳ (>=4 giao điểm vạch nhìn thấy, không cần thấy góc sân) ----
XS = {"biên-trái(đôi)": 0.0, "biên-trái(đơn)": SINGLES, "giữa": W/2, "biên-phải(đơn)": W-SINGLES, "biên-phải(đôi)": W}
YS = {"lưới": 0.0, "giao ngắn gần": 1.98, "giao dài gần": L-0.76, "cuối gần": L,
      "giao ngắn xa": -1.98, "giao dài xa": -(L-0.76), "cuối xa": -L}
def landmark_list():
    """[(tên, X, Y)] X ngang 0..6.10 (trái->phải nhìn từ camera), Y từ lưới: + = nửa gần camera, - = nửa xa."""
    out = []
    for yn, y in YS.items():
        for xn, x in XS.items():
            if xn == "giữa" and yn in ("lưới", "giao dài gần", "giao dài xa", "cuối gần", "cuối xa") and yn != "lưới": pass
            out.append((f"{yn} × {xn}", x, y))
    return out
def homography_from_landmarks(img_pts, world_pts):
    H, _ = cv2.findHomography(np.float32(img_pts), np.float32(world_pts), 0)
    return H
def save_landmarks(path, img_pts, world_pts, size, names=None):
    H = homography_from_landmarks(img_pts, world_pts)
    pw = to_court(H, img_pts); err = float(np.sqrt(((pw - np.float32(world_pts))**2).sum(1)).mean())
    json.dump({"frame_size": size, "court_m": [W, L], "H_image_to_court": H.tolist(),
               "correspondences": [[list(map(float,a)), list(map(float,b))] for a, b in zip(img_pts, world_pts)],
               "names": names, "mean_error_m": err,
               "note": "Y>0 nửa gần camera, Y<0 nửa xa; fisheye chưa hiệu chỉnh"}, open(path, "w"), indent=1)
    return err
