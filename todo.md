# todo

Bước 2 (audio -> cắt -> render) kiểm chứng: 10/10 pha khớp đếm tay trên clip 3:30. NVENC chạy được. Nhiều file đầu vào ĐÃ HỖ TRỢ (autoedit/timeline.py: file/thư mục/glob, timeline chung; thử cắt sample thành 3 file bằng segment muxer -> 10/10 pha khớp bản 1 file, lệch <=0.03s trừ 1 điểm 0.36s, pha vắt ranh giới file vẫn liền).
Calibration sân: work/sample/calib.json (H ảnh->sân, từ click người dùng + vạch giao cầu dài); khớp vạch biên/giữa/giao cầu; fisheye chưa hiệu chỉnh, sai số vài chục px ở rìa.
Môi trường: GPU là GTX 1060 6GB (CC 6.1) -> phải dùng torch 2.7.1+cu126 (bản mới nhất không có kernel cho CC<7.5). RAM 23GB.
TrackNetV3 (third_party/, ckpts đã tải) THỬ VÀ BỎ: trên clip này bám vào giá đựng cầu/khán giả/chân người (5/6 frame kiểm tra sai), 98% "thấy cầu" là do InpaintNet điền; tốc độ ~8 fps (cả clip 3:30 ~27 phút). predict.py gốc đọc cả video vào RAM -> OOM (làm chết phiên Claude Code 2 lần); nếu chạy lại phải thu nhỏ video, --batch_size 4 và systemd-run -p MemoryMax=8G.

Bộ lọc chuyển động trong vùng sân (autoedit/motion.py) ĐÃ ĐO VÀ KHÔNG DÙNG: motion TB trong pha 2.10 vs ngoài pha 2.28 (không phân biệt được; người đi lại/ra vào liên tục). Giữ file làm tham khảo, KHÔNG nối vào pipeline.

Clip UDISK (/media/leon/UDISK/DCIM/100MEDIA, 5 file 4K60 x ~21 phút, tổng 6277s): phát hiện (--no-render, ~4.5 phút, chủ yếu đọc USB) -> 104 pha, giữ 18.3 phút; 17 pha trong 10 phút đầu (work/REC-0001-A+4/rallies.csv). CHƯA đối chiếu số đếm tay; hits/pha median 5 hơi thấp, nghi bỏ sót tiếng đánh. Điểm bắt đầu pha: pre=3s/post=1.5s (người dùng nói start = lúc người chơi đứng sẵn giao cầu; cắt ở điểm giữa nếu 2 pha sát nhau, không gộp).


[2026-12-07] Lỗi người dùng báo: pha bị cắt giữa chừng (cầu chưa chạm đất). Tìm ra: (1) librosa onset_detect chuẩn hóa theo MAX toàn tín hiệu -> bất ổn trên video dài (tín hiệu lệch 0.17s => 1020 vs 1595 onset); đã thay bằng chuẩn hóa theo phân vị 99.9 (audio.detect_hits). (2) đệm cuối 1.5s ngắn -> post=3.0, max_gap 3.5. Có thêm hysteresis 2 ngưỡng (weak/strong) trong group_rallies nhưng mặc định strong=weak=0.7 (tức tắt) vì thử mù không hội tụ.
KHÔNG CÓ ground truth => không tối ưu mù thêm. Độ nhạy phụ thuộc camera/clip: sample YouTube cần delta ~0.4 (10 pha), clip UDISK delta 0.7 tái tạo bản cũ (85 pha, 18% giữ). delta 0.4 trên UDISK giữ 73% (nhiễu liên tục thành pha dài). Otsu trên độ lớn cú: cùng ngưỡng 0.73 cho 2 clip nhưng sample còn 6 pha -> bỏ.
Bản xem thử: out/udisk_first10min_v2.mp4 (16 pha, 285s).

RESUME HERE: xin người dùng mốc thời gian (trong out/udisk_first10min_v2.mp4 hoặc video gốc) của các pha vẫn bị cắt giữa chừng / thừa / thiếu; dùng đó làm ground truth để chỉnh (có thể đổi hướng: bộ phân loại tiếng đánh, hoặc dùng hình ảnh).
