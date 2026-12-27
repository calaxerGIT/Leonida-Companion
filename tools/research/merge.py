"""Merges research batches (JSON Lines saved as JSON arrays in batches/) into app/data/pins.json.

Rules, from the research handoffs:
- Existing pins are matched by exact id. Their coordinates, ids, names, pictures and old text are never changed.
  The research goes into a separate "gd" (guide) object, and its sources are added to "refs".
- "group:<name>" entries become a group guide ("gg") on every pin in that group.
- "new" entries are only placed on the map if they come with a verified position. None so far do,
  so they go into the Mysteries section (k="mystery"), which has no map pins and doesn't count toward progress.
Run from the repository root: python tools/research/merge.py
"""
import json, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
PINS = ROOT / "app/data/pins.json"
B = ROOT / "tools/research/batches"
GUIDE_KEYS = ("summary", "where", "when", "who", "needs", "steps", "reward", "what_it_is", "tips", "missable", "confidence")

# Extra places a group guide should show up, beyond pins in that group.
GROUP_EXTRA = {"Playlists": ["waink-curiosity-073"]}

# New entries: where each one goes and why. Nothing here gets map coordinates.
NEW = {
    "CONSUME neon-sign message": ("mystery-consume-signs", "Awaiting a Map Position",
        "Confirmed in footage, but Panos Plaza isn't on the map yet, so it has no pin."),
    "LIV vehicle (possible Olivia Rodrigo reference)": ("mystery-liv-car", "Awaiting Verification",
        "Reported in one area, but no exact spot yet. The tribute meaning isn't confirmed."),
    "Ambrosia rival campaign houses": ("mystery-ambrosia-campaign-houses", "Awaiting Verification",
        "Only one source so far, with no exact street. Not confirmed."),
    "Little Sam (possible Sam Houser cameo)": ("mystery-little-sam", "Story Easter Egg",
        "Happens in a story cutscene, so there's nothing to find on the map."),
    "CircoLoco hidden radio message": ("mystery-circoloco-radio", "Unsolved Mystery",
        "The message is real. What it leads to, if anything, is still unknown."),
    "Lee Everett gravestone (reported)": ("mystery-lee-everett-grave", "Awaiting Verification",
        "Reported, but no one has confirmed which cemetery."),
    "Featherstone cargo-ship clue chain (reported)": ("mystery-featherstone-cargo-maps", "Unsolved Mystery",
        "A player theory. No proven connection, solution or reward."),
}

def guide(r, batch):
    g = {k: r[k] for k in GUIDE_KEYS if r.get(k) not in (None, "", [])}
    g["batch"] = batch
    if r.get("spoiler"):
        g["spoiler"] = True
    return g

def add_refs(pin, sources):
    refs = pin.setdefault("refs", [])
    have = {x["url"] for x in refs}
    for s in sources or []:
        if s.get("url") and s["url"] not in have:
            refs.append({"url": s["url"], "note": s.get("note", "Research source")})
            have.add(s["url"])

def main():
    pins = json.loads(PINS.read_text())
    by = {p["i"]: p for p in pins}
    report = {"updated": [], "group_guides": [], "added_unmapped": [], "awaiting": [], "duplicates_avoided": [], "skipped": []}
    for f in sorted(B.glob("*.json")):
        batch = f.stem
        for r in json.loads(f.read_text()):
            rid = r["id"]
            if rid.startswith("group:"):
                name = rid.split(":", 1)[1]
                targets = [p for p in pins if p["u"] == name] + [by[i] for i in GROUP_EXTRA.get(name, []) if i in by]
                g = guide(r, batch); g["title"] = r["name"]
                for p in targets:
                    p["gg"] = g
                    add_refs(p, r.get("sources"))
                report["group_guides"].append(f"{name} ({len(targets)} pins)")
            elif rid in by:
                p = by[rid]
                p["gd"] = guide(r, batch)
                add_refs(p, r.get("sources"))
                report["updated"].append(rid)
            elif rid == "new":
                if r["name"] not in NEW:
                    report["skipped"].append(r["name"]); continue
                nid, status, why = NEW[r["name"]]
                if nid in by:
                    report["duplicates_avoided"].append(nid); continue
                p = {"i": nid, "k": "mystery", "u": "Mysteries", "n": r["name"], "g": "ufo", "t": status,
                     "a": r.get("where", ""), "d": r.get("summary", ""), "research": True, "ms": status, "msw": why,
                     "aliases": [], "gd": guide(r, batch), "refs": []}
                if r.get("spoiler"):
                    p["a"] = "Story mission"
                    p["d"] = "A cameo during a story mission. Open the guide below to see it, which spoils part of the story."
                add_refs(p, r.get("sources"))
                pins.append(p); by[nid] = p
                report["added_unmapped"].append(nid)
                if status in ("Awaiting Verification", "Awaiting a Map Position"):
                    report["awaiting"].append(nid)
            else:
                report["skipped"].append(rid)
    PINS.write_text(json.dumps(pins, ensure_ascii=False, separators=(",", ":")))
    for k, v in report.items():
        print(f"{k}: {len(v)}", v if len(v) < 25 else "")
    return report

if __name__ == "__main__":
    main()
