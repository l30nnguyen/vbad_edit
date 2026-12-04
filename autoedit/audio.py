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

def group_rallies(hits, max_gap=2.5, min_hits=4, min_dur=2.0, pad=1.0, total=None):
    rallies, cur = [], []
    for t in hits:
        if cur and t - cur[-1] > max_gap:
            rallies.append(cur); cur = []
        cur.append(float(t))
    if cur: rallies.append(cur)
    out = []
    for r in rallies:
        if len(r) >= min_hits and r[-1] - r[0] >= min_dur:
            s, e = max(0, r[0] - pad), r[-1] + pad
            if total: e = min(e, total)
            if out and s <= out[-1]["end"]:      # đệm chồng nhau thì gộp
                out[-1]["end"] = e; out[-1]["hits"] += len(r)
            else:
                out.append({"start": s, "end": e, "hits": len(r)})
    return out
