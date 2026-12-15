"""First-run setup:  python -m atlas.setup

Safe to run any number of times; it only does what is still missing:
  1. config.json (copied from config.example.json)
  2. finds your Don't Starve Together install (asks for the folder if it can't find it)
  3. extracts the icons/textures the viewer needs from YOUR game install (read-only)
  4. imports your most recently played world
Your save files and game files are only ever read.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

from .config import CONFIG_FILE, ROOT, list_clusters

DATA = ROOT / "data"


def step(msg):
    print(f"  > {msg}", flush=True)


def ensure_config():
    if not CONFIG_FILE.exists():
        ex = ROOT / "config.example.json"
        if ex.exists():
            shutil.copy(ex, CONFIG_FILE)
        else:
            CONFIG_FILE.write_text("{}", encoding="utf-8")


def valid_game_dir(p: Path):
    for cand in (p, p / "dontstarve_steam.app" / "Contents", p.parent):
        if (cand / "data" / "databundles" / "scripts.zip").exists():
            return cand
    return None


def ensure_game_dir():
    from . import config
    if config.GAME_DIR and valid_game_dir(Path(config.GAME_DIR)):
        return
    print("\n  Could not find Don't Starve Together automatically.")
    print("  In Steam: right-click Don't Starve Together > Manage > Browse local files, copy that folder's path.")
    while True:
        raw = input("  Paste the game folder here (or press Enter to cancel): ").strip().strip('"')
        if not raw:
            raise SystemExit("Setup cancelled: the game folder is needed once to extract the map textures.")
        d = valid_game_dir(Path(raw).expanduser())
        if d:
            cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8") or "{}")
            cfg["game_dir"] = str(d)
            CONFIG_FILE.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
            return
        print("  That folder does not look like a DST install (no data\\databundles\\scripts.zip). Try again.")


def run(module, *args):
    r = subprocess.run([sys.executable, "-m", module, *args], cwd=ROOT)
    if r.returncode:
        raise SystemExit(r.returncode)


def main():
    ensure_config()
    if not (DATA / "gamedb.json").exists() or not (ROOT / "web" / "public" / "icons").exists():
        ensure_game_dir()
        step("Extracting map textures and icons from your game install (one time, ~1 minute)...")
        run("atlas.gamedata")
    if not (DATA / "current_db.txt").exists():
        if not list_clusters():
            raise SystemExit(
                "\n  No saved Don't Starve Together world was found on this PC.\n"
                "  Play or host a world once (it must save at least one day), then start the viewer again.\n"
                "  Worlds kept somewhere else can be added to \"extra_world_folders\" in config.json.")
        step("Reading your most recently played world...")
        run("atlas.build")
    if not (ROOT / "web" / "dist" / "index.html").exists():
        print("  Note: web/dist is missing. Build it with Node.js:  cd web && npm install && npm run build")


if __name__ == "__main__":
    main()
