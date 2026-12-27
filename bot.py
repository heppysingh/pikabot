import html
import json
import random
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
import requests

import battle_image
import cloud_sync
import config
import db
import game_data
import pokedex

API_BASE = f"https://api.telegram.org/bot{config.BOT_TOKEN}"
_thread_local = threading.local()


def _get_session() -> requests.Session:
    if not hasattr(_thread_local, "session"):
        _thread_local.session = requests.Session()
    return _thread_local.session


# In-memory state
_spawn_lock = threading.Lock()
_catch_lock = threading.Lock()
_auction_lock = threading.Lock()
_rate_lock = threading.Lock()
_chat_retry_until: dict[int, float] = {}
message_counters: dict[int, int] = {}
battles: dict[str, dict] = {}
pending_moves: dict[str, dict] = {}
pending_trades: dict[str, dict] = {}
pending_sells: dict[str, dict] = {}
_next_auction_time: dict[int, float] = {}


def tg(method: str, payload: dict | None = None, files: dict | None = None):
    chat_id = None
    if payload and "chat_id" in payload:
        try:
            chat_id = int(payload["chat_id"])
        except (TypeError, ValueError):
            chat_id = None

    if chat_id is not None:
        with _rate_lock:
            retry_until = _chat_retry_until.get(chat_id, 0.0)
        if time.time() < retry_until:
            if method == "sendChatAction":
                return {"ok": False, "error_code": 429}

    s = _get_session()
    try:
        if files:
            resp = s.post(f"{API_BASE}/{method}", data=payload, files=files, timeout=20)
        else:
            resp = s.post(f"{API_BASE}/{method}", json=payload, timeout=20)
        data = resp.json()
        if not data.get("ok"):
            if data.get("error_code") == 429 and chat_id is not None:
                retry_after = int(data.get("parameters", {}).get("retry_after", 5))
                with _rate_lock:
                    _chat_retry_until[chat_id] = max(_chat_retry_until.get(chat_id, 0.0), time.time() + retry_after)
            print(f"[TG ERROR] {method}: {data}", flush=True)
        return data
    except (requests.RequestException, ValueError) as e:
        print(f"[TG ERROR] {method}: {e}", flush=True)
        return {"ok": False}


def send_action(chat_id: int, action: str = "typing"):
    with _rate_lock:
        if time.time() < _chat_retry_until.get(chat_id, 0.0):
            return
    tg("sendChatAction", {"chat_id": chat_id, "action": action})


def send_message(chat_id: int, text: str, reply_to: int | None = None, reply_markup: dict | None = None):
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
    }
    if reply_to:
        payload["reply_to_message_id"] = reply_to
    if reply_markup:
        payload["reply_markup"] = reply_markup
    return tg("sendMessage", payload)


