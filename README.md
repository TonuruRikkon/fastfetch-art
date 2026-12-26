<p align="center">
  <img src="assets/banner.jpg" alt="Fastfetch Art Studio Banner" width="100%" />
</p>

<p align="center">
  <strong>Chuyển hình ảnh sang Text Art và tự động áp dụng làm logo cho Fastfetch</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/GTK-4-4A86CF?style=for-the-badge&logo=gtk&logoColor=white" alt="GTK4" />
  <img src="https://img.shields.io/badge/Fastfetch-Ready-9ece6a?style=for-the-badge" alt="Fastfetch" />
  <img src="https://img.shields.io/badge/License-MIT-7aa2f7?style=for-the-badge" alt="MIT License" />
</p>

<p align="center">
  Ứng dụng desktop <strong>GTK4</strong> gọn nhẹ, không cần cài thêm thư viện Python (zero pip dependencies), tích hợp xem trước trực tiếp bằng Cairo/PangoCairo và cập nhật an toàn <code>~/.config/fastfetch/config.jsonc</code>.
</p>

---

## 🖼️ Giao diện ứng dụng

<p align="center">
  <img src="assets/preview.jpg" alt="Fastfetch Art Studio Preview" width="90%" />
  <br />
  <sub><i>Minh họa giao diện Fastfetch Art Studio (Tokyo Night dark theme)</i></sub>
</p>

---

## ✨ Tính năng nổi bật

- **Kéo & thả ảnh trực tiếp** — hỗ trợ PNG, JPG, WebP, GIF, BMP, SVG.
- **Xem trước trực tiếp siêu nét** — render Half-block màu trực tiếp bằng Cairo (không bị khe hở giữa các dòng), kèm tab **Văn bản thô** để kiểm tra & sao chép.
- **Tinh chỉnh linh hoạt** — chiều rộng, tỉ lệ cao/rộng, độ sáng, độ tương phản, ngưỡng nền trong suốt, đảo sáng tối (Invert), tăng viền nét (Outline), ngưỡng chấm Braille.
- **Áp dụng cho Fastfetch chỉ 1 click**:
  - Tự lưu logo vào `~/.config/fastfetch/logo.txt`.
  - Tự sao lưu `config.jsonc.bak` trước khi ghi đè.
  - Hỗ trợ **JSONC** (comment `//`, `/* */`, trailing comma) và giữ nguyên toàn bộ module hiện có.
  - Có nút **Khôi phục backup** và **Xem thử trong Terminal**.
- **Giao diện dark theme độc lập** — tự khóa nền/viền đục (`solid`), không bị ảnh hưởng bởi các theme GTK4 bán trong suốt.

---

## 🎨 Các chế độ chuyển đổi

| Chế độ | Ký tự | Đặc điểm |
| :--- | :---: | :--- |
| **Half-block màu** | `▀` | Sắc nét nhất, hiển thị tốt nhất trong terminal hỗ trợ Truecolor |
| **Braille** | `⣿` | Độ chi tiết cao, cực đẹp cho logo nét mảnh hoặc đơn sắc |
| **Khối Unicode** | `░▒▓█` | Phong cách retro khối chuyển sắc mượt |
| **ASCII cơ bản** | `.:-=+*#%@` | Nhẹ, tương thích mọi terminal và font monospace |
| **ASCII chi tiết** | `.'\`^",:;...` | Nhiều cấp độ sáng tối cho ảnh phức tạp |

> **4 chế độ màu:** Truecolor 24-bit • 256 màu ANSI • Một màu tùy chỉnh • Đơn sắc (theo theme Fastfetch).

---

## 🚀 Cài đặt nhanh

```bash
git clone https://github.com/<your-username>/fastfetch-art.git
cd fastfetch-art
./install.sh
```

Script `install.sh` sẽ tự tạo lệnh `fastfetch-art` trong `~/.local/bin/` và thêm shortcut **Fastfetch Art Studio** vào menu ứng dụng.

---

## 🖥️ Cách sử dụng

- **Từ menu ứng dụng:** mở launcher (KDE/GNOME/...) → tìm **`Fastfetch Art Studio`**.
- **Từ terminal:**
  ```bash
  # Mở ứng dụng
  fastfetch-art

  # Mở trực tiếp kèm một hình ảnh
  fastfetch-art /path/to/image.png
  ```
- **Chạy không cần cài đặt:** `./run.sh` hoặc `python3 app.py`.

---

## 📦 Yêu cầu hệ thống

- Hệ điều hành **Linux** (Wayland hoặc X11)
- **Python 3**, **GTK 4**, **PyGObject** (`python-gobject`), **GdkPixbuf**, **PangoCairo**, **pycairo**
- **fastfetch** *(tùy chọn, dùng để áp dụng và xem thử trực tiếp)*

---

## 📂 Cấu trúc dự án

```text
fastfetch-art/
├── assets/
│   ├── banner.jpg           # Ảnh banner README
│   └── preview.jpg          # Ảnh minh họa giao diện
├── app.py                   # Giao diện GTK4 & xem trước Cairo/PangoCairo
├── converter.py             # Bộ chuyển đổi ảnh sang Text Art (GdkPixbuf)
├── fastfetch_manager.py     # Đọc/ghi JSONC an toàn, backup & restore config
├── install.sh               # Cài đặt lệnh CLI & desktop entry
├── run.sh                   # Script khởi chạy nhanh
├── LICENSE                  # Giấy phép MIT
└── README.md
```

---

## 📄 License

Phát hành theo giấy phép [MIT License](LICENSE).
