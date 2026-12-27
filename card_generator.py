import io
import json
import os
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
THEMES_DIR = os.path.join(BASE_DIR, "assets", "themes")
THEMES_JSON = os.path.join(THEMES_DIR, "themes.json")


def _hex_to_rgba(hex_str: str, alpha: int = 255) -> tuple[int, int, int, int]:
    h = hex_str.lstrip("#")
    if len(h) == 6:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)
    return (19, 19, 26, alpha)


def load_themes() -> list[dict]:
    if os.path.exists(THEMES_JSON):
        with open(THEMES_JSON, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("color_palettes", [])
    return []


def _get_font(size: int, bold: bool = False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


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

    # 16:9 widescreen canvas matching themes.json aspect_ratio_lock
    width, height = 1600, 900
    bg_path = os.path.join(THEMES_DIR, asset_file)

    if os.path.exists(bg_path):
        base = Image.open(bg_path).convert("RGBA").resize((width, height))
    else:
        base = Image.new("RGBA", (width, height), _hex_to_rgba(bg_hex, 255))

    # Draw translucent comic panels onto an overlay layer so alpha blends properly
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    panel_fill = _hex_to_rgba(card_hex, 195)   # Translucent so background art shows through
    header_fill = _hex_to_rgba(card_hex, 225)
    accent_rgba = _hex_to_rgba(accent, 255)
    secondary_rgba = _hex_to_rgba(secondary, 255)

    font_title = _get_font(48, bold=True)
    font_hdr = _get_font(30, bold=True)
    font_item = _get_font(24, bold=False)
    font_small = _get_font(18, bold=False)

    # Header bar
    draw.rounded_rectangle([40, 28, width - 40, 110], radius=14, fill=header_fill, outline=accent_rgba, width=4)
    draw.text((70, 42), title.upper(), fill=text_color, font=font_title)

    # Left Panel: I HAVE
    draw.rounded_rectangle([40, 134, 780, height - 62], radius=14, fill=panel_fill, outline=accent_rgba, width=3)
    draw.text((68, 152), "I HAVE (DUPES)", fill=accent, font=font_hdr)

    sorted_dupes = sorted(merged.get("dupes", {}).items(), key=lambda x: (-x[1], x[0]))[:max_items]
    y = 204
    for name, count in sorted_dupes:
        prefix = "♥ " if name in merged.get("preferred", []) else "• "
        draw.text((68, y), f"{prefix}{name}  ×{count}", fill=text_color, font=font_item)
        y += 50

    if not sorted_dupes:
        draw.text((68, y), "No duplicates saved.", fill=text_color, font=font_item)

    # Right Panel: I NEED
    draw.rounded_rectangle([820, 134, width - 40, height - 62], radius=14, fill=panel_fill, outline=secondary_rgba, width=3)
    draw.text((848, 152), "I NEED (MISSING)", fill=accent, font=font_hdr)

    prefs = set(merged.get("preferred", []))
    finals = set(merged.get("final_for_set", [])) if show_final_badge else set()
    sorted_missing = sorted(
        merged.get("missing", []),
        key=lambda s: (0 if s in finals else 1, 0 if s in prefs else 1, s),
    )[:max_items]

    y = 204
    for name in sorted_missing:
        badge = " [FINAL]" if name in finals else ""
        prefix = "♥ " if name in prefs else "• "
        draw.text((848, y), f"{prefix}{name}{badge}", fill=text_color, font=font_item)
        y += 50

    if not sorted_missing:
        draw.text((848, y), "Album complete!", fill=accent, font=font_item)

    # Footer
    draw.text((48, height - 46), "Generated with BotGo!  •  1:1 Trades Welcome", fill=text_color, font=font_small)

    img = Image.alpha_composite(base, overlay)
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf
