# Type effectiveness chart (attacker_type -> {defender_type: multiplier})
TYPE_CHART = {
    "normal": {"rock": 0.5, "ghost": 0.0, "steel": 0.5},
    "fire": {"fire": 0.5, "water": 0.5, "grass": 2.0, "ice": 2.0, "bug": 2.0, "rock": 0.5, "dragon": 0.5, "steel": 2.0},
    "water": {"fire": 2.0, "water": 0.5, "grass": 0.5, "ground": 2.0, "rock": 2.0, "dragon": 0.5},
    "electric": {"water": 2.0, "electric": 0.5, "grass": 0.5, "ground": 0.0, "flying": 2.0, "dragon": 0.5},
    "grass": {"fire": 0.5, "water": 2.0, "grass": 0.5, "poison": 0.5, "ground": 2.0, "flying": 0.5, "bug": 0.5, "rock": 2.0, "dragon": 0.5, "steel": 0.5},
    "ice": {"fire": 0.5, "water": 0.5, "grass": 2.0, "ice": 0.5, "ground": 2.0, "flying": 2.0, "dragon": 2.0, "steel": 0.5},
    "fighting": {"normal": 2.0, "ice": 2.0, "poison": 0.5, "flying": 0.5, "psychic": 0.5, "bug": 0.5, "rock": 2.0, "ghost": 0.0, "dark": 2.0, "steel": 2.0, "fairy": 0.5},
    "poison": {"grass": 2.0, "poison": 0.5, "ground": 0.5, "rock": 0.5, "ghost": 0.5, "steel": 0.0, "fairy": 2.0},
    "ground": {"fire": 2.0, "electric": 2.0, "grass": 0.5, "poison": 2.0, "flying": 0.0, "bug": 0.5, "rock": 2.0, "steel": 2.0},
    "flying": {"electric": 0.5, "grass": 2.0, "fighting": 2.0, "bug": 2.0, "rock": 0.5, "steel": 0.5},
    "psychic": {"fighting": 2.0, "poison": 2.0, "psychic": 0.5, "dark": 0.0, "steel": 0.5},
    "bug": {"fire": 0.5, "grass": 2.0, "fighting": 0.5, "poison": 0.5, "flying": 0.5, "psychic": 2.0, "ghost": 0.5, "dark": 2.0, "steel": 0.5, "fairy": 0.5},
    "rock": {"fire": 2.0, "ice": 2.0, "fighting": 0.5, "ground": 0.5, "flying": 2.0, "bug": 2.0, "steel": 0.5},
    "ghost": {"normal": 0.0, "psychic": 2.0, "ghost": 2.0, "dark": 0.5},
    "dragon": {"dragon": 2.0, "steel": 0.5, "fairy": 0.0},
    "dark": {"fighting": 0.5, "psychic": 2.0, "ghost": 2.0, "dark": 0.5, "fairy": 0.5},
    "steel": {"fire": 0.5, "water": 0.5, "electric": 0.5, "ice": 2.0, "rock": 2.0, "steel": 0.5, "fairy": 2.0},
    "fairy": {"fire": 0.5, "fighting": 2.0, "poison": 0.5, "dragon": 2.0, "dark": 2.0, "steel": 0.5},
}


def type_effectiveness(move_type: str, defender_types: list[str]) -> float:
    mult = 1.0
    row = TYPE_CHART.get(move_type.lower(), {})
    for dt in defender_types:
        mult *= row.get(dt.lower(), 1.0)
    return mult


# Moves grouped by type: (name, power, accuracy)
TYPE_MOVES = {
    "normal": [("Tackle", 40, 100), ("Quick Attack", 40, 100), ("Body Slam", 85, 100), ("Hyper Beam", 120, 80)],
    "fire": [("Ember", 40, 100), ("Flame Wheel", 60, 100), ("Flamethrower", 90, 100), ("Fire Blast", 110, 85)],
    "water": [("Water Gun", 40, 100), ("Bubble Beam", 65, 100), ("Surf", 90, 100), ("Hydro Pump", 110, 80)],
    "electric": [("Thunder Shock", 40, 100), ("Spark", 65, 100), ("Thunderbolt", 90, 100), ("Thunder", 110, 75)],
    "grass": [("Vine Whip", 45, 100), ("Razor Leaf", 55, 95), ("Energy Ball", 90, 100), ("Solar Beam", 120, 85)],
    "ice": [("Powder Snow", 40, 100), ("Icy Wind", 55, 95), ("Ice Beam", 90, 100), ("Blizzard", 110, 75)],
    "fighting": [("Karate Chop", 50, 100), ("Low Kick", 60, 100), ("Brick Break", 75, 100), ("Close Combat", 110, 85)],
    "poison": [("Poison Sting", 35, 100), ("Acid", 45, 100), ("Sludge Bomb", 90, 100), ("Gunk Shot", 110, 80)],
    "ground": [("Mud-Slap", 40, 100), ("Bulldoze", 60, 100), ("Dig", 80, 100), ("Earthquake", 100, 100)],
    "flying": [("Peck", 40, 100), ("Wing Attack", 60, 100), ("Air Slash", 75, 95), ("Brave Bird", 110, 85)],
    "psychic": [("Confusion", 50, 100), ("Psybeam", 65, 100), ("Psychic", 90, 100), ("Future Sight", 110, 85)],
    "bug": [("Bug Bite", 60, 100), ("X-Scissor", 80, 100), ("Signal Beam", 75, 100), ("Megahorn", 110, 85)],
    "rock": [("Rock Throw", 50, 90), ("Rock Slide", 75, 90), ("Stone Edge", 100, 80), ("Power Gem", 80, 100)],
    "ghost": [("Lick", 35, 100), ("Shadow Sneak", 40, 100), ("Shadow Ball", 80, 100), ("Hex", 65, 100)],
    "dragon": [("Twister", 45, 100), ("Dragon Breath", 60, 100), ("Dragon Claw", 80, 100), ("Outrage", 110, 85)],
    "dark": [("Bite", 60, 100), ("Feint Attack", 60, 100), ("Crunch", 80, 100), ("Dark Pulse", 80, 100)],
    "steel": [("Metal Claw", 50, 95), ("Iron Head", 80, 100), ("Flash Cannon", 80, 100), ("Meteor Mash", 95, 90)],
    "fairy": [("Fairy Wind", 40, 100), ("Disarming Voice", 45, 100), ("Dazzling Gleam", 80, 100), ("Moonblast", 95, 100)],
}


def get_moves_for_types(types: list[str], level: int = 10) -> list[dict]:
    """Return 4 moves tailored to the Pokemon's type(s) and level."""
    t1 = types[0].lower() if types else "normal"
    t2 = types[1].lower() if len(types) > 1 else None
    pool1 = TYPE_MOVES.get(t1, TYPE_MOVES["normal"])
    moves = [
        {"name": pool1[0][0], "type": t1, "power": pool1[0][1], "accuracy": pool1[0][2]},
    ]
    if level >= 20:
        moves.append({"name": pool1[2][0], "type": t1, "power": pool1[2][1], "accuracy": pool1[2][2]})
    else:
        moves.append({"name": pool1[1][0], "type": t1, "power": pool1[1][1], "accuracy": pool1[1][2]})

    if t2 and t2 in TYPE_MOVES:
        p2 = TYPE_MOVES[t2]
        idx = 2 if level >= 25 else 1
        moves.append({"name": p2[idx][0], "type": t2, "power": p2[idx][1], "accuracy": p2[idx][2]})
    else:
        moves.append({"name": pool1[3][0], "type": t1, "power": pool1[3][1], "accuracy": pool1[3][2]})

    # Always include a reliable Normal coverage move (or heavy hit)
    norm = TYPE_MOVES["normal"]
    nm = norm[2] if level >= 18 else norm[1]
    moves.append({"name": nm[0], "type": "normal", "power": nm[1], "accuracy": nm[2]})
    return moves


def learnable_move_at_level(types: list[str], level: int) -> dict | None:
    """Return a new move unlocked at specific milestone levels, if any."""
    milestones = {10: 1, 16: 2, 24: 3, 32: 2, 40: 3}
    idx = milestones.get(level)
    if idx is None:
        return None
    t1 = types[0].lower() if types else "normal"
    t2 = types[1].lower() if len(types) > 1 else None
    # Alternate primary/secondary type on later milestones
    move_type = t2 if (t2 and level in (16, 32) and t2 in TYPE_MOVES) else t1
    pool = TYPE_MOVES.get(move_type, TYPE_MOVES["normal"])
    m = pool[min(idx, len(pool) - 1)]
    return {"name": m[0], "type": move_type, "power": m[1], "accuracy": m[2]}


# Gen 1 level-based evolutions: pokemon_id -> (min_level, evolves_to_id)
EVOLUTIONS = {
    1: (16, 2),    # Bulbasaur -> Ivysaur
    2: (32, 3),    # Ivysaur -> Venusaur
    4: (16, 5),    # Charmander -> Charmeleon
    5: (36, 6),    # Charmeleon -> Charizard
    7: (16, 8),    # Squirtle -> Wartortle
    8: (36, 9),    # Wartortle -> Blastoise
    10: (7, 11),   # Caterpie -> Metapod
    11: (10, 12),  # Metapod -> Butterfree
    13: (7, 14),   # Weedle -> Kakuna
    14: (10, 15),  # Kakuna -> Beedrill
    16: (18, 17),  # Pidgey -> Pidgeotto
    17: (36, 18),  # Pidgeotto -> Pidgeot
    19: (20, 20),  # Rattata -> Raticate
    21: (20, 22),  # Spearow -> Fearow
    23: (22, 24),  # Ekans -> Arbok
    25: (22, 26),  # Pikachu -> Raichu
    27: (22, 28),  # Sandshrew -> Sandslash
    29: (16, 30),  # Nidoran-F -> Nidorina
    32: (16, 33),  # Nidoran-M -> Nidorino
    41: (22, 42),  # Zubat -> Golbat
    43: (21, 44),  # Oddish -> Gloom
    46: (24, 47),  # Paras -> Parasect
    48: (31, 49),  # Venonat -> Venomoth
    50: (26, 51),  # Diglett -> Dugtrio
    52: (28, 53),  # Meowth -> Persian
    54: (33, 55),  # Psyduck -> Golduck
    56: (28, 57),  # Mankey -> Primeape
    60: (25, 61),  # Poliwag -> Poliwhirl
    63: (16, 64),  # Abra -> Kadabra
    66: (28, 67),  # Machop -> Machoke
    69: (21, 70),  # Bellsprout -> Weepinbell
    72: (30, 73),  # Tentacool -> Tentacruel
    74: (25, 75),  # Geodude -> Graveler
    77: (40, 78),  # Ponyta -> Rapidash
    79: (37, 80),  # Slowpoke -> Slowbro
    81: (30, 82),  # Magnemite -> Magneton
    84: (31, 85),  # Doduo -> Dodrio
    86: (34, 87),  # Seel -> Dewgong
    88: (38, 89),  # Grimer -> Muk
    92: (25, 93),  # Gastly -> Haunter
    96: (26, 97),  # Drowzee -> Hypno
    98: (28, 99),  # Krabby -> Kingler
    100: (30, 101),  # Voltorb -> Electrode
    104: (28, 105),  # Cubone -> Marowak
    109: (35, 110),  # Koffing -> Weezing
    111: (42, 112),  # Rhyhorn -> Rhydon
    116: (32, 117),  # Horsea -> Seadra
    118: (33, 119),  # Goldeen -> Seaking
    129: (20, 130),  # Magikarp -> Gyarados
    138: (40, 139),  # Omanyte -> Omastar
    140: (40, 141),  # Kabuto -> Kabutops
    147: (30, 148),  # Dratini -> Dragonair
    148: (55, 149),  # Dragonair -> Dragonite
}


def xp_for_next_level(level: int) -> int:
    return level * level * 10 + 20


def xp_gain_for_ko(opponent_level: int) -> int:
    return opponent_level * 18 + 15


# Store catalog: item_key -> metadata
STORE_ITEMS = {
    "pokeball": {"name": "Poké Ball", "price": 50, "category": "ball", "catch_mult": 1.0},
    "greatball": {"name": "Great Ball", "price": 150, "category": "ball", "catch_mult": 1.5},
    "ultraball": {"name": "Ultra Ball", "price": 400, "category": "ball", "catch_mult": 2.0},
    "masterball": {"name": "Master Ball", "price": 2500, "category": "ball", "catch_mult": 100.0},
    "rarecandy": {"name": "Rare Candy", "price": 600, "category": "candy"},
    "venusaurite": {"name": "Venusaurite", "price": 5000, "category": "megastone", "pokemon_id": 3},
    "charizardite": {"name": "Charizardite X", "price": 5000, "category": "megastone", "pokemon_id": 6},
    "blastoisinite": {"name": "Blastoisinite", "price": 5000, "category": "megastone", "pokemon_id": 9},
    "gengarite": {"name": "Gengarite", "price": 5000, "category": "megastone", "pokemon_id": 94},
    "mewtwonite": {"name": "Mewtwonite X", "price": 8000, "category": "megastone", "pokemon_id": 150},
}

