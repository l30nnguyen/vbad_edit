import subprocess, tempfile, os, time
from pathlib import Path

def _nvenc_ok():
    r = subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=s=256x256:d=0.1","-c:v","h264_nvenc","-f","null","-"],capture_output=True)
    return r.returncode == 0

def _cuda_decode_ok():
    r = subprocess.run(["ffmpeg","-v","error","-hwaccel","cuda","-hwaccel_output_format","cuda","-f","lavfi","-i","color=s=256x256:d=0.1",
                        "-vf","hwupload_cuda,scale_cuda=128:128","-f","null","-"],capture_output=True)
    return r.returncode == 0

def render_cut(tl, rallies, out, height=None):
    """Cắt các pha cầu từ file gốc rồi nối lại. Ưu tiên GPU: NVDEC giải mã + scale_cuda + NVENC (đo: ~3.3x realtime
    trên GTX 1060 với 4K60->1080p; chạy song song nhiều đoạn KHÔNG nhanh hơn vì GPU là nút cổ chai). Fallback CPU/libx264."""
    out = Path(out); out.parent.mkdir(parents=True, exist_ok=True)
    nv = _nvenc_ok(); cu = nv and _cuda_decode_ok()
    print("[render]", "NVDEC+scale_cuda+NVENC" if cu else ("CPU decode + NVENC" if nv else "libx264 (không có NVENC)"))
    pcs = [pc for r in rallies for pc in tl.pieces(r["start"], r["end"])]
    total = sum(t1-t0 for _, t0, t1 in pcs); done = 0.0; t_start = time.time()
    with tempfile.TemporaryDirectory() as td:
        lst = []
        for i, (vf, t0, t1) in enumerate(pcs):
            p = os.path.join(td, f"s{i:04d}.mp4")
            cmd = ["ffmpeg","-v","error","-y"]
            if cu: cmd += ["-hwaccel","cuda","-hwaccel_output_format","cuda"]
            cmd += ["-ss",f"{t0:.3f}","-to",f"{t1:.3f}","-i",str(vf)]
            if height:
                cmd += ["-vf", f"scale_cuda=-2:{height}" if cu else f"scale=-2:{height}"]
            cmd += (["-c:v","h264_nvenc","-preset","p4","-cq","23","-maxrate","12M","-bufsize","24M"] if nv else ["-c:v","libx264","-preset","veryfast","-crf","21"])
            cmd += ["-c:a","aac","-b:a","160k",p]
            subprocess.run(cmd, check=True)
            lst.append(f"file '{p}'"); done += t1-t0
            el = time.time()-t_start; print(f"\r[render] {i+1}/{len(pcs)} đoạn, {done/total:4.0%}, còn ~{el/done*(total-done)/60:.1f} phút", end="", flush=True)
        print()
        lf = os.path.join(td, "list.txt"); open(lf,"w").write("\n".join(lst))
        subprocess.run(["ffmpeg","-v","error","-y","-f","concat","-safe","0","-i",lf,"-c","copy",str(out)],check=True)
