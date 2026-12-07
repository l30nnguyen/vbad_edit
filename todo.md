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


[2026-12-07] Phản hồi người dùng cho v2: tương đối chính xác; (a) giao hỏng bị cắt mất (pha 1-2 cú < min_hits) -> cần giữ vì là 1 điểm; (b) khởi động/dạo cầu 1v1 chưa loại (chủ yếu đánh ĐÔI; khi đánh đơn người dùng sẽ nói rõ) -> phân biệt bằng số người trong sân (>=3-4 = đôi) cần YOLO + calib; (c) thêm tỉ số: video này đánh 21 điểm (sample YouTube là giải đồng đội 11 điểm, KHÔNG phải sân/camera của người dùng) -> cần biết bên thắng mỗi pha.
Clip UDISK là địa điểm KHÁC sample (sân Quán Car/TC Badminton; camera gần lưới, hai góc đường cuối gần nằm NGOÀI khung) => calib sample không dùng được. Đã viết lại autoedit/calib_tool.py: click MỐC bất kỳ trên vạch (giao điểm vạch), chọn tên mốc, >=4 điểm, nửa xa cũng dùng được; autoedit/court.py có save_landmarks/landmark_list.
Ý định tính tỉ số: serve side = nửa sân có chuyển động mạnh nhất ngay TRƯỚC tiếng đánh đầu (server vung vợt, receiver đứng yên); winner(i)=serve side của pha i+1; kiểm chứng chéo bằng luật chẵn/lẻ (server đứng ô phải khi điểm đội giao chẵn) và việc tỉ số game chạm 21; game 21: hơn 2 điểm, trần 30 (CẦN XÁC NHẬN người dùng có hơn 2 điểm/trần 30 hay 'chạm 21' như 11 chạm trước đó).

Nhịp đánh (10 phút đầu UDISK): 0.55-1.0 cú/s, khoảng cách TB 1.3-1.7s, CV 0.25-0.8 -> KHÔNG tách được dạo cầu bằng nhịp audio (đồng thời có vẻ vẫn bỏ sót ~nửa số cú ở delta 0.7). Pha dài bất thường: 4:07.3 (34.6s,20 cú) và 8:57.0 (36.7s,21 cú) nghi dạo cầu -> hỏi người dùng để làm ground truth.


[2026-12-07] Calib UDISK xong: work/REC-0001-A/calib.json (10 mốc người dùng click, chỉ phủ vùng lưới->giao ngắn; mean 12cm với homography thuần) + khớp vạch tự động (autoedit/court_fit.py: fit_landmarks + refine, méo k1,k2 + lệch tâm) -> work/REC-0001-A/calib_fit.json. Sai số tới vạch trắng: trung vị 4.3px / TB 10.3px trên ảnh 4K (~1cm). Overlay: work/REC-0001-A/fit2_overlay.jpg. Dùng court_fit.CourtMap(calib_fit.json).to_court(px)/to_image(world) (khứ hồi đúng 1e-14). Còn lệch ~1 bề rộng vạch ở biên đơn phải. Khung 3840x2160, dùng frame t=60s.
Lưu ý: calib theo TỪNG LẦN QUAY; clip YouTube sample là sân khác.


[2026-12-07] calib_tool v3 (theo gợi ý người dùng: vẽ sơ đồ sân, chỉnh giao điểm): sơ đồ sân bên trái tô sáng điểm cần click, >=4 điểm -> tự dự đoán các giao điểm còn lại (vòng cam rỗng) để KÉO chỉnh; zoom (lăn chuột), kính lúp x6, 'Khớp vạch tự động' (1.3s, có méo ống kính), Lưu ghi calib.json + calib_fit.json; tự nạp calib cũ để chỉnh tiếp. Đã tự kiểm bằng Chrome headless (render, nạp calib cũ, API predict/fit) nhưng CHƯA thử thao tác chuột thật.


