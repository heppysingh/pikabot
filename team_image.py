import io
import os
import requests
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw

import config

ICONS_DIR = os.path.join(config.BASE_DIR, "icons_cache")
os.makedirs(ICONS_DIR, exist_ok=True)


def _fetch_icon_path(pokemon_id: int) -> str | None:
    path = os.path.join(ICONS_DIR, f"{pokemon_id}.png")
    if os.path.isfile(path):
        return path

    url = config.ICON_URL_TEMPLATE.format(id=pokemon_id)
    try:
        resp = requests.get(url, timeout=8)
        if resp.status_code == 200 and resp.content:
            with open(path, "wb") as f:
                f.write(resp.content)
            return path
    except requests.RequestException:
        pass
    return None


def build_team_image(team: list[dict]) -> io.BytesIO | None:
    """
    Composite up to 6 classic mini Pokemon icons into a single crisp PNG image
    using a 3x2 party grid layout. Icons are cached locally for instant reuse.
    """
    if not team:
        return None

    team = team[: config.MAX_TEAM_SIZE]
    pids = [m["pokemon_id"] for m in team]

    # Download any uncached icons in parallel
    with ThreadPoolExecutor(max_workers=6) as ex:
        paths = list(ex.map(_fetch_icon_path, pids))

    # Layout: 3 columns x 2 rows (or 1 row if <= 3 Pokemon)
    cols = min(3, len(team))
    rows = 1 if len(team) <= 3 else 2
    slot_w, slot_h = 120, 100
    pad = 12
    img_w = cols * slot_w + (cols + 1) * pad
    img_h = rows * slot_h + (rows + 1) * pad

    canvas = Image.new("RGBA", (img_w, img_h), (24, 28, 38, 255))
    draw = ImageDraw.Draw(canvas)

    for idx, (mon, path) in enumerate(zip(team, paths)):
        r = idx // 3
        c = idx % 3
        x0 = pad + c * (slot_w + pad)
        y0 = pad + r * (slot_h + pad)
        x1 = x0 + slot_w
        y1 = y0 + slot_h

        # Subtle party slot box
        border_color = (245, 200, 66, 255) if mon.get("is_shiny") else (62, 72, 96, 255)
        draw.rounded_rectangle([x0, y0, x1, y1], radius=10, fill=(36, 42, 58, 255), outline=border_color, width=2)

        if path and os.path.isfile(path):
            try:
                icon = Image.open(path).convert("RGBA")
                # Trim transparent margins so small Pokemon sit nicely centered
                bbox = icon.getbbox()
                if bbox:
                    icon = icon.crop(bbox)
                # Crisp 2x pixel-art upscale capped to slot size
                scale = 2
                nw, nh = icon.width * scale, icon.height * scale
                if nw > slot_w - 16 or nh > slot_h - 16:
                    ratio = min((slot_w - 16) / icon.width, (slot_h - 16) / icon.height)
                    nw = max(1, int(icon.width * ratio))
                    nh = max(1, int(icon.height * ratio))
                icon = icon.resize((nw, nh), Image.NEAREST)
                ix = x0 + (slot_w - nw) // 2
                iy = y0 + (slot_h - nh) // 2
                canvas.paste(icon, (ix, iy), icon)
            except OSError:
                pass

    buf = io.BytesIO()
    canvas.save(buf, format="PNG")
    buf.seek(0)
    return buf
