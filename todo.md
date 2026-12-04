# todo

Bước 2 (MVP audio -> cắt -> render) kiểm chứng: 10/10 pha khớp đếm tay trên clip 3:30. NVENC chạy được. Chỉ hỗ trợ 1 file đầu vào.
Bước 3 đang dở: autoedit/court.py (homography + vẽ mô hình sân để tự kiểm); CHƯA có calib.json hợp lệ vì 4 góc sân gần camera ước lượng bằng mắt chưa khớp vạch (fisheye). Chưa cài torch (cần cho TrackNetV3/YOLO).

RESUME HERE: người dùng chạy `python -m autoedit.calib_tool samples/sample.mp4`, click 4 góc, lưu work/sample/calib.json; rồi cài torch + TrackNetV3.
