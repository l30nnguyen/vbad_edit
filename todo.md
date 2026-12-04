# todo

Bước 2 (audio -> cắt -> render) kiểm chứng: 10/10 pha khớp đếm tay trên clip 3:30. NVENC chạy được. Nhiều file đầu vào ĐÃ HỖ TRỢ (autoedit/timeline.py: file/thư mục/glob, timeline chung; thử cắt sample thành 3 file bằng segment muxer -> 10/10 pha khớp bản 1 file, lệch <=0.03s trừ 1 điểm 0.36s, pha vắt ranh giới file vẫn liền).
Calibration sân: work/sample/calib.json (H ảnh->sân, từ click người dùng + vạch giao cầu dài); khớp vạch biên/giữa/giao cầu; fisheye chưa hiệu chỉnh, sai số vài chục px ở rìa.
Môi trường: GPU là GTX 1060 6GB (CC 6.1) -> phải dùng torch 2.7.1+cu126 (bản mới nhất không có kernel cho CC<7.5). RAM 23GB.
TrackNetV3 (third_party/, ckpts đã tải) THỬ VÀ BỎ: trên clip này bám vào giá đựng cầu/khán giả/chân người (5/6 frame kiểm tra sai), 98% "thấy cầu" là do InpaintNet điền; tốc độ ~8 fps (cả clip 3:30 ~27 phút). predict.py gốc đọc cả video vào RAM -> OOM (làm chết phiên Claude Code 2 lần); nếu chạy lại phải thu nhỏ video, --batch_size 4 và systemd-run -p MemoryMax=8G.

Bộ lọc chuyển động trong vùng sân (autoedit/motion.py) ĐÃ ĐO VÀ KHÔNG DÙNG: motion TB trong pha 2.10 vs ngoài pha 2.28 (không phân biệt được; người đi lại/ra vào liên tục). Giữ file làm tham khảo, KHÔNG nối vào pipeline.

RESUME HERE: chờ clip quay ngày 2026-12-05 (nghỉ dài + đổi người). Khi có: chạy pipeline, xin người dùng số pha đếm tay, rồi làm audio mạnh hơn (nhịp đánh đều 0.4-1.5s + dạng phổ tiếng cầu + ngưỡng theo nền). Song song có thể làm: nhiều file đầu vào (timeline chung) vì camera tự cắt file nhỏ.
