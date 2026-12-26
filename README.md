# Fastfetch Art Studio

Ứng dụng desktop **GTK4** gọn nhẹ (không cần cài thêm thư viện Python) giúp chuyển hình ảnh sang Text Art và tự động áp dụng làm logo cho **fastfetch**.

## Tính năng chính
- **Kéo & thả ảnh** trực tiếp vào cửa sổ (hỗ trợ PNG, JPG, WebP, GIF, BMP, SVG).
- **5 chế độ chuyển đổi**:
  - `Half-block màu (▀)` — sắc nét nhất trong terminal
  - `Braille (⣿)` — chi tiết cao
  - `Khối Unicode (░▒▓█)`
  - `ASCII cơ bản`
  - `ASCII chi tiết`
- **4 chế độ màu**: Truecolor 24-bit, 256 màu ANSI, Một màu tùy chỉnh, Đơn sắc (theo theme Fastfetch).
- **Tinh chỉnh trực tiếp**: chiều rộng, tỉ lệ cao/rộng, độ sáng, độ tương phản, ngưỡng nền trong suốt, đảo sáng tối, tăng viền nét, ngưỡng chấm Braille.
- **Tự động áp dụng cho Fastfetch**:
  - Lưu logo vào `~/.config/fastfetch/logo.txt`
  - Tự tạo backup `config.jsonc.bak` nếu đã có cấu hình cũ
  - Cập nhật `logo` (`type: "file-raw"` hoặc `"file"`, `source`, `padding`) mà vẫn giữ nguyên các module hiện có
  - Hỗ trợ **Khôi phục backup** và **Xem thử trong Terminal**.
- **Giao diện dark theme độc lập**: tự khóa viền/nền đục để không bị trong suốt hay lệch style bởi các theme GTK4 bán trong suốt.

## Yêu cầu
- Linux với `python3`, `GTK 4`, `PyGObject` (`python-gobject`), `GdkPixbuf`, `PangoCairo`, `pycairo`
- `fastfetch` (để áp dụng & xem thử trực tiếp)

## Cài đặt & sử dụng
```bash
git clone https://github.com/<your-username>/fastfetch-art.git
cd fastfetch-art
./install.sh
```

Sau khi cài:
- Mở từ **menu ứng dụng**: tìm **Fastfetch Art Studio**
- Hoặc mở từ **terminal**:
  ```bash
  fastfetch-art
  fastfetch-art /path/to/image.png
  ```

Nếu không muốn cài đặt, bạn có thể chạy trực tiếp bằng `./run.sh` hoặc `python3 app.py`.

## Cấu trúc thư mục
- `app.py` — Giao diện GTK4 + xem trước trực tiếp bằng Cairo/PangoCairo
- `converter.py` — Bộ xử lý ảnh sang Text Art (dùng `GdkPixbuf`)
- `fastfetch_manager.py` — Đọc/ghi JSONC an toàn, backup/restore cấu hình Fastfetch
- `run.sh` — Script khởi chạy ứng dụng
- `install.sh` — Script cài lệnh `fastfetch-art` và shortcut `.desktop`

## License
[MIT](LICENSE)
# fastfetch-art
# fastfetch-art
# fastfetch-art
# fastfetch-art
