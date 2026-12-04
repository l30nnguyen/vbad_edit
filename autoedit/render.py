import subprocess, tempfile, os
from pathlib import Path

def pick_encoder():
    r = subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=s=256x256:d=0.1",
                        "-c:v","h264_nvenc","-f","null","-"],capture_output=True)
    if r.returncode == 0:
        return ["-c:v","h264_nvenc","-preset","p5","-cq","21"]
    print("[warn] h264_nvenc không dùng được, chuyển sang libx264")
    return ["-c:v","libx264","-preset","veryfast","-crf","21"]

def render_cut(tl, rallies, out):
    """Cắt các pha cầu từ file gốc rồi nối lại (h264_nvenc, giữ audio)."""
    out = Path(out); out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        enc = pick_encoder(); lst = []
        pcs = [pc for r in rallies for pc in tl.pieces(r["start"], r["end"])]
        for i, (vf, t0, t1) in enumerate(pcs):
            p = os.path.join(td, f"s{i:04d}.mp4")
            subprocess.run(["ffmpeg","-v","error","-y","-ss",f"{t0:.3f}","-to",f"{t1:.3f}",
                            "-i",str(vf),*enc,
                            "-c:a","aac","-b:a","160k",p],check=True)
            lst.append(f"file '{p}'")
        lf = os.path.join(td, "list.txt"); open(lf,"w").write("\n".join(lst))
        subprocess.run(["ffmpeg","-v","error","-y","-f","concat","-safe","0","-i",lf,"-c","copy",str(out)],check=True)
