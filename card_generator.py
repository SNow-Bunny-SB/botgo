import io
import json
import os
import urllib.request
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
THEMES_DIR = BASE_DIR
THEMES_JSON = os.path.join(BASE_DIR, "themes.json")

FONT_URLS = {
    "Bangers-Regular.ttf": "https://github.com/google/fonts/raw/main/ofl/bangers/Bangers-Regular.ttf",
    "Orbitron-Bold.ttf": "https://github.com/google/fonts/raw/main/ofl/orbitron/static/Orbitron-Bold.ttf",
    "Poppins-Medium.ttf": "https://github.com/google/fonts/raw/main/ofl/poppins/Poppins-Medium.ttf",
}

THEME_TITLE_FONTS = {
    "palette_01": "Bangers-Regular.ttf",
    "palette_02": "Bangers-Regular.ttf",
    "palette_03": "Orbitron-Bold.ttf",
    "palette_04": "Bangers-Regular.ttf",
    "palette_05": "Bangers-Regular.ttf",
    "palette_06": "Orbitron-Bold.ttf",
    "palette_07": "Orbitron-Bold.ttf",
    "palette_08": "Bangers-Regular.ttf",
    "palette_09": "Orbitron-Bold.ttf",
}


def _hex_to_rgba(hex_str: str, alpha: int = 255) -> tuple[int, int, int, int]:
    h = hex_str.lstrip("#")
    if len(h) == 6:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)
    return (19, 19, 26, alpha)


def load_themes() -> list[dict]:
    if os.path.exists(THEMES_JSON):
        with open(THEMES_JSON, "r", encoding="utf-8") as f:
            return json.load(f).get("color_palettes", [])
    return []


def _ensure_font(filename: str) -> str | None:
    path = os.path.join(BASE_DIR, filename)
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        return path
    url = FONT_URLS.get(filename)
    if not url:
        return None
    try:
        urllib.request.urlretrieve(url, path)
        if os.path.exists(path) and os.path.getsize(path) > 1000:
            return path
    except Exception as e:
        print(f"[card_generator] Font download failed for {filename}: {e}")
    return None


def _get_font(size: int, filename: str | None = None, bold: bool = False):
    if filename:
        fetched = _ensure_font(filename)
        if fetched:
            return ImageFont.truetype(fetched, size)
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _draw_centered_text(draw: ImageDraw.ImageDraw, text: str, box: tuple[int, int, int, int], font, fill, shadow_color=None):
    x1, y1, x2, y2 = box
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = x1 + (x2 - x1 - tw) // 2
    ty = y1 + (y2 - y1 - th) // 2 - bbox[1]
    if shadow_color:
        draw.text((tx + 3, ty + 3), text, fill=shadow_color, font=font)
    draw.text((tx, ty), text, fill=fill, font=font)


def _draw_sticker_tile(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    w: int,
    h: int,
    name: str,
    badge: str,
    accent_rgba,
    secondary_rgba,
    card_rgba,
    text_color,
    font_item,
    font_badge,
    is_final: bool = False,
    is_preferred: bool = False,
):
    outline = accent_rgba if (is_final or is_preferred) else secondary_rgba
    draw.rounded_rectangle([x, y, x + w, y + h], radius=12, fill=card_rgba, outline=outline, width=3 if is_final else 2)

    # Truncate long names cleanly
    display_name = name if len(name) <= 16 else name[:15] + "…"
    _draw_centered_text(draw, display_name, (x + 8, y + 6, x + w - 8, y + h - 28), font_item, text_color)

    # Bottom pill badge (count or FINAL)
    if badge:
        pill_w = min(w - 20, 110)
        px1 = x + (w - pill_w) // 2
        py1 = y + h - 32
        pill_fill = accent_rgba if is_final else secondary_rgba
        draw.rounded_rectangle([px1, py1, px1 + pill_w, py1 + 24], radius=10, fill=pill_fill)
        _draw_centered_text(draw, badge, (px1, py1, px1 + pill_w, py1 + 24), font_badge, "#FFFFFF")


