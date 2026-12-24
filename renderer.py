import json
import os
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont

with open("themes.json", "r", encoding="utf-8") as f:
    THEMES_DATA = json.load(f)

PALETTES = {p["id"]: p for p in THEMES_DATA["color_palettes"]}
FONTS_BOLD = {f["id"]: f for f in THEMES_DATA["typography_presets"]["bold_and_comic"]}
FONTS_REFINED = {f["id"]: f for f in THEMES_DATA["typography_presets"]["refined_and_feminine_non_bold"]}
ALL_FONTS = {**FONTS_BOLD, **FONTS_REFINED}

# Map font google_font names to your assets/fonts/ filenames
def load_font(font_id: str, size: int):
    font_meta = ALL_FONTS.get(font_id)
    if font_meta:
        filename = font_meta["google_font"].replace(" ", "") + "-Regular.ttf"
        path = os.path.join("assets", "fonts", filename)
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    # Safe fallback so it never crashes during testing tonight
    try:
        return ImageFont.truetype("DejaVuSans-Bold.ttf", size)
    except OSError:
        return ImageFont.load_default()

def hex_to_rgb(hex_str: str):
    hex_str = hex_str.lstrip("#")
    return tuple(int(hex_str[i:i+2], 16) for i in (0, 2, 4))

def render_trade_card(
    player_name: str,
    sends_used: int,
    offering: list[str],
    seeking: list[str],
    palette_id: str = "palette_07",
    font_id: str = "bold_impact",
) -> BytesIO:
    palette = PALETTES.get(palette_id, PALETTES["palette_07"])
    colors = palette["colors"]
    bg_path = os.path.join("assets", "themes", palette["asset_file"])

    # Load background PNG (fallback to solid color if path differs)
    if os.path.exists(bg_path):
        img = Image.open(bg_path).convert("RGBA").resize((1280, 720))
    else:
        img = Image.new("RGBA", (1280, 720), hex_to_rgb(colors["bg"]) + (255,))

    draw = ImageDraw.Draw(img, "RGBA")

    title_font = load_font(font_id, 54)
    header_font = load_font("classic_narrative", 30)
    body_font = load_font("airy_modern", 26)

    text_color = hex_to_rgb(colors["text"])
    accent_color = hex_to_rgb(colors["accent"])
    card_bg = hex_to_rgb(colors["card_bg"]) + (215,)  # Semi-transparent dark/light box

    # Header Title & Sends Badge
    draw.text((110, 85), f"{player_name.upper()} • 1:1 TRADES", fill=text_color, font=title_font)
    sends_text = f"SENDS: {5 - sends_used}/5 LEFT"
    draw.rounded_rectangle([940, 88, 1170, 148], radius=14, fill=accent_color)
    draw.text((965, 102), sends_text, fill=(10, 10, 15) if colors["accent"] in ("#39FF14", "#FFC72C", "#7CE8FF") else (255, 255, 255), font=header_font)

    # Adaptive padding/density from themes.json
    total_items = max(len(offering), len(seeking))
    if total_items <= 3:
        line_gap = 64
    elif total_items <= 8:
        line_gap = 46
    else:
        line_gap = 34

    # Left Panel: OFFERING
    draw.rounded_rectangle([100, 185, 620, 620], radius=20, fill=card_bg, outline=accent_color, width=3)
    draw.text((130, 205), "OFFERING (DUPES)", fill=accent_color, font=header_font)
    for i, item in enumerate(offering[:10]):
        draw.text((130, 260 + i * line_gap), f"• {item}", fill=text_color, font=body_font)

    # Right Panel: SEEKING
    draw.rounded_rectangle([660, 185, 1180, 620], radius=20, fill=card_bg, outline=hex_to_rgb(colors["secondary"]), width=3)
    draw.text((690, 205), "SEEKING (NEED)", fill=hex_to_rgb(colors["secondary"]), font=header_font)
    for i, item in enumerate(seeking[:10]):
        draw.text((690, 260 + i * line_gap), f"• {item}", fill=text_color, font=body_font)

    out = BytesIO()
    img.convert("RGB").save(out, format="PNG")
    out.seek(0)
    return out
