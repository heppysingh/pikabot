import sqlite3
import time
import config


def _conn():
    c = sqlite3.connect(config.DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def init_db():
    with _conn() as c:
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS players (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                wins INTEGER DEFAULT 0,
                losses INTEGER DEFAULT 0,
                created_at REAL
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS caught (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                pokemon_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                level INTEGER NOT NULL,
                hp INTEGER NOT NULL,
                max_hp INTEGER NOT NULL,
                atk INTEGER NOT NULL,
                def INTEGER NOT NULL,
                spd INTEGER NOT NULL,
                in_team INTEGER DEFAULT 0,
                team_slot INTEGER,
                is_shiny INTEGER DEFAULT 0,
                xp INTEGER DEFAULT 0,
                caught_at REAL
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS spawns (
                chat_id INTEGER PRIMARY KEY,
                pokemon_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                level INTEGER NOT NULL,
                is_shiny INTEGER DEFAULT 0,
                active INTEGER DEFAULT 1,
                spawned_at REAL
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS inventory (
                user_id INTEGER NOT NULL,
                item_key TEXT NOT NULL,
                qty INTEGER DEFAULT 0,
                PRIMARY KEY (user_id, item_key)
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS auctions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                pokemon_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                level INTEGER NOT NULL,
                is_shiny INTEGER DEFAULT 0,
                rarity TEXT NOT NULL,
                start_price INTEGER NOT NULL,
                min_increment INTEGER NOT NULL,
                current_bid INTEGER DEFAULT 0,
                highest_bidder_id INTEGER,
                highest_bidder_name TEXT,
                message_id INTEGER,
                started_at REAL NOT NULL,
                ends_at REAL NOT NULL,
                status TEXT DEFAULT 'active'
            )
            """
        )
        # Safe schema migration for existing DBs
        cols = [r["name"] for r in c.execute("PRAGMA table_info(caught)").fetchall()]
        if "xp" not in cols:
            c.execute("ALTER TABLE caught ADD COLUMN xp INTEGER DEFAULT 0")
        if "moves" not in cols:
            c.execute("ALTER TABLE caught ADD COLUMN moves TEXT DEFAULT ''")
        pcols = [r["name"] for r in c.execute("PRAGMA table_info(players)").fetchall()]
        if "coins" not in pcols:
            c.execute("ALTER TABLE players ADD COLUMN coins INTEGER DEFAULT 100")
        if "gym_progress" not in pcols:
            c.execute("ALTER TABLE players ADD COLUMN gym_progress INTEGER DEFAULT 0")
        if "elite_progress" not in pcols:
            c.execute("ALTER TABLE players ADD COLUMN elite_progress INTEGER DEFAULT 0")
        if "gender" not in pcols:
            c.execute("ALTER TABLE players ADD COLUMN gender TEXT DEFAULT 'boy'")
        if "region" not in pcols:
            c.execute("ALTER TABLE players ADD COLUMN region TEXT DEFAULT 'kanto'")
        if "region_progress" not in pcols:
            c.execute("ALTER TABLE players ADD COLUMN region_progress TEXT DEFAULT '{}'")
        c.commit()


def upsert_player(user_id: int, username: str, first_name: str):
    with _conn() as c:
        row = c.execute("SELECT user_id FROM players WHERE user_id = ?", (user_id,)).fetchone()
        if row:
            c.execute(
                "UPDATE players SET username = ?, first_name = ? WHERE user_id = ?",
                (username, first_name, user_id),
            )
        else:
            c.execute(
                "INSERT INTO players (user_id, username, first_name, created_at) VALUES (?, ?, ?, ?)",
                (user_id, username, first_name, time.time()),
            )
        c.commit()


def player_count_pokemon(user_id: int) -> int:
    with _conn() as c:
        row = c.execute("SELECT COUNT(*) AS cnt FROM caught WHERE user_id = ?", (user_id,)).fetchone()
        return row["cnt"] if row else 0


def add_caught(
    user_id: int,
    pokemon_id: int,
    name: str,
    level: int,
    stats: dict,
    is_shiny: bool = False,
    auto_team: bool = True,
) -> int:
    with _conn() as c:
        in_team = 0
        team_slot = None
        if auto_team:
            cnt = c.execute(
                "SELECT COUNT(*) AS cnt FROM caught WHERE user_id = ? AND in_team = 1",
                (user_id,),
            ).fetchone()["cnt"]
            if cnt < config.MAX_TEAM_SIZE:
                in_team = 1
                team_slot = cnt + 1
        cur = c.execute(
            """
            INSERT INTO caught (user_id, pokemon_id, name, level, hp, max_hp, atk, def, spd, in_team, team_slot, is_shiny, caught_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                pokemon_id,
                name,
                level,
                stats["hp"],
                stats["max_hp"],
                stats["atk"],
                stats["def"],
                stats["spd"],
                in_team,
                team_slot,
                1 if is_shiny else 0,
                time.time(),
            ),
        )
        c.commit()
        return cur.lastrowid


def get_team(user_id: int) -> list:
    with _conn() as c:
        rows = c.execute(
            "SELECT * FROM caught WHERE user_id = ? AND in_team = 1 ORDER BY team_slot ASC, id ASC",
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def get_box(user_id: int, limit: int = 30) -> list:
    with _conn() as c:
        rows = c.execute(
            "SELECT * FROM caught WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
        return [dict(r) for r in rows]


def get_caught_by_id(user_id: int, caught_id: int):
    with _conn() as c:
        row = c.execute(
            "SELECT * FROM caught WHERE user_id = ? AND id = ?",
            (user_id, caught_id),
        ).fetchone()
        return dict(row) if row else None


def add_to_team(user_id: int, caught_id: int) -> tuple[bool, str]:
    with _conn() as c:
        mon = c.execute(
            "SELECT * FROM caught WHERE user_id = ? AND id = ?",
            (user_id, caught_id),
        ).fetchone()
        if not mon:
            return False, "You don't own a Pokémon with that ID."
        if mon["in_team"]:
            return False, f"{mon['name']} is already in your team."
        cnt = c.execute(
            "SELECT COUNT(*) AS cnt FROM caught WHERE user_id = ? AND in_team = 1",
            (user_id,),
        ).fetchone()["cnt"]
        if cnt >= config.MAX_TEAM_SIZE:
            return False, f"Your team is full ({config.MAX_TEAM_SIZE}/{config.MAX_TEAM_SIZE}). Remove one first with /removeteam."
        c.execute(
            "UPDATE caught SET in_team = 1, team_slot = ? WHERE id = ?",
            (cnt + 1, caught_id),
        )
        c.commit()
        return True, f"{mon['name']} (Lv.{mon['level']}) added to your team!"


def swap_team_box(user_id: int, id_a: int, id_b: int) -> tuple[bool, str]:
    """Swap a team Pokemon with a box Pokemon, OR reorder two Pokemon within the team."""
    with _conn() as c:
        a = c.execute("SELECT * FROM caught WHERE user_id = ? AND id = ?", (user_id, id_a)).fetchone()
        b = c.execute("SELECT * FROM caught WHERE user_id = ? AND id = ?", (user_id, id_b)).fetchone()
        if not a or not b:
            return False, "Both IDs must belong to Pokémon you own."
        if a["in_team"] and b["in_team"]:
            slot_a = a["team_slot"] if a["team_slot"] is not None else 1
            slot_b = b["team_slot"] if b["team_slot"] is not None else 2
            c.execute("UPDATE caught SET team_slot = ? WHERE id = ?", (slot_b, a["id"]))
            c.execute("UPDATE caught SET team_slot = ? WHERE id = ?", (slot_a, b["id"]))
            c.commit()
            return True, f"Swapped team positions of {a['name']} (#{a['id']}) and {b['name']} (#{b['id']})!"
        if not a["in_team"] and not b["in_team"]:
            return False, "At least one Pokémon must be in your team to swap."
        team_mon, box_mon = (a, b) if a["in_team"] else (b, a)
        slot = team_mon["team_slot"]
        c.execute("UPDATE caught SET in_team = 0, team_slot = NULL WHERE id = ?", (team_mon["id"],))
        c.execute("UPDATE caught SET in_team = 1, team_slot = ? WHERE id = ?", (slot, box_mon["id"]))
        c.commit()
        return (
            True,
            f"Swapped {team_mon['name']} (#{team_mon['id']}) to box and {box_mon['name']} (#{box_mon['id']}) into your team!",
        )


def remove_from_team(user_id: int, caught_id: int) -> tuple[bool, str]:
    with _conn() as c:
        mon = c.execute(
            "SELECT * FROM caught WHERE user_id = ? AND id = ?",
            (user_id, caught_id),
        ).fetchone()
        if not mon:
            return False, "You don't own a Pokémon with that ID."
        if not mon["in_team"]:
            return False, f"{mon['name']} is not in your team."
        c.execute(
            "UPDATE caught SET in_team = 0, team_slot = NULL WHERE id = ?",
            (caught_id,),
        )
        c.commit()
        return True, f"{mon['name']} removed from your team."


def set_spawn(chat_id: int, pokemon_id: int, name: str, level: int, is_shiny: bool):
    with _conn() as c:
        c.execute(
            """
            INSERT INTO spawns (chat_id, pokemon_id, name, level, is_shiny, active, spawned_at)
            VALUES (?, ?, ?, ?, ?, 1, ?)
            ON CONFLICT(chat_id) DO UPDATE SET
                pokemon_id = excluded.pokemon_id,
                name = excluded.name,
                level = excluded.level,
                is_shiny = excluded.is_shiny,
                active = 1,
                spawned_at = excluded.spawned_at
            """,
            (chat_id, pokemon_id, name, level, 1 if is_shiny else 0, time.time()),
        )
        c.commit()


def get_active_spawn(chat_id: int):
    with _conn() as c:
        row = c.execute(
            "SELECT * FROM spawns WHERE chat_id = ? AND active = 1",
            (chat_id,),
        ).fetchone()
        return dict(row) if row else None


def clear_spawn(chat_id: int):
    with _conn() as c:
        c.execute("UPDATE spawns SET active = 0 WHERE chat_id = ?", (chat_id,))
        c.commit()


def update_pokemon_moves(caught_id: int, moves_json: str):
    with _conn() as c:
        c.execute("UPDATE caught SET moves = ? WHERE id = ?", (moves_json, caught_id))
        c.commit()


def update_pokemon_progress(
    caught_id: int,
    pokemon_id: int,
    name: str,
    level: int,
    xp: int,
    stats: dict,
):
    with _conn() as c:
        c.execute(
            """
            UPDATE caught
            SET pokemon_id = ?, name = ?, level = ?, xp = ?, hp = ?, max_hp = ?, atk = ?, def = ?, spd = ?
            WHERE id = ?
            """,
            (
                pokemon_id,
                name,
                level,
                xp,
                stats["max_hp"],
                stats["max_hp"],
                stats["atk"],
                stats["def"],
                stats["spd"],
                caught_id,
            ),
        )
        c.commit()


def get_gender(user_id: int) -> str:
    with _conn() as c:
        row = c.execute("SELECT gender FROM players WHERE user_id = ?", (user_id,)).fetchone()
        return row["gender"] if row and row["gender"] in ("boy", "girl") else "boy"


def set_gender(user_id: int, gender: str):
    if gender not in ("boy", "girl"):
        return
    with _conn() as c:
        c.execute("UPDATE players SET gender = ? WHERE user_id = ?", (gender, user_id))
        c.commit()


def get_region(user_id: int) -> str:
    with _conn() as c:
        row = c.execute("SELECT region FROM players WHERE user_id = ?", (user_id,)).fetchone()
        r = row["region"] if row and row["region"] else "kanto"
        return r if r in ("kanto", "sinnoh", "kalos") else "kanto"


def set_region(user_id: int, region: str):
    if region not in ("kanto", "sinnoh", "kalos"):
        return
    with _conn() as c:
        c.execute("UPDATE players SET region = ? WHERE user_id = ?", (region, user_id))
        c.commit()


def get_progress(user_id: int, region: str | None = None) -> dict:
    import json as _json
    with _conn() as c:
        row = c.execute(
            "SELECT COALESCE(gym_progress, 0) AS gym, COALESCE(elite_progress, 0) AS elite, "
            "COALESCE(region, 'kanto') AS region, COALESCE(region_progress, '{}') AS rp "
            "FROM players WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        if not row:
            return {"gym": 0, "elite": 0}
        reg = region or row["region"] or "kanto"
        if reg == "kanto":
            return {"gym": int(row["gym"]), "elite": int(row["elite"])}
        try:
            rp = _json.loads(row["rp"] or "{}")
        except (TypeError, _json.JSONDecodeError):
            rp = {}
        entry = rp.get(reg, {})
        return {"gym": int(entry.get("gym", 0)), "elite": int(entry.get("elite", 0))}


def set_gym_progress(user_id: int, value: int, region: str = "kanto"):
    import json as _json
    if region == "kanto":
        with _conn() as c:
            c.execute("UPDATE players SET gym_progress = ? WHERE user_id = ?", (value, user_id))
            c.commit()
        return
    with _conn() as c:
        row = c.execute("SELECT COALESCE(region_progress, '{}') AS rp FROM players WHERE user_id = ?", (user_id,)).fetchone()
        try:
            rp = _json.loads(row["rp"] or "{}") if row else {}
        except (TypeError, _json.JSONDecodeError):
            rp = {}
        entry = rp.get(region, {"gym": 0, "elite": 0})
        entry["gym"] = value
        rp[region] = entry
        c.execute("UPDATE players SET region_progress = ? WHERE user_id = ?", (_json.dumps(rp), user_id))
        c.commit()


def has_claimed_starter(user_id: int, region: str) -> bool:
    import json as _json
    with _conn() as c:
        row = c.execute(
            "SELECT COALESCE(region_progress, '{}') AS rp FROM players WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        if not row:
            return False
        try:
            rp = _json.loads(row["rp"] or "{}")
        except (TypeError, _json.JSONDecodeError):
            rp = {}
        return bool(rp.get(region, {}).get("starter_claimed"))


def mark_starter_claimed(user_id: int, region: str):
    import json as _json
    with _conn() as c:
        row = c.execute(
            "SELECT COALESCE(region_progress, '{}') AS rp FROM players WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        try:
            rp = _json.loads(row["rp"] or "{}") if row else {}
        except (TypeError, _json.JSONDecodeError):
            rp = {}
        entry = rp.get(region, {"gym": 0, "elite": 0})
        entry["starter_claimed"] = True
        rp[region] = entry
        c.execute("UPDATE players SET region_progress = ? WHERE user_id = ?", (_json.dumps(rp), user_id))
        c.commit()


def set_elite_progress(user_id: int, value: int, region: str = "kanto"):
    import json as _json
    if region == "kanto":
        with _conn() as c:
            c.execute("UPDATE players SET elite_progress = ? WHERE user_id = ?", (value, user_id))
            c.commit()
        return
    with _conn() as c:
        row = c.execute("SELECT COALESCE(region_progress, '{}') AS rp FROM players WHERE user_id = ?", (user_id,)).fetchone()
        try:
            rp = _json.loads(row["rp"] or "{}") if row else {}
        except (TypeError, _json.JSONDecodeError):
            rp = {}
        entry = rp.get(region, {"gym": 0, "elite": 0})
        entry["elite"] = value
        rp[region] = entry
        c.execute("UPDATE players SET region_progress = ? WHERE user_id = ?", (_json.dumps(rp), user_id))
        c.commit()


def find_player_by_username(username: str):
    clean = username.lstrip("@").strip().lower()
    with _conn() as c:
        row = c.execute(
            "SELECT * FROM players WHERE LOWER(username) = ?",
            (clean,),
        ).fetchone()
        return dict(row) if row else None


def get_player_stats() -> dict:
    with _conn() as c:
        players = c.execute("SELECT COUNT(*) AS cnt FROM players").fetchone()["cnt"]
        caught = c.execute("SELECT COUNT(*) AS cnt FROM caught").fetchone()["cnt"]
        return {"players": players, "caught": caught}


def get_coins(user_id: int) -> int:
    with _conn() as c:
        row = c.execute("SELECT coins FROM players WHERE user_id = ?", (user_id,)).fetchone()
        return int(row["coins"]) if row and row["coins"] is not None else 0


def add_coins(user_id: int, amount: int) -> int:
    with _conn() as c:
        c.execute("UPDATE players SET coins = COALESCE(coins, 0) + ? WHERE user_id = ?", (amount, user_id))
        c.commit()
        row = c.execute("SELECT coins FROM players WHERE user_id = ?", (user_id,)).fetchone()
        return int(row["coins"]) if row and row["coins"] is not None else 0


def spend_coins(user_id: int, amount: int) -> bool:
    with _conn() as c:
        row = c.execute("SELECT coins FROM players WHERE user_id = ?", (user_id,)).fetchone()
        bal = int(row["coins"]) if row and row["coins"] is not None else 0
        if bal < amount:
            return False
        c.execute("UPDATE players SET coins = coins - ? WHERE user_id = ?", (amount, user_id))
        c.commit()
        return True


def get_inventory(user_id: int) -> dict[str, int]:
    with _conn() as c:
        rows = c.execute("SELECT item_key, qty FROM inventory WHERE user_id = ? AND qty > 0", (user_id,)).fetchall()
        return {r["item_key"]: int(r["qty"]) for r in rows}


def get_item_qty(user_id: int, item_key: str) -> int:
    with _conn() as c:
        row = c.execute(
            "SELECT qty FROM inventory WHERE user_id = ? AND item_key = ?",
            (user_id, item_key),
        ).fetchone()
        return int(row["qty"]) if row else 0


def add_item(user_id: int, item_key: str, qty: int = 1):
    with _conn() as c:
        c.execute(
            """
            INSERT INTO inventory (user_id, item_key, qty)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id, item_key) DO UPDATE SET qty = qty + excluded.qty
            """,
            (user_id, item_key, qty),
        )
        c.commit()


def consume_item(user_id: int, item_key: str, qty: int = 1) -> bool:
    with _conn() as c:
        row = c.execute(
            "SELECT qty FROM inventory WHERE user_id = ? AND item_key = ?",
            (user_id, item_key),
        ).fetchone()
        if not row or int(row["qty"]) < qty:
            return False
        c.execute(
            "UPDATE inventory SET qty = qty - ? WHERE user_id = ? AND item_key = ?",
            (qty, user_id, item_key),
        )
        c.commit()
        return True


def swap_pokemon_owners(id1: int, owner1: int, id2: int, owner2: int) -> bool:
    """Atomically trade two Pokemon between two trainers, moving both to box."""
    with _conn() as c:
        m1 = c.execute("SELECT id FROM caught WHERE id = ? AND user_id = ?", (id1, owner1)).fetchone()
        m2 = c.execute("SELECT id FROM caught WHERE id = ? AND user_id = ?", (id2, owner2)).fetchone()
        if not m1 or not m2:
            return False
        c.execute("UPDATE caught SET user_id = ?, in_team = 0, team_slot = NULL WHERE id = ?", (owner2, id1))
        c.execute("UPDATE caught SET user_id = ?, in_team = 0, team_slot = NULL WHERE id = ?", (owner1, id2))
        c.commit()
        return True


def record_pvp_result(winner_id: int, loser_id: int):
    with _conn() as c:
        c.execute("UPDATE players SET wins = wins + 1 WHERE user_id = ?", (winner_id,))
        c.execute("UPDATE players SET losses = losses + 1 WHERE user_id = ?", (loser_id,))
        c.commit()


def get_leaderboard(limit: int = 10) -> list:
    with _conn() as c:
        rows = c.execute(
            """
            SELECT p.first_name, p.username, p.wins, p.losses, COUNT(c.id) AS caught_count
            FROM players p
            LEFT JOIN caught c ON p.user_id = c.user_id
            GROUP BY p.user_id
            ORDER BY p.wins DESC, caught_count DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]


# ---------- Atomic Sell & Auction Helpers ----------

def sell_pokemon(user_id: int, caught_id: int, payout: int) -> tuple[bool, str, int, dict | None]:
    """Atomically delete a player's Pokemon and credit Pokecoins (prevents double-sell)."""
    payout = max(0, int(payout))
    c = _conn()
    try:
        c.execute("BEGIN IMMEDIATE")
        mon = c.execute(
            "SELECT * FROM caught WHERE user_id = ? AND id = ?",
            (user_id, caught_id),
        ).fetchone()
        if not mon:
            c.rollback()
            return False, "You don't own a Pokémon with that ID.", 0, None
        total = c.execute(
            "SELECT COUNT(*) AS cnt FROM caught WHERE user_id = ?",
            (user_id,),
        ).fetchone()["cnt"]
        if total <= 1:
            c.rollback()
            return False, "You cannot sell your last remaining Pokémon!", 0, None
        cur = c.execute(
            "DELETE FROM caught WHERE user_id = ? AND id = ?",
            (user_id, caught_id),
        )
        if cur.rowcount != 1:
            c.rollback()
            return False, "Could not sell that Pokémon right now.", 0, None
        c.execute(
            "UPDATE players SET coins = COALESCE(coins, 0) + ? WHERE user_id = ?",
            (payout, user_id),
        )
        row = c.execute("SELECT coins FROM players WHERE user_id = ?", (user_id,)).fetchone()
        new_bal = int(row["coins"]) if row and row["coins"] is not None else 0
        c.commit()
        return True, "Sold!", new_bal, dict(mon)
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


def create_auction(
    chat_id: int,
    pokemon_id: int,
    name: str,
    level: int,
    is_shiny: bool,
    rarity: str,
    start_price: int,
    min_increment: int,
    started_at: float,
    ends_at: float,
) -> int:
    with _conn() as c:
        cur = c.execute(
            """
            INSERT INTO auctions (
                chat_id, pokemon_id, name, level, is_shiny, rarity,
                start_price, min_increment, current_bid, started_at, ends_at, status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, 'active')
            """,
            (
                chat_id,
                pokemon_id,
                name,
                level,
                1 if is_shiny else 0,
                rarity,
                int(start_price),
                int(min_increment),
                started_at,
                ends_at,
            ),
        )
        c.commit()
        return cur.lastrowid


def set_auction_message_id(auction_id: int, message_id: int):
    with _conn() as c:
        c.execute("UPDATE auctions SET message_id = ? WHERE id = ?", (message_id, auction_id))
        c.commit()


def get_active_auction(chat_id: int) -> dict | None:
    with _conn() as c:
        row = c.execute(
            "SELECT * FROM auctions WHERE chat_id = ? AND status = 'active' ORDER BY id DESC LIMIT 1",
            (chat_id,),
        ).fetchone()
        return dict(row) if row else None


def get_auction_by_id(auction_id: int) -> dict | None:
    with _conn() as c:
        row = c.execute("SELECT * FROM auctions WHERE id = ?", (auction_id,)).fetchone()
        return dict(row) if row else None


def place_auction_bid(
    auction_id: int,
    user_id: int,
    bidder_name: str,
    amount: int,
) -> tuple[bool, str, dict | None]:
    """Atomically escrow a bid, refunding the previous highest bidder in the same transaction."""
    amount = int(amount)
    if amount <= 0:
        return False, "Bid amount must be a positive number.", None

    c = _conn()
    try:
        c.execute("BEGIN IMMEDIATE")
        auc = c.execute("SELECT * FROM auctions WHERE id = ?", (auction_id,)).fetchone()
        if not auc or auc["status"] != "active":
            c.rollback()
            return False, "This auction has already ended.", None
        if time.time() >= float(auc["ends_at"]):
            c.rollback()
            return False, "Time's up! This auction has already ended.", None

        prev_bid = int(auc["current_bid"] or 0)
        prev_bidder_id = auc["highest_bidder_id"]
        min_inc = int(auc["min_increment"])
        min_required = int(auc["start_price"]) if prev_bidder_id is None else prev_bid + min_inc

        if amount < min_required:
            c.rollback()
            return False, f"Minimum bid is {min_required} 🪙!", dict(auc)

        # Ensure bidder row exists
        prow = c.execute("SELECT coins FROM players WHERE user_id = ?", (user_id,)).fetchone()
        if not prow:
            c.rollback()
            return False, "Use /start first to register as a trainer!", dict(auc)
        bal = int(prow["coins"] or 0)

        if prev_bidder_id == user_id:
            cost = amount - prev_bid
            if bal < cost:
                c.rollback()
                return False, f"Not enough Pokécoins! Need {cost} more 🪙 (you have {bal} 🪙).", dict(auc)
            c.execute("UPDATE players SET coins = COALESCE(coins, 0) - ? WHERE user_id = ?", (cost, user_id))
        else:
            if bal < amount:
                c.rollback()
                return False, f"Not enough Pokécoins! Need {amount} 🪙 (you have {bal} 🪙).", dict(auc)
            if prev_bidder_id is not None and prev_bid > 0:
                c.execute(
                    "UPDATE players SET coins = COALESCE(coins, 0) + ? WHERE user_id = ?",
                    (prev_bid, prev_bidder_id),
                )
            c.execute("UPDATE players SET coins = COALESCE(coins, 0) - ? WHERE user_id = ?", (amount, user_id))

        c.execute(
            """
            UPDATE auctions
            SET current_bid = ?, highest_bidder_id = ?, highest_bidder_name = ?
            WHERE id = ?
            """,
            (amount, user_id, bidder_name, auction_id),
        )
        updated = c.execute("SELECT * FROM auctions WHERE id = ?", (auction_id,)).fetchone()
        c.commit()
        return True, f"Bid placed: {amount} 🪙!", dict(updated)
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


def finalize_auction(auction_id: int) -> dict | None:
    """Atomically mark an active auction as ended and return its final snapshot."""
    c = _conn()
    try:
        c.execute("BEGIN IMMEDIATE")
        auc = c.execute("SELECT * FROM auctions WHERE id = ?", (auction_id,)).fetchone()
        if not auc or auc["status"] != "active":
            c.rollback()
            return None
        c.execute("UPDATE auctions SET status = 'ended' WHERE id = ?", (auction_id,))
        c.commit()
        return dict(auc)
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


def cancel_and_refund_active_auctions() -> list[dict]:
    """Safely refund any active auctions interrupted by a bot restart."""
    c = _conn()
    refunded = []
    try:
        c.execute("BEGIN IMMEDIATE")
        rows = c.execute("SELECT * FROM auctions WHERE status = 'active'").fetchall()
        for auc in rows:
            prev_bid = int(auc["current_bid"] or 0)
            prev_bidder_id = auc["highest_bidder_id"]
            if prev_bidder_id is not None and prev_bid > 0:
                c.execute(
                    "UPDATE players SET coins = COALESCE(coins, 0) + ? WHERE user_id = ?",
                    (prev_bid, prev_bidder_id),
                )
            c.execute("UPDATE auctions SET status = 'cancelled' WHERE id = ?", (auc["id"],))
            refunded.append(dict(auc))
        c.commit()
        return refunded
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()