def render_have_need_card(
    merged: dict,
    theme_id: str = "palette_01",
    show_final_badge: bool = True,
    title: str = "HAVE & NEED",
    max_items: int = 12,
) -> io.BytesIO:
    themes = load_themes()
    theme = next((t for t in themes if t.get("id") == theme_id), None)

    if theme:
        colors = theme.get("colors", {})
        bg_hex = colors.get("bg", "#13131A")
        card_hex = colors.get("card_bg", "#1E1E28")
        text_color = colors.get("text", "#FFFFFF")
        accent = colors.get("accent", "#9B59B6")
        secondary = colors.get("secondary", "#6C2DC7")
        asset_file = theme.get("asset_file", f"{theme_id}.png")
    else:
        bg_hex, card_hex, text_color, accent, secondary = "#13131A", "#1E1E28", "#FFFFFF", "#9B59B6", "#6C2DC7"
        asset_file = f"{theme_id}.png"

    width, height = 1600, 900
    bg_path = os.path.join(THEMES_DIR, asset_file)

    if os.path.exists(bg_path):
        base = Image.open(bg_path).convert("RGBA").resize((width, height))
    else:
        base = Image.new("RGBA", (width, height), _hex_to_rgba(bg_hex, 255))

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    is_light = card_hex.upper() == "#FFFFFF"
    panel_fill = _hex_to_rgba(card_hex, 115 if is_light else 95)
    header_fill = _hex_to_rgba(card_hex, 175 if is_light else 155)
    tile_fill = _hex_to_rgba(card_hex, 195 if is_light else 165)
    accent_rgba = _hex_to_rgba(accent, 255)
    secondary_rgba = _hex_to_rgba(secondary, 255)
    shadow_rgba = (0, 0, 0, 140) if not is_light else (0, 0, 0, 60)

    title_font_file = THEME_TITLE_FONTS.get(theme_id, "Bangers-Regular.ttf")
    body_font_file = "Poppins-Medium.ttf"

    font_title = _get_font(64, title_font_file, bold=True)
    font_hdr = _get_font(38, title_font_file, bold=True)
    font_item = _get_font(20, body_font_file, bold=False)
    font_badge = _get_font(15, body_font_file, bold=True)
    font_small = _get_font(18, body_font_file, bold=False)

    pad_x = 110
    # Centered Header bar
    hdr_box = (pad_x, 58, width - pad_x, 148)
    draw.rounded_rectangle(hdr_box, radius=18, fill=header_fill, outline=accent_rgba, width=4)
    _draw_centered_text(draw, title.upper(), hdr_box, font_title, text_color, shadow_rgba)

    mid = width // 2

    # Left Panel: I HAVE (2x6 grid of tiles)
    left_box = (pad_x, 170, mid - 18, height - 92)
    draw.rounded_rectangle(left_box, radius=16, fill=panel_fill, outline=accent_rgba, width=3)
    _draw_centered_text(draw, "I HAVE (DUPES)", (left_box[0], left_box[1] + 10, left_box[2], left_box[1] + 58), font_hdr, accent, shadow_rgba)

    sorted_dupes = sorted(merged.get("dupes", {}).items(), key=lambda x: (-x[1], x[0]))[:max_items]
    cols, tile_gap = 2, 16
    inner_w = (left_box[2] - left_box[0]) - 40
    tile_w = (inner_w - tile_gap * (cols - 1)) // cols
    tile_h = 80
    start_x = left_box[0] + 20
    start_y = left_box[1] + 74

    if sorted_dupes:
        for i, (name, count) in enumerate(sorted_dupes):
            r, c = divmod(i, cols)
            _draw_sticker_tile(
                draw,
                start_x + c * (tile_w + tile_gap),
                start_y + r * (tile_h + 12),
                tile_w,
                tile_h,
                name,
                f"×{count}",
                accent_rgba,
                secondary_rgba,
                tile_fill,
                text_color,
                font_item,
                font_badge,
                is_preferred=name in merged.get("preferred", []),
            )
    else:
        _draw_centered_text(draw, "No duplicates saved.", (left_box[0], start_y, left_box[2], start_y + 120), font_item, text_color)

    # Right Panel: I NEED (2x6 grid of tiles)
    right_box = (mid + 18, 170, width - pad_x, height - 92)
    draw.rounded_rectangle(right_box, radius=16, fill=panel_fill, outline=secondary_rgba, width=3)
    _draw_centered_text(draw, "I NEED (MISSING)", (right_box[0], right_box[1] + 10, right_box[2], right_box[1] + 58), font_hdr, accent, shadow_rgba)

    prefs = set(merged.get("preferred", []))
    finals = set(merged.get("final_for_set", [])) if show_final_badge else set()
    sorted_missing = sorted(
        merged.get("missing", []),
        key=lambda s: (0 if s in finals else 1, 0 if s in prefs else 1, s),
    )[:max_items]

    r_start_x = right_box[0] + 20
    if sorted_missing:
        for i, name in enumerate(sorted_missing):
            r, c = divmod(i, cols)
            badge = "FINAL!" if name in finals else ("♥ PREF" if name in prefs else "NEED")
            _draw_sticker_tile(
                draw,
                r_start_x + c * (tile_w + tile_gap),
                start_y + r * (tile_h + 12),
                tile_w,
                tile_h,
                name,
                badge,
                accent_rgba,
                secondary_rgba,
                tile_fill,
                text_color,
                font_item,
                font_badge,
                is_final=name in finals,
                is_preferred=name in prefs,
            )
    else:
        _draw_centered_text(draw, "Album complete!", (right_box[0], start_y, right_box[2], start_y + 120), font_item, accent)

    # Centered footer
    _draw_centered_text(draw, "Generated with BotGo!  •  1:1 Trades Welcome", (pad_x, height - 80, width - pad_x, height - 42), font_small, text_color, shadow_rgba)

    img = Image.alpha_composite(base, overlay)
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf
