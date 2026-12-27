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
    # Sinnoh evolutions
    387: (18, 388),  # Turtwig -> Grotle
    388: (32, 389),  # Grotle -> Torterra
    390: (14, 391),  # Chimchar -> Monferno
    391: (36, 392),  # Monferno -> Infernape
    393: (16, 394),  # Piplup -> Prinplup
    394: (36, 395),  # Prinplup -> Empoleon
    396: (14, 397),  # Starly -> Staravia
    397: (34, 398),  # Staravia -> Staraptor
    399: (15, 400),  # Bidoof -> Bibarel
    401: (10, 402),  # Kricketot -> Kricketune
    403: (15, 404),  # Shinx -> Luxio
    404: (30, 405),  # Luxio -> Luxray
    408: (30, 409),  # Cranidos -> Rampardos
    410: (30, 411),  # Shieldon -> Bastiodon
    418: (26, 419),  # Buizel -> Floatzel
    420: (25, 421),  # Cherubi -> Cherrim
    422: (30, 423),  # Shellos -> Gastrodon
    425: (28, 426),  # Drifloon -> Drifblim
    431: (38, 432),  # Glameow -> Purugly
    434: (34, 435),  # Stunky -> Skuntank
    436: (33, 437),  # Bronzor -> Bronzong
    443: (24, 444),  # Gible -> Gabite
    444: (48, 445),  # Gabite -> Garchomp
    447: (20, 448),  # Riolu -> Lucario
    449: (34, 450),  # Hippopotas -> Hippowdon
    451: (40, 452),  # Skorupi -> Drapion
    453: (37, 454),  # Croagunk -> Toxicroak
    456: (31, 457),  # Finneon -> Lumineon
    459: (40, 460),  # Snover -> Abomasnow
    # Kalos evolutions
    650: (16, 651),  # Chespin -> Quilladin
    651: (36, 652),  # Quilladin -> Chesnaught
    653: (16, 654),  # Fennekin -> Braixen
    654: (36, 655),  # Braixen -> Delphox
    656: (16, 657),  # Froakie -> Frogadier
    657: (36, 658),  # Frogadier -> Greninja
    659: (20, 660),  # Bunnelby -> Diggersby
    661: (17, 662),  # Fletchling -> Fletchinder
    662: (35, 663),  # Fletchinder -> Talonflame
    664: (9, 665),   # Scatterbug -> Spewpa
    665: (12, 666),  # Spewpa -> Vivillon
    667: (35, 668),  # Litleo -> Pyroar
    669: (19, 670),  # Flabebe -> Floette
    672: (32, 673),  # Skiddo -> Gogoat
    674: (32, 675),  # Pancham -> Pangoro
    677: (25, 678),  # Espurr -> Meowstic
    679: (35, 680),  # Honedge -> Doublade
    686: (30, 687),  # Inkay -> Malamar
    688: (39, 689),  # Binacle -> Barbaracle
    690: (48, 691),  # Skrelp -> Dragalge
    692: (37, 693),  # Clauncher -> Clawitzer
    696: (39, 697),  # Tyrunt -> Tyrantrum
    698: (39, 699),  # Amaura -> Aurorus
    704: (40, 705),  # Goomy -> Sliggoo
    705: (50, 706),  # Sliggoo -> Goodra
    712: (37, 713),  # Bergmite -> Avalugg
    714: (48, 715),  # Noibat -> Noivern
}


def xp_for_next_level(level: int) -> int:
    return level * 100 + 100


def xp_gain_for_ko(opponent_level: int) -> int:
    return opponent_level * 40 + 50


# Store catalog: item_key -> metadata
STORE_ITEMS = {
    "pokeball": {"name": "Poké Ball", "price": 50, "category": "ball", "catch_mult": 1.0},
    "greatball": {"name": "Great Ball", "price": 150, "category": "ball", "catch_mult": 1.5},
    "ultraball": {"name": "Ultra Ball", "price": 400, "category": "ball", "catch_mult": 2.0},
    "masterball": {"name": "Master Ball", "price": 2500, "category": "ball", "catch_mult": 100.0},
    "rarecandy": {"name": "Rare Candy", "price": 600, "category": "candy"},
    "potion": {"name": "Potion", "price": 100, "category": "battle_item", "heal": 20},
    "superpotion": {"name": "Super Potion", "price": 250, "category": "battle_item", "heal": 50},
    "hyperpotion": {"name": "Hyper Potion", "price": 500, "category": "battle_item", "heal": 120},
    "oranberry": {"name": "Oran Berry", "price": 80, "category": "battle_item", "heal": 30},
    "lumberry": {"name": "Lum Berry", "price": 120, "category": "battle_item", "cure_status": True},
    "flytoken": {"name": "Fly Token", "price": 0, "category": "key"},
    "venusaurite": {"name": "Venusaurite", "price": 5000, "category": "megastone", "pokemon_id": 3},
    "charizardite": {"name": "Charizardite X", "price": 5000, "category": "megastone", "pokemon_id": 6},
    "charizardite_y": {"name": "Charizardite Y", "price": 5000, "category": "megastone", "pokemon_id": 6},
    "blastoisinite": {"name": "Blastoisinite", "price": 5000, "category": "megastone", "pokemon_id": 9},
    "beedrillite": {"name": "Beedrillite", "price": 4000, "category": "megastone", "pokemon_id": 15},
    "pidgeotite": {"name": "Pidgeotite", "price": 4000, "category": "megastone", "pokemon_id": 18},
    "alakazite": {"name": "Alakazite", "price": 5000, "category": "megastone", "pokemon_id": 65},
    "slowbronite": {"name": "Slowbronite", "price": 4500, "category": "megastone", "pokemon_id": 80},
    "gengarite": {"name": "Gengarite", "price": 5500, "category": "megastone", "pokemon_id": 94},
    "kangaskhanite": {"name": "Kangaskhanite", "price": 5000, "category": "megastone", "pokemon_id": 115},
    "pinsirite": {"name": "Pinsirite", "price": 4500, "category": "megastone", "pokemon_id": 127},
    "gyaradosite": {"name": "Gyaradosite", "price": 5500, "category": "megastone", "pokemon_id": 130},
    "aerodactylite": {"name": "Aerodactylite", "price": 5000, "category": "megastone", "pokemon_id": 142},
    "mewtwonite": {"name": "Mewtwonite X", "price": 8000, "category": "megastone", "pokemon_id": 150},
    "ampharosite": {"name": "Ampharosite", "price": 4500, "category": "megastone", "pokemon_id": 181},
    "steelixite": {"name": "Steelixite", "price": 4500, "category": "megastone", "pokemon_id": 208},
    "scizorite": {"name": "Scizorite", "price": 5000, "category": "megastone", "pokemon_id": 212},
    "heracronite": {"name": "Heracronite", "price": 5000, "category": "megastone", "pokemon_id": 214},
    "houndoominite": {"name": "Houndoominite", "price": 4500, "category": "megastone", "pokemon_id": 229},
    "tyranitarite": {"name": "Tyranitarite", "price": 6000, "category": "megastone", "pokemon_id": 248},
    "sceptilite": {"name": "Sceptilite", "price": 5000, "category": "megastone", "pokemon_id": 254},
    "blazikenite": {"name": "Blazikenite", "price": 5500, "category": "megastone", "pokemon_id": 257},
    "swampertite": {"name": "Swampertite", "price": 5000, "category": "megastone", "pokemon_id": 260},
    "gardevoirite": {"name": "Gardevoirite", "price": 5500, "category": "megastone", "pokemon_id": 282},
    "aggronite": {"name": "Aggronite", "price": 5000, "category": "megastone", "pokemon_id": 306},
    "medichamite": {"name": "Medichamite", "price": 4500, "category": "megastone", "pokemon_id": 308},
    "altarianite": {"name": "Altarianite", "price": 4500, "category": "megastone", "pokemon_id": 334},
    "absolite": {"name": "Absolite", "price": 4500, "category": "megastone", "pokemon_id": 359},
    "salamencite": {"name": "Salamencite", "price": 6000, "category": "megastone", "pokemon_id": 373},
    "metagrossite": {"name": "Metagrossite", "price": 6000, "category": "megastone", "pokemon_id": 376},
    "lopunnite": {"name": "Lopunnite", "price": 4500, "category": "megastone", "pokemon_id": 428},
    "garchompite": {"name": "Garchompite", "price": 6500, "category": "megastone", "pokemon_id": 445},
    "lucarionite": {"name": "Lucarionite", "price": 6000, "category": "megastone", "pokemon_id": 448},
    "abomasite": {"name": "Abomasite", "price": 4500, "category": "megastone", "pokemon_id": 460},
    "galladite": {"name": "Galladite", "price": 5500, "category": "megastone", "pokemon_id": 475},
    "diancite": {"name": "Diancite", "price": 7500, "category": "megastone", "pokemon_id": 719},
}

