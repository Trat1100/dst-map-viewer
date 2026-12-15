"""Universal search over everything indexed from the save + game catalogue.

Matching layers (all combined into one score):
  exact / singular-form match, prefix match, FTS5 token prefix match,
  fuzzy similarity (rapidfuzz: typos, word order, partial words).
Results are grouped by target (a prefab, biome, landmark, terrain type, category,
stored item) and always carry the *real* count from the saved world.
"""
import json
import re
import sqlite3
from collections import defaultdict

from rapidfuzz import fuzz, process

from . import catalog
from .build import norm, singular


class SearchIndex:
    def __init__(self, con: sqlite3.Connection):
        self.con = con
        self.terms = con.execute("SELECT id, shard, term, norm, sing, ttype, target, weight FROM terms").fetchall()
        self.norms = [t[3] for t in self.terms]
        self.sings = [t[4] for t in self.terms]
        self.game = {r[0]: (r[1], r[2]) for r in con.execute("SELECT prefab, name, icon FROM game_prefabs")}
        self.game_norm = {}
        for pf, (name, icon) in self.game.items():
            for n in {norm(pf), norm(pf.replace("_", " ")), norm(name or "")}:
                if n:
                    self.game_norm.setdefault(n, set()).add(pf)
        self.game_norm_keys = list(self.game_norm)

    # ------------------------------------------------------------------
    def candidates(self, q):
        qn = norm(q)
        qs = singular(qn)
        if not qn:
            return {}
        scores = {}
        # exact / prefix / containment
        for i, (n, s) in enumerate(zip(self.norms, self.sings)):
            if n == qn or s == qs:
                sc = 100
            elif n.startswith(qn) or s.startswith(qs):
                sc = 92 - min(10, (len(n) - len(qn)) * 0.4)
            elif re.search(r"\b" + re.escape(qs), s):
                sc = 84 - min(10, (len(n) - len(qn)) * 0.2)
            else:
                continue
            scores[i] = max(scores.get(i, 0), sc)
        # FTS5 token-prefix match (all query words present as word prefixes)
        toks = [t for t in re.findall(r"[a-z0-9]+", qs) if t]
        if toks:
            fts = " ".join(f'"{t}"*' for t in toks)
            try:
                for (rid,) in self.con.execute("SELECT rowid FROM terms_fts WHERE terms_fts MATCH ?", (fts,)):
                    i = rid - 1
                    if 0 <= i < len(self.terms):
                        scores[i] = max(scores.get(i, 0), 80)
            except sqlite3.OperationalError:
                pass
        # fuzzy (typos, swapped words)
        if len(qs) >= 3:
            for (_, sc, i) in process.extract(qs, self.sings, scorer=fuzz.WRatio, limit=60, score_cutoff=78):
                # penalise very short partial hits
                n = self.sings[i]
                if len(n) < len(qs) * 0.5:
                    sc -= 15
                sc = min(sc, 90) * 0.95
                scores[i] = max(scores.get(i, 0), sc)
            for (_, sc, i) in process.extract(qs, self.sings, scorer=fuzz.ratio, limit=30, score_cutoff=72):
                scores[i] = max(scores.get(i, 0), sc * 0.97)
        return scores

    def shards(self):
        return [r[0] for r in self.con.execute("SELECT shard FROM world_info")]

    def search(self, q, shard=None, limit=40, prefer=None):
        scores = self.candidates(q)
        groups = {}
        for i, sc in scores.items():
            tid, tshard, term, n, s, ttype, target, weight = self.terms[i]
            if shard and tshard != shard:
                continue
            final = sc * (0.75 + 0.25 * weight) + (0.5 if prefer and tshard == prefer else 0)
            key = (tshard, ttype, target)
            g = groups.get(key)
            if not g or g["score"] < final:
                groups[key] = {"shard": tshard, "type": ttype, "target": target, "score": round(final, 1),
                               "matched": term}
        out = sorted(groups.values(), key=lambda g: -g["score"])
        if out:
            best = out[0]["score"]
            floor = 82 if best >= 95 else max(60, best - 22)
            out = [g for g in out if g["score"] >= floor]
        out = out[:limit]
        for g in out:
            self.describe(g)
        notes = self.notes(q, out)
        out.sort(key=lambda g: (-(g["score"] // 1), g["shard"] != prefer))
        return {"query": q, "results": out, "notes": notes}

    # ------------------------------------------------------------------
    def describe(self, g):
        con = self.con
        s, t, target = g["shard"], g["type"], g["target"]
        if t == "prefab":
            r = con.execute("SELECT name, category, icon, count, wiki FROM prefabs WHERE shard=? AND prefab=?", (s, target)).fetchone()
            if r:
                g.update(label=r[0], category=r[1], icon=r[2], count=r[3], wiki=r[4], prefab=target)
            stored = con.execute("SELECT COALESCE(SUM(stack),0), COUNT(*) FROM stored_items WHERE shard=? AND prefab=?", (s, target)).fetchone()
            g["stored"] = stored[0]
        elif t == "stored":
            r = con.execute("SELECT COALESCE(SUM(stack),0), COUNT(DISTINCT container) FROM stored_items WHERE shard=? AND prefab=?", (s, target)).fetchone()
            name, icon = self.game.get(target, (None, None))
            g.update(label=(name or target) + " (stored)", category="stored", icon=icon, count=r[1], stack=r[0], prefab=target)
        elif t == "biome":
            r = con.execute("SELECT json FROM world_info WHERE shard=?", (s,)).fetchone()
            info = json.loads(r[0])
            regs = [x for x in info["regions"] if x["biome"] == target]
            g.update(label=target, category="biome", count=len(regs),
                     tiles=sum(x["tiles"] for x in regs))
        elif t == "landmark":
            r = con.execute("SELECT json FROM world_info WHERE shard=?", (s,)).fetchone()
            lm = json.loads(r[0])["landmarks"][int(target)]
            g.update(label=lm["name"], category="landmark", count=1, x=lm["x"], z=lm["z"], radius=lm["radius"],
                     kind=lm["kind"], biome=lm.get("biome"))
        elif t == "tile":
            r = con.execute("SELECT json FROM world_info WHERE shard=?", (s,)).fetchone()
            info = json.loads(r[0])
            g.update(label=f"{info['tile_names'].get(target, target)} (terrain)", category="terrain",
                     count=info["tile_counts"].get(target, 0))
        elif t == "category":
            r = con.execute("SELECT COUNT(*) FROM entities WHERE shard=? AND category=?", (s, target)).fetchone()
            g.update(label=catalog.CATEGORIES.get(target, target) + " (category)", category="category", count=r[0])
        return g

    def notes(self, q, results):
        """Honest explanations for things that are not on this map."""
        qn = singular(norm(q))
        notes = []
        has_caves = any(s != "Master" for s in self.shards())
        for key, label in ({} if has_caves else catalog.CAVE_ONLY).items():
            if qn == key or (len(qn) > 4 and fuzz.ratio(qn, key) > 85):
                notes.append({"kind": "caves", "text": f"{label} is located in the Caves, "
                              "but this world has no saved Caves shard."})
                break
        for b in catalog.BOSSES:
            names = [norm(b["name"])] + [norm(x) for x in b["entities"]]
            if any(qn and (qn == n or (len(qn) > 3 and n.startswith(qn)) or fuzz.ratio(qn, n) > 85) for n in names):
                if not any(x["kind"] == "boss" and x["text"].startswith(b["name"]) for x in notes):
                    notes.append({"kind": "boss", "boss": b["key"], "text": f"{b['name']}: {b['note']}"})
        exact = self.game_norm.get(qn) or self.game_norm.get(norm(q)) or set()
        present = {r.get("prefab") for r in results if r.get("count")}
        missing = sorted(p for p in exact if p not in present)
        if exact and missing and not (exact & present):
            names = sorted({self.game[p][0] for p in missing if self.game[p][0]}) or missing
            notes.append({"kind": "absent", "text": f"No saved {', '.join(names)} was found in this world snapshot "
                          "(it exists in the game, but none is recorded in the save). Other results below are only similar names."})
        elif not any(r.get("count") for r in results):
            # known game prefab that simply is not in this save?
            hits = process.extract(qn, self.game_norm_keys, scorer=fuzz.WRatio, limit=3, score_cutoff=88)
            known = sorted({pf for (k, _, _) in hits for pf in self.game_norm[k]})[:6]
            if known:
                names = sorted({self.game[p][0] or p for p in known})
                notes.append({"kind": "absent", "text": "No matching saved entity was found in this world snapshot. "
                              f"(Known game object(s): {', '.join(names)} — none present in the save.)"})
            else:
                notes.append({"kind": "absent", "text": "No matching saved entity was found in this world snapshot."})
        return notes

    def suggest(self, q, shard=None, limit=10, prefer=None):
        scores = self.candidates(q)
        seen = set()
        out = []
        for i, sc in sorted(scores.items(), key=lambda kv: -kv[1]):
            tid, tshard, term, n, s, ttype, target, weight = self.terms[i]
            if shard and tshard != shard:
                continue
            key = (tshard, ttype, target)
            if key in seen:
                continue
            seen.add(key)
            g = self.describe({"shard": tshard, "type": ttype, "target": target, "matched": term, "score": sc})
            out.append({"text": g.get("label") or term, "matched": term, "type": ttype, "target": target, "shard": tshard,
                        "icon": g.get("icon"), "count": g.get("count"), "category": g.get("category")})
            if len(out) >= limit:
                break
        return out
