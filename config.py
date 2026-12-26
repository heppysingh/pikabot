import os

# Telegram Bot API Token

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not BOT_TOKEN:
    raise RuntimeError("TELEGRAM_BOT_TOKEN environment variable is not set")


# Allowed group chat IDs for spawning and group games
ALLOWED_CHATS = {
    -1005780053691,
    -1003969681826,
}

# Local sprites directory (optional fallback if user clones PokeAPI/sprites to ~/sprites)
LOCAL_SPRITES_DIR = os.path.expanduser("~/sprites/sprites/pokemon")

# PokeAPI sprites raw GitHub URLs
SPRITE_URL_TEMPLATE = (
    "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/{id}.png"
)
SHINY_SPRITE_URL_TEMPLATE = (
    "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/shiny/{id}.png"
)
ICON_URL_TEMPLATE = (
    "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/versions/generation-vii/icons/{id}.png"
)

# Gameplay settings
SPAWN_EVERY_N_MESSAGES = 10
SHINY_CHANCE = 0.02  # 2% chance for a shiny spawn
MAX_POKEMON_ID = 151  # Gen 1 by default (can increase up to 1025)
MAX_TEAM_SIZE = 6

# Auction settings
AUCTION_DURATION_SECONDS = 300       # 5 minutes per auction
AUCTION_MIN_INTERVAL_SECONDS = 1800  # 30 minutes minimum between auctions
AUCTION_MAX_INTERVAL_SECONDS = 3600  # 60 minutes maximum between auctions
AUCTION_SHINY_CHANCE = 0.03          # 3% shiny chance in auctions

# Starter choices for /start
STARTERS = [
    {"id": 1, "name": "Bulbasaur", "type": "Grass"},
    {"id": 4, "name": "Charmander", "type": "Fire"},
    {"id": 7, "name": "Squirtle", "type": "Water"},
]

# Database and cache paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "pokebot.db")
CACHE_PATH = os.path.join(BASE_DIR, "pokemon_cache.json")
