#!/usr/bin/env python3
"""Fastfetch Art Studio — GTK4 desktop app for Image → Text Art & Fastfetch."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Optional

import cairo
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango, PangoCairo

from converter import ArtResult, ConvertSettings, convert_pixbuf, load_image
from fastfetch_manager import (
    CONFIG_PATH,
    DEFAULT_LOGO_PATH,
    apply_to_fastfetch,
    has_backup,
    is_fastfetch_installed,
    launch_fastfetch_terminal,
    restore_backup,
)


APP_CSS = b"""
window,
window.background,
window.csd,
window.background.csd,
window:backdrop,
window.csd:backdrop {
    background-color: #16161e;
    background-image: none;
    color: #c0caf5;
    opacity: 1.0;
}
window.csd,
window.background.csd {
    border: 1px solid #292e42;
    border-radius: 10px;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.55);
}
window.csd.maximized,
window.csd.fullscreen,
window.csd.tiled {
    border: none;
    border-radius: 0;
    box-shadow: none;
}
decoration,
decoration:backdrop {
    border: 1px solid #292e42;
    border-radius: 10px;
    background-color: #16161e;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.55);
}
headerbar,
headerbar.titlebar,
headerbar:backdrop,
headerbar.titlebar:backdrop {
    background-color: #1a1b26;
    background-image: none;
    color: #c0caf5;
    border: none;
    border-bottom: 1px solid #292e42;
    box-shadow: none;
    min-height: 48px;
}
popover > contents,
popover > arrow {
    background-color: #1f2335;
    border: 1px solid #292e42;
    color: #c0caf5;
}
paned > separator {
    background-color: #292e42;
    min-width: 1px;
    min-height: 1px;
}
.sidebar {
    background-color: #1a1b26;
    border-right: 1px solid #292e42;
}
.section-card {
    background-color: #1f2335;
    border: 1px solid #292e42;
    border-radius: 10px;
    padding: 12px;
}
.section-title {
    font-weight: 700;
    font-size: 12px;
    color: #7aa2f7;
    letter-spacing: 0.4px;
}
.dim-label {
    color: #787c99;
    font-size: 12px;
}
.thumb-box {
    background-color: #16161e;
    border: 1px dashed #3b4261;
    border-radius: 8px;
    min-height: 110px;
}
.preview-frame {
    background-color: #0f1117;
    border: 1px solid #292e42;
    border-radius: 12px;
}
.status-bar {
    background-color: #1a1b26;
    border-top: 1px solid #292e42;
    padding: 6px 14px;
    font-size: 12px;
    color: #a9b1d6;
}
.status-ok {
    color: #9ece6a;
    font-weight: 600;
}
.status-err {
    color: #f7768e;
    font-weight: 600;
}
button.suggested-action {
    background: #7aa2f7;
    color: #16161e;
    font-weight: 700;
    border-radius: 8px;
}
button.suggested-action:hover {
    background: #89b4fa;
}
textview.raw-view, textview.raw-view text {
    background-color: #0f1117;
    color: #c0caf5;
    font-family: monospace;
    font-size: 11px;
}
.drop-active {
    border: 2px dashed #7aa2f7;
    background-color: #1e2438;
}
"""

MODES = [
    ("halfblock", "Half-block màu (▀) — Nét nhất"),
    ("braille", "Braille (⣿) — Chi tiết cao"),
    ("blocks", "Khối Unicode (░▒▓█)"),
    ("ascii", "ASCII cơ bản ( .:-=+*#%@)"),
    ("ascii_detailed", "ASCII chi tiết"),
]

COLOR_MODES = [
    ("ansi24", "Truecolor 24-bit (Đẹp nhất)"),
    ("ansi256", "256 màu ANSI"),
    ("mono_color", "Một màu tùy chỉnh"),
    ("none", "Đơn sắc (Theo Fastfetch)"),
]


class ArtPreviewArea(Gtk.DrawingArea):
    """Crisp Cairo + PangoCairo renderer for live text art preview."""

    def __init__(self) -> None:
        super().__init__()
        self.art: Optional[ArtResult] = None
        self.settings: ConvertSettings = ConvertSettings()
        self.zoom_pt: float = 9.0
        self.set_hexpand(True)
        self.set_vexpand(True)
        self.set_draw_func(self._on_draw)

    def set_art(
        self, art: Optional[ArtResult], settings: ConvertSettings, zoom_pt: float
    ) -> None:
        self.art = art
        self.settings = settings
        self.zoom_pt = zoom_pt
        self._update_size()
        self.queue_draw()

    def _cell_metrics(self) -> tuple[float, float]:
        cw = max(4.0, self.zoom_pt * 0.62)
        ch = max(8.0, self.zoom_pt * 1.24)
        return cw, ch

    def _update_size(self) -> None:
        if self.art is None:
            self.set_content_width(480)
            self.set_content_height(320)
            return
        cw, ch = self._cell_metrics()
        pad = 36
        self.set_content_width(int(self.art.char_width * cw) + pad * 2)
        self.set_content_height(int(self.art.char_height * ch) + pad * 2)

    def _on_draw(
        self, _area: Gtk.DrawingArea, ctx: cairo.Context, width: int, height: int
    ) -> None:
        # Dark terminal background
        ctx.set_source_rgb(0.059, 0.067, 0.090)
        ctx.rectangle(0, 0, width, height)
        ctx.fill()

        if self.art is None:
            layout = PangoCairo.create_layout(ctx)
            layout.set_text(
                "Kéo & thả ảnh vào đây\nhoặc bấm nút 'Mở ảnh' ở thanh trên cùng\n\n"
                "Hỗ trợ: PNG, JPG, WebP, GIF, BMP, SVG",
                -1,
            )
            layout.set_alignment(Pango.Alignment.CENTER)
            desc = Pango.FontDescription.from_string("Sans 13")
            layout.set_font_description(desc)
            lw, lh = layout.get_pixel_size()
            ctx.set_source_rgb(0.47, 0.49, 0.60)
            ctx.move_to((width - lw) / 2.0, (height - lh) / 2.0)
            PangoCairo.show_layout(ctx, layout)
            return

        cw, ch = self._cell_metrics()
        total_w = self.art.char_width * cw
        total_h = self.art.char_height * ch
        ox = max(20.0, (width - total_w) / 2.0)
        oy = max(20.0, (height - total_h) / 2.0)

        # Draw crisp pixel rectangles for colored half-block mode (no subpixel gaps!)
        if self.settings.mode == "halfblock" and self.settings.color_mode != "none":
            half_h = ch / 2.0
            for y_idx, row in enumerate(self.art.rows):
                py = oy + y_idx * ch
                for x_idx, (glyph, fg, bg) in enumerate(row):
                    px = ox + x_idx * cw
                    if glyph == " ":
                        continue
                    if glyph == "▀":
                        if fg is not None:
                            ctx.set_source_rgb(fg[0] / 255.0, fg[1] / 255.0, fg[2] / 255.0)
                            ctx.rectangle(px, py, cw + 0.35, half_h + 0.35)
                            ctx.fill()
                        if bg is not None:
                            ctx.set_source_rgb(bg[0] / 255.0, bg[1] / 255.0, bg[2] / 255.0)
                            ctx.rectangle(px, py + half_h, cw + 0.35, half_h + 0.35)
                            ctx.fill()
                    elif glyph == "▄":
                        if fg is not None:
                            ctx.set_source_rgb(fg[0] / 255.0, fg[1] / 255.0, fg[2] / 255.0)
                            ctx.rectangle(px, py + half_h, cw + 0.35, half_h + 0.35)
                            ctx.fill()
            return

        # Render monospace text with PangoCairo (handles Braille, blocks, ASCII properly)
        layout = PangoCairo.create_layout(ctx)
        font_desc = Pango.FontDescription.from_string(f"Monospace {self.zoom_pt:.1f}")
        layout.set_font_description(font_desc)
        # Compute cell height from actual font metrics
        ctx.save()
        default_fg = (0.753, 0.792, 0.961)
        for y_idx, row in enumerate(self.art.rows):
            py = oy + y_idx * ch
            for x_idx, (glyph, fg, _bg) in enumerate(row):
                if glyph == " ":
                    continue
                if fg is not None:
                    ctx.set_source_rgb(fg[0] / 255.0, fg[1] / 255.0, fg[2] / 255.0)
                else:
                    ctx.set_source_rgb(*default_fg)
                layout.set_text(glyph, -1)
                ctx.move_to(ox + x_idx * cw, py)
                PangoCairo.show_layout(ctx, layout)
        ctx.restore()


class FastfetchArtWindow(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application) -> None:
        super().__init__(application=app, title="Fastfetch Art Studio")
        self.set_default_size(1160, 740)

        self.image_path: Optional[str] = None
        self.pixbuf: Optional[GdkPixbuf.Pixbuf] = None
        self.art: Optional[ArtResult] = None
        self._render_timeout_id: int = 0
        self._mono_rgb: tuple[int, int, int] = (122, 162, 247)

        self._build_ui()
        self._setup_drag_drop()
        self._update_restore_sensitivity()

        if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
            GLib.idle_add(self.load_image_file, sys.argv[1])

    def _build_ui(self) -> None:
        # HeaderBar
        header = Gtk.HeaderBar()
        title_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        title_lbl = Gtk.Label(label="Fastfetch Art Studio")
        title_lbl.add_css_class("heading")
        subtitle_lbl = Gtk.Label(label="Chuyển ảnh sang Text Art & tự áp dụng cho Fastfetch")
        subtitle_lbl.add_css_class("dim-label")
        title_box.append(title_lbl)
        title_box.append(subtitle_lbl)
        header.set_title_widget(title_box)

        self.btn_open = Gtk.Button(label="Mở ảnh")
        self.btn_open.set_icon_name("document-open-symbolic")
        self.btn_open.connect("clicked", self._on_open_clicked)
        header.pack_start(self.btn_open)

        self.btn_copy = Gtk.Button(label="Sao chép")
        self.btn_copy.set_tooltip_text("Sao chép text art (kèm mã ANSI nếu có) vào clipboard")
        self.btn_copy.set_sensitive(False)
        self.btn_copy.connect("clicked", self._on_copy_clicked)
        header.pack_end(self.btn_copy)

        self.btn_save = Gtk.Button(label="Lưu .txt")
        self.btn_save.set_sensitive(False)
        self.btn_save.connect("clicked", self._on_save_clicked)
        header.pack_end(self.btn_save)

        self.btn_apply = Gtk.Button(label="Áp dụng cho Fastfetch")
        self.btn_apply.add_css_class("suggested-action")
        self.btn_apply.set_sensitive(False)
        self.btn_apply.connect("clicked", self._on_apply_clicked)
        header.pack_end(self.btn_apply)

        self.set_titlebar(header)

        # Main vertical layout (content + status bar)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.set_child(root)

        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        paned.set_vexpand(True)
        paned.set_position(340)
        paned.set_shrink_start_child(False)
        paned.set_shrink_end_child(False)
        root.append(paned)

        # Left sidebar (scrollable controls)
        sidebar_scroll = Gtk.ScrolledWindow()
        sidebar_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sidebar_scroll.set_size_request(310, -1)
        sidebar_scroll.add_css_class("sidebar")
        paned.set_start_child(sidebar_scroll)

        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        sidebar.set_margin_top(14)
        sidebar.set_margin_bottom(14)
        sidebar.set_margin_start(14)
        sidebar.set_margin_end(14)
        sidebar_scroll.set_child(sidebar)

        # Thumbnail card
        thumb_card = self._make_card("ẢNH GỐC")
        self.thumb_frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.thumb_frame.add_css_class("thumb-box")
        self.thumb_frame.set_halign(Gtk.Align.FILL)
        self.thumb_frame.set_valign(Gtk.Align.CENTER)
        self.thumb_picture = Gtk.Picture()
        self.thumb_picture.set_can_shrink(True)
        self.thumb_picture.set_size_request(-1, 108)
        self.thumb_picture.set_visible(False)
        self.thumb_placeholder = Gtk.Label(label="Chưa chọn ảnh\n(Kéo thả hoặc nhấn 'Mở ảnh')")
        self.thumb_placeholder.set_justify(Gtk.Justification.CENTER)
        self.thumb_placeholder.add_css_class("dim-label")
        self.thumb_frame.append(self.thumb_picture)
        self.thumb_frame.append(self.thumb_placeholder)
        thumb_card.append(self.thumb_frame)
        self.lbl_img_info = Gtk.Label(label="—")
        self.lbl_img_info.add_css_class("dim-label")
        self.lbl_img_info.set_xalign(0.0)
        self.lbl_img_info.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        thumb_card.append(self.lbl_img_info)
        sidebar.append(thumb_card)

        # Mode & color card
        style_card = self._make_card("KIỂU CHUYỂN ĐỔI")
        mode_labels = [label for _, label in MODES]
        self.dd_mode = Gtk.DropDown.new_from_strings(mode_labels)
        self.dd_mode.set_selected(0)
        self.dd_mode.connect("notify::selected", self._on_setting_changed)
        style_card.append(self._labeled_row("Chế độ:", self.dd_mode))

        color_labels = [label for _, label in COLOR_MODES]
        self.dd_color = Gtk.DropDown.new_from_strings(color_labels)
        self.dd_color.set_selected(0)
        self.dd_color.connect("notify::selected", self._on_color_mode_changed)
        style_card.append(self._labeled_row("Màu sắc:", self.dd_color))

        color_dialog = Gtk.ColorDialog()
        self.btn_mono_color = Gtk.ColorDialogButton(dialog=color_dialog)
        rgba = Gdk.RGBA()
        rgba.parse("#7aa2f7")
        self.btn_mono_color.set_rgba(rgba)
        self.btn_mono_color.connect("notify::rgba", self._on_mono_color_changed)
        self.row_mono_color = self._labeled_row("Chọn màu:", self.btn_mono_color)
        self.row_mono_color.set_visible(False)
        style_card.append(self.row_mono_color)
        sidebar.append(style_card)

        # Size & image adjustment card
        adj_card = self._make_card("KÍCH THƯỚC & TINH CHỈNH")
        self.scale_width, w_box = self._make_slider("Chiều rộng (ký tự)", 16, 120, 44, 1, digits=0)
        adj_card.append(w_box)
        self.scale_aspect, a_box = self._make_slider("Tỉ lệ cao/rộng", 0.30, 0.80, 0.50, 0.02, digits=2)
        adj_card.append(a_box)
        self.scale_bright, b_box = self._make_slider("Độ sáng", -80, 80, 0, 1, digits=0)
        adj_card.append(b_box)
        self.scale_contrast, c_box = self._make_slider("Độ tương phản", -80, 80, 0, 1, digits=0)
        adj_card.append(c_box)
        self.scale_alpha, al_box = self._make_slider("Ngưỡng trong suốt", 0, 250, 40, 5, digits=0)
        adj_card.append(al_box)
        self.scale_braille, br_box = self._make_slider("Ngưỡng chấm Braille", 10, 245, 128, 1, digits=0)
        self.row_braille = br_box
        self.row_braille.set_visible(False)
        adj_card.append(br_box)

        self.sw_alpha = self._make_switch("Bỏ qua nền trong suốt", True)
        adj_card.append(self.sw_alpha[1])
        self.sw_invert = self._make_switch("Đảo sáng tối (Invert)", False)
        adj_card.append(self.sw_invert[1])
        self.sw_edge = self._make_switch("Tăng viền nét (Outline)", False)
        adj_card.append(self.sw_edge[1])
        sidebar.append(adj_card)

        # Fastfetch options card
        ff_card = self._make_card("CẤU HÌNH FASTFETCH")
        pad_grid = Gtk.Grid(column_spacing=8, row_spacing=6)
        self.spin_pad_top = self._make_spin(0, 10, 1)
        self.spin_pad_left = self._make_spin(0, 20, 1)
        self.spin_pad_right = self._make_spin(0, 20, 2)
        pad_grid.attach(self._small_lbl("Top"), 0, 0, 1, 1)
        pad_grid.attach(self.spin_pad_top, 0, 1, 1, 1)
        pad_grid.attach(self._small_lbl("Left"), 1, 0, 1, 1)
        pad_grid.attach(self.spin_pad_left, 1, 1, 1, 1)
        pad_grid.attach(self._small_lbl("Right"), 2, 0, 1, 1)
        pad_grid.attach(self.spin_pad_right, 2, 1, 1, 1)
        ff_card.append(pad_grid)

        ff_btns = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        ff_btns.set_margin_top(6)
        self.btn_test_ff = Gtk.Button(label="Xem thử trong Terminal")
        self.btn_test_ff.connect("clicked", self._on_test_terminal_clicked)
        ff_btns.append(self.btn_test_ff)

        row_misc = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6, homogeneous=True)
        self.btn_reset = Gtk.Button(label="Đặt lại")
        self.btn_reset.connect("clicked", self._on_reset_clicked)
        self.btn_restore = Gtk.Button(label="Khôi phục backup")
        self.btn_restore.connect("clicked", self._on_restore_clicked)
        row_misc.append(self.btn_reset)
        row_misc.append(self.btn_restore)
        ff_btns.append(row_misc)
        ff_card.append(ff_btns)
        sidebar.append(ff_card)

        # Right preview panel
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        right.set_margin_top(12)
        right.set_margin_bottom(12)
        right.set_margin_start(12)
        right.set_margin_end(12)
        paned.set_end_child(right)

        # Toolbar above preview
        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.stack_switcher = Gtk.StackSwitcher()
        toolbar.append(self.stack_switcher)

        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        toolbar.append(spacer)

        zoom_lbl = Gtk.Label(label="Thu phóng:")
        zoom_lbl.add_css_class("dim-label")
        toolbar.append(zoom_lbl)
        self.scale_zoom = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 5, 16, 0.5)
        self.scale_zoom.set_value(9.0)
        self.scale_zoom.set_size_request(130, -1)
        self.scale_zoom.set_draw_value(True)
        self.scale_zoom.set_digits(1)
        self.scale_zoom.connect("value-changed", self._on_zoom_changed)
        toolbar.append(self.scale_zoom)
        right.append(toolbar)

        # Preview Stack (Visual / Raw text)
        self.preview_stack = Gtk.Stack()
        self.preview_stack.set_vexpand(True)
        self.preview_stack.set_hexpand(True)
        self.preview_stack.add_css_class("preview-frame")
        self.stack_switcher.set_stack(self.preview_stack)

        preview_scroll = Gtk.ScrolledWindow()
        preview_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.preview_area = ArtPreviewArea()
        preview_scroll.set_child(self.preview_area)
        self.preview_stack.add_titled(preview_scroll, "visual", "Xem trước")

        raw_scroll = Gtk.ScrolledWindow()
        self.raw_view = Gtk.TextView()
        self.raw_view.set_editable(False)
        self.raw_view.set_monospace(True)
        self.raw_view.set_wrap_mode(Gtk.WrapMode.NONE)
        self.raw_view.set_top_margin(12)
        self.raw_view.set_bottom_margin(12)
        self.raw_view.set_left_margin(14)
        self.raw_view.set_right_margin(14)
        self.raw_view.add_css_class("raw-view")
        raw_scroll.set_child(self.raw_view)
        self.preview_stack.add_titled(raw_scroll, "raw", "Văn bản thô")

        right.append(self.preview_stack)

        # Status bar
        status_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        status_bar.add_css_class("status-bar")
        self.lbl_status = Gtk.Label(
            label="Sẵn sàng — Hãy mở hoặc kéo thả một hình ảnh để bắt đầu."
        )
        self.lbl_status.set_xalign(0.0)
        self.lbl_status.set_hexpand(True)
        self.lbl_status.set_ellipsize(Pango.EllipsizeMode.END)
        status_bar.append(self.lbl_status)

        ff_state = "fastfetch ✓" if is_fastfetch_installed() else "Chưa cài fastfetch"
        self.lbl_dims = Gtk.Label(label=ff_state)
        self.lbl_dims.add_css_class("dim-label")
        status_bar.append(self.lbl_dims)
        root.append(status_bar)

    def _make_card(self, title: str) -> Gtk.Box:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.add_css_class("section-card")
        lbl = Gtk.Label(label=title)
        lbl.add_css_class("section-title")
        lbl.set_xalign(0.0)
        box.append(lbl)
        return box

    def _labeled_row(self, text: str, widget: Gtk.Widget) -> Gtk.Box:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        lbl = Gtk.Label(label=text)
        lbl.set_xalign(0.0)
        lbl.set_size_request(72, -1)
        widget.set_hexpand(True)
        row.append(lbl)
        row.append(widget)
        return row

    def _small_lbl(self, text: str) -> Gtk.Label:
        lbl = Gtk.Label(label=text)
        lbl.add_css_class("dim-label")
        lbl.set_xalign(0.0)
        return lbl

    def _make_spin(self, lo: int, hi: int, val: int) -> Gtk.SpinButton:
        spin = Gtk.SpinButton.new_with_range(lo, hi, 1)
        spin.set_value(val)
        spin.set_hexpand(True)
        return spin

    def _make_slider(
        self, title: str, lo: float, hi: float, val: float, step: float, digits: int = 0
    ) -> tuple[Gtk.Scale, Gtk.Box]:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        lbl = Gtk.Label(label=title)
        lbl.set_xalign(0.0)
        lbl.set_hexpand(True)
        val_lbl = Gtk.Label(label=f"{val:.{digits}f}")
        val_lbl.add_css_class("dim-label")
        header.append(lbl)
        header.append(val_lbl)

        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, step)
        scale.set_value(val)
        scale.set_draw_value(False)

        def on_val(s: Gtk.Scale) -> None:
            val_lbl.set_text(f"{s.get_value():.{digits}f}")
            self._schedule_render()

        scale.connect("value-changed", on_val)
        box.append(header)
        box.append(scale)
        return scale, box

    def _make_switch(self, title: str, active: bool) -> tuple[Gtk.Switch, Gtk.Box]:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        lbl = Gtk.Label(label=title)
        lbl.set_xalign(0.0)
        lbl.set_hexpand(True)
        sw = Gtk.Switch()
        sw.set_active(active)
        sw.set_valign(Gtk.Align.CENTER)
        sw.connect("notify::active", self._on_setting_changed)
        row.append(lbl)
        row.append(sw)
        return sw, row

    def _setup_drag_drop(self) -> None:
        drop = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY)
        drop.connect("enter", self._on_drag_enter)
        drop.connect("leave", self._on_drag_leave)
        drop.connect("drop", self._on_drop)
        self.add_controller(drop)

    def _on_drag_enter(self, *_args) -> Gdk.DragAction:
        self.preview_stack.add_css_class("drop-active")
        return Gdk.DragAction.COPY

    def _on_drag_leave(self, *_args) -> None:
        self.preview_stack.remove_css_class("drop-active")

    def _on_drop(self, _target, value, _x, _y) -> bool:
        self.preview_stack.remove_css_class("drop-active")
        if isinstance(value, Gdk.FileList):
            files = value.get_files()
            if files:
                path = files[0].get_path()
                if path:
                    self.load_image_file(path)
                    return True
        return False

    def _set_status(self, message: str, kind: str = "normal") -> None:
        self.lbl_status.remove_css_class("status-ok")
        self.lbl_status.remove_css_class("status-err")
        if kind == "ok":
            self.lbl_status.add_css_class("status-ok")
        elif kind == "err":
            self.lbl_status.add_css_class("status-err")
        self.lbl_status.set_text(message)

    def _current_settings(self) -> ConvertSettings:
        mode_key = MODES[self.dd_mode.get_selected()][0]
        color_key = COLOR_MODES[self.dd_color.get_selected()][0]
        return ConvertSettings(
            mode=mode_key,
            color_mode=color_key,
            width=int(round(self.scale_width.get_value())),
            aspect_ratio=float(self.scale_aspect.get_value()),
            brightness=float(self.scale_bright.get_value()),
            contrast=float(self.scale_contrast.get_value()),
            invert=self.sw_invert[0].get_active(),
            edge_boost=self.sw_edge[0].get_active(),
            alpha_threshold=int(round(self.scale_alpha.get_value())),
            braille_threshold=int(round(self.scale_braille.get_value())),
            respect_alpha=self.sw_alpha[0].get_active(),
            mono_rgb=self._mono_rgb,
        )

    def _on_color_mode_changed(self, *_args) -> None:
        color_key = COLOR_MODES[self.dd_color.get_selected()][0]
        self.row_mono_color.set_visible(color_key == "mono_color")
        self._schedule_render()

    def _on_mono_color_changed(self, btn: Gtk.ColorDialogButton, *_args) -> None:
        rgba = btn.get_rgba()
        self._mono_rgb = (
            int(round(rgba.red * 255)),
            int(round(rgba.green * 255)),
            int(round(rgba.blue * 255)),
        )
        self._schedule_render()

    def _on_setting_changed(self, *_args) -> None:
        mode_key = MODES[self.dd_mode.get_selected()][0]
        self.row_braille.set_visible(mode_key == "braille")
        self._schedule_render()

    def _on_zoom_changed(self, scale: Gtk.Scale) -> None:
        self.preview_area.set_art(self.art, self._current_settings(), scale.get_value())

    def _schedule_render(self) -> None:
        if self.pixbuf is None:
            return
        if self._render_timeout_id:
            GLib.source_remove(self._render_timeout_id)
        self._render_timeout_id = GLib.timeout_add(45, self._run_render)

    def _run_render(self) -> bool:
        self._render_timeout_id = 0
        if self.pixbuf is None:
            return False
        settings = self._current_settings()
        try:
            self.art = convert_pixbuf(self.pixbuf, settings)
        except Exception as exc:
            self._set_status(f"Lỗi chuyển đổi: {exc}", "err")
            return False

        self.preview_area.set_art(self.art, settings, self.scale_zoom.get_value())
        buf = self.raw_view.get_buffer()
        buf.set_text(self.art.plain_text)

        self.btn_apply.set_sensitive(True)
        self.btn_save.set_sensitive(True)
        self.btn_copy.set_sensitive(True)

        self.lbl_dims.set_text(
            f"{self.art.char_width} × {self.art.char_height} ký tự"
        )
        return False

    def load_image_file(self, path: str) -> None:
        try:
            pb = load_image(path)
        except Exception as exc:
            self._set_status(f"Không thể mở ảnh: {exc}", "err")
            return

        self.image_path = path
        self.pixbuf = pb

        # Update thumbnail
        tex = Gdk.Texture.new_for_pixbuf(pb)
        self.thumb_picture.set_paintable(tex)
        self.thumb_picture.set_visible(True)
        self.thumb_placeholder.set_visible(False)

        name = Path(path).name
        self.lbl_img_info.set_text(f"{name} ({pb.get_width()}×{pb.get_height()} px)")
        self._set_status(f"Đã tải ảnh: {name}")
        self._run_render()

    def _on_open_clicked(self, _btn: Gtk.Button) -> None:
        dialog = Gtk.FileDialog(title="Chọn hình ảnh")
        img_filter = Gtk.FileFilter()
        img_filter.set_name("Hình ảnh (PNG, JPG, WebP, GIF, BMP, SVG)")
        for pattern in ["*.png", "*.jpg", "*.jpeg", "*.webp", "*.gif", "*.bmp", "*.svg", "*.tiff"]:
            img_filter.add_pattern(pattern)
            img_filter.add_pattern(pattern.upper())
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(img_filter)
        all_filter = Gtk.FileFilter()
        all_filter.set_name("Tất cả tệp")
        all_filter.add_pattern("*")
        filters.append(all_filter)
        dialog.set_filters(filters)

        def on_done(d: Gtk.FileDialog, res: Gio.AsyncResult) -> None:
            try:
                f = d.open_finish(res)
                if f and f.get_path():
                    self.load_image_file(f.get_path())
            except GLib.Error:
                pass

        dialog.open(self, None, on_done)

    def _on_save_clicked(self, _btn: Gtk.Button) -> None:
        if self.art is None:
            return
        dialog = Gtk.FileDialog(title="Lưu Text Art")
        dialog.set_initial_name("logo.txt")

        def on_done(d: Gtk.FileDialog, res: Gio.AsyncResult) -> None:
            try:
                f = d.save_finish(res)
                if f and f.get_path():
                    path = Path(f.get_path())
                    content = self.art.ansi_text
                    if not content.endswith("\n"):
                        content += "\n"
                    path.write_text(content, encoding="utf-8")
                    self._set_status(f"Đã lưu text art tại: {path}", "ok")
            except Exception as exc:
                if not isinstance(exc, GLib.Error):
                    self._set_status(f"Lỗi khi lưu file: {exc}", "err")

        dialog.save(self, None, on_done)

    def _on_copy_clicked(self, _btn: Gtk.Button) -> None:
        if self.art is None:
            return
        display = Gdk.Display.get_default()
        if display is not None:
            display.get_clipboard().set(self.art.ansi_text)
            self._set_status("Đã sao chép text art vào clipboard!", "ok")

    def _on_apply_clicked(self, _btn: Gtk.Button) -> None:
        if self.art is None:
            return
        try:
            res = apply_to_fastfetch(
                text_art=self.art.ansi_text,
                uses_ansi=self.art.uses_ansi,
                padding_top=int(self.spin_pad_top.get_value()),
                padding_left=int(self.spin_pad_left.get_value()),
                padding_right=int(self.spin_pad_right.get_value()),
                logo_path=DEFAULT_LOGO_PATH,
                config_path=CONFIG_PATH,
            )
            bak_note = " (đã backup config cũ)" if res.backup_created else ""
            self._set_status(
                f"Đã áp dụng cho Fastfetch! Logo: {res.logo_path}{bak_note}", "ok"
            )
            self._update_restore_sensitivity()
        except Exception as exc:
            self._set_status(f"Lỗi áp dụng Fastfetch: {exc}", "err")

    def _on_test_terminal_clicked(self, _btn: Gtk.Button) -> None:
        try:
            term = launch_fastfetch_terminal()
            self._set_status(f"Đang mở xem thử fastfetch bằng {term}...", "ok")
        except Exception as exc:
            self._set_status(str(exc), "err")

    def _on_restore_clicked(self, _btn: Gtk.Button) -> None:
        try:
            path = restore_backup(CONFIG_PATH)
            self._set_status(f"Đã khôi phục cấu hình từ backup: {path}", "ok")
        except Exception as exc:
            self._set_status(f"Lỗi khôi phục: {exc}", "err")

    def _on_reset_clicked(self, _btn: Gtk.Button) -> None:
        self.dd_mode.set_selected(0)
        self.dd_color.set_selected(0)
        self.scale_width.set_value(44)
        self.scale_aspect.set_value(0.50)
        self.scale_bright.set_value(0)
        self.scale_contrast.set_value(0)
        self.scale_alpha.set_value(40)
        self.scale_braille.set_value(128)
        self.sw_alpha[0].set_active(True)
        self.sw_invert[0].set_active(False)
        self.sw_edge[0].set_active(False)
        self.spin_pad_top.set_value(1)
        self.spin_pad_left.set_value(1)
        self.spin_pad_right.set_value(2)
        self._set_status("Đã đặt lại các thông số mặc định.")

    def _update_restore_sensitivity(self) -> None:
        self.btn_restore.set_sensitive(has_backup(CONFIG_PATH))


class FastfetchArtApp(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(
            application_id="com.local.FastfetchArtStudio",
            flags=Gio.ApplicationFlags.FLAGS_NONE,
        )

    def do_startup(self) -> None:
        Gtk.Application.do_startup(self)
        settings = Gtk.Settings.get_default()
        if settings is not None:
            settings.set_property("gtk-application-prefer-dark-theme", True)
        provider = Gtk.CssProvider()
        provider.load_from_data(APP_CSS)
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(
                display, provider, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1
            )

    def do_activate(self) -> None:
        win = self.props.active_window
        if not win:
            win = FastfetchArtWindow(self)
        win.present()


def main() -> int:
    app = FastfetchArtApp()
    return app.run(None)


if __name__ == "__main__":
    raise SystemExit(main())
