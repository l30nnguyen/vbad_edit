"""Tự khớp mô hình sân (homography + méo fisheye 1 tham số) vào vạch trắng nhìn thấy.
Điểm ngoài khung hình bị bỏ qua nên góc sân khuất không sao."""
import json, numpy as np, cv2
from scipy.optimize import least_squares
from . import court

def white_mask(img):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY); hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    th = cv2.morphologyEx(g, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(25,25)))
    m = ((th > 35) & (hsv[...,1] < 90)).astype(np.uint8)*255
    m[:int(img.shape[0]*0.3)] = 0
    return m

def project(params, world, size):
    """world (N,2) mét -> pixel. params = 8 phần tử H (h33=1) + k."""
    H = np.append(params[:8], 1.0).reshape(3,3); k = params[8]
    k2 = params[9] if len(params) > 9 else 0.0
    f = size[0]/2
    c = np.array(size, float)/2 + (np.array(params[10:12])*f if len(params) > 11 else 0.0)   # tâm quang học lệch
    p = np.c_[world, np.ones(len(world))] @ H.T; p = p[:,:2]/p[:,2:3]
    d = p - c; r2 = (d**2).sum(1, keepdims=True)/f**2
    return c + d/(1 + k*r2 + k2*r2**2)

def sample_lines(n=160):
    pts = []
    for a,b in court.court_lines():
        t = np.linspace(0,1,n)[:,None]; pts.append(np.array(a)*(1-t)+np.array(b)*t)
    return np.vstack(pts)

def fit(img, init_pts, k0=0.0, verbose=True):
    h, w = img.shape[:2]; size = (w, h)
    m = white_mask(img)
    dt = cv2.distanceTransform(255 - m, cv2.DIST_L2, 5)
    world = sample_lines()
    H0 = court.homography(init_pts)                    # ảnh->sân
    Hi = np.linalg.inv(H0); Hi /= Hi[2,2]
    x0 = np.append(Hi.ravel()[:8], k0)
    def res(x, clip):
        p = project(x, world, size)
        ins = (p[:,0]>=0)&(p[:,0]<w-1)&(p[:,1]>=0)&(p[:,1]<h-1)&(p[:,1] > h*0.31)
        r = np.zeros(len(p))
        if ins.sum() < 200: return r + clip
        q = np.clip(p[ins],0,[w-1,h-1]).astype(np.float32)
        d = cv2.remap(dt, q[:,0:1].reshape(-1,1), q[:,1:2].reshape(-1,1), cv2.INTER_LINEAR).ravel()
        r[ins] = np.minimum(d, clip)
        r[~ins] = 0
        # phạt nhẹ nếu quá ít điểm trong khung (tránh thu nhỏ mô hình)
        return r
    x = x0
    for clip in (80, 40, 20, 10):
        scale = np.maximum(np.abs(x), 1e-3); scale[8] = 1.0
        sol = least_squares(lambda z: res(x*0+z, clip), x, x_scale=scale, loss="soft_l1", f_scale=clip/4, max_nfev=150)
        x = sol.x
        if verbose: print(f"clip={clip}: cost={sol.cost:.1f}, k={x[8]:.3f}")
    return x, m

def render(img, x, color=(0,0,255)):
    out = img.copy(); size = (img.shape[1], img.shape[0])
    for a,b in court.court_lines():
        t = np.linspace(0,1,60)[:,None]; wp = np.array(a)*(1-t)+np.array(b)*t
        q = project(x, wp, size).astype(np.int32)
        cv2.polylines(out,[q],False,color,3)
    return out


# ---- khớp theo mốc người dùng click + vạch trắng, cả 2 nửa sân ----
def all_lines():
    W, L, S = court.W, court.L, court.SINGLES
    ln = []
    for y in (0, 1.98, L-0.76, L, -1.98, -(L-0.76), -L): ln.append(((0,y),(W,y)))
    for x in (0, S, W-S, W): ln.append(((x,-L),(x,L)))
    ln += [((W/2, 1.98),(W/2, L)), ((W/2,-1.98),(W/2,-L))]
    return ln

def sample_all(n=200):
    pts = []
    for a, b in all_lines():
        t = np.linspace(0,1,n)[:,None]; pts.append(np.array(a,float)*(1-t)+np.array(b,float)*t)
    return np.vstack(pts)

def fit_landmarks(img, img_pts, world_pts, scale=0.5, w_land=1.0, verbose=True):
    """img: ảnh gốc (BGR). img_pts: mốc click (px ảnh gốc). Trả về params (H sân->ảnh @scale + k1), scale."""
    small = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    h, w = small.shape[:2]; size = (w, h)
    m = white_mask(small); dt = cv2.distanceTransform(255 - m, cv2.DIST_L2, 5)
    ip = np.float32(img_pts)*scale; wp = np.float32(world_pts)
    H0 = cv2.findHomography(wp, ip, 0)[0]; H0 /= H0[2,2]
    x0 = np.append(H0.ravel()[:8], 0.0)
    world = sample_all()
    def res(x, clip, wl):
        p = project(x, world, size)
        ins = (p[:,0]>=0)&(p[:,0]<w-1)&(p[:,1]>=0)&(p[:,1]<h-1)
        r = np.zeros(len(p))
        if ins.sum() > 100:
            q = p[ins].astype(np.float32)
            d = cv2.remap(dt, q[:,0].reshape(-1,1), q[:,1].reshape(-1,1), cv2.INTER_LINEAR).ravel()
            r[ins] = np.minimum(d, clip)
        lm = (project(x, wp, size) - ip).ravel() * wl
        return np.r_[r, lm]
    x = x0.copy()
    for clip, wl, free_k in ((60, 3.0, False), (40, 2.0, True), (20, 1.0, True), (10, 1.0, True)):
        def f(z):
            xx = x.copy(); xx[:8] = z[:8]
            xx[8] = z[8] if free_k else 0.0
            return res(xx, clip, wl)
        sc = np.maximum(np.abs(x), 1e-3); sc[8] = 0.5
        sol = least_squares(f, x, x_scale=sc, loss="soft_l1", f_scale=clip/4, max_nfev=200)
        x = sol.x.copy()
        if not free_k: x[8] = 0.0
        err = np.sqrt(((project(x, wp, size) - ip)**2).sum(1)).mean()/scale
        if verbose: print(f"clip={clip}: cost={sol.cost:.0f}, k={x[8]:.3f}, sai số mốc TB={err:.1f}px (ảnh gốc)")
    return x, scale

