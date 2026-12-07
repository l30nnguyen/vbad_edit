# badminton-autoedit — Bối cảnh & đặc tả

> Đọc hết file này trước khi làm bất cứ gì. Những chỗ ghi **[giả định]** là chưa được xác nhận:
> hãy kiểm tra trên video thật và hỏi người dùng nếu kết quả mâu thuẫn.

## 1. Chuyện gì đang xảy ra (bối cảnh)

Người dùng (Leon) chơi cầu lông nghiệp dư ở nhà thi đấu trong nhà, nơi có **nhiều sân đặt sát nhau**.
Anh ấy quay lại các trận của mình bằng **action camera** rồi xem lại / chia sẻ.

Vấn đề: file quay thô rất dài và nhàm. Một trận ~30-60 phút thì phần lớn thời gian **không có cầu đang bay**:
nhặt cầu, đi về vị trí, nói chuyện, uống nước, đổi sân, chỉnh camera...
Phần đáng xem chỉ là các **pha cầu** (rally).

Mục tiêu: một công cụ CLI chạy trên máy này (Linux + GPU NVIDIA RTX), đưa vào file mp4 thô,
nhận ra file mp4 đã edit, **không cần edit tay**.

### Video đầu vào trông như thế nào
- Camera gắn **nam châm**, đặt **cố định, trên cao**, nhìn xuống sân từ **phía sau một đầu sân**
  (thẳng trục sân hoặc hơi chéo). Camera không lia, không zoom trong suốt trận.
- Sân của người dùng chiếm phần lớn khung hình: nửa sân **gần** camera ở dưới, nửa **xa** ở trên, lưới ở giữa.
- **Sân mặc định = sân GẦN camera nhất, nằm giữa khung hình.** Nếu video nào dùng sân khác, người dùng sẽ ghi chú riêng.
- **Một sân chính, người chơi ra vào/đổi người liên tục** (không phải cùng 4 người cả buổi). Hệ quả: chuyển động trong sân KHÔNG đủ để kết luận có pha cầu (người đi vào/ra/đứng chờ cũng tạo chuyển động) → phải có tiếng đánh nối nhịp; A/B và minimap gán theo nửa sân, không theo ID người/track. Người dùng quay đoạn nghỉ dài vào hôm sau (2026-12-05) để thử.
- **Khởi động/dạo cầu** chủ yếu là 1 vs 1 (2 người trong sân) nhưng đôi khi **2 vs 2 với 2 quả cầu cùng lúc** → đếm người một mình KHÔNG đủ; cần thêm dấu hiệu (độ dài pha bất thường, không có thế giao cầu ở đầu pha, nhịp đánh). Chỗ không chắc thì đánh dấu `?` trong rallies.csv để người dùng duyệt, đừng tự cắt.
- Mép khung hình thường thấy **các sân bên cạnh** với người khác đang đánh → nhiễu cả hình lẫn tiếng.
- [giả định] Thường là **đánh đôi** (4 người), đôi khi đánh đơn.
- [giả định] Có audio thu từ mic camera; tiếng đánh cầu nghe rõ nhưng lẫn tiếng sân bên.
- Chưa biết fps / độ phân giải → **việc đầu tiên: chạy `ffprobe` trên file mẫu**.
- **Mỗi lần quay = 1 vị trí đặt camera** (có thể giống hoặc khác lần trước); các file của một lần quay có tên tăng dần (REC-0001-A, REC-0002-A...). → calib.json là **theo từng lần quay (bộ file đầu vào)**, không dùng chung giữa các lần quay trừ khi người dùng nói camera đặt giống nhau. Camera gắn nam châm nên có thể xê dịch chút.

