import io
import json
import os
from PIL import Image, ImageDraw, ImageFont

THEMES_DIR = os.path.join("assets", "themes")
THEMES_JSON = os.path.join(THEMES_DIR, "themes.json")


def load_themes() -> list[dict]:
    if os.path.exists(THEMES_JSON):
        with open(THEMES_JSON, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else data.get("themes", [])
    # Fallback theme if themes.json isn't uploaded yet
    return [
        {
            "id": "palette_01",
            "name": "Stealth Dark",
            "file": "palette_01.png",
            "bg_color": "#13131A",
            "text_color": "#FFFFFF",
            "accent_color": "#9B59B6",
            "secondary_color": "#2C2C3A",
        }
    ]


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
    theme = next((t for t in themes if t.get("id") == theme_id), themes[0])

    width, height = 1080, 1080
    bg_path = os.path.join(THEMES_DIR, theme.get("file", f"{theme_id}.png"))

    if os.path.exists(bg_path):
        img = Image.open(bg_path).convert("RGBA").resize((width, height))
    else:
        img = Image.new("RGBA", (width, height), theme.get("bg_color", "#13131A"))

    draw = ImageDraw.Draw(img)
    text_color = theme.get("text_color", "#FFFFFF")
    accent = theme.get("accent_color", "#9B59B6")
    panel_fill = (18, 18, 26, 210)  # Semi-transparent dark card backing

    font_title = _get_font(56, bold=True)
    font_hdr = _get_font(34, bold=True)
    font_item = _get_font(26, bold=False)
    font_small = _get_font(20, bold=False)

    # Header
    draw.rectangle([40, 36, width - 40, 128], fill=panel_fill, outline=accent, width=3)
    draw.text((70, 52), title.upper(), fill=text_color, font=font_title)

    # Left Panel: I HAVE
    draw.rectangle([40, 160, 525, height - 80], fill=panel_fill, outline=accent, width=3)
    draw.text((68, 182), "I HAVE (DUPES)", fill=accent, font=font_hdr)

    sorted_dupes = sorted(merged.get("dupes", {}).items(), key=lambda x: (-x[1], x[0]))[:max_items]
    y = 242
    for name, count in sorted_dupes:
        prefix = "♥ " if name in merged.get("preferred", []) else "• "
        draw.text((68, y), f"{prefix}{name}  ×{count}", fill=text_color, font=font_item)
        y += 58

    if not sorted_dupes:
        draw.text((68, y), "No duplicates saved.", fill="#AAAAAA", font=font_item)

    # Right Panel: I NEED
    draw.rectangle([555, 160, width - 40, height - 80], fill=panel_fill, outline=accent, width=3)
    draw.text((583, 182), "I NEED (MISSING)", fill=accent, font=font_hdr)

    # Pin preferred & final-for-set stickers to the top
    prefs = set(merged.get("preferred", []))
    finals = set(merged.get("final_for_set", [])) if show_final_badge else set()
    sorted_missing = sorted(
        merged.get("missing", []),
        key=lambda s: (0 if s in finals else 1, 0 if s in prefs else 1, s),
    )[:max_items]

    y = 242
    for name in sorted_missing:
        badge = ""
        if name in finals:
            badge += " [FINAL]"
        if name in prefs:
            badge = "♥ " + name + badge
        else:
            badge = "• " + name + badge
        draw.text((583, y), badge, fill=text_color, font=font_item)
        y += 58

    if not sorted_missing:
        draw.text((583, y), "Album complete!", fill="#6CE5B1", font=font_item)

    # Footer (no account names printed)
    draw.text((48, height - 56), "Generated with BotGo!  •  1:1 Trades Welcome", fill="#CCCCCC", font=font_small)

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf
