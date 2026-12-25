import base64
import os
import threading
import time
import requests

import config

GIST_FILENAME = "pokebot_db.b64"
GIST_DESCRIPTION = "pokebot-db-backup"
GITHUB_API = "https://api.github.com/gists"

_cached_gist_id: str | None = os.getenv("GIST_ID") or None


def _headers() -> dict | None:
    token = os.getenv("GITHUB_TOKEN")
    if not token:
        return None
    return {
        "Authorization": f"token {token}",
        "Accept": "application/vnd.github+json",
    }


def _find_or_create_gist_id(headers: dict) -> str | None:
    global _cached_gist_id
    if _cached_gist_id:
        return _cached_gist_id

    # Try to find an existing backup gist by description
    try:
        resp = requests.get(GITHUB_API, headers=headers, params={"per_page": 30}, timeout=15)
        if resp.status_code == 200:
            for g in resp.json():
                if g.get("description") == GIST_DESCRIPTION and GIST_FILENAME in g.get("files", {}):
                    _cached_gist_id = g["id"]
                    return _cached_gist_id
    except requests.RequestException as e:
        print(f"[CLOUD SYNC] Search failed: {e}", flush=True)

    return None


def load_from_gist() -> bool:
    """Download pokebot.db from the private GitHub Gist on startup."""
    headers = _headers()
    if not headers:
        print("[CLOUD SYNC] GITHUB_TOKEN not set; using local pokebot.db only.", flush=True)
        return False

    gist_id = _find_or_create_gist_id(headers)
    if not gist_id:
        print("[CLOUD SYNC] No existing cloud backup found yet. Will create one on first save.", flush=True)
        return False

    try:
        resp = requests.get(f"{GITHUB_API}/{gist_id}", headers=headers, timeout=20)
        if resp.status_code != 200:
            print(f"[CLOUD SYNC] Failed to load gist ({resp.status_code}).", flush=True)
            return False
        files = resp.json().get("files", {})
        b64_content = files.get(GIST_FILENAME, {}).get("content")
        if not b64_content:
            return False
        raw = base64.b64decode(b64_content)
        tmp_path = config.DB_PATH + ".tmp"
        with open(tmp_path, "wb") as f:
            f.write(raw)
        os.replace(tmp_path, config.DB_PATH)
        print(f"[CLOUD SYNC] Loaded pokebot.db from GitHub Gist ({len(raw)} bytes).", flush=True)
        return True
    except Exception as e:
        print(f"[CLOUD SYNC] Load error: {e}", flush=True)
        return False


def save_to_gist() -> bool:
    """Upload pokebot.db (base64-encoded) to a private GitHub Gist."""
    headers = _headers()
    if not headers or not os.path.isfile(config.DB_PATH):
        return False

    global _cached_gist_id
    try:
        with open(config.DB_PATH, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")

        payload = {
            "description": GIST_DESCRIPTION,
            "public": False,
            "files": {GIST_FILENAME: {"content": b64}},
        }

        gist_id = _find_or_create_gist_id(headers)
        if gist_id:
            resp = requests.patch(f"{GITHUB_API}/{gist_id}", headers=headers, json=payload, timeout=20)
        else:
            resp = requests.post(GITHUB_API, headers=headers, json=payload, timeout=20)

        if resp.status_code in (200, 201):
            _cached_gist_id = resp.json()["id"]
            print(f"[CLOUD SYNC] Backed up pokebot.db to private Gist ({_cached_gist_id}).", flush=True)
            return True
        print(f"[CLOUD SYNC] Save failed ({resp.status_code}): {resp.text[:120]}", flush=True)
    except Exception as e:
        print(f"[CLOUD SYNC] Save error: {e}", flush=True)
    return False


def start_auto_backup(interval_seconds: int = 120):
    """Run periodic backups in a daemon thread if GITHUB_TOKEN is configured."""
    if not os.getenv("GITHUB_TOKEN"):
        return

    def _loop():
        while True:
            time.sleep(interval_seconds)
            save_to_gist()

    threading.Thread(target=_loop, daemon=True).start()
    print(f"[CLOUD SYNC] Auto-backup enabled every {interval_seconds}s.", flush=True)