### Thuật ngữ
- **Pha cầu (rally)**: từ cú giao cầu đến khi cầu chạm đất / ra ngoài / phạm lỗi. Thường 3-30 giây.
- **Thời gian chết**: mọi thứ ngoài pha cầu.
- **Team A** = bên **GẦN** camera. **Team B** = bên **XA** camera. Không dùng tên người.
- **Game**: tuỳ buổi. Video giải đồng đội (sample YouTube) = 11 chạm. Video của người dùng (UDISK) = **21 điểm, luật chuẩn: cách 2 điểm, trần 30** (29-29 thì ai chạm 30 trước thắng). Số game/trận và quy tắc đổi sân: chưa rõ → hỏi người dùng khi làm bước 4. Luật điểm phải là THAM SỐ (`--points 21|11`), không hard-code.

## 2. Output mong muốn

File mp4 mà người xem thấy **liên tục các pha cầu**, gọn gàng, dễ nhìn:

| Hạng mục | Mức độ |
|---|---|
| Cắt bỏ thời gian chết, chỉ giữ các pha cầu (mỗi pha thêm đệm ~1s trước/sau) | **Bắt buộc** |
| Bảng tỉ số A/B | Tùy chọn (`--score`) |
| Thời gian pha cầu + số cú đánh | Tùy chọn (đi kèm bảng tỉ số) |
| Minimap vị trí người chơi | Tùy chọn (`--minimap`) |
| Highlight: phát lại slow-mo 2-3 pha hay nhất | Tùy chọn (`--highlights N`) |

### Nguyên tắc overlay: TỐI GIẢN — người dùng nhấn mạnh hiện nhiều thì rối mắt
Chỉ hiện:
1. Góc trên trái: `A 12 - 9 B · G1`, cạnh đó `00:07 · 9 cú` (chỉ hiện khi đang trong pha cầu).
2. Góc dưới phải: minimap nhỏ (~18-20% bề ngang), sân nhìn từ trên xuống, **chỉ có chấm A/B**.
3. Trong đoạn slow-mo: chỉ một nhãn nhỏ `REPLAY`.

**Cấm** hiện: tốc độ cầu, vòng/khung tracking quanh người hoặc cầu, tên người,
vệt bay của cầu, biểu đồ thể lực/quãng đường.
Style: nền đen trong suốt ~50%, chữ trắng, 1 font sans-serif, 2 màu nhấn A/B dùng chung cho mọi chỗ,
cách mép ~3%, không che vùng sân.

### Đầu vào nhiều file
Action camera tự cắt quay thành nhiều file mp4 nhỏ → CLI nhận **danh sách file** (hoặc thư mục/glob), sắp theo tên/thời gian quay,
coi như một timeline liên tục. Pha cầu có thể vắt qua ranh giới 2 file (xử lý bằng timeline chung, không phát hiện từng file riêng);
tỉ số/game tiếp tục xuyên suốt các file. Cắt/render trực tiếp từ các file gốc, không cần ghép trước.

### Về pipeline
Pipeline dưới đây chỉ là ý tưởng ban đầu; nếu có cách tiếp cận tốt hơn thì cứ dùng (người dùng đã đồng ý).

## 3. Kiến trúc

```
input.mp4
 → [0] probe (ffprobe) + hiệu chỉnh sân (calib.json)
 → [1] phát hiện pha cầu          → rallies.json
 → [2] tính tỉ số / số cú đánh    → rallies.csv (người dùng sửa tay được)
 → [3] theo dõi người chơi (khi --minimap) → positions.parquet
 → [4] render (ffmpeg, h264_nvenc) → out/<tên>_edited.mp4
```
Mỗi bước ghi kết quả ra file trung gian và **có thể chạy lại riêng** (idempotent, có cache).

### [0] Hiệu chỉnh sân
- Lấy 1 frame; tìm 4 góc sân (OpenCV phát hiện vạch, hoặc cho người dùng click qua một cửa sổ đơn giản).
- Homography: ảnh → sân thật 13.40 × 6.10 m. Lưu `calib.json`, dùng lại cho các video cùng góc đặt camera.
- Dùng để: biết nửa gần/xa, lọc người/cầu ở sân bên cạnh, vẽ minimap.