def render_all(img, x, scale, color=(0,0,255), th=3):
    out = img.copy(); small = (int(img.shape[1]*scale), int(img.shape[0]*scale))
    for a, b in all_lines():
        t = np.linspace(0,1,120)[:,None]; wp = np.array(a,float)*(1-t)+np.array(b,float)*t
        q = (project(x, wp, small) / scale).astype(np.int32); cv2.polylines(out, [q], False, color, th)
    return out


def line_error(img, x, scale):
    """Khoảng cách (px ảnh gốc) từ các điểm mô hình trong khung hình tới vạch trắng gần nhất: (trung bình, trung vị)."""
    small = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA); h, w = small.shape[:2]
    dt = cv2.distanceTransform(255 - white_mask(small), cv2.DIST_L2, 5)
    p = project(x, sample_all(), (w, h)); ins = (p[:,0]>=0)&(p[:,0]<w-1)&(p[:,1]>=0)&(p[:,1]<h-1)
    q = p[ins].astype(np.float32); d = cv2.remap(dt, q[:,0].reshape(-1,1), q[:,1].reshape(-1,1), cv2.INTER_LINEAR).ravel() / scale
    d = np.minimum(d, 60/scale)
    return float(d.mean()), float(np.median(d)), int(ins.sum())

def refine(img, x, img_pts, world_pts, scale=0.75, verbose=True):
    """Tinh chỉnh tiếp với k2 + tâm quang học, ở độ phân giải cao hơn; chamfer là chính, mốc click chỉ neo nhẹ."""
    small = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA); h, w = small.shape[:2]; size = (w, h)
    dt = cv2.distanceTransform(255 - white_mask(small), cv2.DIST_L2, 5)
    ip = np.float32(img_pts)*scale; wp = np.float32(world_pts); world = sample_all()
    r = 0.75/0.5                                           # x hiện ở scale 0.5 -> đổi H sang scale mới
    x = np.array(x, float); H = np.append(x[:8],1).reshape(3,3); S = np.diag([r, r, 1.0]); H = S @ H; H /= H[2,2]
    x0 = np.r_[H.ravel()[:8], x[8], 0.0, 0.0, 0.0]
    def res(z, clip, wl):
        p = project(z, world, size); ins = (p[:,0]>=0)&(p[:,0]<w-1)&(p[:,1]>=0)&(p[:,1]<h-1)
        rr = np.zeros(len(p))
        if ins.sum() > 100:
            q = p[ins].astype(np.float32); rr[ins] = np.minimum(cv2.remap(dt, q[:,0].reshape(-1,1), q[:,1].reshape(-1,1), cv2.INTER_LINEAR).ravel(), clip)
        return np.r_[rr, (project(z, wp, size) - ip).ravel() * wl]
    z = x0
    for clip, wl in ((30, 0.5), (15, 0.3), (8, 0.2)):
        sc = np.maximum(np.abs(z), 1e-3); sc[8:] = 0.3
        sol = least_squares(lambda q: res(q, clip, wl), z, x_scale=sc, loss="soft_l1", f_scale=clip/4, max_nfev=300); z = sol.x
        if verbose: print(f"  refine clip={clip}: cost={sol.cost:.0f} k1={z[8]:.3f} k2={z[9]:.3f} tâm=({z[10]:.3f},{z[11]:.3f})")
    return z, scale


def save_fit(path, z, scale, frame_size, extra=None):
    json.dump({"model": "H(sân->ảnh)+méo chia (k1,k2)+lệch tâm; toạ độ ảnh ở thang `scale` so với khung gốc",
               "params": [float(v) for v in z], "scale": scale, "frame_size": list(frame_size), **(extra or {})}, open(path, "w"), indent=1)

class CourtMap:
    """Đổi điểm ảnh (px khung gốc) -> toạ độ sân (mét, X ngang, Y từ lưới, + = nửa gần camera) và ngược lại."""
    def __init__(self, path):
        d = json.load(open(path)); self.z = np.array(d["params"], float); self.scale = d["scale"]; self.fs = tuple(d["frame_size"])
        self.size = (self.fs[0]*self.scale, self.fs[1]*self.scale)
    def to_image(self, world):
        return project(self.z, np.asarray(world, float).reshape(-1,2), self.size) / self.scale
    def to_court(self, px):
        px = np.asarray(px, float).reshape(-1,2) * self.scale; z = self.z; f = self.size[0]/2
        c = np.array(self.size, float)/2 + z[10:12]*f
        d = px - c; u = d.copy()                                 # giải ngược méo: d = u / (1 + k1 r² + k2 r⁴)
        for _ in range(30):
            r2 = (u**2).sum(1, keepdims=True)/f**2; u = d * (1 + z[8]*r2 + z[9]*r2**2)
        p = c + u; H = np.append(z[:8], 1.0).reshape(3,3); q = np.c_[p, np.ones(len(p))] @ np.linalg.inv(H).T
        return q[:,:2]/q[:,2:3]
