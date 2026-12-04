"""Tự khớp mô hình sân (homography + méo fisheye 1 tham số) vào vạch trắng nhìn thấy.
Điểm ngoài khung hình bị bỏ qua nên góc sân khuất không sao."""
import numpy as np, cv2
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
    p = np.c_[world, np.ones(len(world))] @ H.T; p = p[:,:2]/p[:,2:3]
    c = np.array(size, float)/2; f = size[0]/2
    d = p - c; r2 = (d**2).sum(1, keepdims=True)/f**2
    return c + d/(1 + k*r2)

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