# Mega Evolution mapping: base pokemon_id -> required megastone item_key, display name, stat multiplier
MEGA_EVOLUTIONS = {
    3: {"stone": "venusaurite", "name": "Mega Venusaur", "stat_mult": 1.25},
    6: {"stone": "charizardite", "name": "Mega Charizard X", "stat_mult": 1.30},
    9: {"stone": "blastoisinite", "name": "Mega Blastoise", "stat_mult": 1.25},
    15: {"stone": "beedrillite", "name": "Mega Beedrill", "stat_mult": 1.25},
    18: {"stone": "pidgeotite", "name": "Mega Pidgeot", "stat_mult": 1.25},
    65: {"stone": "alakazite", "name": "Mega Alakazam", "stat_mult": 1.30},
    80: {"stone": "slowbronite", "name": "Mega Slowbro", "stat_mult": 1.25},
    94: {"stone": "gengarite", "name": "Mega Gengar", "stat_mult": 1.30},
    115: {"stone": "kangaskhanite", "name": "Mega Kangaskhan", "stat_mult": 1.28},
    127: {"stone": "pinsirite", "name": "Mega Pinsir", "stat_mult": 1.28},
    130: {"stone": "gyaradosite", "name": "Mega Gyarados", "stat_mult": 1.30},
    142: {"stone": "aerodactylite", "name": "Mega Aerodactyl", "stat_mult": 1.28},
    150: {"stone": "mewtwonite", "name": "Mega Mewtwo X", "stat_mult": 1.30},
    181: {"stone": "ampharosite", "name": "Mega Ampharos", "stat_mult": 1.25},
    208: {"stone": "steelixite", "name": "Mega Steelix", "stat_mult": 1.25},
    212: {"stone": "scizorite", "name": "Mega Scizor", "stat_mult": 1.28},
    214: {"stone": "heracronite", "name": "Mega Heracross", "stat_mult": 1.28},
    229: {"stone": "houndoominite", "name": "Mega Houndoom", "stat_mult": 1.25},
    248: {"stone": "tyranitarite", "name": "Mega Tyranitar", "stat_mult": 1.30},
    254: {"stone": "sceptilite", "name": "Mega Sceptile", "stat_mult": 1.28},
    257: {"stone": "blazikenite", "name": "Mega Blaziken", "stat_mult": 1.30},
    260: {"stone": "swampertite", "name": "Mega Swampert", "stat_mult": 1.28},
    282: {"stone": "gardevoirite", "name": "Mega Gardevoir", "stat_mult": 1.30},
    306: {"stone": "aggronite", "name": "Mega Aggron", "stat_mult": 1.25},
    308: {"stone": "medichamite", "name": "Mega Medicham", "stat_mult": 1.28},
    334: {"stone": "altarianite", "name": "Mega Altaria", "stat_mult": 1.25},
    359: {"stone": "absolite", "name": "Mega Absol", "stat_mult": 1.25},
    373: {"stone": "salamencite", "name": "Mega Salamence", "stat_mult": 1.30},
    376: {"stone": "metagrossite", "name": "Mega Metagross", "stat_mult": 1.30},
    428: {"stone": "lopunnite", "name": "Mega Lopunny", "stat_mult": 1.25},
    445: {"stone": "garchompite", "name": "Mega Garchomp", "stat_mult": 1.30},
    448: {"stone": "lucarionite", "name": "Mega Lucario", "stat_mult": 1.30},
    460: {"stone": "abomasite", "name": "Mega Abomasnow", "stat_mult": 1.25},
    475: {"stone": "galladite", "name": "Mega Gallade", "stat_mult": 1.28},
    719: {"stone": "diancite", "name": "Mega Diancie", "stat_mult": 1.30},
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
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/lorelei-gen3.png",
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
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/agatha-gen3.png",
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


# Regional metadata & Pokedex ranges
REGIONS = {
    "kanto": {"name": "Kanto", "min_id": 1, "max_id": 151},
    "sinnoh": {"name": "Sinnoh", "min_id": 387, "max_id": 493},
    "kalos": {"name": "Kalos", "min_id": 650, "max_id": 721},
}

REGION_PROFESSORS = {
    "sinnoh": {
        "name": "Professor Rowan",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/rowan.png",
        "intro": "Welcome to the Sinnoh region! Choose your new partner Pokémon:",
        "starters": [
            {"id": 387, "name": "Turtwig", "type": "Grass"},
            {"id": 390, "name": "Chimchar", "type": "Fire"},
            {"id": 393, "name": "Piplup", "type": "Water"},
        ],
    },
    "kalos": {
        "name": "Professor Sycamore",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/sycamore.png",
        "intro": "Bonjour! Welcome to the Kalos region! Which starter Pokémon will join you?",
        "starters": [
            {"id": 650, "name": "Chespin", "type": "Grass"},
            {"id": 653, "name": "Fennekin", "type": "Fire"},
            {"id": 656, "name": "Froakie", "type": "Water"},
        ],
    },
}

SINNOH_GYMS = [
    {
        "name": "Roark",
        "city": "Oreburgh City",
        "badge": "🪨 Coal Badge",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/roark.png",
        "intro": "I'm Roark, the Oreburgh Gym Leader! Show me what you've got!",
        "win": "That was an awesome battle! Here's the Coal Badge!",
        "lose": "My Rock-types crushed it!",
        "reward": 250,
        "team": [(74, "Geodude", 12), (95, "Onix", 12), (408, "Cranidos", 14)],
    },
    {
        "name": "Gardenia",
        "city": "Eterna City",
        "badge": "🌿 Forest Badge",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/gardenia.png",
        "intro": "I'm Gardenia! Let's see how well your team handles Grass-types!",
        "win": "You're seriously strong! Take the Forest Badge!",
        "lose": "Nature always finds a way!",
        "reward": 300,
        "team": [(420, "Cherubi", 19), (387, "Turtwig", 19), (407, "Roserade", 22)],
    },
    {
        "name": "Maylene",
        "city": "Veilstone City",
        "badge": "🥊 Cobble Badge",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/maylene.png",
        "intro": "I'm Maylene, the Fighting-type Leader! Give it everything!",
        "win": "Whoa, you beat us fair and square! Here's the Cobble Badge!",
        "lose": "We still have more training to do!",
        "reward": 350,
        "team": [(307, "Meditite", 27), (67, "Machoke", 27), (448, "Lucario", 30)],
    },
    {
        "name": "Crasher Wake",
        "city": "Pastoria City",
        "badge": "💧 Fen Badge",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/crasherwake.png",
        "intro": "I'm Crasher Wake! Prepare to be drowned in a tidal wave!",
        "win": "Awesome! Take the Fen Badge!",
        "lose": "Crasher Wake rides the wave again!",
        "reward": 400,
        "team": [(130, "Gyarados", 27), (195, "Quagsire", 27), (419, "Floatzel", 30)],
    },
    {
        "name": "Fantina",
        "city": "Hearthome City",
        "badge": "👻 Relic Badge",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/fantina.png",
        "intro": "Bonjour! My Ghost-types will dazzle and defeat you!",
        "win": "Tres bien! You have earned the Relic Badge!",
        "lose": "Magnifique! My Ghosts prevail!",
        "reward": 450,
        "team": [(426, "Drifblim", 32), (94, "Gengar", 34), (429, "Mismagius", 36)],
    },
    {
        "name": "Byron",
        "city": "Canalave City",
        "badge": "⚙️ Mine Badge",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/byron.png",
        "intro": "I am Byron! My Steel-type Pokémon are unbreakable!",
        "win": "You shattered my defense! Here's the Mine Badge!",
        "lose": "Steel stands strong!",
        "reward": 500,
        "team": [(82, "Magneton", 36), (208, "Steelix", 36), (411, "Bastiodon", 39)],
    },
    {
        "name": "Candice",
        "city": "Snowpoint City",
        "badge": "❄️ Icicle Badge",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/candice.png",
        "intro": "It's all about focus! Let's see if you can handle the cold!",
        "win": "You're tough! Take the Icicle Badge!",
        "lose": "Ice-cold victory!",
        "reward": 550,
        "team": [(215, "Sneasel", 38), (221, "Piloswine", 38), (460, "Abomasnow", 40), (478, "Froslass", 42)],
    },
    {
        "name": "Volkner",
        "city": "Sunyshore City",
        "badge": "⚡ Beacon Badge",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/volkner.png",
        "intro": "Finally a real challenger! Let's make this electrifying!",
        "win": "I'm shocked! Take the Beacon Badge!",
        "lose": "Still looking for a worthy challenger...",
        "reward": 650,
        "team": [(135, "Jolteon", 46), (26, "Raichu", 46), (405, "Luxray", 48), (466, "Electivire", 50)],
    },
]

SINNOH_ELITE_FOUR = [
    {
        "name": "Aaron",
        "title": "Sinnoh Elite Four #1",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/aaron.png",
        "intro": "I'm Aaron of the Elite Four! Bug-types are perfection!",
        "win": "I lost with the most beautiful and toughest of the bug Pokémon...",
        "lose": "Bug Pokémon reign supreme!",
        "reward": 550,
        "team": [(469, "Yanmega", 49), (212, "Scizor", 49), (416, "Vespiquen", 50), (214, "Heracross", 51), (452, "Drapion", 53)],
    },
    {
        "name": "Bertha",
        "title": "Sinnoh Elite Four #2",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/bertha.png",
        "intro": "Well, well! Show me if you can overcome my Ground-types!",
        "win": "You're quite something, youngster!",
        "lose": "My Ground-types stood firm!",
        "reward": 600,
        "team": [(340, "Whiscash", 50), (472, "Gliscor", 53), (450, "Hippowdon", 52), (76, "Golem", 52), (464, "Rhyperior", 55)],
    },
    {
        "name": "Flint",
        "title": "Sinnoh Elite Four #3",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/flint.png",
        "intro": "I'm Flint! Feel the burning passion of my Fire-type team!",
        "win": "Whoa! My flames got extinguished!",
        "lose": "Burn baby, burn!",
        "reward": 650,
        "team": [(229, "Houndoom", 52), (136, "Flareon", 55), (78, "Rapidash", 53), (392, "Infernape", 55), (467, "Magmortar", 57)],
    },
    {
        "name": "Lucian",
        "title": "Sinnoh Elite Four #4",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/lucian.png",
        "intro": "I'm Lucian. My Psychic-types will read your every move.",
        "win": "Congratulations. You have beaten the Elite Four!",
        "lose": "Mind over matter.",
        "reward": 750,
        "team": [(122, "Mr-mime", 53), (196, "Espeon", 55), (437, "Bronzong", 54), (65, "Alakazam", 56), (475, "Gallade", 59)],
    },
    {
        "name": "Champion Cynthia",
        "title": "Sinnoh Champion",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/cynthia.png",
        "intro": "I am Cynthia, the Sinnoh Champion. Show me your strongest bond!",
        "win": "That was magnificent! You are the new Sinnoh Champion!",
        "lose": "Even stronger trainers await you someday.",
        "reward": 1200,
        "team": [(442, "Spiritomb", 58), (407, "Roserade", 58), (468, "Togekiss", 60), (448, "Lucario", 60), (350, "Milotic", 58), (445, "Garchomp", 62)],
    },
]

KALOS_GYMS = [
    {
        "name": "Viola",
        "city": "Santalune City",
        "badge": "🐞 Bug Badge",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/viola.png",
        "intro": "It's always fantastically fun to battle! Say cheese!",
        "win": "You got a great shot! Take the Bug Badge!",
        "lose": "Captured on camera!",
        "reward": 250,
        "team": [(283, "Surskit", 10), (666, "Vivillon", 12)],
    },
    {
        "name": "Grant",
        "city": "Cyllage City",
        "badge": "🪨 Cliff Badge",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/grant.png",
        "intro": "Let's climb straight to the top of this battle!",
        "win": "You scaled past my Rock-types! Here's the Cliff Badge!",
        "lose": "Rock solid!",
        "reward": 300,
        "team": [(698, "Amaura", 25), (696, "Tyrunt", 25)],
    },
    {
        "name": "Korrina",
        "city": "Shalour City",
        "badge": "🥊 Rumble Badge",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/korrina.png",
        "intro": "Time for a high-energy Fighting showdown!",
        "win": "Whoa! You rolled right past us! Take the Rumble Badge!",
        "lose": "Showtime victory!",
        "reward": 350,
        "team": [(619, "Mienfoo", 29), (67, "Machoke", 28), (701, "Hawlucha", 32)],
    },
    {
        "name": "Ramos",
        "city": "Coumarine City",
        "badge": "🌿 Plant Badge",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/ramos.png",
        "intro": "Hohoho! Ready to face the fruits of my Grass-type training?",
        "win": "Splendid! Here is the Plant Badge, whippersnapper!",
        "lose": "Experience wins out!",
        "reward": 400,
        "team": [(189, "Jumpluff", 30), (70, "Weepinbell", 31), (673, "Gogoat", 34)],
    },
    {
        "name": "Clemont",
        "city": "Lumiose City",
        "badge": "⚡ Voltage Badge",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/clemont.png",
        "intro": "The future is now, thanks to science! Prepare for my Electric team!",
        "win": "My calculations were off! Take the Voltage Badge!",
        "lose": "Science triumphs!",
        "reward": 450,
        "team": [(587, "Emolga", 35), (82, "Magneton", 35), (695, "Heliolisk", 37)],
    },
    {
        "name": "Valerie",
        "city": "Laverre City",
        "badge": "🧚 Fairy Badge",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/valerie.png",
        "intro": "Oh my... Welcome to my Fairy-type fantasy!",
        "win": "How wondrous! Accept the Fairy Badge.",
        "lose": "A fairy tale ending for me.",
        "reward": 500,
        "team": [(303, "Mawile", 38), (122, "Mr-mime", 39), (700, "Sylveon", 42)],
    },
    {
        "name": "Olympia",
        "city": "Anistar City",
        "badge": "🔮 Psychic Badge",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/olympia.png",
        "intro": "The stars have foretold this battle!",
        "win": "Your future shines bright! Take the Psychic Badge.",
        "lose": "As the stars decreed.",
        "reward": 550,
        "team": [(561, "Sigilyph", 44), (199, "Slowking", 45), (678, "Meowstic", 48)],
    },
    {
        "name": "Wulfric",
        "city": "Snowbelle City",
        "badge": "❄️ Iceberg Badge",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/wulfric.png",
        "intro": "My Ice-type team is tough as a glacier! Bring it on!",
        "win": "You melted right through us! Here's the Iceberg Badge!",
        "lose": "Frozen solid!",
        "reward": 650,
        "team": [(460, "Abomasnow", 56), (615, "Cryogonal", 55), (713, "Avalugg", 59)],
    },
]

KALOS_ELITE_FOUR = [
    {
        "name": "Malva",
        "title": "Kalos Elite Four #1",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/malva.png",
        "intro": "Welcome! My Fire-type Pokémon will make headlines!",
        "win": "You burned brighter than me!",
        "lose": "Breaking news: I win!",
        "reward": 600,
        "team": [(668, "Pyroar", 63), (324, "Torkoal", 63), (609, "Chandelure", 63), (663, "Talonflame", 65)],
    },
    {
        "name": "Siebold",
        "title": "Kalos Elite Four #2",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/siebold.png",
        "intro": "Water-type battling is a true art form!",
        "win": "A masterpiece of a battle! Bravo!",
        "lose": "Perfection!",
        "reward": 650,
        "team": [(693, "Clawitzer", 63), (130, "Gyarados", 63), (121, "Starmie", 63), (689, "Barbaracle", 65)],
    },
    {
        "name": "Wikstrom",
        "title": "Kalos Elite Four #3",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/wikstrom.png",
        "intro": "Forsooth! My Steel-types stand as an honorable wall!",
        "win": "Well fought, noble Trainer!",
        "lose": "Honor belongs to the victor!",
        "reward": 700,
        "team": [(707, "Klefki", 63), (476, "Probopass", 63), (212, "Scizor", 63), (681, "Aegislash", 65)],
    },
    {
        "name": "Drasna",
        "title": "Kalos Elite Four #4",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/drasna.png",
        "intro": "Oh my! My Dragon-types are eager to meet you!",
        "win": "What a wonderful battle you gave us!",
        "lose": "My Dragons prevailed!",
        "reward": 800,
        "team": [(691, "Dragalge", 63), (621, "Druddigon", 63), (334, "Altaria", 63), (715, "Noivern", 65)],
    },
    {
        "name": "Champion Diantha",
        "title": "Kalos Champion",
        "sprite": "https://play.pokemonshowdown.com/sprites/trainers/diantha.png",
        "intro": "Welcome! I am Diantha, Champion of Kalos. Show me your brilliance!",
        "win": "Truly dazzling! You are the new Kalos Champion!",
        "lose": "The spotlight stays with me.",
        "reward": 1300,
        "team": [(701, "Hawlucha", 64), (697, "Tyrantrum", 65), (699, "Aurorus", 65), (711, "Gourgeist", 65), (706, "Goodra", 66), (282, "Gardevoir", 68)],
    },
]


def get_region_gyms(region: str) -> list[dict]:
    return {"kanto": KANTO_GYMS, "sinnoh": SINNOH_GYMS, "kalos": KALOS_GYMS}.get(region, KANTO_GYMS)


def get_region_elite(region: str) -> list[dict]:
    return {"kanto": KANTO_ELITE_FOUR, "sinnoh": SINNOH_ELITE_FOUR, "kalos": KALOS_ELITE_FOUR}.get(region, KANTO_ELITE_FOUR)


# ---------- Rarity, Luck System, Auction & Sell Pricing ----------

# Tier configuration (weights sum to 100.0)
RARITY_CONFIG = {
    "common": {
        "label": "Common",
        "emoji": "⚪",
        "weight": 48.0,
        "base_price": 40,
        "per_level": 3,
        "min_bid_inc": 20,
        "level_range": (8, 22),
        "xp_mult": 1.00,
    },
    "uncommon": {
        "label": "Uncommon",
        "emoji": "🟢",
        "weight": 28.0,
        "base_price": 90,
        "per_level": 5,
        "min_bid_inc": 35,
        "level_range": (12, 28),
        "xp_mult": 1.10,
    },
    "rare": {
        "label": "Rare",
        "emoji": "🔵",
        "weight": 14.0,
        "base_price": 200,
        "per_level": 9,
        "min_bid_inc": 60,
        "level_range": (18, 36),
        "xp_mult": 1.25,
    },
    "epic": {
        "label": "Epic",
        "emoji": "🟣",
        "weight": 7.0,
        "base_price": 450,
        "per_level": 14,
        "min_bid_inc": 100,
        "level_range": (25, 45),
        "xp_mult": 1.40,
    },
    "legendary": {
        "label": "Legendary",
        "emoji": "🟡",
        "weight": 2.5,
        "base_price": 1200,
        "per_level": 25,
        "min_bid_inc": 200,
        "level_range": (40, 55),
        "xp_mult": 1.75,
    },
    "mythical": {
        "label": "Mythical",
        "emoji": "🔴",
        "weight": 0.5,
        "base_price": 1800,
        "per_level": 35,
        "min_bid_inc": 300,
        "level_range": (45, 60),
        "xp_mult": 2.00,
    },
}

RARITY_ORDER = ("common", "uncommon", "rare", "epic", "legendary", "mythical")

# Explicit Legendary & Mythical IDs (Gen 1-6)
LEGENDARY_IDS = {
    144, 145, 146, 150,                                         # Kanto
    243, 244, 245, 249, 250,                                    # Johto
    377, 378, 379, 380, 381, 382, 383, 384,                     # Hoenn
    480, 481, 482, 483, 484, 485, 486, 487, 488,                # Sinnoh
    638, 639, 640, 641, 642, 643, 644, 645, 646,                # Unova
    716, 717, 718,                                              # Kalos
}

MYTHICAL_IDS = {
    151,                                                        # Kanto
    251,                                                        # Johto
    385, 386,                                                   # Hoenn
    489, 490, 491, 492, 493,                                    # Sinnoh
    494, 647, 648, 649,                                         # Unova
    719, 720, 721,                                              # Kalos
}

# Curated non-overlapping pools per rarity tier (Kanto, Sinnoh, Kalos + iconic pseudo-legendaries)
AUCTION_POOLS = {
    "common": [
        10, 13, 16, 19, 21, 23, 25, 27, 29, 32, 39, 41, 43, 46, 48, 50, 52, 54,
        56, 60, 63, 66, 69, 74, 81, 84, 92, 98, 100, 109, 116, 129, 133,
        396, 399, 401, 403, 412, 415, 420, 427, 431, 433, 434, 436, 440, 447,
        659, 661, 664, 667, 669, 672, 674, 677, 682, 684, 686, 690, 702, 704, 712, 714,
    ],
    "uncommon": [
        1, 2, 4, 5, 7, 8, 12, 15, 17, 20, 22, 24, 30, 33, 35, 37, 42, 44, 49,
        53, 55, 58, 61, 64, 67, 70, 72, 77, 79, 86, 88, 93, 96, 104, 111, 118,
        120, 122, 138, 140, 147,
        387, 388, 390, 391, 393, 394, 397, 404, 408, 410, 418, 422, 425, 432,
        435, 443, 444, 449, 451, 453, 456, 459,
        650, 651, 653, 654, 656, 657, 662, 665, 670, 679, 680, 688, 694, 696, 698, 708, 710,
    ],
    "rare": [
        3, 6, 9, 18, 26, 28, 31, 34, 36, 38, 40, 45, 51, 57, 62, 65, 68, 71,
        73, 75, 76, 78, 80, 82, 85, 87, 89, 91, 94, 97, 99, 101, 103, 105, 106,
        107, 110, 112, 113, 114, 115, 117, 119, 121, 123, 124, 125, 126, 127,
        128, 132, 134, 135, 136, 137, 139, 141, 148,
        389, 392, 395, 398, 400, 402, 405, 407, 409, 411, 416, 417, 419, 421,
        423, 424, 426, 428, 429, 430, 437, 441, 442, 448, 452, 454, 455, 457,
        460, 461, 462, 463, 465, 470, 471, 474, 476, 477, 478, 479,
        652, 655, 658, 660, 663, 668, 671, 673, 675, 676, 678, 681, 683, 685,
        687, 689, 691, 692, 693, 695, 700, 701, 703, 705, 707, 709, 711, 713,
    ],
    "epic": [
        59, 130, 131, 142, 143, 149,
        248, 373, 376,
        445, 450, 464, 466, 467, 468, 469, 472, 473, 475,
        635, 697, 699, 706, 715,
    ],
    "legendary": [144, 145, 146, 150, 480, 481, 482, 483, 484, 485, 486, 487, 488, 716, 717, 718],
    "mythical": [151, 489, 490, 491, 492, 493, 719, 720, 721],
}

# Inverted lookup ensures 100% consistent rarity between auction rolls, /info, /pokedex, and /sell
_RARITY_BY_ID = {
    pid: tier
    for tier, ids in AUCTION_POOLS.items()
    for pid in ids
}


def get_pokemon_rarity(pokemon_info: dict) -> str:
    """Return canonical rarity key for a Pokemon dict."""
    pid = int(pokemon_info.get("id") or pokemon_info.get("pokemon_id") or 0)
    if pid in MYTHICAL_IDS:
        return "mythical"
    if pid in LEGENDARY_IDS:
        return "legendary"
    if pid in _RARITY_BY_ID:
        return _RARITY_BY_ID[pid]
    # Fallback for species outside AUCTION_POOLS using the 4 stored base stats
    stat_sum = (
        int(pokemon_info.get("hp", 50))
        + int(pokemon_info.get("atk", 50))
        + int(pokemon_info.get("def", 50))
        + int(pokemon_info.get("spd", 50))
    )
    if stat_sum >= 370:
        return "epic"
    if stat_sum >= 310:
        return "rare"
    if stat_sum >= 245:
        return "uncommon"
    return "common"


def get_rarity_label(rarity: str) -> str:
    cfg = RARITY_CONFIG.get(rarity, RARITY_CONFIG["common"])
    return f"{cfg['emoji']} {cfg['label']}"


def get_auction_start_price(pokemon_info: dict, level: int, is_shiny: bool = False) -> int:
    """Calculate starting auction price based on rarity, level, and shiny status."""
    rarity = get_pokemon_rarity(pokemon_info)
    cfg = RARITY_CONFIG[rarity]
    lvl = max(1, int(level))
    raw = cfg["base_price"] + lvl * cfg["per_level"]
    if is_shiny:
        raw = int(raw * 2.0)
    return max(20, int(raw))


def get_sell_price(pokemon_info: dict, level: int, is_shiny: bool = False) -> int:
    """Calculate safe NPC sell payout (50% of auction starting value to prevent exploits)."""
    start_price = get_auction_start_price(pokemon_info, level, is_shiny=is_shiny)
    return max(10, int(start_price * 0.5))


def get_auction_min_increment(rarity: str, is_shiny: bool = False) -> int:
    cfg = RARITY_CONFIG.get(rarity, RARITY_CONFIG["common"])
    inc = cfg["min_bid_inc"]
    return int(inc * 1.5) if is_shiny else inc


def xp_gain_for_catch(opponent_level: int, pokemon_info: dict | None = None) -> int:
    """Balanced catch XP scaled by the caught Pokemon's level and rarity."""
    base_xp = xp_gain_for_ko(max(1, int(opponent_level)))
    if not pokemon_info:
        return max(10, int(base_xp * 0.85))
    rarity = get_pokemon_rarity(pokemon_info)
    mult = RARITY_CONFIG[rarity]["xp_mult"]
    return max(10, int(base_xp * 0.85 * mult))


def roll_auction_rarity(rng=None) -> str:
    """Roll a rarity tier using configured luck weights."""
    import random as _random
    r = (rng or _random).random() * sum(RARITY_CONFIG[t]["weight"] for t in RARITY_ORDER)
    cumulative = 0.0
    for tier in RARITY_ORDER:
        cumulative += RARITY_CONFIG[tier]["weight"]
        if r <= cumulative:
            return tier
    return "common"


def roll_auction_pokemon(fetch_fn, shiny_chance: float = 0.03, rng=None) -> dict:
    """Roll an auction Pokemon matching its luck-determined rarity tier, level, and price."""
    import random as _random
    gen = rng or _random
    rarity = roll_auction_rarity(gen)
    pool = AUCTION_POOLS[rarity]
    pid = gen.choice(pool)
    info = fetch_fn(pid)
    cfg = RARITY_CONFIG[rarity]
    lo, hi = cfg["level_range"]
    level = gen.randint(lo, hi)
    is_shiny = gen.random() < shiny_chance
    # Derive canonical rarity from info (matches _RARITY_BY_ID identically)
    final_rarity = get_pokemon_rarity(info)
    start_price = get_auction_start_price(info, level, is_shiny=is_shiny)
    min_inc = get_auction_min_increment(final_rarity, is_shiny=is_shiny)
    return {
        "pokemon_id": info["id"],
        "name": info["name"],
        "types": info.get("types", ["normal"]),
        "info": info,
        "level": level,
        "is_shiny": is_shiny,
        "rarity": final_rarity,
        "start_price": start_price,
        "min_increment": min_inc,
    }
