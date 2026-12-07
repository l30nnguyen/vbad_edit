"""Phát hiện tiếng đánh cầu và gom thành pha cầu (MVP, chỉ dùng audio)."""
import subprocess, numpy as np, librosa

def extract_audio(video, wav, sr=22050):
    subprocess.run(["ffmpeg","-v","error","-y","-i",str(video),"-vn","-ac","1","-ar",str(sr),str(wav)],check=True)

def timeline_audio(tl, workdir, sr=22050):
    """Trích audio từng file (cache) rồi nối thành 1 tín hiệu theo timeline. Trả về (y, sr)."""
    import soundfile as sf
    ys = []
    for i, f in enumerate(tl.files):
        w = workdir/f"audio_{i:03d}_{f.stem}.wav"
        if not w.exists(): extract_audio(f, w, sr)
        y, _ = sf.read(str(w), dtype="float32")
        n = int(round(tl.durs[i]*sr)); y = y[:n] if len(y) >= n else np.pad(y, (0, n-len(y)))   # khớp đúng thời lượng file
        ys.append(y)
    return np.concatenate(ys), sr

def detect_hits(wav, lo=2000, hi=8000, delta=0.4, ref_pct=99.9, return_height=False):
    """Phát hiện tiếng đánh. Ngưỡng = delta * (phân vị ref_pct của độ tăng năng lượng toàn tín hiệu).
    Không dùng giá trị lớn nhất như librosa mặc định: trên video dài, 1 tiếng động to làm lệch độ nhạy
    (đo: tín hiệu khác nhau 0.17s -> 1020 vs 1595 onset)."""
    y, sr = wav if isinstance(wav, tuple) else librosa.load(str(wav), sr=None)
    hop = 256
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=hop))
    f = librosa.fft_frequencies(sr=sr, n_fft=1024)
    band = S[(f > lo) & (f < hi)].sum(0)
    flux = np.maximum(0, np.diff(np.log1p(band), prepend=0))
    env = flux / max(np.percentile(flux, ref_pct), 1e-9)
    pk = librosa.util.peak_pick(env, pre_max=3, post_max=3, pre_avg=10, post_avg=10, delta=delta, wait=3)
    t = pk * hop / sr
    return (t, env[pk]) if return_height else t

def otsu_log(h, nbins=64):
    """Ngưỡng Otsu trên log(độ lớn) -> tách cụm tiếng đánh to (sân gần mic) khỏi cụm nhỏ (sân xa/nhiễu)."""
    x = np.log(np.asarray(h) + 1e-9); hist, edges = np.histogram(x, nbins); c = (edges[:-1] + edges[1:]) / 2
    w0 = np.cumsum(hist); w1 = w0[-1] - w0; m0 = np.cumsum(hist * c) / np.maximum(w0, 1)
    m1 = (np.sum(hist * c) - np.cumsum(hist * c)) / np.maximum(w1, 1)
    k = np.argmax(w0 * w1 * (m0 - m1) ** 2); return float(np.exp(c[k]))

def group_rallies(hits, weak=None, max_gap=3.5, min_hits=4, min_dur=2.0, pre=3.0, post=3.0,
                  weak_gap=2.5, extend_max=4.0, bridge_max=4.5, total=None):
    """Gom tiếng đánh thành pha, 2 ngưỡng (hysteresis).
    - LÕI: các cú đánh mạnh `hits` (>= min_hits, cách nhau <= max_gap).
    - `weak` (cú yếu hơn, ngưỡng thấp): chỉ dùng để (a) kéo dài đầu/cuối lõi tối đa `extend_max` giây qua chuỗi cú cách nhau <= weak_gap,
      (b) nối 2 lõi cách nhau <= bridge_max giây nếu cú yếu bắc cầu liên tục. Nhờ đó pha có cú nhẹ không bị cắt giữa chừng
      mà tiếng ồn cũng không kéo pha dài vô hạn.
    Mỗi pha giữ riêng ('first','last', 'hits' = số cú tính cả cú yếu trong pha); start/end là đoạn đã đệm pre/post,
    chỗ đệm chồng nhau thì cắt ở điểm giữa."""
    weak = np.array(sorted(weak if weak is not None else hits), float)
    groups, cur = [], []
    for t in hits:
        if cur and t - cur[-1] > max_gap:
            groups.append(cur); cur = []
        cur.append(float(t))
    if cur: groups.append(cur)
    cores = [[g[0], g[-1]] for g in groups if len(g) >= min_hits and g[-1] - g[0] >= min_dur]
    def bridged(a, b):          # cú yếu bắc cầu liên tục từ a đến b?
        if b - a > bridge_max: return False
        pts = np.r_[a, weak[(weak > a) & (weak < b)], b]
        return bool(np.all(np.diff(pts) <= weak_gap))
    merged = []
    for c in cores:
        if merged and bridged(merged[-1][1], c[0]): merged[-1][1] = c[1]
        else: merged.append(list(c))
    out = []
    for first, last in merged:
        a = first
        while True:                       # kéo dài về trước
            prev = weak[(weak < a) & (weak >= first - extend_max) & (weak >= a - weak_gap)]
            if len(prev) == 0: break
            a = float(prev.min())
        b = last
        while True:                       # kéo dài về sau
            nxt = weak[(weak > b) & (weak <= last + extend_max) & (weak <= b + weak_gap)]
            if len(nxt) == 0: break
            b = float(nxt.max())
        out.append({"first": a, "last": b, "hits": int(((weak >= a) & (weak <= b)).sum())})
    for i, r in enumerate(out):
        st, e = r["first"] - pre, r["last"] + post
        if i > 0: st = max(st, (out[i-1]["last"] + r["first"]) / 2)
        if i + 1 < len(out): e = min(e, (r["last"] + out[i+1]["first"]) / 2)
        r["start"], r["end"] = max(0.0, st), min(e, total) if total else e
    return out
