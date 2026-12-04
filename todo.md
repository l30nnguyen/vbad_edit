# todo

Bước 2 (MVP audio -> cắt -> render) kiểm chứng: 10/10 pha khớp đếm tay trên clip 3:30. NVENC chạy được. Chỉ hỗ trợ 1 file đầu vào.
Bước 3 đang dở: autoedit/court.py (homography + vẽ mô hình sân để tự kiểm); calib.json (người dùng click, work/sample/calib.json) + court_fit.py khớp thêm méo fisheye (work/sample/calib_fit.json): khớp vạch biên/giữa/giao cầu ngắn, đường cuối lệch ~15px. Chưa cài torch (cần cho TrackNetV3/YOLO).

RESUME HERE: cài torch + TrackNetV3, lọc cầu/người bằng vùng sân từ calib (cho phép ~1m lề).