[2026-12-07] Calib UDISK được người dùng xác nhận '99% chính xác'; kiểm tra lại cả buổi (12 thời điểm phút 1-102): sai số trung vị tới vạch trắng 1-3px/4K => camera KHÔNG xê dịch.
Đếm người YOLO (autoedit/players.py; CLI --calib work/REC-0001-A/calib_fit.json; cache work/<tên>/players.json; ~6.7 phút cho 85 pha x 5 frame): 85 pha: 56 pha 4 người, 7 pha 5, 19 pha 2 người, 2 pha 3. 19 pha '1v1?' LIỀN NHAU ở phút 86:03-100:09 (frame xác nhận chỉ 1 người mỗi bên) -> bị loại khỏi render (--singles để giữ). 2 pha dài>30s (4:10, 8:59, 4 người) chỉ gắn nhãn, KHÔNG loại; pha 15 (8:57) có 1 quả cầu nằm trên sàn trong lúc 4 người đứng -> nghi dạo cầu 2v2 nhiều trái. Kết quả: 66 pha giữ, 929s/6277s.
Fix: timeline.expand bỏ file ẩn ._REC-*.mp4 (AppleDouble xuất hiện trong thư mục clip).
CHƯA làm: giao hỏng (pha 1-3 cú), tỉ số 21.


[2026-12-07] Người dùng xác nhận: pha 8:09-8:12 và 8:57-8:59 là DẠO CẦU (pha 13 có 3 người, pha 15 có 4 người + 1 quả cầu nằm sàn). Pha 4:10 (35s) không bị nhắc -> coi là pha thật (=> độ dài không dùng để loại).
Bộ lọc dạo cầu: tốc độ di chuyển người trong sân (autoedit/players.rally_stats: frame mỗi 1.5s, ghép gần nhất, m/s). Dạo cầu 13/15: TB 0.29/0.28 m/s, P90 0.47/0.46; pha thật 0.5-0.94 (P90>=1.1). Luật: >=5 frame & TB<0.45 & P90<0.9 -> 'dạo?' (loại); pha <~6s giữ (ít mẫu, không tin). Thêm --keep-warmup, --review-flagged.
Toàn clip UDISK (85 pha): 58 rally, 8 'dạo?' (8:12, 8:43, 8:58, 9:48, 12:14, 17:40, 18:11, 25:27; chỉ 2 cái đầu/3 xác nhận), 19 '1v1?' (86:03-100:09 liền nhau, khung hình xác nhận 1 người mỗi bên). Reel duyệt 8 pha 'dạo?': out/review_warmup_candidates.mp4 (143s, 720p, thứ tự #1..#8 như liệt kê).
CHƯA kiểm chứng: 6 pha 'dạo?' còn lại có đúng là dạo cầu không; đoạn 86-100 là 1v1 đơn hay dạo.


[2026-12-07] Người dùng xem reel: 4 pha đầu (8:12.5, 8:43.5, 8:58.9, 9:48.7) = DẠO CẦU; 4 pha sau (12:14.6, 17:40.4, 18:11.3, 25:27.3) = PHA THẬT (bị loại nhầm bởi luật cũ). Lưu nhãn: labels/udisk_session1.json.
Luật mới (hai tầng + gần nhau theo thời gian): 'mốc' dạo cầu = >=5 frame & TB<0.35 m/s & P90<0.55; 'có vẻ' (TB<0.45 & P90<0.9) chỉ bị loại nếu cách mốc/pha đã loại <=90s (--warm-near). Kết quả: đúng 4 pha dạo cầu, 8/8 nhãn khớp. Cảnh báo: chỉnh trên đúng 8 nhãn -> có thể khớp quá. Toàn clip: 62 rally giữ (842s/6277s), 4 dạo?, 19 1v1?.

RESUME HERE: người dùng duyệt bản cắt đầy đủ out/udisk_edited_1080p.mp4; rồi giao hỏng (giữ pha 1-3 cú khi có thế giao cầu 4 người) và tỉ số 21 (serve-side = nửa sân có người vung vợt ngay trước cú đầu; kiểm parity). Hỏi người dùng đoạn 86-100 phút là 1v1 đơn hay dạo.