### [1] Phát hiện pha cầu
- **Chính**: TrackNetV3 (model mã nguồn mở theo dõi quả cầu lông) chạy trên CUDA.
  Pha cầu = đoạn quả cầu được thấy bay liên tục **bên trong vùng sân** (dùng homography lọc cầu sân bên);
  nối các khoảng mất dấu < ~1.5s.
- **Phụ / kiểm tra chéo**: tiếng đánh cầu từ audio (librosa onset); các cú cách nhau < 2-3s thì gộp thành pha.
  Rủi ro chính: tiếng sân bên → báo nhầm.
- Bỏ pha < ~2s (thường là nhặt cầu / đánh cầu cho bên kia).

### [2] Tỉ số & số cú đánh
- [giả định, cần kiểm chứng] Theo luật, **bên thắng pha N giao cầu ở pha N+1**.
  Bên giao = nửa sân nơi quả cầu xuất hiện đầu tiên ở pha N+1 → suy ra ai thắng pha N.
- Pha cuối mỗi game: dùng nửa sân nơi cầu rơi; không chắc thì đánh dấu `?` để người dùng sửa.
- Tỉ số reset 0-0 mỗi game; A/B luôn theo **bên sân** (gần/xa), không theo người.
- Số cú đánh: số lần TrackNet thấy cầu đổi hướng, kiểm tra chéo với audio onset; lệch thì tin TrackNet.
- Luôn xuất `rallies.csv` (start, end, duration, hits, winner A/B/?, game, score). Có `--review` để dừng
  ở đây cho người dùng sửa CSV, rồi chạy lại render từ CSV.

### [3] Minimap (chỉ khi `--minimap`)
- YOLO (person) + ByteTrack; vị trí = điểm giữa cạnh dưới box (chân) → homography → tọa độ sân.
- Chỉ giữ người trong sân + lề ~1m. Team theo nửa sân. Làm mượt (EMA/Kalman); mất track thì giữ vị trí cũ ~0.5s.
- Không vẽ quả cầu lên minimap (cầu bay trên cao → homography chiếu sai).

### [4] Render
- ffmpeg, encode `h264_nvenc`; giữ nguyên độ phân giải & fps gốc; giữ audio.
- Highlight: xếp hạng theo số cú đánh, rồi đến thời lượng; top N phát lại ngay sau pha gốc với tốc độ 0.25-0.5x.
  Slow-mo chỉ mượt nếu nguồn ≥ 120fps; nếu thấp hơn thì báo người dùng và dùng 0.5x.
- `--overlay minimal|none`.

## 4. CLI
```
autoedit input1.mp4 [input2.mp4 ...] [-o out/x.mp4] [--score] [--minimap] [--highlights N]
                   [--review] [--overlay minimal|none] [--calib calib.json]
```

## 5. Thứ tự làm (mỗi bước phải kiểm chứng trên clip thật 5-10 phút trước khi sang bước sau)
1. `ffprobe` file mẫu; báo lại fps, độ phân giải, có audio không.
2. MVP: phát hiện pha cầu bằng audio → cắt → render. Xuất kèm danh sách timestamp để người dùng đối chiếu.
3. Hiệu chỉnh sân + TrackNetV3; so sánh với audio (đếm pha bị sót / pha thừa).
4. Tỉ số tự động + rallies.csv + `--review`.
5. Overlay tối giản (tỉ số, thời gian pha, số cú).
6. Highlight slow-mo.
7. Minimap.

## 6. Quy ước làm việc
- Không sửa/ghi đè file gốc. Mọi output vào `out/`, file trung gian vào `work/<tên-video>/`.
- Giữ `todo.md`: chỉ trạng thái hiện tại + một dòng `RESUME HERE: <bước tiếp theo cụ thể>`.
- Commit sau mỗi mốc đã kiểm chứng; `todo.md` ghi hash commit.
- Báo kết quả bằng số liệu cụ thể (VD: "phát hiện 84 pha, người dùng đếm tay 86"), không chỉ "chạy được".
- Khi kết quả mâu thuẫn với một [giả định] ở trên → dừng lại hỏi người dùng.
