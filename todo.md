# todo

Bước 2 (MVP audio -> cắt -> render) chạy được trên samples/sample.mp4: 10 pha, giữ 72.5s/210s. Chưa đối chiếu với đếm tay.
NVENC đã chạy lại bình thường (kiểm tra 2026-12-04); render tự fallback libx264 nếu lỗi. Chỉ hỗ trợ 1 file đầu vào.

RESUME HERE: người dùng xem out/sample_edited.mp4, đếm pha thật để so với 10 pha; sau đó bước 3 (hiệu chỉnh sân + TrackNetV3) vì audio lẫn tiếng sân bên (163 onset/210s).
