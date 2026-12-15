"""Locations of the game install, the world save and project folders.

Everything can be overridden in config.json at the project root.
"""
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_FILE = ROOT / "config.json"


def _cfg():
    if CONFIG_FILE.exists():
        return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    return {}


def find_steam():
    try:
        import winreg
        for hive, key in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
                          (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam")):
            try:
                with winreg.OpenKey(hive, key) as k:
                    for val in ("SteamPath", "InstallPath"):
                        try:
                            p = Path(winreg.QueryValueEx(k, val)[0])
                            if p.exists():
                                return p
                        except OSError:
                            pass
            except OSError:
                pass
    except ImportError:
        pass
    home = Path(os.path.expanduser("~"))
    for p in (Path("C:/Program Files (x86)/Steam"), Path("C:/Program Files/Steam"),
              home / ".steam" / "steam", home / ".local" / "share" / "Steam",            # Linux
              home / ".var" / "app" / "com.valvesoftware.Steam" / ".local" / "share" / "Steam",  # Linux (Flatpak)
              home / "Library" / "Application Support" / "Steam"):                      # macOS
        if p.exists():
            return p
    return None


def find_game_dir():
    cfg = _cfg()
    if cfg.get("game_dir"):
        return Path(cfg["game_dir"])
    steam = find_steam()
    libs = []
    if steam:
        libs.append(steam)
        vdf = steam / "steamapps" / "libraryfolders.vdf"
        if vdf.exists():
            for m in re.finditer(r'"path"\s+"([^"]+)"', vdf.read_text(encoding="utf-8", errors="replace")):
                libs.append(Path(m.group(1).replace("\\\\", "\\")))
    for lib in libs:
        d = lib / "steamapps" / "common" / "Don't Starve Together"
        for cand in (d, d / "dontstarve_steam.app" / "Contents"):  # macOS keeps data inside the .app
            if (cand / "data").exists():
                return cand
    raise FileNotFoundError("Don't Starve Together install not found; set game_dir in config.json")


def klei_roots():
    """Folders where DST keeps worlds (normal, OneDrive-redirected Documents, and custom)."""
    home = Path(os.path.expanduser("~"))
    cands = [home / "Documents" / "Klei"]
    for env in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        if os.environ.get(env):
            cands.append(Path(os.environ[env]) / "Documents" / "Klei")
    try:  # the real "Documents" location (may be moved to another drive)
        import ctypes.wintypes
        buf = ctypes.create_unicode_buffer(ctypes.wintypes.MAX_PATH)
        ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf)
        cands.append(Path(buf.value) / "Klei")
    except Exception:  # noqa: BLE001
        pass
    cands.append(home / ".klei")  # Linux / macOS dedicated servers
    cands += [Path(p) for p in _cfg().get("extra_world_folders", [])]
    out = []
    for c in cands:
        for name in ("DoNotStarveTogether", "DoNotStarveTogetherBetaBranch", ""):
            d = c / name if name else c
            if d.exists() and d not in out and (name or c in [Path(p) for p in _cfg().get("extra_world_folders", [])]):
                out.append(d)
    return out


def klei_root():
    r = klei_roots()
    return r[0] if r else Path(os.path.expanduser("~")) / "Documents" / "Klei" / "DoNotStarveTogether"


def cluster_info(c: Path):
    """Describe a cluster folder, or None when it holds no saved world."""
    c = Path(c)
    try:
        shards = [s.name for s in c.iterdir() if (s / "save" / "session").exists()]
    except OSError:
        return None
    if not shards:
        return None
    name = c.name
    ini = c / "cluster.ini"
    if ini.exists():
        m = re.search(r"cluster_name\s*=\s*(.*)", ini.read_text(encoding="utf-8", errors="replace"))
        if m:
            name = m.group(1).strip()
    latest = 0
    for s in shards:
        for sess in (c / s / "save" / "session").glob("*"):
            try:
                latest = max(latest, sess.stat().st_mtime)
            except OSError:
                pass
    return {"path": str(c), "name": name, "folder": c.name, "parent": c.parent.name, "shards": shards, "mtime": latest}


def list_clusters():
    """All cluster folders (Cluster_N or dedicated server folders) containing a shard save."""
    out, seen = [], set()
    for root in klei_roots():
        for ini in root.rglob("cluster.ini"):
            if ini.parent in seen:
                continue
            seen.add(ini.parent)
            ci = cluster_info(ini.parent)
            if ci:
                out.append(ci)
    out.sort(key=lambda x: -x["mtime"])
    return out


def cluster_dir():
    """The world to show: config.json's cluster_dir, else the most recently played world."""
    c = _cfg().get("cluster_dir")
    if c and Path(c).exists():
        return Path(c)
    cl = list_clusters()
    if cl:
        return Path(cl[0]["path"])
    return Path(c) if c else klei_root()


def game_version():
    v = GAME_DIR / "version.txt" if GAME_DIR else None
    return v.read_text().strip() if v and v.exists() else "unknown"


def port():
    return int(_cfg().get("port", 8765))


try:
    GAME_DIR = find_game_dir()
except FileNotFoundError:  # only asset extraction needs it; `python -m atlas.setup` asks for it
    GAME_DIR = None
DATA_DIR = ROOT / "data"
