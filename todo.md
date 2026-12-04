# todo

Bước 2 (audio -> cắt -> render) kiểm chứng: 10/10 pha khớp đếm tay trên clip 3:30. NVENC chạy được. Chỉ hỗ trợ 1 file đầu vào.
Calibration sân: work/sample/calib.json (H ảnh->sân, từ click người dùng + vạch giao cầu dài); khớp vạch biên/giữa/giao cầu; fisheye chưa hiệu chỉnh, sai số vài chục px ở rìa.
Môi trường: GPU là GTX 1060 6GB (CC 6.1) -> phải dùng torch 2.7.1+cu126 (bản mới nhất không có kernel cho CC<7.5). RAM 23GB.
TrackNetV3 (third_party/, ckpts đã tải) THỬ VÀ BỎ: trên clip này bám vào giá đựng cầu/khán giả/chân người (5/6 frame kiểm tra sai), 98% "thấy cầu" là do InpaintNet điền; tốc độ ~8 fps (cả clip 3:30 ~27 phút). predict.py gốc đọc cả video vào RAM -> OOM (làm chết phiên Claude Code 2 lần); nếu chạy lại phải thu nhỏ video, --batch_size 4 và systemd-run -p MemoryMax=8G.

RESUME HERE: lọc pha cầu = tiếng đánh (audio) AND chuyển động người trong vùng sân gần camera (polygon từ calib.json, lề ~1m); đo trên clip, so với 10 pha đã đúng.