def edit_message(chat_id: int, message_id: int, text: str, reply_markup: dict | None = None, is_photo: bool = False):
    if is_photo:
        payload = {
            "chat_id": chat_id,
            "message_id": message_id,
            "caption": text,
            "parse_mode": "HTML",
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        return tg("editMessageCaption", payload)
    payload = {
        "chat_id": chat_id,
        "message_id": message_id,
        "text": text,
        "parse_mode": "HTML",
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    return tg("editMessageText", payload)


def update_battle_scene(chat_id: int, message_id: int, battle: dict, text: str, reply_markup: dict | None = None):
    """Replace the battle message's photo with an updated scene image (e.g. after a switch/KO)."""
    if not battle.get("is_photo"):
        edit_message(chat_id, message_id, text, reply_markup=reply_markup, is_photo=False)
        return
    try:
        m1 = active_mon(battle["p1"])
        m2 = active_mon(battle["p2"])
        img_buf = battle_image.build_battle_image(
            m1,
            m2,
            trainer_sprite_url=battle.get("trainer_sprite"),
            player_sprite_url=battle.get("player_sprite"),
        )
        if img_buf:
            media = {
                "type": "photo",
                "media": "attach://battle_photo",
                "caption": text,
                "parse_mode": "HTML",
            }
            payload = {
                "chat_id": chat_id,
                "message_id": message_id,
                "media": json.dumps(media),
            }
            if reply_markup:
                payload["reply_markup"] = json.dumps(reply_markup)
            res = tg("editMessageMedia", payload, files={"battle_photo": ("battle.png", img_buf, "image/png")})
            if res.get("ok") or res.get("error_code") == 429:
                return
    except Exception as e:
        print(f"[BATTLE IMG UPDATE ERROR] {e}", flush=True)
    edit_message(chat_id, message_id, text, reply_markup=reply_markup, is_photo=True)


def answer_callback(callback_id: str, text: str = "", show_alert: bool = False):
    tg("answerCallbackQuery", {"callback_query_id": callback_id, "text": text, "show_alert": show_alert})


def send_sprite(chat_id: int, pokemon_id: int, caption: str, is_shiny: bool = False, reply_to: int | None = None, reply_markup: dict | None = None):
    kind, value = pokedex.get_sprite(pokemon_id, is_shiny=is_shiny)
    payload = {
        "chat_id": chat_id,
        "caption": caption,
        "parse_mode": "HTML",
    }
    if reply_to:
        payload["reply_to_message_id"] = reply_to
    if reply_markup:
        payload["reply_markup"] = json.dumps(reply_markup) if kind == "file" else reply_markup

    if kind == "file":
        with open(value, "rb") as f:
            return tg("sendPhoto", payload, files={"photo": f})
    else:
        payload["photo"] = value
        return tg("sendPhoto", payload)


def user_label(user: dict) -> str:
    return html.escape(user.get("first_name") or user.get("username") or "Trainer")


def hp_bar(current: int, maximum: int, length: int = 10) -> str:
    if maximum <= 0:
        return "░" * length
    filled = max(0, min(length, round((current / maximum) * length)))
    return "█" * filled + "░" * (length - filled)


def spawn_wild(chat_id: int):
    info, level, is_shiny = pokedex.random_wild_pokemon()
    db.set_spawn(chat_id, info["id"], info["name"], level, is_shiny)
    shiny_tag = " ✨ <b>SHINY!</b>" if is_shiny else ""
    hint = info["name"][0] + "_" * (len(info["name"]) - 1)
    caption = (
        f"🌿 A wild Pokémon appeared!{shiny_tag}\n"
        f"Level: <i>Scales to your current gym</i>\n"
        f"Hint: <code>{hint}</code>\n\n"
        f"Catch it with: <code>/catch &lt;name&gt;</code> (or <code>/c &lt;name&gt;</code>)"
    )
    send_sprite(chat_id, info["id"], caption, is_shiny=is_shiny)


# ---------- PvP Battle Helpers ----------

def active_mon(side: dict) -> dict:
    return side["team"][side["active_idx"]]


def find_next_alive(side: dict) -> int | None:
    for i, m in enumerate(side["team"]):
        if m["battle_hp"] > 0:
            return i
    return None


def ensure_starter(chat_id: int, user: dict, reply_to: int | None = None) -> dict | None:
    """Automatically assign a random starter to any new trainer with 0 Pokemon."""
    db.upsert_player(user["id"], user.get("username", ""), user.get("first_name", ""))
    if db.player_count_pokemon(user["id"]) > 0:
        return None
    starter = random.choice(config.STARTERS)
    base = pokedex.get_pokemon(starter["id"])
    stats = pokedex.calc_stats(base, 5)
    cid = db.add_caught(user["id"], base["id"], base["name"], 5, stats, is_shiny=False)
    send_sprite(
        chat_id,
        base["id"],
        f"🎒 Welcome, <b>{user_label(user)}</b>! You were automatically given starter "
        f"<b>{base['name']}</b> (Lv.5, Box ID: <code>#{cid}</code>)!",
        reply_to=reply_to,
    )
    return base


def _prompt_learn_move(chat_id: int, owner_id: int, mon: dict, new_move: dict):
    """If Pokemon has <4 moves, learn immediately; otherwise send replace-move prompt."""
    current = mon.get("moves") or []
    if any(m["name"].lower() == new_move["name"].lower() for m in current):
        return
    if len(current) < 4:
        current.append(new_move)
        mon["moves"] = current
        if mon.get("id"):
            db.update_pokemon_moves(mon["id"], json.dumps(current))
        send_message(chat_id, f"📘 <b>{html.escape(mon['name'])}</b> learned <b>{html.escape(new_move['name'])}</b>!")
        return

    token = uuid.uuid4().hex[:8]
    pending_moves[token] = {
        "owner_id": owner_id,
        "mon_id": mon["id"],
        "mon_name": mon["name"],
        "moves": list(current),
        "new_move": new_move,
    }
    buttons = [
        [{"text": f"Replace {m['name']} ({m['type'].capitalize()}, {m['power']})", "callback_data": f"lrn:{token}:{i}"}]
        for i, m in enumerate(current)
    ]
    buttons.append([{"text": "❌ Don't learn", "callback_data": f"lrn:{token}:skip"}])
    send_message(
        chat_id,
        f"📘 <b>{html.escape(mon['name'])}</b> wants to learn <b>{html.escape(new_move['name'])}</b> "
        f"({new_move['type'].capitalize()}, Power {new_move['power']})!\n"
        f"It already knows 4 moves. Which move should be forgotten?",
        reply_markup={"inline_keyboard": buttons},
    )


def grant_xp_and_evolve(mon: dict, gained_xp: int, chat_id: int | None = None, owner_id: int | None = None) -> list[str]:
    """Award XP to a Pokemon, handle level-ups, evolutions, and new move prompts."""
    msgs = [f"✨ {mon['name']} gained <b>{gained_xp} XP</b>!"]
    pid = mon["pokemon_id"]
    name = mon["name"]
    level = mon["level"]
    xp = (mon.get("xp") or 0) + gained_xp
    leveled_up = False
    evolved = False
    new_moves_unlocked = []

    while level < 100 and xp >= game_data.xp_for_next_level(level):
        xp -= game_data.xp_for_next_level(level)
        level += 1
        leveled_up = True
        msgs.append(f"⬆️ <b>{name}</b> grew to <b>Lv.{level}</b>!")

        # Check evolution
        evo = game_data.EVOLUTIONS.get(pid)
        if evo and level >= evo[0]:
            old_name = name
            new_pid = evo[1]
            new_base = pokedex.get_pokemon(new_pid)
            pid = new_pid
            name = new_base["name"]
            evolved = True
            msgs.append(f"🎊 <b>{old_name}</b> evolved into <b>{name}</b>!")

        # Check move unlock at this level
        cur_types = pokedex.get_pokemon(pid).get("types", ["normal"])
        unlocked = game_data.learnable_move_at_level(cur_types, level)
        if unlocked:
            new_moves_unlocked.append(unlocked)

    if leveled_up or evolved:
        base = pokedex.get_pokemon(pid)
        stats = pokedex.calc_stats(base, level)
        mon["pokemon_id"] = pid
        mon["level"] = level
        mon["max_hp"] = stats["max_hp"]
        mon["types"] = base.get("types", ["normal"])
        if mon.get("mega_evolved"):
            mult = game_data.MEGA_EVOLUTIONS.get(pid, {}).get("stat_mult", 1.25)
            mon["orig_name"] = base["name"]
            mon["orig_atk"] = stats["atk"]
            mon["orig_def"] = stats["def"]
            mon["orig_spd"] = stats["spd"]
            mon["atk"] = int(stats["atk"] * mult)
            mon["def"] = int(stats["def"] * mult)
            mon["spd"] = int(stats["spd"] * mult)
        else:
            mon["name"] = name
            mon["atk"] = stats["atk"]
            mon["def"] = stats["def"]
            mon["spd"] = stats["spd"]
    else:
        stats = {
            "max_hp": mon["max_hp"],
            "atk": mon.get("orig_atk", mon["atk"]),
            "def": mon.get("orig_def", mon["def"]),
            "spd": mon.get("orig_spd", mon["spd"]),
        }

    mon["xp"] = xp
    db_name = mon.get("orig_name", name) if mon.get("mega_evolved") else name
    db.update_pokemon_progress(mon["id"], pid, db_name, level, xp, stats)

    if chat_id and owner_id and mon.get("id"):
        for nm in new_moves_unlocked:
            _prompt_learn_move(chat_id, owner_id, mon, nm)
    return msgs


def _prepare_battle_team(team: list[dict]) -> list[dict]:
    for m in team:
        base = pokedex.get_pokemon(m["pokemon_id"])
        m["types"] = base.get("types", ["normal"])
        saved_moves = []
        raw_moves = m.get("moves") or ""
        if raw_moves:
            try:
                parsed = json.loads(raw_moves)
                if isinstance(parsed, list) and len(parsed) > 0:
                    saved_moves = parsed[:4]
            except (TypeError, json.JSONDecodeError):
                pass
        if not saved_moves:
            saved_moves = game_data.get_moves_for_types(m["types"], m["level"])
            if m.get("id"):
                db.update_pokemon_moves(m["id"], json.dumps(saved_moves))
        m["moves"] = saved_moves
        m["battle_hp"] = m["max_hp"]
        m["xp"] = m.get("xp") or 0
    return team


def render_battle(battle: dict, log: str = "") -> tuple[str, dict]:
    p1 = battle["p1"]
    p2 = battle["p2"]
    m1 = active_mon(p1)
    m2 = active_mon(p2)
    turn_side = battle[battle["turn"]]
    turn_mon = active_mon(turn_side)

    def _status_tag(m: dict) -> str:
        st = m.get("status")
        if st == "burn":
            return " [BRN]"
        if st == "sleep":
            return " [SLP]"
        if st == "confused":
            return " [CNF]"
        return ""

    text = (
        f"⚔️ <b>PvP Battle: {p1['name']} vs {p2['name']}</b>\n\n"
        f"🔵 <b>{p1['name']}</b> — {html.escape(m1['name'])}{_status_tag(m1)} (Lv.{m1['level']})\n"
        f"HP: [{hp_bar(m1['battle_hp'], m1['max_hp'])}] {m1['battle_hp']}/{m1['max_hp']}\n\n"
        f"🔴 <b>{p2['name']}</b> — {html.escape(m2['name'])}{_status_tag(m2)} (Lv.{m2['level']})\n"
        f"HP: [{hp_bar(m2['battle_hp'], m2['max_hp'])}] {m2['battle_hp']}/{m2['max_hp']}\n"
    )
    if log:
        text += f"\n<i>{log}</i>\n"
    text += f"\n👉 Turn: <b>{turn_side['name']}</b> ({html.escape(turn_mon['name'])})"

    bid = battle["id"]
    moves = turn_mon["moves"]
    end_btn = (
        {"text": "🏃 Run", "callback_data": f"b:{bid}:ff"}
        if battle.get("is_wild")
        else {"text": "🏳️ Forfeit", "callback_data": f"b:{bid}:ff"}
    )
    rows = [
        [
            {"text": f"{moves[0]['name']} ({moves[0]['type'].capitalize()})", "callback_data": f"b:{bid}:mv:0"},
            {"text": f"{moves[1]['name']} ({moves[1]['type'].capitalize()})", "callback_data": f"b:{bid}:mv:1"},
        ],
        [
            {"text": f"{moves[2]['name']} ({moves[2]['type'].capitalize()})", "callback_data": f"b:{bid}:mv:2"},
            {"text": f"{moves[3]['name']} ({moves[3]['type'].capitalize()})", "callback_data": f"b:{bid}:mv:3"},
        ],
    ]
    extra_row = [{"text": "🧪 Items", "callback_data": f"b:{bid}:itemmenu"}]
    if battle.get("is_wild"):
        extra_row.append({"text": "⚾ Catch", "callback_data": f"b:{bid}:catchmenu"})
    mega_info = game_data.MEGA_EVOLUTIONS.get(turn_mon["pokemon_id"])
    if (
        mega_info
        and not turn_mon.get("mega_evolved")
        and not turn_side.get("used_mega")
        and db.get_item_qty(turn_side["id"], mega_info["stone"]) > 0
    ):
        extra_row.append({"text": "💎 Mega Evolve", "callback_data": f"b:{bid}:mega"})
    if extra_row:
        rows.append(extra_row)
    rows.append([{"text": "🔄 Switch", "callback_data": f"b:{bid}:sw"}, end_btn])
    keyboard = {"inline_keyboard": rows}
    return text, keyboard


def _check_before_attack(atk_mon: dict) -> tuple[bool, str]:
    """Check sleep/confusion before a Pokemon attacks. Returns (can_attack, log_note)."""
    st = atk_mon.get("status")
    if st == "sleep":
        turns = atk_mon.get("status_turns", 1) - 1
        if turns <= 0:
            atk_mon["status"] = None
            return True, f"😴 {atk_mon['name']} woke up!"
        atk_mon["status_turns"] = turns
        return False, f"😴 {atk_mon['name']} is fast asleep!"
    if st == "confused":
        turns = atk_mon.get("status_turns", 1) - 1
        if turns <= 0:
            atk_mon["status"] = None
            return True, f"💫 {atk_mon['name']} snapped out of confusion!"
        atk_mon["status_turns"] = turns
        if random.random() < 0.33:
            self_dmg = max(1, atk_mon["max_hp"] // 10)
            atk_mon["battle_hp"] = max(0, atk_mon["battle_hp"] - self_dmg)
            return False, f"💫 {atk_mon['name']} is confused and hurt itself for {self_dmg} dmg!"
        return True, f"💫 {atk_mon['name']} is confused!"
    return True, ""


def _apply_after_attack_status(def_mon: dict, move: dict) -> str:
    """Possibly inflict burn/sleep/confused on defender after a damaging move."""
    if def_mon["battle_hp"] <= 0 or def_mon.get("status"):
        return ""
    st, chance = game_data.status_effect_for_move(move["type"])
    if st and random.random() < chance:
        def_mon["status"] = st
        if st == "sleep":
            def_mon["status_turns"] = random.randint(1, 2)
            return f" 😴 {def_mon['name']} fell asleep!"
        if st == "confused":
            def_mon["status_turns"] = random.randint(1, 3)
            return f" 💫 {def_mon['name']} became confused!"
        if st == "burn":
            return f" 🔥 {def_mon['name']} was burned!"
    return ""


def _apply_burn_tick(mon: dict) -> str:
    if mon.get("status") == "burn" and mon["battle_hp"] > 0:
        bdmg = max(1, mon["max_hp"] // 16)
        mon["battle_hp"] = max(0, mon["battle_hp"] - bdmg)
        return f" 🔥 {mon['name']} took {bdmg} burn dmg!"
    return ""


def calc_move_damage(attacker: dict, defender: dict, move: dict) -> tuple[int, bool, bool, float]:
    """Returns (damage, is_crit, missed, effectiveness)."""
    acc = move.get("accuracy", 100)
    if random.randint(1, 100) > acc:
        return 0, False, True, 1.0
    eff = game_data.type_effectiveness(move["type"], defender.get("types", ["normal"]))
    if eff == 0.0:
        return 0, False, False, 0.0
    power = move["power"]
    stab = 1.5 if move["type"] in attacker.get("types", []) else 1.0
    crit = random.random() < 0.08
    ratio = max(0.4, attacker["atk"] / max(1, defender["def"]))
    if attacker.get("status") == "burn":
        ratio *= 0.5
    dmg = int((((2 * attacker["level"] / 5 + 2) * power * ratio) / 50) + 2)
    dmg = int(dmg * stab * eff * random.uniform(0.85, 1.0))
    if crit:
        dmg = int(dmg * 1.5)
    return max(1, dmg), crit, False, eff


# ---------- Command Handlers ----------

def handle_start(chat_id: int, user: dict, reply_to: int):
    db.upsert_player(user["id"], user.get("username", ""), user.get("first_name", ""))
    count = db.player_count_pokemon(user["id"])
    if count > 0:
        send_message(
            chat_id,
            f"Welcome back, <b>{user_label(user)}</b>! You have <b>{count}</b> Pokémon.\n"
            f"Use /team to view your team or /help for commands.",
            reply_to=reply_to,
        )
        return

    kb = {
        "inline_keyboard": [
            [
                {"text": "👦 Boy", "callback_data": f"oak_g:{user['id']}:boy"},
                {"text": "👧 Girl", "callback_data": f"oak_g:{user['id']}:girl"},
            ]
        ]
    }
    res = tg(
        "sendPhoto",
        {
            "chat_id": chat_id,
            "photo": game_data.OAK_SPRITE,
            "caption": (
                f"<b>Professor Oak</b>:\n"
                f"\"Hello there, <b>{user_label(user)}</b>! Welcome to the world of Pokémon!\n"
                f"First, tell me... are you a boy or a girl?\""
            ),
            "parse_mode": "HTML",
            "reply_to_message_id": reply_to,
            "reply_markup": kb,
        },
    )
    if not res.get("ok"):
        send_message(
            chat_id,
            f"<b>Professor Oak</b>: \"Hello <b>{user_label(user)}</b>! Are you a boy or a girl?\"",
            reply_to=reply_to,
            reply_markup=kb,
        )


def handle_pokedex(chat_id: int, args: str, reply_to: int):
    raw = args.strip().lower()
    if not raw:
        send_message(chat_id, "Usage: <code>/pokedex [shiny] &lt;name or #id&gt;</code> (e.g. <code>/pokedex pikachu</code> or <code>/pokedex shiny charizard</code>)", reply_to=reply_to)
        return

    tokens = raw.split()
    is_shiny = "shiny" in tokens
    tokens = [t for t in tokens if t != "shiny"]
    query = "-".join(tokens).lstrip("#")
    if not query:
        send_message(chat_id, "Usage: <code>/pokedex [shiny] &lt;name or #id&gt;</code>", reply_to=reply_to)
        return

    info = None
    if query.isdigit():
        pid = int(query)
        if 1 <= pid <= 1025:
            info = pokedex.get_pokemon(pid)
    else:
        try:
            resp = _get_session().get(f"https://pokeapi.co/api/v2/pokemon/{query}", timeout=8)
            if resp.status_code == 200:
                d = resp.json()
                info = pokedex.get_pokemon(d["id"])
        except requests.RequestException:
            pass

    if not info:
        send_message(chat_id, f"❌ Pokémon <b>{html.escape(args.strip())}</b> not found.", reply_to=reply_to)
        return

    types_str = " / ".join(t.capitalize() for t in info.get("types", ["normal"]))
    evo_line = ""
    evo = game_data.EVOLUTIONS.get(info["id"])
    if evo:
        evo_info = pokedex.get_pokemon(evo[1])
        evo_line = f"\nEvolves into: <b>{evo_info['name']}</b> at Lv.{evo[0]}"
    trade_evo = game_data.TRADE_EVOLUTIONS.get(info["id"])
    if trade_evo:
        te_info = pokedex.get_pokemon(trade_evo)
        evo_line += f"\nTrade Evolution: <b>{te_info['name']}</b>"

    shiny_tag = " ✨ <b>SHINY</b>" if is_shiny else ""
    rarity = game_data.get_pokemon_rarity(info)
    rarity_label = game_data.get_rarity_label(rarity)
    base_val = game_data.get_auction_start_price(info, 10, is_shiny=is_shiny)
    sell_val = game_data.get_sell_price(info, 10, is_shiny=is_shiny)
    caption = (
        f"📖 <b>#{info['id']:03d} {html.escape(info['name'])}</b>{shiny_tag}\n"
        f"Type: <b>{types_str}</b> | Rarity: <b>{rarity_label}</b>\n"
        f"Base Stats: HP <b>{info['hp']}</b> | ATK <b>{info['atk']}</b> | DEF <b>{info['def']}</b> | SPD <b>{info['spd']}</b>\n"
        f"Lv.10 Value — Auction Base: <b>{base_val} 🪙</b> | Sell: <b>{sell_val} 🪙</b>"
        f"{evo_line}"
    )
    send_sprite(chat_id, info["id"], caption, is_shiny=is_shiny, reply_to=reply_to)


def _normalize_name(name: str) -> str:
    return "".join(ch for ch in name.lower() if ch.isalnum())


def handle_catch(chat_id: int, user: dict, args: str, reply_to: int):
    ensure_starter(chat_id, user, reply_to=reply_to)
    spawn = db.get_active_spawn(chat_id)
    if not spawn:
        send_message(chat_id, "There is no wild Pokémon to catch right now! Keep chatting or use /wild.", reply_to=reply_to)
        return

    guess = args.strip()
    if not guess:
        send_message(chat_id, "Usage: <code>/catch &lt;pokemon name&gt;</code>", reply_to=reply_to)
        return

    if _normalize_name(guess) != _normalize_name(spawn["name"]):
        send_message(chat_id, f"❌ That's not <b>{html.escape(guess)}</b>! Try again.", reply_to=reply_to)
        return

    db.clear_spawn(chat_id)
    base = pokedex.get_pokemon(spawn["pokemon_id"])

    # Scale caught level to 4-5 levels below the average level of the player's current gym/region
    region = db.get_region(user["id"])
    gyms = game_data.get_region_gyms(region)
    elites = game_data.get_region_elite(region)
    prog = db.get_progress(user["id"], region)
    if prog["gym"] < len(gyms):
        gym_team = gyms[prog["gym"]]["team"]
        avg_lvl = sum(lvl for _, _, lvl in gym_team) / len(gym_team)
    elif prog["elite"] < len(elites):
        e4_team = elites[prog["elite"]]["team"]
        avg_lvl = sum(lvl for _, _, lvl in e4_team) / len(e4_team)
    else:
        lead = db.get_team(user["id"])
        avg_lvl = lead[0]["level"] if lead else 10
    catch_level = max(2, round(avg_lvl - random.randint(4, 5)))

    stats = pokedex.calc_stats(base, catch_level)
    caught_id = db.add_caught(
        user["id"],
        spawn["pokemon_id"],
        spawn["name"],
        catch_level,
        stats,
        is_shiny=bool(spawn["is_shiny"]),
    )
    shiny_tag = " ✨ <b>SHINY</b>" if spawn["is_shiny"] else ""
    send_message(
        chat_id,
        f"🎉 Congratulations <b>{user_label(user)}</b>! You caught a Lv.{catch_level} "
        f"{shiny_tag} <b>{spawn['name']}</b>! (Box ID: <code>#{caught_id}</code>)",
        reply_to=reply_to,
    )


def handle_team(chat_id: int, user: dict, reply_to: int):
    send_action(chat_id, "upload_photo")
    team = db.get_team(user["id"])
    if not team:
        send_message(chat_id, "Your team is empty! Use /start or /catch to get Pokémon, then /addteam <id>.", reply_to=reply_to)
        return
    lines = [f"👥 <b>{user_label(user)}'s Team ({len(team)}/{config.MAX_TEAM_SIZE}):</b>"]
    for i, m in enumerate(team, 1):
        shiny = " ✨" if m["is_shiny"] else ""
        lead = " ⭐ LEAD" if i == 1 else ""
        cur_xp = m.get("xp") or 0
        need_xp = game_data.xp_for_next_level(m["level"])
        lines.append(
            f"{i}. <b>{html.escape(m['name'])}{shiny}</b> (Lv.{m['level']}){lead} — "
            f"XP: {cur_xp}/{need_xp} | HP:{m['max_hp']} ATK:{m['atk']} DEF:{m['def']} SPD:{m['spd']} [<code>#{m['id']}</code>]"
        )
    caption = "\n".join(lines)
    try:
        import team_image
        img_buf = team_image.build_team_image(team)
        if img_buf:
            res = tg(
                "sendPhoto",
                {
                    "chat_id": chat_id,
                    "caption": caption,
                    "parse_mode": "HTML",
                    "reply_to_message_id": reply_to,
                },
                files={"photo": ("team.png", img_buf, "image/png")},
            )
            if res.get("ok"):
                return
    except Exception as e:
        print(f"[TEAM IMG ERROR] {e}", flush=True)
    send_message(chat_id, caption, reply_to=reply_to)


def handle_box(chat_id: int, user: dict, reply_to: int):
    box = db.get_box(user["id"], limit=50)
    if not box:
        send_message(chat_id, "Your box is empty! Use /start or /catch to collect Pokémon.", reply_to=reply_to)
        return
    in_team = db.get_team(user["id"])
    in_box = [m for m in box if not m["in_team"]]
    lines = [f"📦 <b>{user_label(user)}'s Pokémon</b>"]
    if in_team:
        lines.append("\n<b>Team (slot 1 leads /wild ±3 lv):</b>")
        for i, m in enumerate(in_team, 1):
            shiny = " ✨" if m["is_shiny"] else ""
            lead = " ⭐ LEAD" if i == 1 else ""
            lines.append(f"• <code>#{m['id']}</code> <b>{html.escape(m['name'])}{shiny}</b> Lv.{m['level']}{lead}")
    if in_box:
        lines.append("\n<b>Box:</b>")
        for m in in_box:
            shiny = " ✨" if m["is_shiny"] else ""
            lines.append(f"• <code>#{m['id']}</code> <b>{html.escape(m['name'])}{shiny}</b> Lv.{m['level']}")
    lines.append("\nUse <code>/swap &lt;id1&gt; &lt;id2&gt;</code> (team↔box or team↔team to change lead), <code>/addteam &lt;id&gt;</code>, <code>/removeteam &lt;id&gt;</code>, or <code>/info &lt;id&gt;</code>.")
    send_message(chat_id, "\n".join(lines), reply_to=reply_to)


def handle_swap(chat_id: int, user: dict, args: str, reply_to: int):
    parts = [p.lstrip("#") for p in args.split()]
    if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
        send_message(chat_id, "Usage: <code>/swap &lt;team_id&gt; &lt;box_id&gt;</code>", reply_to=reply_to)
        return
    ok, msg = db.swap_team_box(user["id"], int(parts[0]), int(parts[1]))
    send_message(chat_id, ("✅ " if ok else "❌ ") + html.escape(msg), reply_to=reply_to)


def handle_addteam(chat_id: int, user: dict, args: str, reply_to: int):
    if not args.strip().lstrip("#").isdigit():
        send_message(chat_id, "Usage: <code>/addteam &lt;box id&gt;</code>", reply_to=reply_to)
        return
    cid = int(args.strip().lstrip("#"))
    ok, msg = db.add_to_team(user["id"], cid)
    send_message(chat_id, ("✅ " if ok else "❌ ") + html.escape(msg), reply_to=reply_to)


def handle_removeteam(chat_id: int, user: dict, args: str, reply_to: int):
    if not args.strip().lstrip("#").isdigit():
        send_message(chat_id, "Usage: <code>/removeteam &lt;box id&gt;</code>", reply_to=reply_to)
        return
    cid = int(args.strip().lstrip("#"))
    ok, msg = db.remove_from_team(user["id"], cid)
    send_message(chat_id, ("✅ " if ok else "❌ ") + html.escape(msg), reply_to=reply_to)


def handle_info(chat_id: int, user: dict, args: str, reply_to: int):
    if not args.strip().lstrip("#").isdigit():
        send_message(chat_id, "Usage: <code>/info &lt;box id&gt;</code>", reply_to=reply_to)
        return
    cid = int(args.strip().lstrip("#"))
    m = db.get_caught_by_id(user["id"], cid)
    if not m:
        send_message(chat_id, "You don't own a Pokémon with that ID.", reply_to=reply_to)
        return
    shiny = " ✨ <b>SHINY</b>" if m["is_shiny"] else ""
    cur_xp = m.get("xp") or 0
    need_xp = game_data.xp_for_next_level(m["level"])
    left_xp = max(0, need_xp - cur_xp)
    evo_line = ""
    evo = game_data.EVOLUTIONS.get(m["pokemon_id"])
    if evo:
        evo_lvl, evo_pid = evo
        evo_name = pokedex.get_pokemon(evo_pid)["name"]
        if m["level"] < evo_lvl:
            total_to_evo = max(0, sum(game_data.xp_for_next_level(lv) for lv in range(m["level"], evo_lvl)) - cur_xp)
            evo_line = f"\nEvolution: <b>{evo_name}</b> at Lv.{evo_lvl} (<b>{total_to_evo} XP</b> left)"
    base_info = pokedex.get_pokemon(m["pokemon_id"])
    rarity = game_data.get_pokemon_rarity(base_info)
    rarity_label = game_data.get_rarity_label(rarity)
    auc_val = game_data.get_auction_start_price(base_info, m["level"], is_shiny=bool(m["is_shiny"]))
    sell_val = game_data.get_sell_price(base_info, m["level"], is_shiny=bool(m["is_shiny"]))
    caption = (
        f"<b>{html.escape(m['name'])}</b>{shiny} (<code>#{m['id']}</code>)\n"
        f"Rarity: <b>{rarity_label}</b>\n"
        f"Level: <b>{m['level']}</b> | XP: <b>{cur_xp}/{need_xp}</b> (<b>{left_xp} XP</b> to next lv)\n"
        f"HP: {m['max_hp']} | ATK: {m['atk']} | DEF: {m['def']} | SPD: {m['spd']}\n"
        f"Value: Auction Base <b>{auc_val} 🪙</b> | Sell <b>{sell_val} 🪙</b>\n"
        f"In Team: {'Yes' if m['in_team'] else 'No'}"
        f"{evo_line}"
    )
    send_sprite(chat_id, m["pokemon_id"], caption, is_shiny=bool(m["is_shiny"]), reply_to=reply_to)


def _prompt_next_pokemon(chat_id: int, message_id: int, battle: dict, side_key: str, log: str):
    """If side has >1 alive Pokemon, let them pick which one to send out; NPCs/last mon auto-send."""
    side = battle[side_key]
    alive = [(i, m) for i, m in enumerate(side["team"]) if m["battle_hp"] > 0]
    if len(alive) == 1 or (battle.get("is_npc") and side_key == "p2"):
        idx, m = alive[0]
        side["active_idx"] = idx
        battle["turn"] = "p1" if (battle.get("is_npc") and side_key == "p2") else side_key
        log += f"\n{side['name']} sent out {m['name']}!"
        text, kb = render_battle(battle, log=log)
        update_battle_scene(chat_id, message_id, battle, text, reply_markup=kb)
        return

    bid = battle["id"]
    battle["awaiting_pick"] = side_key
    buttons = [
        [{"text": f"{m['name']} (Lv.{m['level']}, {m['battle_hp']}/{m['max_hp']} HP)", "callback_data": f"b:{bid}:pick:{side_key}:{i}"}]
        for i, m in alive
    ]
    text = f"⚔️ <b>Battle</b>\n\n<i>{log}</i>\n\n👉 <b>{side['name']}</b>, choose your next Pokémon:"
    update_battle_scene(chat_id, message_id, battle, text, reply_markup={"inline_keyboard": buttons})


def _run_wild_turn(chat_id: int, message_id: int, battle: dict, prev_log: str):
    """Execute the wild Pokemon's counter-attack turn automatically."""
    wild_side = battle["p2"]
    player_side = battle["p1"]
    atk_mon = active_mon(wild_side)
    def_mon = active_mon(player_side)
    move = random.choice(atk_mon["moves"])

    dmg, crit, missed, eff = calc_move_damage(atk_mon, def_mon, move)
    if missed:
        wlog = f"Wild {atk_mon['name']} used {move['name']}, but it missed!"
    elif eff == 0.0:
        wlog = f"Wild {atk_mon['name']} used {move['name']}! No effect on {def_mon['name']}!"
    else:
        def_mon["battle_hp"] = max(0, def_mon["battle_hp"] - dmg)
        extras = []
        if eff >= 2.0:
            extras.append("Super effective!")
        elif eff <= 0.5:
            extras.append("Not very effective...")
        if crit:
            extras.append("CRITICAL HIT!")
        extra_txt = (" " + " ".join(extras)) if extras else ""
        wlog = f"Wild {atk_mon['name']} used {move['name']} for {dmg} dmg!{extra_txt}"

    log = (prev_log + "\n" + wlog).strip()

    if def_mon["battle_hp"] <= 0:
        log += f"\n💀 {def_mon['name']} fainted!"
        next_idx = find_next_alive(player_side)
        if next_idx is None:
            del battles[battle["id"]]
            update_battle_scene(
                chat_id,
                message_id,
                battle,
                f"⚔️ <b>Wild Battle Over!</b>\n\n<i>{log}</i>\n\nWild <b>{atk_mon['name']}</b> won!",
            )
            return
        player_side["active_idx"] = next_idx
        _prompt_next_pokemon(chat_id, message_id, battle, "p1", log)
        return

    battle["turn"] = "p1"
    text, kb = render_battle(battle, log=log)
    edit_message(chat_id, message_id, text, reply_markup=kb, is_photo=battle.get("is_photo", False))


def handle_wild(chat_id: int, user: dict, reply_to: int):
    ensure_starter(chat_id, user, reply_to=reply_to)
    t1 = _prepare_battle_team(db.get_team(user["id"]))
    if not t1:
        send_message(chat_id, "You have no Pokémon in your team! Use /start or /addteam.", reply_to=reply_to)
        return

    # Wild Pokemon spawns within +-3 levels of the leading Pokemon, from player's current region
    region = db.get_region(user["id"])
    reg_info = game_data.REGIONS.get(region, game_data.REGIONS["kanto"])
    lead_level = t1[0]["level"]
    wild_level = max(2, lead_level + random.randint(-3, 3))
    info, _, is_shiny = pokedex.random_wild_pokemon(reg_info["min_id"], reg_info["max_id"])
    stats = pokedex.calc_stats(info, wild_level)
    wild_mon = {
        "id": None,
        "pokemon_id": info["id"],
        "name": info["name"],
        "level": wild_level,
        "max_hp": stats["max_hp"],
        "atk": stats["atk"],
        "def": stats["def"],
        "spd": stats["spd"],
        "is_shiny": 1 if is_shiny else 0,
        "types": info.get("types", ["normal"]),
        "moves": game_data.get_moves_for_types(info.get("types", ["normal"]), wild_level),
        "battle_hp": stats["max_hp"],
        "xp": 0,
    }

    bid = uuid.uuid4().hex[:8]
    player_sprite = game_data.PLAYER_SPRITES.get(db.get_gender(user["id"]))
    battle = {
        "id": bid,
        "chat_id": chat_id,
        "is_wild": True,
        "player_sprite": player_sprite,
        "p1": {"id": user["id"], "name": user_label(user), "team": t1, "active_idx": 0},
        "p2": {"id": 0, "name": f"Wild {wild_mon['name']}", "team": [wild_mon], "active_idx": 0},
        "turn": "p1",
        "is_photo": False,
    }
    battles[bid] = battle

    shiny_tag = " ✨" if is_shiny else ""
    text, kb = render_battle(battle, log=f"A wild {wild_mon['name']}{shiny_tag} (Lv.{wild_level}) appeared!")
    try:
        img_buf = battle_image.build_battle_image(t1[0], wild_mon, player_sprite_url=player_sprite)
        if img_buf:
            res = tg(
                "sendPhoto",
                {
                    "chat_id": chat_id,
                    "caption": text,
                    "parse_mode": "HTML",
                    "reply_to_message_id": reply_to,
                    "reply_markup": json.dumps(kb),
                },
                files={"photo": ("battle.png", img_buf, "image/png")},
            )
            if res.get("ok"):
                battle["is_photo"] = True
                return
    except Exception as e:
        print(f"[WILD IMG ERROR] {e}", flush=True)
    send_message(chat_id, text, reply_to=reply_to, reply_markup=kb)


def handle_duel(chat_id: int, user: dict, message: dict):
    reply = message.get("reply_to_message")
    reply_to = message["message_id"]
    if not reply or not reply.get("from"):
        send_message(chat_id, "Reply to another trainer's message with <code>/duel</code> to challenge them!", reply_to=reply_to)
        return

    opponent = reply["from"]
    if opponent.get("is_bot") or opponent["id"] == user["id"]:
        send_message(chat_id, "You must reply to another real trainer to duel!", reply_to=reply_to)
        return

    ensure_starter(chat_id, user, reply_to=reply_to)
    ensure_starter(chat_id, opponent, reply_to=reply_to)

    t1 = _prepare_battle_team(db.get_team(user["id"]))
    t2 = _prepare_battle_team(db.get_team(opponent["id"]))
    if not t1:
        send_message(chat_id, "You have no Pokémon in your team! Use /start or /addteam.", reply_to=reply_to)
        return
    if not t2:
        send_message(chat_id, f"{user_label(opponent)} has no Pokémon in their team!", reply_to=reply_to)
        return

    bid = uuid.uuid4().hex[:8]
    first_turn = "p1" if t1[0]["spd"] >= t2[0]["spd"] else "p2"
    player_sprite = game_data.PLAYER_SPRITES.get(db.get_gender(user["id"]))
    opp_sprite = game_data.PLAYER_SPRITES.get(db.get_gender(opponent["id"]))
    battle = {
        "id": bid,
        "chat_id": chat_id,
        "player_sprite": player_sprite,
        "trainer_sprite": opp_sprite,
        "p1": {"id": user["id"], "name": user_label(user), "team": t1, "active_idx": 0},
        "p2": {"id": opponent["id"], "name": user_label(opponent), "team": t2, "active_idx": 0},
        "turn": first_turn,
        "is_photo": False,
    }
    battles[bid] = battle

    text, kb = render_battle(battle, log="Battle started!")
    try:
        img_buf = battle_image.build_battle_image(t1[0], t2[0], trainer_sprite_url=opp_sprite, player_sprite_url=player_sprite)
        if img_buf:
            res = tg(
                "sendPhoto",
                {
                    "chat_id": chat_id,
                    "caption": text,
                    "parse_mode": "HTML",
                    "reply_to_message_id": reply_to,
                    "reply_markup": json.dumps(kb),
                },
                files={"photo": ("battle.png", img_buf, "image/png")},
            )
            if res.get("ok"):
                battle["is_photo"] = True
                return
    except Exception as e:
        print(f"[BATTLE IMG ERROR] {e}", flush=True)
    send_message(chat_id, text, reply_to=reply_to, reply_markup=kb)


def handle_leaderboard(chat_id: int, reply_to: int):
    rows = db.get_leaderboard(10)
    if not rows:
        send_message(chat_id, "No trainers yet!", reply_to=reply_to)
        return
    lines = ["🏆 <b>Top Trainers</b>"]
    for i, r in enumerate(rows, 1):
        name = html.escape(r["first_name"] or r["username"] or "Trainer")
        lines.append(f"{i}. <b>{name}</b> — {r['wins']}W/{r['losses']}L | {r['caught_count']} caught")
    send_message(chat_id, "\n".join(lines), reply_to=reply_to)


def handle_trade(chat_id: int, user: dict, args: str, message: dict):
    reply = message.get("reply_to_message")
    reply_to = message["message_id"]
    if not reply or not reply.get("from"):
        send_message(chat_id, "Reply to a trainer's message with <code>/trade &lt;your_id&gt; &lt;their_id&gt;</code>!", reply_to=reply_to)
        return
    partner = reply["from"]
    if partner.get("is_bot") or partner["id"] == user["id"]:
        send_message(chat_id, "You must reply to another real trainer to trade!", reply_to=reply_to)
        return

    parts = [p.lstrip("#") for p in args.split()]
    if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
        send_message(chat_id, "Usage (reply to trainer): <code>/trade &lt;your_id&gt; &lt;their_id&gt;</code>", reply_to=reply_to)
        return

    my_id, their_id = int(parts[0]), int(parts[1])
    m1 = db.get_caught_by_id(user["id"], my_id)
    m2 = db.get_caught_by_id(partner["id"], their_id)
    if not m1:
        send_message(chat_id, f"You don't own a Pokémon with ID <code>#{my_id}</code>.", reply_to=reply_to)
        return
    if not m2:
        send_message(chat_id, f"{user_label(partner)} doesn't own a Pokémon with ID <code>#{their_id}</code>.", reply_to=reply_to)
        return

    tid = uuid.uuid4().hex[:8]
    pending_trades[tid] = {
        "p1_id": user["id"],
        "p1_name": user_label(user),
        "m1": m1,
        "p2_id": partner["id"],
        "p2_name": user_label(partner),
        "m2": m2,
    }
    kb = {
        "inline_keyboard": [
            [
                {"text": "✅ Accept Trade", "callback_data": f"tr:{tid}:yes"},
                {"text": "❌ Decline", "callback_data": f"tr:{tid}:no"},
            ]
        ]
    }
    send_message(
        chat_id,
        f"🔄 <b>Trade Offer</b>\n\n"
        f"<b>{user_label(user)}</b> offers: <b>{html.escape(m1['name'])}</b> (Lv.{m1['level']}, <code>#{m1['id']}</code>)\n"
        f"<b>{user_label(partner)}</b> gives: <b>{html.escape(m2['name'])}</b> (Lv.{m2['level']}, <code>#{m2['id']}</code>)\n\n"
        f"👉 Waiting for <b>{user_label(partner)}</b> to accept!",
        reply_to=reply_to,
        reply_markup=kb,
    )


def handle_candy(chat_id: int, user: dict, args: str, reply_to: int):
    db.upsert_player(user["id"], user.get("username", ""), user.get("first_name", ""))
    if not args.strip().lstrip("#").isdigit():
        send_message(chat_id, "Usage: <code>/candy &lt;box id&gt;</code>", reply_to=reply_to)
        return
    cid = int(args.strip().lstrip("#"))
    mon = db.get_caught_by_id(user["id"], cid)
    if not mon:
        send_message(chat_id, "You don't own a Pokémon with that ID.", reply_to=reply_to)
        return
    if mon["level"] >= 100:
        send_message(chat_id, f"{html.escape(mon['name'])} is already Lv.100!", reply_to=reply_to)
        return
    if not db.consume_item(user["id"], "rarecandy", 1):
        send_message(chat_id, "You don't have any Rare Candy! Buy some in /store.", reply_to=reply_to)
        return

    needed = game_data.xp_for_next_level(mon["level"])
    base = pokedex.get_pokemon(mon["pokemon_id"])
    mon["types"] = base.get("types", ["normal"])
    raw_moves = mon.get("moves") or ""
    try:
        mon["moves"] = json.loads(raw_moves) if raw_moves else game_data.get_moves_for_types(mon["types"], mon["level"])
    except (TypeError, json.JSONDecodeError):
        mon["moves"] = game_data.get_moves_for_types(mon["types"], mon["level"])
    mon["xp"] = 0
    msgs = grant_xp_and_evolve(mon, needed, chat_id=chat_id, owner_id=user["id"])
    send_message(chat_id, f"🍬 Used a <b>Rare Candy</b> on <b>{html.escape(mon['name'])}</b>!\n" + "\n".join(msgs), reply_to=reply_to)


def _render_store_page(user_id: int, section: str = "items") -> tuple[str, dict]:
    coins = db.get_coins(user_id)
    if section == "mega":
        lines = [
            f"💎 <b>PokéMart — Mega Stones</b>",
            f"Your balance: <b>{coins} 🪙 Pokécoins</b>",
            "",
        ]
        btns = []
        for key, item in game_data.STORE_ITEMS.items():
            if item["category"] == "megastone":
                owned = " ✅" if db.get_item_qty(user_id, key) > 0 else ""
                lines.append(f"• {item['name']} — <b>{item['price']} 🪙</b>{owned}")
                btns.append({"text": f"{item['name']} ({item['price']})", "callback_data": f"buy:{user_id}:{key}"})
        rows = [btns[i:i + 2] for i in range(0, len(btns), 2)]
        rows.append([{"text": "↩️ Back to Items & Balls", "callback_data": f"shop:{user_id}:items"}])
        return "\n".join(lines), {"inline_keyboard": rows}

    lines = [
        f"🛒 <b>PokéMart — Items &amp; Poké Balls</b>",
        f"Your balance: <b>{coins} 🪙 Pokécoins</b>",
        "",
    ]
    btns = []
    for key, item in game_data.STORE_ITEMS.items():
        if item["category"] in ("ball", "candy", "battle_item"):
            lines.append(f"• {item['name']} — <b>{item['price']} 🪙</b>")
            btns.append({"text": f"{item['name']} ({item['price']})", "callback_data": f"buy:{user_id}:{key}"})
    rows = [btns[i:i + 2] for i in range(0, len(btns), 2)]
    rows.append([{"text": "💎 Mega Stones Section →", "callback_data": f"shop:{user_id}:mega"}])
    return "\n".join(lines), {"inline_keyboard": rows}


def handle_store(chat_id: int, user: dict, reply_to: int):
    db.upsert_player(user["id"], user.get("username", ""), user.get("first_name", ""))
    text, kb = _render_store_page(user["id"], "items")
    send_message(chat_id, text, reply_to=reply_to, reply_markup=kb)


def handle_bag(chat_id: int, user: dict, reply_to: int):
    db.upsert_player(user["id"], user.get("username", ""), user.get("first_name", ""))
    coins = db.get_coins(user["id"])
    inv = db.get_inventory(user["id"])
    lines = [f"🎒 <b>{user_label(user)}'s Bag</b>", f"Balance: <b>{coins} 🪙 Pokécoins</b>", ""]
    if not inv:
        lines.append("Your bag is empty. Visit /store to buy Poké Balls and Mega Stones!")
    else:
        for key, qty in inv.items():
            item = game_data.STORE_ITEMS.get(key)
            name = item["name"] if item else key
            lines.append(f"• {name} × <b>{qty}</b>")
    send_message(chat_id, "\n".join(lines), reply_to=reply_to)


ADMIN_IDS = {8599880613, 7830180558}


# ---------- Sell & Auction Helpers ----------

def _is_mon_busy(user_id: int, caught_id: int) -> str | None:
    """Return reason string if the Pokemon is currently in an active battle or pending trade."""
    for b in list(battles.values()):
        for side_key in ("p1", "p2"):
            side = b.get(side_key)
            if side and side.get("id") == user_id:
                for m in side.get("team", []):
                    if m.get("id") == caught_id:
                        return "in an active battle"
    for tr in list(pending_trades.values()):
        if tr.get("p1_id") == user_id and tr.get("m1", {}).get("id") == caught_id:
            return "in a pending trade"
        if tr.get("p2_id") == user_id and tr.get("m2", {}).get("id") == caught_id:
            return "in a pending trade"
    return None


def handle_sell(chat_id: int, user: dict, args: str, reply_to: int):
    db.upsert_player(user["id"], user.get("username", ""), user.get("first_name", ""))
    raw = args.strip().lstrip("#")
    if not raw.isdigit():
        send_message(chat_id, "Usage: <code>/sell &lt;box id&gt;</code>", reply_to=reply_to)
        return
    cid = int(raw)
    mon = db.get_caught_by_id(user["id"], cid)
    if not mon:
        send_message(chat_id, "You don't own a Pokémon with that ID.", reply_to=reply_to)
        return
    if db.player_count_pokemon(user["id"]) <= 1:
        send_message(chat_id, "❌ You cannot sell your last remaining Pokémon!", reply_to=reply_to)
        return
    busy = _is_mon_busy(user["id"], cid)
    if busy:
        send_message(chat_id, f"❌ You cannot sell <b>{html.escape(mon['name'])}</b> while it is {busy}.", reply_to=reply_to)
        return

    info = pokedex.get_pokemon(mon["pokemon_id"])
    rarity = game_data.get_pokemon_rarity(info)
    rarity_label = game_data.get_rarity_label(rarity)
    is_shiny = bool(mon.get("is_shiny"))
    auc_val = game_data.get_auction_start_price(info, mon["level"], is_shiny=is_shiny)
    sell_val = game_data.get_sell_price(info, mon["level"], is_shiny=is_shiny)
    shiny_tag = " ✨ <b>SHINY</b>" if is_shiny else ""

    token = uuid.uuid4().hex[:8]
    pending_sells[token] = {
        "owner_id": user["id"],
        "mon_id": cid,
        "mon_name": mon["name"],
        "pokemon_id": mon["pokemon_id"],
        "level": mon["level"],
        "is_shiny": is_shiny,
        "rarity_label": rarity_label,
        "sell_price": sell_val,
    }
    kb = {
        "inline_keyboard": [
            [
                {"text": f"✅ Sell for {sell_val} 🪙", "callback_data": f"sell:{token}:yes"},
                {"text": "❌ Cancel", "callback_data": f"sell:{token}:no"},
            ]
        ]
    }
    send_message(
        chat_id,
        f"💰 <b>Confirm Sale</b>\n\n"
        f"Pokémon: <b>{html.escape(mon['name'])}</b>{shiny_tag} (Lv.{mon['level']}, <code>#{cid}</code>)\n"
        f"Rarity: <b>{rarity_label}</b>\n"
        f"Auction Base Value: <b>{auc_val} 🪙</b>\n"
        f"Sell Payout (50%): <b>{sell_val} 🪙</b>\n\n"
        f"<i>This action cannot be undone.</i>",
        reply_to=reply_to,
        reply_markup=kb,
    )


def _format_time_left(ends_at: float) -> str:
    secs = max(0, int(round(ends_at - time.time())))
    mins, rem = divmod(secs, 60)
    return f"{mins}m {rem:02d}s" if mins > 0 else f"{rem}s"


def _render_auction_view(auc: dict) -> tuple[str, dict]:
    rarity = auc["rarity"]
    rarity_label = game_data.get_rarity_label(rarity)
    shiny_tag = " ✨ <b>SHINY!</b>" if auc.get("is_shiny") else ""
    min_inc = int(auc["min_increment"])
    has_bid = auc.get("highest_bidder_id") is not None
    cur_bid = int(auc.get("current_bid") or 0)
    min_next = cur_bid + min_inc if has_bid else int(auc["start_price"])
    time_left = _format_time_left(float(auc["ends_at"]))

    bid_line = (
        f"Highest Bid: <b>{cur_bid} 🪙</b> by <b>{html.escape(auc.get('highest_bidder_name') or 'Trainer')}</b>"
        if has_bid
        else f"Starting Bid: <b>{int(auc['start_price'])} 🪙</b> (No bids yet!)"
    )

    info = pokedex.get_pokemon(auc["pokemon_id"])
    types_str = " / ".join(t.capitalize() for t in info.get("types", ["normal"]))

    caption = (
        f"🔨 <b>POKÉMON AUCTION</b>\n\n"
        f"<b>{html.escape(auc['name'])}</b>{shiny_tag} (Lv.{auc['level']})\n"
        f"Rarity: <b>{rarity_label}</b> | Type: <b>{types_str}</b>\n"
        f"{bid_line}\n"
        f"Min Increment: <b>+{min_inc} 🪙</b> | Next Min Bid: <b>{min_next} 🪙</b>\n"
        f"⏳ Time Left: <b>{time_left}</b>\n\n"
        f"Use <code>/bid &lt;amount&gt;</code> or tap a quick-bid button below!"
    )
    aid = auc["id"]
    kb = {
        "inline_keyboard": [
            [
                {"text": f"Bid {min_next} 🪙", "callback_data": f"auc:{aid}:{min_next}"},
                {"text": f"Bid {min_next + min_inc} 🪙", "callback_data": f"auc:{aid}:{min_next + min_inc}"},
            ],
            [
                {"text": f"Bid {min_next + min_inc * 3} 🪙", "callback_data": f"auc:{aid}:{min_next + min_inc * 3}"},
            ],
        ]
    }
    return caption, kb


def _finish_auction(auction_id: int):
    auc = db.finalize_auction(auction_id)
    if not auc:
        return
    chat_id = auc["chat_id"]
    msg_id = auc.get("message_id")
    rarity_label = game_data.get_rarity_label(auc["rarity"])
    shiny_tag = " ✨ <b>SHINY</b>" if auc.get("is_shiny") else ""

    if auc.get("highest_bidder_id") is not None:
        winner_id = int(auc["highest_bidder_id"])
        winner_name = html.escape(auc.get("highest_bidder_name") or "Trainer")
        winning_bid = int(auc.get("current_bid") or 0)
        try:
            base = pokedex.get_pokemon(auc["pokemon_id"])
            stats = pokedex.calc_stats(base, auc["level"])
            cid = db.add_caught(
                winner_id,
                auc["pokemon_id"],
                auc["name"],
                auc["level"],
                stats,
                is_shiny=bool(auc.get("is_shiny")),
            )
            init_moves = game_data.get_moves_for_types(base.get("types", ["normal"]), auc["level"])
            db.update_pokemon_moves(cid, json.dumps(init_moves))
            final_text = (
                f"🔨 <b>AUCTION ENDED!</b>\n\n"
                f"🏆 <b>{winner_name}</b> won <b>{html.escape(auc['name'])}</b>{shiny_tag} "
                f"(Lv.{auc['level']}, {rarity_label}) for <b>{winning_bid} 🪙</b>!\n"
                f"Box ID: <code>#{cid}</code>"
            )
        except Exception as e:
            print(f"[AUCTION AWARD ERROR] auction={auction_id}: {e}", flush=True)
            db.add_coins(winner_id, winning_bid)
            final_text = (
                f"⚠️ <b>Auction Error</b>\n"
                f"Could not deliver <b>{html.escape(auc['name'])}</b>. "
                f"Refunded <b>{winning_bid} 🪙</b> to <b>{winner_name}</b>."
            )
    else:
        final_text = (
            f"🔨 <b>AUCTION ENDED!</b>\n\n"
            f"No bids were placed for <b>{html.escape(auc['name'])}</b>{shiny_tag} "
            f"(Lv.{auc['level']}, {rarity_label}). It returned to the wild!"
        )

    if msg_id:
        res = edit_message(chat_id, msg_id, final_text, is_photo=True)
        if not res.get("ok"):
            send_message(chat_id, final_text)
    else:
        send_message(chat_id, final_text)


def start_auction(chat_id: int, forced_pokemon: dict | None = None) -> dict | None:
    with _auction_lock:
        existing = db.get_active_auction(chat_id)
        if existing:
            return existing
        if forced_pokemon is not None:
            rolled = forced_pokemon
        else:
            rolled = game_data.roll_auction_pokemon(
                pokedex.get_pokemon,
                shiny_chance=config.AUCTION_SHINY_CHANCE,
            )
        now = time.time()
        ends_at = now + config.AUCTION_DURATION_SECONDS
        aid = db.create_auction(
            chat_id=chat_id,
            pokemon_id=rolled["pokemon_id"],
            name=rolled["name"],
            level=rolled["level"],
            is_shiny=rolled["is_shiny"],
            rarity=rolled["rarity"],
            start_price=rolled["start_price"],
            min_increment=rolled["min_increment"],
            started_at=now,
            ends_at=ends_at,
        )
        auc = db.get_auction_by_id(aid)

    caption, kb = _render_auction_view(auc)
    res = send_sprite(chat_id, auc["pokemon_id"], caption, is_shiny=bool(auc["is_shiny"]), reply_markup=kb)
    if res.get("ok") and res.get("result", {}).get("message_id"):
        db.set_auction_message_id(aid, res["result"]["message_id"])

    timer = threading.Timer(config.AUCTION_DURATION_SECONDS, _finish_auction, args=(aid,))
    timer.daemon = True
    timer.start()
    print(
        f"[AUCTION] Started auction #{aid} in chat={chat_id}: "
        f"{auc['name']} Lv.{auc['level']} ({auc['rarity']}, shiny={auc['is_shiny']}, start={auc['start_price']})",
        flush=True,
    )
    return auc


def _start_auction_scheduler():
    now = time.time()
    for cid in config.ALLOWED_CHATS:
        _next_auction_time[cid] = now + random.randint(
            config.AUCTION_MIN_INTERVAL_SECONDS,
            config.AUCTION_MAX_INTERVAL_SECONDS,
        )

    def _loop():
        while True:
            time.sleep(15)
            cur = time.time()
            for cid in list(config.ALLOWED_CHATS):
                due = _next_auction_time.get(cid)
                if due is None:
                    _next_auction_time[cid] = cur + random.randint(
                        config.AUCTION_MIN_INTERVAL_SECONDS,
                        config.AUCTION_MAX_INTERVAL_SECONDS,
                    )
                    continue
                if cur >= due:
                    _next_auction_time[cid] = cur + random.randint(
                        config.AUCTION_MIN_INTERVAL_SECONDS,
                        config.AUCTION_MAX_INTERVAL_SECONDS,
                    )
                    try:
                        if not db.get_active_auction(cid):
                            start_auction(cid)
                    except Exception as e:
                        print(f"[AUCTION SCHEDULER ERROR] chat={cid}: {e}", flush=True)

    threading.Thread(target=_loop, daemon=True).start()
    print(
        f"[AUCTION] Scheduler enabled (every {config.AUCTION_MIN_INTERVAL_SECONDS // 60}-"
        f"{config.AUCTION_MAX_INTERVAL_SECONDS // 60} min, {config.AUCTION_DURATION_SECONDS // 60} min duration).",
        flush=True,
    )


def handle_auction(chat_id: int, user: dict, reply_to: int):
    db.upsert_player(user["id"], user.get("username", ""), user.get("first_name", ""))
    auc = db.get_active_auction(chat_id)
    if auc:
        caption, kb = _render_auction_view(auc)
        res = send_sprite(chat_id, auc["pokemon_id"], caption, is_shiny=bool(auc["is_shiny"]), reply_to=reply_to, reply_markup=kb)
        if res.get("ok") and res.get("result", {}).get("message_id"):
            db.set_auction_message_id(auc["id"], res["result"]["message_id"])
        return
    due = _next_auction_time.get(chat_id)
    if due:
        mins_left = max(1, int((due - time.time()) // 60) + 1)
        eta = f"Next random auction in roughly <b>~{mins_left} min</b>."
    else:
        eta = "Auctions spawn randomly every 30–60 minutes in allowed group chats."
    send_message(
        chat_id,
        f"🔨 No active auction right now.\n{eta}\n"
        f"<i>Each auction lasts 5 minutes — highest bid wins!</i>",
        reply_to=reply_to,
    )


def handle_bid(chat_id: int, user: dict, args: str, reply_to: int):
    db.upsert_player(user["id"], user.get("username", ""), user.get("first_name", ""))
    raw = args.strip().replace(",", "")
    if not raw.isdigit() or int(raw) <= 0:
        send_message(chat_id, "Usage: <code>/bid &lt;amount&gt;</code>", reply_to=reply_to)
        return
    auc = db.get_active_auction(chat_id)
    if not auc:
        send_message(chat_id, "There is no active auction in this chat right now!", reply_to=reply_to)
        return
    amount = int(raw)
    bidder_name = user.get("first_name") or user.get("username") or "Trainer"
    ok, msg, updated = db.place_auction_bid(auc["id"], user["id"], bidder_name, amount)
    if not ok:
        send_message(chat_id, f"❌ {html.escape(msg)}", reply_to=reply_to)
        return
    if updated and updated.get("message_id"):
        caption, kb = _render_auction_view(updated)
        edit_message(chat_id, updated["message_id"], caption, reply_markup=kb, is_photo=True)
    send_message(
        chat_id,
        f"✅ <b>{user_label(user)}</b> bid <b>{amount} 🪙</b> on <b>{html.escape(updated['name'])}</b>! "
        f"({html.escape(_format_time_left(float(updated['ends_at'])))} left)",
        reply_to=reply_to,
    )


def _build_npc_team(team_spec: list[tuple[int, str, int]]) -> list[dict]:
    team = []
    for pid, name, lvl in team_spec:
        base = pokedex.get_pokemon(pid)
        stats = pokedex.calc_stats(base, lvl)
        team.append({
            "id": None,
            "pokemon_id": pid,
            "name": name,
            "level": lvl,
            "max_hp": stats["max_hp"],
            "atk": stats["atk"],
            "def": stats["def"],
            "spd": stats["spd"],
            "is_shiny": 0,
            "types": base.get("types", ["normal"]),
            "moves": game_data.get_moves_for_types(base.get("types", ["normal"]), lvl),
            "battle_hp": stats["max_hp"],
            "xp": 0,
        })
    return team


def _start_npc_battle(chat_id: int, user: dict, reply_to: int, npc: dict, mode: str, idx: int, region: str = "kanto"):
    ensure_starter(chat_id, user, reply_to=reply_to)
    raw_team = db.get_team(user["id"])
    if mode == "gym":
        reg_info = game_data.REGIONS.get(region, game_data.REGIONS["kanto"])
        min_id, max_id = reg_info["min_id"], reg_info["max_id"]
        raw_team = [m for m in raw_team if min_id <= m["pokemon_id"] <= max_id]
        if not raw_team:
            send_message(
                chat_id,
                f"🔒 For <b>{reg_info['name']}</b> Gym battles, you can only use <b>{reg_info['name']}</b> Pokémon "
                f"(#{min_id}–#{max_id})! Add one to your team with <code>/addteam</code> or catch one in <code>/wild</code>.",
                reply_to=reply_to,
            )
            return
    t1 = _prepare_battle_team(raw_team)
    if not t1:
        send_message(chat_id, "You have no Pokémon in your team! Use /start or /addteam.", reply_to=reply_to)
        return
    t2 = _build_npc_team(npc["team"])
    bid = uuid.uuid4().hex[:8]
    player_sprite = game_data.PLAYER_SPRITES.get(db.get_gender(user["id"]))
    battle = {
        "id": bid,
        "chat_id": chat_id,
        "is_npc": True,
        "npc_mode": mode,
        "npc_idx": idx,
        "npc_region": region,
        "npc": npc,
        "trainer_sprite": npc.get("sprite"),
        "player_sprite": player_sprite,
        "p1": {"id": user["id"], "name": user_label(user), "team": t1, "active_idx": 0},
        "p2": {"id": 0, "name": npc["name"], "team": t2, "active_idx": 0},
        "turn": "p1",
        "is_photo": False,
    }
    battles[bid] = battle
    header = f"🏟️ <b>{npc['name']}</b>: \"{npc['intro']}\""
    text, kb = render_battle(battle, log=header)
    try:
        img_buf = battle_image.build_battle_image(
            t1[0],
            t2[0],
            trainer_sprite_url=npc.get("sprite"),
            player_sprite_url=player_sprite,
        )
        if img_buf:
            res = tg(
                "sendPhoto",
                {
                    "chat_id": chat_id,
                    "caption": text,
                    "parse_mode": "HTML",
                    "reply_to_message_id": reply_to,
                    "reply_markup": json.dumps(kb),
                },
                files={"photo": ("battle.png", img_buf, "image/png")},
            )
            if res.get("ok"):
                battle["is_photo"] = True
                return
    except Exception as e:
        print(f"[NPC IMG ERROR] {e}", flush=True)
    send_message(chat_id, text, reply_to=reply_to, reply_markup=kb)


def handle_gym(chat_id: int, user: dict, reply_to: int):
    ensure_starter(chat_id, user, reply_to=reply_to)
    region = db.get_region(user["id"])
    gyms = game_data.get_region_gyms(region)
    reg_name = game_data.REGIONS[region]["name"]
    prog = db.get_progress(user["id"], region)
    idx = prog["gym"]
    if idx >= len(gyms):
        send_message(
            chat_id,
            f"🏆 You already defeated all {len(gyms)} {reg_name} Gym Leaders! Challenge the League with <code>/elite</code>!",
            reply_to=reply_to,
        )
        return
    _start_npc_battle(chat_id, user, reply_to, gyms[idx], "gym", idx, region=region)


def handle_elite(chat_id: int, user: dict, reply_to: int):
    ensure_starter(chat_id, user, reply_to=reply_to)
    region = db.get_region(user["id"])
    gyms = game_data.get_region_gyms(region)
    elites = game_data.get_region_elite(region)
    reg_name = game_data.REGIONS[region]["name"]
    prog = db.get_progress(user["id"], region)
    if prog["gym"] < len(gyms):
        send_message(
            chat_id,
            f"🔒 Defeat all {len(gyms)} {reg_name} Gym Leaders first! Progress: <b>{prog['gym']}/{len(gyms)}</b> badges. Use <code>/gym</code>.",
            reply_to=reply_to,
        )
        return
    idx = prog["elite"]
    if idx >= len(elites):
        send_message(
            chat_id,
            f"👑 You are already the <b>{reg_name} Pokémon League Champion</b>! Use <code>/fly &lt;region&gt;</code> to travel or <code>/badges</code> to view badges.",
            reply_to=reply_to,
        )
        return
    _start_npc_battle(chat_id, user, reply_to, elites[idx], "elite", idx, region=region)


def handle_badges(chat_id: int, user: dict, reply_to: int):
    db.upsert_player(user["id"], user.get("username", ""), user.get("first_name", ""))
    region = db.get_region(user["id"])
    reg_name = game_data.REGIONS[region]["name"]
    gyms = game_data.get_region_gyms(region)
    elites = game_data.get_region_elite(region)
    prog = db.get_progress(user["id"], region)
    earned = [g["badge"] for g in gyms[: prog["gym"]]]
    lines = [
        f"🌍 Region: <b>{reg_name}</b> | Fly Tokens: <b>{db.get_item_qty(user['id'], 'flytoken')}</b>",
        f"🏅 <b>{user_label(user)}'s {reg_name} Badges ({len(earned)}/{len(gyms)}):</b>",
    ]
    if earned:
        lines.append("\n".join(f"• {b}" for b in earned))
    else:
        lines.append(f"No badges yet. Challenge {gyms[0]['name']} with <code>/gym</code>!")
    if prog["gym"] < len(gyms):
        nxt = gyms[prog["gym"]]
        lines.append(f"\nNext Gym: <b>{nxt['name']}</b> ({nxt['city']})")
    elif prog["elite"] < len(elites):
        nxt = elites[prog["elite"]]
        lines.append(f"\nNext League Battle: <b>{nxt['name']}</b> ({nxt['title']}) — use <code>/elite</code>")
    else:
        lines.append(f"\n👑 <b>{reg_name} Champion!</b> Use <code>/fly sinnoh</code> or <code>/fly kalos</code> to travel.")
    send_message(chat_id, "\n".join(lines), reply_to=reply_to)


def handle_fly(chat_id: int, user: dict, args: str, reply_to: int):
    db.upsert_player(user["id"], user.get("username", ""), user.get("first_name", ""))
    cur = db.get_region(user["id"])
    target = args.strip().lower()
    tokens = db.get_item_qty(user["id"], "flytoken")
    if not target or target not in game_data.REGIONS:
        opts = ", ".join(f"<code>{r}</code>" for r in game_data.REGIONS)
        send_message(
            chat_id,
            f"✈️ Current region: <b>{game_data.REGIONS[cur]['name']}</b>\n"
            f"Fly Tokens: <b>{tokens}</b>\n\n"
            f"Usage: <code>/fly &lt;region&gt;</code> ({opts})\n"
            f"<i>Defeat a region's Elite Four &amp; Champion to earn a Fly Token!</i>",
            reply_to=reply_to,
        )
        return
    if target == cur:
        send_message(chat_id, f"You are already in <b>{game_data.REGIONS[cur]['name']}</b>!", reply_to=reply_to)
        return
    if not db.consume_item(user["id"], "flytoken", 1):
        send_message(chat_id, "🔒 You need a <b>Fly Token</b>! Beat the Elite Four &amp; Champion to earn one.", reply_to=reply_to)
        return
    db.set_region(user["id"], target)
    send_message(
        chat_id,
        f"✈️ <b>{user_label(user)}</b> flew to <b>{game_data.REGIONS[target]['name']}</b>!\n"
        f"Wild Pokémon in <code>/wild</code> and gyms in <code>/gym</code> are now from <b>{game_data.REGIONS[target]['name']}</b>!",
        reply_to=reply_to,
    )
    prof = game_data.REGION_PROFESSORS.get(target)
    if prof and not db.has_claimed_starter(user["id"], target):
        buttons = [
            [{"text": f"{s['name']} ({s['type']})", "callback_data": f"regstarter:{user['id']}:{target}:{s['id']}"}]
            for s in prof["starters"]
        ]
        res = tg(
            "sendPhoto",
            {
                "chat_id": chat_id,
                "photo": prof["sprite"],
                "caption": f"<b>{prof['name']}</b>:\n\"{prof['intro']}\"",
                "parse_mode": "HTML",
                "reply_to_message_id": reply_to,
                "reply_markup": {"inline_keyboard": buttons},
            },
        )
        if not res.get("ok"):
            send_message(
                chat_id,
                f"<b>{prof['name']}</b>:\n\"{prof['intro']}\"",
                reply_to=reply_to,
                reply_markup={"inline_keyboard": buttons},
            )


def handle_admin(chat_id: int, user: dict, reply_to: int):
    if user["id"] not in ADMIN_IDS:
        send_message(chat_id, "⛔ Admin only.", reply_to=reply_to)
        return
    st = db.get_player_stats()
    send_message(
        chat_id,
        "🛠️ <b>Admin Panel</b>\n"
        f"• Registered trainers: <b>{st['players']}</b>\n"
        f"• Total caught Pokémon: <b>{st['caught']}</b>\n"
        f"• Active battles: <b>{len(battles)}</b>\n\n"
        "<b>Commands:</b>\n"
        "• <code>/give @username &lt;amount&gt;</code> — Give Pokécoins\n"
        "• <code>/startauction [shiny] [name|#id] [level]</code> — Start a 5-min auction now",
        reply_to=reply_to,
    )


def _lookup_pokemon_by_query(query: str) -> dict | None:
    """Resolve a Pokemon by numeric ID (1-1025) or name via PokeAPI/cache."""
    q = query.strip().lower().lstrip("#")
    if not q:
        return None
    if q.isdigit():
        pid = int(q)
        if 1 <= pid <= 1025:
            return pokedex.get_pokemon(pid)
        return None
    try:
        resp = _get_session().get(f"https://pokeapi.co/api/v2/pokemon/{q}", timeout=8)
        if resp.status_code == 200:
            d = resp.json()
            return pokedex.get_pokemon(d["id"])
    except requests.RequestException:
        pass
    return None


def handle_startauction(chat_id: int, user: dict, args: str, reply_to: int):
    if user["id"] not in ADMIN_IDS:
        send_message(chat_id, "⛔ Admin only.", reply_to=reply_to)
        return
    if db.get_active_auction(chat_id):
        send_message(
            chat_id,
            "⚠️ An auction is already active in this chat! Wait for it to finish before starting another.",
            reply_to=reply_to,
        )
        return

    raw = args.strip()
    forced_pokemon = None
    if raw:
        tokens = raw.lower().split()
        is_shiny = False
        if "shiny" in tokens:
            is_shiny = True
            tokens = [t for t in tokens if t != "shiny"]
        if not tokens:
            send_message(
                chat_id,
                "Usage: <code>/startauction [shiny] [name|#id] [level]</code>\n"
                "Examples: <code>/startauction</code>, <code>/startauction mewtwo</code>, "
                "<code>/startauction shiny charizard 50</code>, <code>/startauction #150 60</code>",
                reply_to=reply_to,
            )
            return

        custom_level = None
        if len(tokens) >= 2 and tokens[-1].isdigit():
            custom_level = int(tokens.pop())
            if not (1 <= custom_level <= 100):
                send_message(chat_id, "❌ Level must be between 1 and 100.", reply_to=reply_to)
                return

        query = "-".join(tokens)
        info = _lookup_pokemon_by_query(query)
        if not info:
            send_message(chat_id, f"❌ Pokémon <b>{html.escape(query)}</b> not found.", reply_to=reply_to)
            return

        rarity = game_data.get_pokemon_rarity(info)
        cfg = game_data.RARITY_CONFIG[rarity]
        if custom_level is None:
            lo, hi = cfg["level_range"]
            level = random.randint(lo, hi)
        else:
            level = custom_level
        if not is_shiny:
            is_shiny = random.random() < config.AUCTION_SHINY_CHANCE
        forced_pokemon = {
            "pokemon_id": info["id"],
            "name": info["name"],
            "types": info.get("types", ["normal"]),
            "info": info,
            "level": level,
            "is_shiny": is_shiny,
            "rarity": rarity,
            "start_price": game_data.get_auction_start_price(info, level, is_shiny=is_shiny),
            "min_increment": game_data.get_auction_min_increment(rarity, is_shiny=is_shiny),
        }

    # Push next auto-auction window forward so an automatic auction doesn't overlap soon after
    _next_auction_time[chat_id] = time.time() + random.randint(
        config.AUCTION_MIN_INTERVAL_SECONDS,
        config.AUCTION_MAX_INTERVAL_SECONDS,
    )
    auc = start_auction(chat_id, forced_pokemon=forced_pokemon)
    if not auc:
        send_message(chat_id, "❌ Could not start auction.", reply_to=reply_to)


def handle_give(chat_id: int, user: dict, args: str, reply_to: int):
    if user["id"] not in ADMIN_IDS:
        send_message(chat_id, "⛔ Admin only.", reply_to=reply_to)
        return
    parts = args.split()
    if len(parts) != 2 or not parts[1].lstrip("-").isdigit():
        send_message(chat_id, "Usage: <code>/give @username &lt;amount&gt;</code>", reply_to=reply_to)
        return
    target_name, amount = parts[0], int(parts[1])
    target = db.find_player_by_username(target_name)
    if not target:
        send_message(chat_id, f"❌ Trainer <b>{html.escape(target_name)}</b> not found in database.", reply_to=reply_to)
        return
    new_bal = db.add_coins(target["user_id"], amount)
    send_message(
        chat_id,
        f"✅ Gave <b>{amount} 🪙</b> to <b>@{html.escape(target['username'])}</b>! "
        f"New balance: <b>{new_bal} 🪙</b>",
        reply_to=reply_to,
    )


def handle_help(chat_id: int, reply_to: int):
    send_message(
        chat_id,
        "🎮 <b>PokéBot Commands</b>\n"
        "/start — Meet Professor Oak, pick gender &amp; starter\n"
        "/catch &lt;name&gt; — Catch the wild Pokémon in chat (alias: /c)\n"
        "/wild — Battle &amp; catch a wild Pokémon in your region (±3 lv of lead)\n"
        "/gym — Challenge your current region's next Gym Leader\n"
        "/elite — Challenge the Elite Four &amp; Champion (earn Fly Token!)\n"
        "/badges — View your earned badges, region &amp; Fly Tokens\n"
        "/fly &lt;region&gt; — Travel to kanto, sinnoh, or kalos (1 Fly Token)\n"
        "/duel (reply) — Challenge another trainer to PvP\n"
        "/trade &lt;my_id&gt; &lt;their_id&gt; (reply) — Trade Pokémon (with trade evolutions!)\n"
        "/team — View your active team (with mini sprites)\n"
        "/box — View your Team &amp; Box Pokémon IDs\n"
        "/swap &lt;id1&gt; &lt;id2&gt; — Swap team↔box or team↔team (set lead)\n"
        "/addteam &lt;id&gt; — Add Pokémon to your team\n"
        "/removeteam &lt;id&gt; — Remove Pokémon from your team\n"
        "/info &lt;id&gt; — View Pokémon stats &amp; sprite\n"
        "/pokedex [shiny] &lt;name or #id&gt; — Look up a Pokémon &amp; sprite\n"
        "/store — Buy Poké Balls, Potions, Berries, Rare Candy &amp; Mega Stones\n"
        "/bag — View your Pokécoins &amp; items\n"
        "/candy &lt;id&gt; — Use a Rare Candy to instantly level up\n"
        "/sell &lt;id&gt; — Sell a Pokémon for Pokécoins (based on rarity &amp; level)\n"
        "/auction — View the active 5-min auction or next auction countdown\n"
        "/bid &lt;amount&gt; — Place a bid in the active auction\n"
        "/leaderboard — View top trainers",
        reply_to=reply_to,
    )


# ---------- Callback Query Handler ----------

def handle_callback(cb: dict):
    cb_id = cb["id"]
    data = cb.get("data", "")
    user = cb["from"]
    msg = cb.get("message")
    if not msg:
        answer_callback(cb_id)
        return
    chat_id = msg["chat"]["id"]
    message_id = msg["message_id"]

    # Regional starter selection (Sinnoh / Kalos)
    if data.startswith("regstarter:"):
        _, owner_id, region, pid = data.split(":")
        if user["id"] != int(owner_id):
            answer_callback(cb_id, "This starter selection is for another trainer!", show_alert=True)
            return
        if db.has_claimed_starter(user["id"], region):
            answer_callback(cb_id, f"You already chose your {game_data.REGIONS[region]['name']} starter!", show_alert=True)
            return
        base = pokedex.get_pokemon(int(pid))
        stats = pokedex.calc_stats(base, 5)
        cid = db.add_caught(user["id"], base["id"], base["name"], 5, stats, is_shiny=False)
        db.mark_starter_claimed(user["id"], region)
        answer_callback(cb_id, f"You chose {base['name']}!")
        edit_message(
            chat_id,
            message_id,
            f"🎉 <b>{user_label(user)}</b> chose <b>{base['name']}</b> (Lv.5, Box ID: <code>#{cid}</code>) "
            f"as their <b>{game_data.REGIONS[region]['name']}</b> starter!",
            is_photo=bool(msg.get("photo")),
        )
        send_sprite(chat_id, base["id"], f"Welcome to {game_data.REGIONS[region]['name']}, <b>{base['name']}</b>!")
        return

    # Professor Oak gender selection
    if data.startswith("oak_g:"):
        _, owner_id, gender = data.split(":")
        if user["id"] != int(owner_id):
            answer_callback(cb_id, "This onboarding is for another trainer!", show_alert=True)
            return
        db.set_gender(user["id"], gender)
        answer_callback(cb_id, f"Selected {gender.capitalize()}!")
        buttons = [
            [{"text": f"{s['name']} ({s['type']})", "callback_data": f"starter:{user['id']}:{s['id']}"}]
            for s in config.STARTERS
        ]
        edit_message(
            chat_id,
            message_id,
            f"<b>Professor Oak</b>:\n"
            f"\"Wonderful! Now, <b>{user_label(user)}</b>, which starter Pokémon would you like to choose?\"",
            reply_markup={"inline_keyboard": buttons},
            is_photo=bool(msg.get("photo")),
        )
        return

    # Starter selection
    if data.startswith("starter:"):
        _, owner_id, pid = data.split(":")
        if user["id"] != int(owner_id):
            answer_callback(cb_id, "This starter selection is for another trainer!", show_alert=True)
            return
        if db.player_count_pokemon(user["id"]) > 0:
            answer_callback(cb_id, "You already chose a starter!", show_alert=True)
            return
        base = pokedex.get_pokemon(int(pid))
        stats = pokedex.calc_stats(base, 5)
        cid = db.add_caught(user["id"], base["id"], base["name"], 5, stats, is_shiny=False)
        answer_callback(cb_id, f"You chose {base['name']}!")
        edit_message(
            chat_id,
            message_id,
            f"🎉 <b>{user_label(user)}</b> chose <b>{base['name']}</b> (Lv.5, Box ID: <code>#{cid}</code>)!\n"
            f"Use /team to see your team or wait for wild Pokémon to spawn!",
        )
        send_sprite(chat_id, base["id"], f"Welcome, <b>{base['name']}</b>!")
        return

    # Trade confirmation
    if data.startswith("tr:"):
        _, tid, choice = data.split(":")
        tr = pending_trades.get(tid)
        if not tr:
            answer_callback(cb_id, "This trade offer has expired.", show_alert=True)
            return
        if user["id"] != tr["p2_id"] and not (choice == "no" and user["id"] == tr["p1_id"]):
            answer_callback(cb_id, "Only the invited trainer can respond!", show_alert=True)
            return
        pending_trades.pop(tid, None)
        if choice == "no":
            answer_callback(cb_id, "Trade declined.")
            edit_message(chat_id, message_id, f"❌ Trade between <b>{tr['p1_name']}</b> and <b>{tr['p2_name']}</b> was cancelled.")
            return
        if not db.swap_pokemon_owners(tr["m1"]["id"], tr["p1_id"], tr["m2"]["id"], tr["p2_id"]):
            answer_callback(cb_id, "Trade failed — one Pokémon is no longer owned.", show_alert=True)
            edit_message(chat_id, message_id, "❌ Trade failed because ownership changed.")
            return

        evo_notes = []
        for mon in (tr["m1"], tr["m2"]):
            evo_pid = game_data.TRADE_EVOLUTIONS.get(mon["pokemon_id"])
            if evo_pid:
                new_base = pokedex.get_pokemon(evo_pid)
                stats = pokedex.calc_stats(new_base, mon["level"])
                db.update_pokemon_progress(mon["id"], evo_pid, new_base["name"], mon["level"], mon.get("xp") or 0, stats)
                evo_notes.append(f"🎊 <b>{html.escape(mon['name'])}</b> evolved into <b>{html.escape(new_base['name'])}</b> during the trade!")

        answer_callback(cb_id, "Trade complete!")
        extra = ("\n\n" + "\n".join(evo_notes)) if evo_notes else ""
        edit_message(
            chat_id,
            message_id,
            f"✅ <b>Trade Complete!</b>\n"
            f"• <b>{tr['p1_name']}</b> received <b>{html.escape(tr['m2']['name'])}</b> (<code>#{tr['m2']['id']}</code>)\n"
            f"• <b>{tr['p2_name']}</b> received <b>{html.escape(tr['m1']['name'])}</b> (<code>#{tr['m1']['id']}</code>)\n"
            f"<i>(Both placed in /box — use /addteam or /swap to add them to your team.)</i>{extra}",
        )
        return

    # Store section switcher
    if data.startswith("shop:"):
        _, owner_id, section = data.split(":")
        if user["id"] != int(owner_id):
            answer_callback(cb_id, "Open your own /store to browse!", show_alert=True)
            return
        answer_callback(cb_id)
        text, kb = _render_store_page(user["id"], section)
        edit_message(chat_id, message_id, text, reply_markup=kb)
        return

    # Store purchase
    if data.startswith("buy:"):
        _, owner_id, item_key = data.split(":")
        if user["id"] != int(owner_id):
            answer_callback(cb_id, "Open your own /store to buy items!", show_alert=True)
            return
        item = game_data.STORE_ITEMS.get(item_key)
        if not item:
            answer_callback(cb_id, "Unknown item.", show_alert=True)
            return
        if item["category"] == "megastone" and db.get_item_qty(user["id"], item_key) > 0:
            answer_callback(cb_id, f"You already own {item['name']}!", show_alert=True)
            return
        if not db.spend_coins(user["id"], item["price"]):
            answer_callback(cb_id, f"Not enough Pokécoins! Need {item['price']}.", show_alert=True)
            return
        db.add_item(user["id"], item_key, 1)
        bal = db.get_coins(user["id"])
        answer_callback(cb_id, f"Bought {item['name']}! Balance: {bal} 🪙", show_alert=True)
        return

    # Sell confirmation
    if data.startswith("sell:"):
        _, token, choice = data.split(":")
        ps = pending_sells.get(token)
        if not ps:
            answer_callback(cb_id, "This sell prompt has expired.", show_alert=True)
            return
        if user["id"] != ps["owner_id"]:
            answer_callback(cb_id, "This sell prompt is for another trainer!", show_alert=True)
            return
        pending_sells.pop(token, None)
        if choice == "no":
            answer_callback(cb_id, "Sale cancelled.")
            edit_message(chat_id, message_id, f"❌ Sale of <b>{html.escape(ps['mon_name'])}</b> cancelled.")
            return
        busy = _is_mon_busy(user["id"], ps["mon_id"])
        if busy:
            answer_callback(cb_id, f"Cannot sell while {busy}!", show_alert=True)
            edit_message(chat_id, message_id, f"❌ Sale cancelled — <b>{html.escape(ps['mon_name'])}</b> is {busy}.")
            return
        info = pokedex.get_pokemon(ps["pokemon_id"])
        payout = game_data.get_sell_price(info, ps["level"], is_shiny=ps["is_shiny"])
        ok, msg, new_bal, sold_mon = db.sell_pokemon(user["id"], ps["mon_id"], payout)
        if not ok:
            answer_callback(cb_id, msg, show_alert=True)
            edit_message(chat_id, message_id, f"❌ {html.escape(msg)}")
            return
        shiny_tag = " ✨" if sold_mon.get("is_shiny") else ""
        answer_callback(cb_id, f"Sold for {payout} 🪙!")
        edit_message(
            chat_id,
            message_id,
            f"💰 <b>Sold!</b>\n"
            f"<b>{user_label(user)}</b> sold <b>{html.escape(sold_mon['name'])}{shiny_tag}</b> "
            f"(Lv.{sold_mon['level']}, {ps['rarity_label']}) for <b>+{payout} 🪙</b>!\n"
            f"New balance: <b>{new_bal} 🪙</b>",
        )
        return

    # Auction quick-bid buttons
    if data.startswith("auc:"):
        _, aid_str, amt_str = data.split(":")
        if not aid_str.isdigit() or not amt_str.isdigit():
            answer_callback(cb_id, "Invalid bid.", show_alert=True)
            return
        db.upsert_player(user["id"], user.get("username", ""), user.get("first_name", ""))
        bidder_name = user.get("first_name") or user.get("username") or "Trainer"
        ok, msg, updated = db.place_auction_bid(int(aid_str), user["id"], bidder_name, int(amt_str))
        if not ok:
            answer_callback(cb_id, msg, show_alert=True)
            return
        answer_callback(cb_id, msg)
        caption, kb = _render_auction_view(updated)
        edit_message(chat_id, message_id, caption, reply_markup=kb, is_photo=bool(msg.get("photo")))
        return

    # Move learning / replacement prompt
    if data.startswith("lrn:"):
        _, token, choice = data.split(":")
        pm = pending_moves.get(token)
        if not pm:
            answer_callback(cb_id, "This move prompt has expired.", show_alert=True)
            return
        if user["id"] != pm["owner_id"]:
            answer_callback(cb_id, "This move prompt is for another trainer!", show_alert=True)
            return
        pending_moves.pop(token, None)
        if choice == "skip":
            answer_callback(cb_id, "Skipped.")
            edit_message(
                chat_id,
                message_id,
                f"📘 <b>{html.escape(pm['mon_name'])}</b> did not learn <b>{html.escape(pm['new_move']['name'])}</b>.",
            )
            return
        idx = int(choice)
        old_move = pm["moves"][idx]
        pm["moves"][idx] = pm["new_move"]
        db.update_pokemon_moves(pm["mon_id"], json.dumps(pm["moves"]))
        answer_callback(cb_id, f"Learned {pm['new_move']['name']}!")
        edit_message(
            chat_id,
            message_id,
            f"📘 <b>{html.escape(pm['mon_name'])}</b> forgot <b>{html.escape(old_move['name'])}</b> "
            f"and learned <b>{html.escape(pm['new_move']['name'])}</b>!",
        )
        return

    # PvP battle actions
    if data.startswith("b:"):
        parts = data.split(":")
        bid = parts[1]
        action = parts[2]
        battle = battles.get(bid)
        if not battle:
            answer_callback(cb_id, "This battle has ended.", show_alert=True)
            return

        turn_key = battle["turn"]
        opp_key = "p2" if turn_key == "p1" else "p1"
        turn_side = battle[turn_key]
        opp_side = battle[opp_key]

        if action == "pick":
            side_key = parts[3]
            idx = int(parts[4])
            side = battle[side_key]
            if user["id"] != side["id"]:
                answer_callback(cb_id, "Only that trainer can choose their next Pokémon!", show_alert=True)
                return
            if side["team"][idx]["battle_hp"] <= 0:
                answer_callback(cb_id, "That Pokémon has fainted!", show_alert=True)
                return
            side["active_idx"] = idx
            battle.pop("awaiting_pick", None)
            battle["turn"] = side_key
            answer_callback(cb_id)
            text, kb = render_battle(battle, log=f"{side['name']} sent out {active_mon(side)['name']}!")
            update_battle_scene(chat_id, message_id, battle, text, reply_markup=kb)
            return

        if user["id"] != turn_side["id"]:
            answer_callback(cb_id, "It's not your turn!", show_alert=True)
            return

        is_photo = battle.get("is_photo", False)

        if action == "ff":
            if battle.get("is_wild"):
                del battles[bid]
                answer_callback(cb_id, "You ran away!")
                edit_message(
                    chat_id,
                    message_id,
                    f"🏃 <b>{turn_side['name']}</b> ran away from the wild Pokémon!",
                    is_photo=is_photo,
                )
                return
            db.record_pvp_result(opp_side["id"], turn_side["id"])
            db.add_coins(opp_side["id"], 100)
            db.add_coins(turn_side["id"], 25)
            del battles[bid]
            answer_callback(cb_id, "You forfeited.")
            edit_message(
                chat_id,
                message_id,
                f"🏳️ <b>{turn_side['name']}</b> forfeited!\n"
                f"🏆 <b>{opp_side['name']}</b> wins (+100 🪙)! ({turn_side['name']} +25 🪙)",
                is_photo=is_photo,
            )
            return

        if action == "mega":
            cur_mon = active_mon(turn_side)
            mega_info = game_data.MEGA_EVOLUTIONS.get(cur_mon["pokemon_id"])
            if not mega_info or cur_mon.get("mega_evolved") or turn_side.get("used_mega"):
                answer_callback(cb_id, "Cannot Mega Evolve right now!", show_alert=True)
                return
            if db.get_item_qty(turn_side["id"], mega_info["stone"]) <= 0:
                answer_callback(cb_id, "You don't own the required Mega Stone!", show_alert=True)
                return
            mult = mega_info["stat_mult"]
            old_atk, old_def, old_spd = cur_mon["atk"], cur_mon["def"], cur_mon["spd"]
            cur_mon["orig_name"] = cur_mon["name"]
            cur_mon["orig_atk"] = old_atk
            cur_mon["orig_def"] = old_def
            cur_mon["orig_spd"] = old_spd
            cur_mon["mega_evolved"] = True
            turn_side["used_mega"] = True
            cur_mon["name"] = mega_info["name"]
            cur_mon["atk"] = int(cur_mon["atk"] * mult)
            cur_mon["def"] = int(cur_mon["def"] * mult)
            cur_mon["spd"] = int(cur_mon["spd"] * mult)
            answer_callback(cb_id, f"Mega Evolved into {mega_info['name']}!")
            text, kb = render_battle(
                battle,
                log=(
                    f"💎 {turn_side['name']}'s Pokémon Mega Evolved into <b>{mega_info['name']}</b>!\n"
                    f"ATK {old_atk}→<b>{cur_mon['atk']}</b> | DEF {old_def}→<b>{cur_mon['def']}</b> | SPD {old_spd}→<b>{cur_mon['spd']}</b>"
                ),
            )
            update_battle_scene(chat_id, message_id, battle, text, reply_markup=kb)
            return

        if action == "itemmenu":
            inv = db.get_inventory(turn_side["id"])
            buttons = []
            for key, item in game_data.STORE_ITEMS.items():
                if item["category"] == "battle_item" and inv.get(key, 0) > 0:
                    buttons.append([{"text": f"{item['name']} (×{inv[key]})", "callback_data": f"b:{bid}:useitem:{key}"}])
            if not buttons:
                answer_callback(cb_id, "No potions or berries! Buy some in /store.", show_alert=True)
                return
            buttons.append([{"text": "↩️ Back", "callback_data": f"b:{bid}:back"}])
            answer_callback(cb_id)
            text, _ = render_battle(battle, log="Choose an item to use:")
            edit_message(chat_id, message_id, text, reply_markup={"inline_keyboard": buttons}, is_photo=is_photo)
            return

        if action == "useitem":
            item_key = parts[3]
            item = game_data.STORE_ITEMS.get(item_key)
            if not item or item["category"] != "battle_item" or not db.consume_item(turn_side["id"], item_key, 1):
                answer_callback(cb_id, "You don't have that item!", show_alert=True)
                return
            cur_mon = active_mon(turn_side)
            if item.get("heal"):
                healed = min(item["heal"], cur_mon["max_hp"] - cur_mon["battle_hp"])
                cur_mon["battle_hp"] += healed
                log = f"🧪 {turn_side['name']} used {item['name']} on {cur_mon['name']} (+{healed} HP)!"
            elif item.get("cure_status"):
                cur_mon["status"] = None
                log = f"🫐 {turn_side['name']} used {item['name']} on {cur_mon['name']}! Status cured!"
            else:
                log = f"Used {item['name']}!"
            answer_callback(cb_id, f"Used {item['name']}!")
            if battle.get("is_wild") or battle.get("is_npc"):
                _run_wild_turn(chat_id, message_id, battle, log)
                return
            battle["turn"] = opp_key
            text, kb = render_battle(battle, log=log)
            edit_message(chat_id, message_id, text, reply_markup=kb, is_photo=is_photo)
            return

        if action == "catchmenu":
            if not battle.get("is_wild"):
                answer_callback(cb_id, "You can't catch a trainer's Pokémon!", show_alert=True)
                return
            inv = db.get_inventory(turn_side["id"])
            buttons = []
            for key, item in game_data.STORE_ITEMS.items():
                if item["category"] == "ball" and inv.get(key, 0) > 0:
                    buttons.append([{"text": f"Throw {item['name']} (×{inv[key]})", "callback_data": f"b:{bid}:throw:{key}"}])
            if not buttons:
                answer_callback(cb_id, "No Poké Balls! Buy some in /store.", show_alert=True)
                return
            buttons.append([{"text": "↩️ Back", "callback_data": f"b:{bid}:back"}])
            answer_callback(cb_id)
            text, _ = render_battle(battle, log="Choose a Poké Ball to throw:")
            edit_message(chat_id, message_id, text, reply_markup={"inline_keyboard": buttons}, is_photo=is_photo)
            return

        if action == "throw":
            if not battle.get("is_wild"):
                return
            ball_key = parts[3]
            item = game_data.STORE_ITEMS.get(ball_key)
            if not item or item.get("category") != "ball":
                answer_callback(cb_id, "Invalid Poké Ball!", show_alert=True)
                return
            with _catch_lock:
                if battles.get(bid) is not battle:
                    answer_callback(cb_id, "This battle has ended.", show_alert=True)
                    return
            if not db.consume_item(turn_side["id"], ball_key, 1):
                answer_callback(cb_id, "You don't have that ball!", show_alert=True)
                return
            wild_mon = active_mon(battle["p2"])
            prob = game_data.catch_probability(wild_mon["battle_hp"], wild_mon["max_hp"], ball_key)
            answer_callback(cb_id, f"Threw {item['name']}!")
            if random.random() <= prob:
                with _catch_lock:
                    if battles.pop(bid, None) is None:
                        return
                stats = {
                    "hp": wild_mon["max_hp"],
                    "max_hp": wild_mon["max_hp"],
                    "atk": wild_mon["atk"],
                    "def": wild_mon["def"],
                    "spd": wild_mon["spd"],
                }
                cid = db.add_caught(
                    turn_side["id"],
                    wild_mon["pokemon_id"],
                    wild_mon["name"],
                    wild_mon["level"],
                    stats,
                    is_shiny=bool(wild_mon.get("is_shiny")),
                )
                caught_moves = game_data.get_moves_for_types(wild_mon.get("types", ["normal"]), wild_mon["level"])
                db.update_pokemon_moves(cid, json.dumps(caught_moves))
                db.add_coins(turn_side["id"], 15)

                wild_info = pokedex.get_pokemon(wild_mon["pokemon_id"])
                rarity = game_data.get_pokemon_rarity(wild_info)
                rarity_label = game_data.get_rarity_label(rarity)
                gained_xp = game_data.xp_gain_for_catch(wild_mon["level"], wild_info)
                xp_msgs = grant_xp_and_evolve(
                    active_mon(turn_side),
                    gained_xp,
                    chat_id=chat_id,
                    owner_id=turn_side["id"],
                )

                shiny_tag = " ✨ <b>SHINY</b>" if wild_mon.get("is_shiny") else ""
                edit_message(
                    chat_id,
                    message_id,
                    f"🎉 Gotcha! <b>{turn_side['name']}</b> caught{shiny_tag} <b>{wild_mon['name']}</b> "
                    f"(Lv.{wild_mon['level']}, {rarity_label}) with a {item['name']}!\n"
                    f"Box ID: <code>#{cid}</code> | +15 🪙\n"
                    + " ".join(xp_msgs),
                    is_photo=is_photo,
                )
                return
            _run_wild_turn(chat_id, message_id, battle, f"{wild_mon['name']} broke free from the {item['name']}!")
            return

        if action == "sw":
            buttons = []
            for i, m in enumerate(turn_side["team"]):
                if i != turn_side["active_idx"] and m["battle_hp"] > 0:
                    buttons.append(
                        [{"text": f"{m['name']} (Lv.{m['level']}, {m['battle_hp']}/{m['max_hp']} HP)", "callback_data": f"b:{bid}:dosw:{i}"}]
                    )
            if not buttons:
                answer_callback(cb_id, "No other Pokémon available to switch!", show_alert=True)
                return
            buttons.append([{"text": "↩️ Back", "callback_data": f"b:{bid}:back"}])
            answer_callback(cb_id)
            text, _ = render_battle(battle, log="Choose a Pokémon to switch in:")
            edit_message(chat_id, message_id, text, reply_markup={"inline_keyboard": buttons}, is_photo=is_photo)
            return

        if action == "back":
            answer_callback(cb_id)
            text, kb = render_battle(battle)
            edit_message(chat_id, message_id, text, reply_markup=kb, is_photo=is_photo)
            return

        if action == "dosw":
            idx = int(parts[3])
            if turn_side["team"][idx]["battle_hp"] <= 0:
                answer_callback(cb_id, "That Pokémon has fainted!", show_alert=True)
                return
            turn_side["active_idx"] = idx
            new_mon = active_mon(turn_side)
            answer_callback(cb_id)
            log = f"{turn_side['name']} switched to {new_mon['name']}!"
            if battle.get("is_wild") or battle.get("is_npc"):
                _run_wild_turn(chat_id, message_id, battle, log)
                return
            battle["turn"] = opp_key
            text, kb = render_battle(battle, log=log)
            update_battle_scene(chat_id, message_id, battle, text, reply_markup=kb)
            return

        if action in ("mv", "atk"):
            atk_mon = active_mon(turn_side)
            def_mon = active_mon(opp_side)
            if action == "mv":
                mv_idx = int(parts[3])
                move = atk_mon["moves"][mv_idx]
            else:
                mv_idx = 1 if parts[3] == "1" else 0
                move = atk_mon["moves"][mv_idx]

            can_atk, pre_log = _check_before_attack(atk_mon)
            if not can_atk:
                log = pre_log
            else:
                dmg, crit, missed, eff = calc_move_damage(atk_mon, def_mon, move)
                if missed:
                    log = (pre_log + " " if pre_log else "") + f"{atk_mon['name']} used {move['name']}, but it missed!"
                elif eff == 0.0:
                    log = (pre_log + " " if pre_log else "") + f"{atk_mon['name']} used {move['name']}! It has no effect on {def_mon['name']}!"
                else:
                    def_mon["battle_hp"] = max(0, def_mon["battle_hp"] - dmg)
                    extras = []
                    if eff >= 2.0:
                        extras.append("Super effective!")
                    elif eff <= 0.5:
                        extras.append("Not very effective...")
                    if crit:
                        extras.append("CRITICAL HIT!")
                    extra_txt = (" " + " ".join(extras)) if extras else ""
                    st_note = _apply_after_attack_status(def_mon, move)
                    log = (pre_log + " " if pre_log else "") + f"{atk_mon['name']} used {move['name']} for {dmg} dmg!{extra_txt}{st_note}"
            log += _apply_burn_tick(atk_mon)

            answer_callback(cb_id)

            if def_mon["battle_hp"] <= 0:
                log += f"\n💀 {def_mon['name']} fainted!"
                xp_msgs = grant_xp_and_evolve(
                    atk_mon,
                    game_data.xp_gain_for_ko(def_mon["level"]),
                    chat_id=chat_id,
                    owner_id=turn_side["id"],
                )
                log += "\n" + " ".join(xp_msgs)

                next_idx = find_next_alive(opp_side)
                if next_idx is None:
                    if battle.get("is_wild"):
                        coins_won = 20 + def_mon["level"] * 2
                        db.add_coins(turn_side["id"], coins_won)
                        coin_msg = f"\n🪙 +{coins_won} Pokécoins!"
                    elif battle.get("is_npc"):
                        npc = battle["npc"]
                        reg = battle.get("npc_region", "kanto")
                        coins_won = npc.get("reward", 200)
                        db.add_coins(turn_side["id"], coins_won)
                        if battle.get("npc_mode") == "gym":
                            db.set_gym_progress(turn_side["id"], battle["npc_idx"] + 1, reg)
                            coin_msg = f"\n\n<b>{npc['name']}</b>: \"{npc['win']}\"\n🏅 Earned <b>{npc['badge']}</b>! | +{coins_won} 🪙"
                        else:
                            elites = game_data.get_region_elite(reg)
                            new_idx = battle["npc_idx"] + 1
                            db.set_elite_progress(turn_side["id"], new_idx, reg)
                            extra_token = ""
                            if new_idx >= len(elites):
                                db.add_item(turn_side["id"], "flytoken", 1)
                                extra_token = "\n✈️ Earned a <b>Fly Token</b>! Use <code>/fly &lt;region&gt;</code> to travel!"
                            coin_msg = f"\n\n<b>{npc['name']}</b>: \"{npc['win']}\"\n👑 League Victory! | +{coins_won} 🪙{extra_token}"
                    else:
                        db.record_pvp_result(turn_side["id"], opp_side["id"])
                        db.add_coins(turn_side["id"], 100)
                        db.add_coins(opp_side["id"], 25)
                        coin_msg = f"\n🪙 {turn_side['name']} +100 | {opp_side['name']} +25 Pokécoins!"
                    del battles[bid]
                    update_battle_scene(
                        chat_id,
                        message_id,
                        battle,
                        f"⚔️ <b>Battle Over!</b>\n\n<i>{log}</i>\n\n🏆 <b>{turn_side['name']}</b> defeated <b>{opp_side['name']}</b>!{coin_msg}",
                    )
                    return
                opp_side["active_idx"] = next_idx
                _prompt_next_pokemon(chat_id, message_id, battle, opp_key, log)
                return

            if battle.get("is_wild") or battle.get("is_npc"):
                _run_wild_turn(chat_id, message_id, battle, log)
                return

            battle["turn"] = opp_key
            text, kb = render_battle(battle, log=log)
            edit_message(chat_id, message_id, text, reply_markup=kb, is_photo=is_photo)
            return


# ---------- Main Update Loop ----------

def process_message(message: dict):
    chat_id = message["chat"]["id"]
    user = message.get("from")
    if not user or user.get("is_bot"):
        return

    text = (message.get("text") or "").strip()
    reply_to = message["message_id"]

    # Handle commands
    if text.startswith("/"):
        parts = text.split(None, 1)
        cmd = parts[0].split("@")[0].lower()
        args = parts[1] if len(parts) > 1 else ""

        print(f"[CMD] chat={chat_id} user={user.get('id')} cmd={cmd} args={args!r}", flush=True)

        if cmd == "/start":
            send_action(chat_id, "typing")
            handle_start(chat_id, user, reply_to)
        elif cmd in ("/catch", "/c"):
            send_action(chat_id, "typing")
            handle_catch(chat_id, user, args, reply_to)
        elif cmd == "/team":
            handle_team(chat_id, user, reply_to)
        elif cmd == "/box":
            send_action(chat_id, "typing")
            handle_box(chat_id, user, reply_to)
        elif cmd == "/addteam":
            send_action(chat_id, "typing")
            handle_addteam(chat_id, user, args, reply_to)
        elif cmd == "/removeteam":
            send_action(chat_id, "typing")
            handle_removeteam(chat_id, user, args, reply_to)
        elif cmd == "/swap":
            send_action(chat_id, "typing")
            handle_swap(chat_id, user, args, reply_to)
        elif cmd == "/info":
            send_action(chat_id, "upload_photo")
            handle_info(chat_id, user, args, reply_to)
        elif cmd in ("/duel", "/pvp"):
            send_action(chat_id, "typing")
            handle_duel(chat_id, user, message)
        elif cmd == "/wild":
            send_action(chat_id, "upload_photo")
            handle_wild(chat_id, user, reply_to)
        elif cmd == "/store":
            send_action(chat_id, "typing")
            handle_store(chat_id, user, reply_to)
        elif cmd == "/bag":
            send_action(chat_id, "typing")
            handle_bag(chat_id, user, reply_to)
        elif cmd == "/candy":
            send_action(chat_id, "typing")
            handle_candy(chat_id, user, args, reply_to)
        elif cmd == "/sell":
            send_action(chat_id, "typing")
            handle_sell(chat_id, user, args, reply_to)
        elif cmd == "/auction":
            send_action(chat_id, "typing")
            handle_auction(chat_id, user, reply_to)
        elif cmd == "/bid":
            send_action(chat_id, "typing")
            handle_bid(chat_id, user, args, reply_to)
        elif cmd == "/admin":
            send_action(chat_id, "typing")
            handle_admin(chat_id, user, reply_to)
        elif cmd == "/give":
            send_action(chat_id, "typing")
            handle_give(chat_id, user, args, reply_to)
        elif cmd == "/startauction":
            send_action(chat_id, "typing")
            handle_startauction(chat_id, user, args, reply_to)
        elif cmd == "/gym":
            send_action(chat_id, "upload_photo")
            handle_gym(chat_id, user, reply_to)
        elif cmd == "/elite":
            send_action(chat_id, "upload_photo")
            handle_elite(chat_id, user, reply_to)
        elif cmd == "/badges":
            send_action(chat_id, "typing")
            handle_badges(chat_id, user, reply_to)
        elif cmd == "/fly":
            send_action(chat_id, "typing")
            handle_fly(chat_id, user, args, reply_to)
        elif cmd == "/pokedex":
            send_action(chat_id, "upload_photo")
            handle_pokedex(chat_id, args, reply_to)
        elif cmd == "/trade":
            send_action(chat_id, "typing")
            handle_trade(chat_id, user, args, message)
        elif cmd == "/leaderboard":
            send_action(chat_id, "typing")
            handle_leaderboard(chat_id, reply_to)
        elif cmd == "/help":
            send_action(chat_id, "typing")
            handle_help(chat_id, reply_to)
        return

    # Auto-spawn in allowed chats
    if chat_id in config.ALLOWED_CHATS:
        should_spawn = False
        with _spawn_lock:
            count = message_counters.get(chat_id, 0) + 1
            print(f"[AUTO-SPAWN] chat={chat_id} count={count}/{config.SPAWN_EVERY_N_MESSAGES}", flush=True)
            if count >= config.SPAWN_EVERY_N_MESSAGES:
                message_counters[chat_id] = 0
                should_spawn = True
            else:
                message_counters[chat_id] = count
        if should_spawn:
            spawn_wild(chat_id)


def register_commands():
    commands = [
        {"command": "start", "description": "Register and pick your starter"},
        {"command": "catch", "description": "Catch the wild Pokémon in chat"},
        {"command": "c", "description": "Shortcut for /catch"},
        {"command": "team", "description": "View your active team (max 6)"},
        {"command": "box", "description": "View your caught Pokémon"},
        {"command": "addteam", "description": "Add a Pokémon to your team"},
        {"command": "removeteam", "description": "Remove a Pokémon from your team"},
        {"command": "swap", "description": "Swap a team Pokémon with a box Pokémon"},
        {"command": "info", "description": "View stats & sprite for a Pokémon"},
        {"command": "duel", "description": "Reply to a trainer to start PvP"},
        {"command": "wild", "description": "Battle & catch a wild Pokémon"},
        {"command": "store", "description": "Buy Poké Balls & Mega Stones"},
        {"command": "bag", "description": "View your Pokécoins & items"},
        {"command": "candy", "description": "Use a Rare Candy to level up a Pokémon"},
        {"command": "sell", "description": "Sell a Pokémon for Pokécoins"},
        {"command": "auction", "description": "View the active Pokémon auction"},
        {"command": "bid", "description": "Place a bid in the active auction"},
        {"command": "gym", "description": "Challenge the next Kanto Gym Leader"},
        {"command": "elite", "description": "Challenge the Kanto Elite Four"},
        {"command": "badges", "description": "View your earned badges & progress"},
        {"command": "fly", "description": "Use a Fly Token to travel regions"},
        {"command": "pokedex", "description": "Look up a Pokémon sprite and stats"},
        {"command": "trade", "description": "Reply to a trainer to trade Pokémon"},
        {"command": "leaderboard", "description": "Top trainers by wins & caught"},
        {"command": "help", "description": "Show command list"},
    ]
    tg("setMyCommands", {"commands": commands})


def main():
    cloud_sync.load_from_gist()
    db.init_db()
    refunded = db.cancel_and_refund_active_auctions()
    if refunded:
        print(f"[AUCTION] Refunded {len(refunded)} interrupted auction(s) on startup.", flush=True)
    cloud_sync.start_auto_backup(interval_seconds=120)
    register_commands()
    _start_auction_scheduler()
    print("PokéBot started! Listening for updates...", flush=True)
    print(f"Allowed chats: {sorted(config.ALLOWED_CHATS)}", flush=True)
    executor = ThreadPoolExecutor(max_workers=4)
    offset = 0
    while True:
        try:
            resp = _get_session().get(
                f"{API_BASE}/getUpdates",
                params={
                    "timeout": 25,
                    "offset": offset,
                    "allowed_updates": json.dumps(["message", "callback_query"]),
                },
                timeout=30,
            )
            data = resp.json()
            if not data.get("ok"):
                print(f"[POLL ERROR] {data}", flush=True)
                time.sleep(2)
                continue
            for update in data.get("result", []):
                offset = update["update_id"] + 1
                if "message" in update:
                    executor.submit(process_message, update["message"])
                elif "callback_query" in update:
                    executor.submit(handle_callback, update["callback_query"])
        except requests.RequestException as e:
            print(f"[POLL ERROR] {e}", flush=True)
            time.sleep(3)
        except Exception as e:
            print(f"[ERROR] {e}", flush=True)
            time.sleep(1)


if __name__ == "__main__":
    main()
