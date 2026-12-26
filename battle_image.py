import io
import os
import requests
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw

import config

SPRITES_DIR = os.path.join(config.BASE_DIR, "sprites_cache")
os.makedirs(SPRITES_DIR, exist_ok=True)


def _fetch_sprite_path(pokemon_id: int, back: bool = False, shiny: bool = False) -> str | None:
    suffix = ("_back" if back else "_front") + ("_shiny" if shiny else "")
    path = os.path.join(SPRITES_DIR, f"{pokemon_id}{suffix}.png")
    if os.path.isfile(path):
        return path

    parts = ["https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon"]
    if back:
        parts.append("back")
    if shiny:
        parts.append("shiny")
    parts.append(f"{pokemon_id}.png")
    url = "/".join(parts)

    try:
        resp = requests.get(url, timeout=8)
        if resp.status_code == 200 and resp.content:
            with open(path, "wb") as f:
                f.write(resp.content)
            return path
    except requests.RequestException:
        pass

    # Fallback to front sprite if back sprite isn't available
    if back:
        return _fetch_sprite_path(pokemon_id, back=False, shiny=shiny)
    return None


def _paste_scaled(canvas: Image.Image, path: str | None, center_x: int, bottom_y: int, target_size: int = 128):
    if not path or not os.path.isfile(path):
        return
    try:
        spr = Image.open(path).convert("RGBA")
        bbox = spr.getbbox()
        if bbox:
            spr = spr.crop(bbox)
        scale = max(1, min(3, target_size // max(1, max(spr.width, spr.height))))
        nw, nh = spr.width * scale, spr.height * scale
        if nw > target_size or nh > target_size:
            ratio = min(target_size / spr.width, target_size / spr.height)
            nw = max(1, int(spr.width * ratio))
            nh = max(1, int(spr.height * ratio))
        spr = spr.resize((nw, nh), Image.NEAREST)
        canvas.paste(spr, (center_x - nw // 2, bottom_y - nh), spr)
    except OSError:
        pass


def _fetch_url_path(url: str) -> str | None:
    safe_name = "tr_" + url.rsplit("/", 1)[-1]
    path = os.path.join(SPRITES_DIR, safe_name)
    if os.path.isfile(path):
        return path
    try:
        resp = requests.get(url, timeout=8)
        if resp.status_code == 200 and resp.content:
            with open(path, "wb") as f:
                f.write(resp.content)
            return path
    except requests.RequestException:
        pass
    return None


def _mega_slug(name: str) -> str | None:
    """Convert 'Mega Charizard X' -> 'charizard-megax', 'Mega Gengar' -> 'gengar-mega'."""
    low = (name or "").lower().strip()
    if not low.startswith("mega "):
        return None
    rest = low[5:].strip().split()
    if len(rest) == 2 and rest[1] in ("x", "y"):
        return f"{rest[0]}-mega{rest[1]}"
    return f"{rest[0]}-mega"


def _fetch_mega_sprite_path(name: str, back: bool = False) -> str | None:
    slug = _mega_slug(name)
    if not slug:
        return None
    folder = "gen5-back" if back else "gen5"
    path = os.path.join(SPRITES_DIR, f"mega_{slug}_{'back' if back else 'front'}.png")
    if os.path.isfile(path):
        return path
    url = f"https://play.pokemonshowdown.com/sprites/{folder}/{slug}.png"
    try:
        resp = requests.get(url, timeout=8)
        if resp.status_code == 200 and resp.content:
            with open(path, "wb") as f:
                f.write(resp.content)
            return path
    except requests.RequestException:
        pass
    return None


def build_battle_image(
    p1_mon: dict,
    p2_mon: dict,
    trainer_sprite_url: str | None = None,
    player_sprite_url: str | None = None,
) -> io.BytesIO | None:
    """
    Create a single classic Pokemon battle scene PNG:
    - p1_mon (bottom-left, back sprite) + optional player_sprite_url beside it
    - p2_mon (top-right, front sprite) + optional trainer_sprite_url beside it
    """
    w, h = 420, 220
    canvas = Image.new("RGBA", (w, h), (135, 206, 235, 255))
    draw = ImageDraw.Draw(canvas)

    # Sky & ground bands
    draw.rectangle([0, 0, w, 120], fill=(120, 195, 235, 255))
    draw.rectangle([0, 120, w, h], fill=(104, 178, 92, 255))
    draw.rectangle([0, 120, w, 126], fill=(84, 152, 74, 255))

    # Battle platforms (ellipses)
    draw.ellipse([220, 96, 405, 138], fill=(168, 214, 132, 255), outline=(92, 138, 72, 255), width=2)
    draw.ellipse([15, 170, 210, 214], fill=(150, 204, 118, 255), outline=(82, 128, 64, 255), width=2)

    # Fetch sprites in parallel (cached locally)
    def _get_mon_path(mon: dict, back: bool) -> str | None:
        if mon.get("mega_evolved"):
            mp = _fetch_mega_sprite_path(mon.get("name", ""), back=back)
            if mp:
                return mp
        return _fetch_sprite_path(mon["pokemon_id"], back, bool(mon.get("is_shiny")))

    with ThreadPoolExecutor(max_workers=4) as ex:
        f1 = ex.submit(_get_mon_path, p1_mon, True)
        f2 = ex.submit(_get_mon_path, p2_mon, False)
        ft = ex.submit(_fetch_url_path, trainer_sprite_url) if trainer_sprite_url else None
        fp = ex.submit(_fetch_url_path, player_sprite_url) if player_sprite_url else None
        path1, path2 = f1.result(), f2.result()
        patht = ft.result() if ft else None
        pathp = fp.result() if fp else None

    if patht:
        _paste_scaled(canvas, patht, center_x=378, bottom_y=124, target_size=90)
        _paste_scaled(canvas, path2, center_x=290, bottom_y=124, target_size=108)
    else:
        _paste_scaled(canvas, path2, center_x=315, bottom_y=124, target_size=112)

    if pathp:
        _paste_scaled(canvas, pathp, center_x=52, bottom_y=204, target_size=92)
        _paste_scaled(canvas, path1, center_x=136, bottom_y=200, target_size=116)
    else:
        _paste_scaled(canvas, path1, center_x=110, bottom_y=200, target_size=124)

    buf = io.BytesIO()
    canvas.save(buf, format="PNG")
    buf.seek(0)
    return buf