# Mega Evolution mapping: base pokemon_id -> required megastone item_key, display name, stat multiplier
MEGA_EVOLUTIONS = {
    3: {"stone": "venusaurite", "name": "Mega Venusaur", "stat_mult": 1.25},
    6: {"stone": "charizardite", "name": "Mega Charizard X", "stat_mult": 1.30},
    9: {"stone": "blastoisinite", "name": "Mega Blastoise", "stat_mult": 1.25},
    94: {"stone": "gengarite", "name": "Mega Gengar", "stat_mult": 1.30},
    150: {"stone": "mewtwonite", "name": "Mega Mewtwo X", "stat_mult": 1.30},
}


# Classic trade evolutions: pokemon_id -> evolves_to_id
TRADE_EVOLUTIONS = {
    64: 65,   # Kadabra -> Alakazam
    67: 68,   # Machoke -> Machamp
    75: 76,   # Graveler -> Golem
    93: 94,   # Haunter -> Gengar
}


def status_effect_for_move(move_type: str) -> tuple[str | None, float]:
    """Return (status_key, trigger_probability) for a move's type."""
    t = move_type.lower()
    if t == "fire":
        return ("burn", 0.20)
    if t in ("psychic", "ghost", "fairy", "dark"):
        return ("confused", 0.15)
    if t in ("grass", "ice"):
        return ("sleep", 0.12)
    return (None, 0.0)


def catch_probability(current_hp: int, max_hp: int, ball_key: str) -> float:
    """Classic-style catch probability scaled by remaining HP and ball multiplier."""
    item = STORE_ITEMS.get(ball_key)
    if not item or item["category"] != "ball":
        return 0.0
    if ball_key == "masterball":
        return 1.0
    hp_factor = max(0.2, 1.0 - (current_hp / max(1, max_hp)) * 0.7)
    return min(0.95, hp_factor * 0.45 * item["catch_mult"])


# Classic Kanto Gym Leaders (in order)
OAK_SPRITE = "https://play.pokemonshowdown.com/sprites/trainers/oak.png"
PLAYER_SPRITES = {
    "boy": "https://play.pokemonshowdown.com/sprites/trainers/red.png",
    "girl": "https://play.pokemonshowdown.com/sprites/trainers/leaf.png",
}

KANTO_GYMS = [
    {
        "name": "Brock",
        "city": "Pewter City",
        "badge": "🪨 Boulder Badge",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/brock.png",
        "intro": "My rock-hard willpower is evident in even my Pokémon! Show me your best!",
        "win": "I took you for granted! As proof of your victory, here's the Boulder Badge!",
        "lose": "My Rock-type defense is impenetrable!",
        "reward": 200,
        "team": [(74, "Geodude", 12), (95, "Onix", 14)],
    },
    {
        "name": "Misty",
        "city": "Cerulean City",
        "badge": "💧 Cascade Badge",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/misty.png",
        "intro": "My policy is an all-out offensive with Water-type Pokémon!",
        "win": "Wow! You're too much! All right, you can have the Cascade Badge!",
        "lose": "Water-type Pokémon are unbeatable!",
        "reward": 250,
        "team": [(120, "Staryu", 18), (121, "Starmie", 21)],
    },
    {
        "name": "Lt. Surge",
        "city": "Vermilion City",
        "badge": "⚡ Thunder Badge",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/ltsurge.png",
        "intro": "Hey, kid! What do you think you're doing here? I'll shock you!",
        "win": "Whoa! You're the real deal, kid! Fine, take the Thunder Badge!",
        "lose": "Ten-hut! You got zapped!",
        "reward": 300,
        "team": [(100, "Voltorb", 21), (25, "Pikachu", 18), (26, "Raichu", 24)],
    },
    {
        "name": "Erika",
        "city": "Celadon City",
        "badge": "🌈 Rainbow Badge",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/erika.png",
        "intro": "Hello... Lovely weather, isn't it? Oh, my name is Erika. I shall not lose.",
        "win": "Oh! I concede defeat. I must confer on you the Rainbow Badge.",
        "lose": "How delightful... My Grass Pokémon prevailed.",
        "reward": 350,
        "team": [(71, "Victreebel", 29), (114, "Tangela", 24), (45, "Vileplume", 29)],
    },
    {
        "name": "Koga",
        "city": "Fuchsia City",
        "badge": "💜 Soul Badge",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/koga.png",
        "intro": "Fwahahaha! A mere child like you dares to challenge me? Face my ninja techniques!",
        "win": "Humph! You have proven your worth! Here! Take the Soul Badge!",
        "lose": "Despair to the creeping horror of Poison-type Pokémon!",
        "reward": 400,
        "team": [(109, "Koffing", 37), (89, "Muk", 39), (109, "Koffing", 37), (110, "Weezing", 43)],
    },
    {
        "name": "Sabrina",
        "city": "Saffron City",
        "badge": "🔮 Marsh Badge",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/sabrina.png",
        "intro": "I had a vision of your arrival! I have had psychic powers since I was a child.",
        "win": "I'm shocked! But a loss is a loss. You earned the Marsh Badge!",
        "lose": "Your defeat was foreseen.",
        "reward": 450,
        "team": [(64, "Kadabra", 38), (122, "Mr-mime", 37), (49, "Venomoth", 38), (65, "Alakazam", 43)],
    },
    {
        "name": "Blaine",
        "city": "Cinnabar Island",
        "badge": "🔥 Volcano Badge",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/blaine.png",
        "intro": "Hah! I am Blaine! I am the Leader of Cinnabar Gym! My fiery Pokémon will incinerate you!",
        "win": "I have burnt out! You have earned the Volcano Badge!",
        "lose": "Better have Burn Heal!",
        "reward": 500,
        "team": [(58, "Growlithe", 42), (77, "Ponyta", 40), (78, "Rapidash", 42), (59, "Arcanine", 47)],
    },
    {
        "name": "Giovanni",
        "city": "Viridian City",
        "badge": "🌍 Earth Badge",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/giovanni.png",
        "intro": "Fwahahaha! This is my hideout! Face me as Viridian's Gym Leader!",
        "win": "Ha! That was a truly intense fight. You have won the Earth Badge!",
        "lose": "You are still too weak to stop Team Rocket!",
        "reward": 600,
        "team": [(111, "Rhyhorn", 45), (51, "Dugtrio", 42), (31, "Nidoqueen", 44), (34, "Nidoking", 45), (112, "Rhydon", 50)],
    },
]

