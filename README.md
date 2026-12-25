# PokéBot (Telegram Pokétwo-like Game)

A lightweight Python Telegram bot where players catch wild Pokémon spawning in chat, build a team of up to 6, and battle each other in turn-based PvP.

Uses only `requests` (no heavy dependencies) and SQLite (`pokebot.db`). Sprites are loaded directly from [PokeAPI/sprites](https://github.com/PokeAPI/sprites) (or from `~/sprites/sprites/pokemon/` if you clone the repo locally).

## Run

```bash
cd ~/pokebot
python3 bot.py
```

## Commands

- `/start` — Register and pick a starter (Bulbasaur, Charmander, or Squirtle)
- `/catch <name>` — Catch the active wild Pokémon in the chat
- `/spawn` — Manually spawn a wild Pokémon
- `/team` — View your active team (max 6)
- `/box` — View your caught Pokémon
- `/addteam <id>` — Add a Pokémon from your box to your team
- `/removeteam <id>` — Remove a Pokémon from your team
- `/info <id>` — View stats and sprite for a Pokémon
- `/duel` or `/pvp` (reply to a player) — Turn-based PvP battle with inline buttons
- `/leaderboard` — Top trainers by PvP wins & Pokémon caught
- `/help` — Show command list
