import json
import os
import random
import requests

import config

# Fallback built-in data for starters and a few classics in case PokeAPI is unreachable
FALLBACK_POKEMON = {
    1: {"id": 1, "name": "Bulbasaur", "types": ["grass", "poison"], "hp": 45, "atk": 49, "def": 49, "spd": 45},
    4: {"id": 4, "name": "Charmander", "types": ["fire"], "hp": 39, "atk": 52, "def": 43, "spd": 65},
    7: {"id": 7, "name": "Squirtle", "types": ["water"], "hp": 44, "atk": 48, "def": 65, "spd": 43},
    25: {"id": 25, "name": "Pikachu", "types": ["electric"], "hp": 35, "atk": 55, "def": 40, "spd": 90},
    94: {"id": 94, "name": "Gengar", "types": ["ghost", "poison"], "hp": 60, "atk": 65, "def": 60, "spd": 110},
    133: {"id": 133, "name": "Eevee", "types": ["normal"], "hp": 55, "atk": 55, "def": 50, "spd": 55},
    143: {"id": 143, "name": "Snorlax", "types": ["normal"], "hp": 160, "atk": 110, "def": 65, "spd": 30},
    149: {"id": 149, "name": "Dragonite", "types": ["dragon", "flying"], "hp": 91, "atk": 134, "def": 95, "spd": 80},
    150: {"id": 150, "name": "Mewtwo", "types": ["psychic"], "hp": 106, "atk": 110, "def": 90, "spd": 130},
}

_cache = {}


def _load_cache():
    global _cache
    if os.path.exists(config.CACHE_PATH):
        try:
            with open(config.CACHE_PATH, "r", encoding="utf-8") as f:
                _cache = json.load(f)
        except (OSError, json.JSONDecodeError):
            _cache = {}


def _save_cache():
    try:
        with open(config.CACHE_PATH, "w", encoding="utf-8") as f:
            json.dump(_cache, f, indent=2)
    except OSError:
        pass


_load_cache()


def get_pokemon(pokemon_id: int) -> dict:
    """Fetch pokemon info from cache, PokeAPI, or fallback dict."""
    key = str(pokemon_id)
    if key in _cache:
        return _cache[key]

    try:
        resp = requests.get(f"https://pokeapi.co/api/v2/pokemon/{pokemon_id}", timeout=8)
        if resp.status_code == 200:
            data = resp.json()
            stats = {s["stat"]["name"]: s["base_stat"] for s in data["stats"]}
            info = {
                "id": data["id"],
                "name": data["name"].capitalize(),
                "types": [t["type"]["name"] for t in data["types"]],
                "hp": stats.get("hp", 50),
                "atk": stats.get("attack", 50),
                "def": stats.get("defense", 50),
                "spd": stats.get("speed", 50),
            }
            _cache[key] = info
            _save_cache()
            return info
    except requests.RequestException:
        pass

    if pokemon_id in FALLBACK_POKEMON:
        return FALLBACK_POKEMON[pokemon_id]

    return {
        "id": pokemon_id,
        "name": f"Pokemon-{pokemon_id}",
        "types": ["normal"],
        "hp": 50,
        "atk": 50,
        "def": 50,
        "spd": 50,
    }


def get_sprite(pokemon_id: int, is_shiny: bool = False):
    """
    Returns a tuple (kind, value):
      - ("file", local_path) if present in ~/sprites
      - ("url", raw_github_url) otherwise
    """
    if is_shiny:
        local_path = os.path.join(config.LOCAL_SPRITES_DIR, "shiny", f"{pokemon_id}.png")
        url = config.SHINY_SPRITE_URL_TEMPLATE.format(id=pokemon_id)
    else:
        local_path = os.path.join(config.LOCAL_SPRITES_DIR, f"{pokemon_id}.png")
        url = config.SPRITE_URL_TEMPLATE.format(id=pokemon_id)

    if os.path.isfile(local_path):
        return ("file", local_path)
    return ("url", url)


def random_wild_pokemon(min_id: int = 1, max_id: int | None = None) -> tuple[dict, int, bool]:
    """Return (pokemon_info, level, is_shiny) within the given Pokedex ID range."""
    hi = max_id if max_id is not None else config.MAX_POKEMON_ID
    pid = random.randint(min_id, hi)
    info = get_pokemon(pid)
    level = random.randint(5, 35)
    is_shiny = random.random() < config.SHINY_CHANCE
    return info, level, is_shiny


def calc_stats(base: dict, level: int) -> dict:
    """Simple Gen-like stat scaling."""
    max_hp = int(((2 * base["hp"]) * level) / 100) + level + 10
    atk = int(((2 * base["atk"]) * level) / 100) + 5
    defense = int(((2 * base["def"]) * level) / 100) + 5
    spd = int(((2 * base["spd"]) * level) / 100) + 5
    return {"max_hp": max_hp, "hp": max_hp, "atk": atk, "def": defense, "spd": spd}