# Classic Kanto Elite Four + Champion
KANTO_ELITE_FOUR = [
    {
        "name": "Lorelei",
        "title": "Elite Four #1",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/lorelei.png",
        "intro": "Welcome to the Pokémon League! No one can best me when it comes to icy Pokémon!",
        "win": "How dare you! ...You're better than I thought!",
        "lose": "Freezing moves are powerful!",
        "reward": 500,
        "team": [(87, "Dewgong", 54), (91, "Cloyster", 53), (80, "Slowbro", 54), (124, "Jynx", 56), (131, "Lapras", 56)],
    },
    {
        "name": "Bruno",
        "title": "Elite Four #2",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/bruno.png",
        "intro": "I am Bruno of the Elite Four! We will grind you down with our superior power! Hoo hah!",
        "win": "Why? How could I lose?",
        "lose": "Hoo hah! We are invincible!",
        "reward": 550,
        "team": [(95, "Onix", 53), (107, "Hitmonchan", 55), (106, "Hitmonlee", 55), (95, "Onix", 56), (68, "Machamp", 58)],
    },
    {
        "name": "Agatha",
        "title": "Elite Four #3",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/agatha.png",
        "intro": "I am Agatha of the Elite Four! I'll show you how a real Trainer fights!",
        "win": "Oh ho! You're something special, child!",
        "lose": "Heh heh heh... My Ghost Pokémon prevail!",
        "reward": 600,
        "team": [(94, "Gengar", 56), (42, "Golbat", 56), (93, "Haunter", 55), (24, "Arbok", 58), (94, "Gengar", 60)],
    },
    {
        "name": "Lance",
        "title": "Elite Four #4",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/lance.png",
        "intro": "I am Lance, the dragon master! Are you ready to lose? Your League challenge ends with me!",
        "win": "That's it! I hate to admit it, but you are a Pokémon master!",
        "lose": "Dragons are virtually indestructible!",
        "reward": 700,
        "team": [(130, "Gyarados", 58), (148, "Dragonair", 56), (148, "Dragonair", 56), (142, "Aerodactyl", 60), (149, "Dragonite", 62)],
    },
    {
        "name": "Champion Blue",
        "title": "Kanto Champion",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/blue.png",
        "intro": "I am the most powerful Trainer in the world! Smell ya later!",
        "win": "NO! That can't be! You beat my best! You're the new Pokémon League Champion!",
        "lose": "Haha! I'm still the Champion!",
        "reward": 1000,
        "team": [(18, "Pidgeot", 61), (65, "Alakazam", 59), (112, "Rhydon", 61), (103, "Exeggutor", 61), (130, "Gyarados", 63), (6, "Charizard", 65)],
    },
]
