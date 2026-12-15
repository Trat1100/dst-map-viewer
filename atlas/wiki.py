"""Verify DST wiki page titles (dontstarve.wiki.gg) and collect redirect titles as
search aliases.  Results are cached in data/wiki_cache.json so this only runs
when new prefab names appear.  Only public game names are sent to the wiki."""
import json
import time
import urllib.parse
import urllib.request

from .config import DATA_DIR

API = "https://dontstarve.wiki.gg/api.php"
CACHE = DATA_DIR / "wiki_cache.json"
UA = {"User-Agent": "DST-Map-Viewer/1.0 (open-source offline map viewer)"}


def _load():
    if CACHE.exists():
        return json.loads(CACHE.read_text(encoding="utf-8"))
    return {}


def _query(titles):
    params = {"action": "query", "titles": "|".join(titles), "redirects": 1, "prop": "redirects",
              "rdlimit": "max", "format": "json"}
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(params), headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def missing(titles):
    cache = _load()
    return sorted({t for t in titles if t and t not in cache})


def resolve(titles, verbose=True, network=True):
    """Return {requested title: {"page": real title or None, "aliases": [...]}}.
    With network=False only the local cache is used (instant)."""
    cache = _load()
    todo = sorted({t for t in titles if t and t not in cache}) if network else []
    for i in range(0, len(todo), 40):
        batch = todo[i:i + 40]
        try:
            d = _query(batch).get("query", {})
        except Exception as ex:
            if verbose:
                print("  wiki lookup failed (offline?):", ex)
            break
        norm = {n["from"]: n["to"] for n in d.get("normalized", [])}
        redir = {r["from"]: r["to"] for r in d.get("redirects", [])}
        pages = {p["title"]: p for p in d.get("pages", {}).values()}
        for t in batch:
            t2 = norm.get(t, t)
            t3 = redir.get(t2, t2)
            p = pages.get(t3)
            if p and "missing" not in p and "invalid" not in p:
                cache[t] = {"page": p["title"], "aliases": [r["title"] for r in p.get("redirects", [])]}
            else:
                cache[t] = {"page": None, "aliases": []}
        time.sleep(0.3)
    if todo:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(cache, indent=0), encoding="utf-8")
    return {t: cache.get(t, {"page": None, "aliases": []}) for t in titles if t}


def url(page):
    return "https://dontstarve.wiki.gg/wiki/" + urllib.parse.quote(page.replace(" ", "_")) if page else None
