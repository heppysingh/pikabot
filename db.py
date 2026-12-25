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
        # Safe schema migration for existing DBs
        cols = [r["name"] for r in c.execute("PRAGMA table_info(caught)").fetchall()]
        if "xp" not in cols:
            c.execute("ALTER TABLE caught ADD COLUMN xp INTEGER DEFAULT 0")
        if "moves" not in cols:
            c.execute("ALTER TABLE caught ADD COLUMN moves TEXT DEFAULT ''")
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
    """Swap one Pokemon in the team with one Pokemon in the box."""
    with _conn() as c:
        a = c.execute("SELECT * FROM caught WHERE user_id = ? AND id = ?", (user_id, id_a)).fetchone()
        b = c.execute("SELECT * FROM caught WHERE user_id = ? AND id = ?", (user_id, id_b)).fetchone()
        if not a or not b:
            return False, "Both IDs must belong to Pokémon you own."
        if a["in_team"] == b["in_team"]:
            return False, "Pick one Pokémon from your team and one from your box to swap."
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
