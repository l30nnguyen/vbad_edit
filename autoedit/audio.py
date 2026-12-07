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

def detect_hits(wav, lo=2000, hi=8000, delta=0.3):
    y, sr = wav if isinstance(wav, tuple) else librosa.load(str(wav), sr=None)
    hop = 256
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=hop))
    f = librosa.fft_frequencies(sr=sr, n_fft=1024)
    band = S[(f > lo) & (f < hi)].sum(0)
    flux = np.maximum(0, np.diff(np.log1p(band), prepend=0))
    return librosa.onset.onset_detect(onset_envelope=flux, sr=sr, hop_length=hop,
                                      units="time", delta=delta, wait=3)

def group_rallies(hits, max_gap=2.5, min_hits=4, min_dur=2.0, pre=3.0, post=1.5, total=None):
    """Gom tiếng đánh thành pha. Mỗi pha giữ 'first'/'last' (tiếng đánh đầu/cuối) và start/end đã đệm.
    Hai pha sát nhau KHÔNG bị gộp: chỗ đệm chồng nhau thì cắt ở điểm giữa last(trước) và first(sau)."""
    groups, cur = [], []
    for t in hits:
        if cur and t - cur[-1] > max_gap:
            groups.append(cur); cur = []
        cur.append(float(t))
    if cur: groups.append(cur)
    out = [{"first": g[0], "last": g[-1], "hits": len(g)} for g in groups
           if len(g) >= min_hits and g[-1] - g[0] >= min_dur]
    for i, r in enumerate(out):
        s, e = r["first"] - pre, r["last"] + post
        if i > 0:
            s = max(s, (out[i-1]["last"] + r["first"]) / 2)
        if i + 1 < len(out):
            e = min(e, (r["last"] + out[i+1]["first"]) / 2)
        r["start"], r["end"] = max(0.0, s), min(e, total) if total else e
    return out
