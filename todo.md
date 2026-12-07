# todo

Bước 2 (audio -> cắt -> render) kiểm chứng: 10/10 pha khớp đếm tay trên clip 3:30. NVENC chạy được. Nhiều file đầu vào ĐÃ HỖ TRỢ (autoedit/timeline.py: file/thư mục/glob, timeline chung; thử cắt sample thành 3 file bằng segment muxer -> 10/10 pha khớp bản 1 file, lệch <=0.03s trừ 1 điểm 0.36s, pha vắt ranh giới file vẫn liền).
Calibration sân: work/sample/calib.json (H ảnh->sân, từ click người dùng + vạch giao cầu dài); khớp vạch biên/giữa/giao cầu; fisheye chưa hiệu chỉnh, sai số vài chục px ở rìa.
Môi trường: GPU là GTX 1060 6GB (CC 6.1) -> phải dùng torch 2.7.1+cu126 (bản mới nhất không có kernel cho CC<7.5). RAM 23GB.
TrackNetV3 (third_party/, ckpts đã tải) THỬ VÀ BỎ: trên clip này bám vào giá đựng cầu/khán giả/chân người (5/6 frame kiểm tra sai), 98% "thấy cầu" là do InpaintNet điền; tốc độ ~8 fps (cả clip 3:30 ~27 phút). predict.py gốc đọc cả video vào RAM -> OOM (làm chết phiên Claude Code 2 lần); nếu chạy lại phải thu nhỏ video, --batch_size 4 và systemd-run -p MemoryMax=8G.

Bộ lọc chuyển động trong vùng sân (autoedit/motion.py) ĐÃ ĐO VÀ KHÔNG DÙNG: motion TB trong pha 2.10 vs ngoài pha 2.28 (không phân biệt được; người đi lại/ra vào liên tục). Giữ file làm tham khảo, KHÔNG nối vào pipeline.

Clip UDISK (/media/leon/UDISK/DCIM/100MEDIA, 5 file 4K60 x ~21 phút, tổng 6277s): phát hiện (--no-render, ~4.5 phút, chủ yếu đọc USB) -> 104 pha, giữ 18.3 phút; 17 pha trong 10 phút đầu (work/REC-0001-A+4/rallies.csv). CHƯA đối chiếu số đếm tay; hits/pha median 5 hơi thấp, nghi bỏ sót tiếng đánh. Điểm bắt đầu pha: pre=3s/post=1.5s (người dùng nói start = lúc người chơi đứng sẵn giao cầu; cắt ở điểm giữa nếu 2 pha sát nhau, không gộp).

RESUME HERE: xin người dùng số pha đếm tay trong 10 phút đầu (hoặc xem preview) để chấm điểm; nếu thiếu thì chỉnh delta/ngưỡng onset + dạng phổ.

Render: GPU NVDEC+scale_cuda+NVENC, 10 phút đầu clip UDISK (17 pha, 235s) @1080p60 mất 86s (~2.7x realtime gồm khởi động); song song KHÔNG nhanh hơn (GPU bão hoà). Đã thêm --height, --range; bản xem thử: out/udisk_first10min.mp4 (bản này encode chưa giới hạn bitrate = 505MB; code đã đặt maxrate 12M).
