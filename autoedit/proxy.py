"""Tạo video proxy nhẹ (360p, 30fps) cho từng file để xem/đánh dấu trong trình duyệt. NVDEC + scale_cuda + NVENC (fallback CPU)."""
import subprocess, sys, time
from pathlib import Path
from . import timeline, render


def make_proxy(src, dst, height=360, fps=30):
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        return dst
    tmp = dst.with_name(dst.stem + ".tmp.mp4")
    nv = render._nvenc_ok()
    cu = nv and render._cuda_decode_ok()
    cmd = ["ffmpeg", "-v", "error", "-y"] + (["-hwaccel", "cuda", "-hwaccel_output_format", "cuda"] if cu else []) + ["-i", str(src)]
    cmd += ["-vf", f"scale_cuda=-2:{height}" if cu else f"scale=-2:{height}", "-r", str(fps)]
    cmd += (["-c:v", "h264_nvenc", "-preset", "p4", "-cq", "31", "-g", "60"] if nv
            else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "30", "-g", "60"])
    cmd += ["-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart", "-f", "mp4", str(tmp)]
    subprocess.run(cmd, check=True)
    tmp.rename(dst)
    return dst


if __name__ == "__main__":
    out = Path(sys.argv[1])
    files = timeline.expand(sys.argv[2:] or ["/media/leon/UDISK/DCIM/100MEDIA"])
    for i, f in enumerate(files):
        t0 = time.time()
        make_proxy(f, out / f"{i:02d}_{f.stem}.mp4")
        print(f"[proxy] {f.name} xong sau {time.time()-t0:.0f}s", flush=True)
