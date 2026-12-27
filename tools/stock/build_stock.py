"""Builds app/data/stock.json: what each store sells.

Each catalog is one stock list that several stores share (a gun store tier, a clothing brand).
Stores point at catalogs by pin id, and can add their own exclusives.
Prices are the list prices the store menus show. Some stores show a lower sale price too.
Run from the repository root: python tools/stock/build_stock.py
"""
import json, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
P = lambda n, price=None, note=None: {k: v for k, v in (("n", n), ("price", price), ("note", note)) if v is not None}

UNLOCK = "Needs more stock unlocked"

SIDEARMS = [P("Scorpio Nipper .38", 550), P("Girardi ES9", 700), P("Klose K17", 975), P("Duke 1922", 1050), P("Schlamm DRX", 2100)]
REVOLVERS = [P("Wortham WCR1", 600, UNLOCK), P("Hawk & Little .38", 1075), P("Duke Mustang .357", 1800)]
SMGS = [P("Wortham W-10", 825), P("Zhang Wu Type 9", 1100), P("BZI Vatra", 1200), P("Deever Tech DSG", 1350), P("Schlamm DW-9", 1750), P("Vom Feuer VF5", 2325)]
SHOTGUNS = [P("Fortune & Son Moreland 850", 700, "Discounted during Gear Up"), P("Fortune & Son Gorse 425", 850), P("Shrewsbury Drifter", 1150),
            P("Shrewsbury Hobo", 1325), P("Mason & Keen Longshot", 1425), P("Mason & Keen Shortstraw", 1625, UNLOCK),
            P("Girardi AZ1200", 2300, UNLOCK), P("Girardi Verro", 2700, UNLOCK), P("Girardi Super400", 2825)]
RIFLES = [P("Kozlov KZ-59", 1250, UNLOCK), P("Duke 556", 1450), P("Kozlov Hind", 1700), P("ADB FRA", 2900, UNLOCK),
          P("Hawk & Little Mediator", 900, "Tactical rifle. Discounted during Gear Up"), P("Wortham W-14", 1400, "Tactical rifle")]
AMMO = [P("Pistol Ammo x50", 24), P("Revolver Ammo x50", 32), P("SMG Ammo x50", 28), P("Shotgun Ammo x10", 15), P("Assault Rifle Ammo x30", 22),
        P("Tactical Rifle Ammo x30", 36), P("Small Game Rifle Ammo x50", 20), P("Sniper Rifle Ammo x20", 45), P("Machine Gun Ammo x100", 260)]
MELEE = [P("Brass Knuckles", 95), P("Hunting Knife", 125), P("Bushcraft Knife", 230), P("EDC Knife", 275), P("Switchblade", 290), P("Diving Knife", 300)]
THROWN = [P("Frag Grenade", 140), P("Sticky Bomb", 185, "Carry up to 5")]
GEAR = [P("Body Armor", 250), P("Parachute Bag", 300), P("Ammo Pack", 950), P("Explosives Pack", 1500)]

EXPANDED_ONLY = {
    "Sidearms": [P("Girardi ES18", 1550), P("Klose K17 MCD", 1700), P("Fairview Kalinga .50", 3100), P("Scorpio Akulus", 3000, "Revolver")],
    "SMGs": [P("Vom Feuer VF5C", 2600), P("ADB PD-90", 3350)],
    "Shotguns": [P("Kozlov KVGA-12", 3650), P("Goodwin Comshot 12", 3825)],
    "Rifles": [P("Hillinger Heathen", 2450), P("Vom Feuer VF-G1", 3700), P("Hillinger M306", 2375, "Tactical rifle. " + UNLOCK)],
    "Sniper Rifles": [P("Fortune & Son Laird 350", 950), P("Shrewsbury SM-69", 1850, UNLOCK),
                      P("Shrewsbury SMS-01", 2150, "Locked until Bret Vogel's ninth hunting quest"), P("Fairview FF-SR", 2950), P("Fairview FF-50", 3975)],
    "Heavy Weapons": [P("ADB M350", 10000, "LMG"), P("Goodwin LMG 6", 15250, "LMG"), P("Hillinger Boomer", 12000, "Grenade launcher"),
                      P("Deever Tech GLR40", 15500, "Grenade launcher"), P("Hauners H-AT", 16000, "Rocket launcher")],
    "Ammo": [P("Grenade and Rocket Ammo", note="Only sold at Expanded stores")],
}

def standard_sections():
    return [
        {"name": "Sidearms", "items": SIDEARMS + REVOLVERS},
        {"name": "SMGs", "items": SMGS},
        {"name": "Shotguns", "items": SHOTGUNS},
        {"name": "Rifles", "items": RIFLES},
        {"name": "Ammo", "items": AMMO},
        {"name": "Melee", "items": MELEE},
        {"name": "Explosives", "items": THROWN},
        {"name": "Equipment", "items": GEAR},
    ]

def expanded_sections():
    out = []
    for s in standard_sections():
        out.append({"name": s["name"], "items": s["items"] + EXPANDED_ONLY.get(s["name"], [])})
        if s["name"] == "Rifles":
            out.append({"name": "Sniper Rifles", "items": EXPANDED_ONLY["Sniper Rifles"]})
            out.append({"name": "Heavy Weapons", "items": EXPANDED_ONLY["Heavy Weapons"]})
    return out

AMMU_NOTES = [
    "Gun stores first open in the Chapter 1 mission Gear Up. During Gear Up only long guns can be bought.",
    "Some guns stay sold out at first. More stock opens in Chapter 3, again after Welcome to Vice City, and as you buy guns.",
    "Some stores show two prices. The lower one is what you pay.",
    "Expensive items are paid from your BuckMe bank account, not cash.",
]
SRC_GUNS = [
    {"url": "https://www.keengamer.com/articles/guides/gta-6-all-weapons-list-and-how-to-get-them/", "note": "Weapon prices and which tier sells them"},
    {"url": "https://www.keengamer.com/articles/guides/gta-6-all-24-gun-store-locations-and-where-to-buy-lmgs-snipers-and-launchers/", "note": "Store tiers, heavy weapon prices, exclusives"},
    {"url": "https://allthings.how/gta-6-ammu-nation-prices-gun-stats/", "note": "Full menus at Chuck's, Pawn & Gun and Zenon's"},
    {"url": "https://www.neonlightsmedia.com/blog/gta-6-ammu-nation-gun-stores-guide", "note": "Stock unlock rules, exclusive prices"},
]

CATALOGS = {
    "ammu-standard": {"title": "Ammu-Nation: Standard Stock", "sections": standard_sections(),
                      "notes": ["Standard stores don't sell sniper rifles, LMGs or launchers. One guide saw the Laird 350 and SM-69 at Zenon's, so a few may carry them."] + AMMU_NOTES,
                      "sources": SRC_GUNS},
    "ammu-expanded": {"title": "Ammu-Nation: Expanded Stock", "sections": expanded_sections(),
                      "notes": ["Everything Standard stores sell, plus sniper rifles, LMGs, grenade and rocket launchers and their ammo."] + AMMU_NOTES,
                      "sources": SRC_GUNS},
    "ammu-hunting": {"title": "Ammu-Nation: Hunting Stock", "sections": [
                        {"name": "Rifles", "items": [P("Fortune & Son Laird 350", 950, "Sniper rifle"), P("Wortham W-22", note="Small game rifle"),
                                                     P("Shrewsbury SM-69", 1850, "Sniper rifle. " + UNLOCK), P("Hillinger M306", 2375, "Tactical rifle. " + UNLOCK)]},
                        {"name": "Sidearms", "items": [P("Scorpio Akulus", 3000, "Revolver")]},
                        {"name": "Ammo", "items": AMMO},
                        {"name": "Equipment", "items": [P("Body Armor", 250), P("Parachute Bag", 300)]}],
                     "notes": ["Built around hunting rifles. Every gun store also sells ammo, body armor and parachutes."] + AMMU_NOTES[1:],
                     "sources": SRC_GUNS},
    "ammu-limited": {"title": "Chuck's Tackle & Shot: Gun Counter", "sections": [
                        {"name": "Sidearms", "items": [P("Scorpio Nipper .38", 550), P("Girardi ES9", 700), P("Klose K17", 975), P("Duke 1922", 1050)]},
                        {"name": "Shotguns", "items": [P("Fortune & Son Moreland 850", 700, "Discounted during Gear Up"), P("Fortune & Son Gorse 425", 850),
                                                       P("Shrewsbury Drifter", 1150), P("Shrewsbury Hobo", 1325)]},
                        {"name": "Rifles", "items": [P("Duke 556", 1450), P("Hawk & Little Mediator", 900, "Tactical rifle. The clerk, Andrew, recommends it"),
                                                     P("Wortham W-14", 1400, "Tactical rifle"), P("Fortune & Son Laird 350", 950, "Sniper rifle")]},
                        {"name": "Ammo", "items": AMMO},
                        {"name": "Melee", "items": [P("Hunting Knife", 125), P("Bushcraft Knife", 230), P("Diving Knife", 300)]},
                        {"name": "Explosives", "items": THROWN},
                        {"name": "Equipment", "items": GEAR}],
                     "notes": ["A bait shop with a small gun counter. Until you buy your Gear Up gun, it only sells that long gun. Its stock grows after your first purchase."] + AMMU_NOTES[2:],
                     "sources": SRC_GUNS},
}

AMMU = {  # pin id: (catalog, exclusives)
    "ammu-nation-001": ("ammu-expanded", ["Honky Tonk Mustang .357", "Star Spangled 556"]),
    "ammu-nation-002": ("ammu-standard", ["Basher Gorse 425"]),
    "ammu-nation-003": ("ammu-standard", [("Bruiser Super400", 5930)]),
    "ammu-nation-004": ("ammu-expanded", ["Iron & Oak WCR1", "Dazzler DW-9"]),
    "ammu-nation-005": ("ammu-standard", ["Mossy Mediator"]),
    "ammu-nation-006": ("ammu-limited", [("Mahi Nipper .38", 1160)]),
    "ammu-nation-007": ("ammu-hunting", ["Fincredible Laird 350"]),
    "ammu-nation-008": ("ammu-standard", ["Shack Attack W-14"]),
    "ammu-nation-009": ("ammu-expanded", ["Woodhatch Longshot"]),
    "ammu-nation-010": ("ammu-expanded", ["Sand Storm ES9", "The Silver 1922"]),
    "ammu-nation-011": ("ammu-standard", []),
    "ammu-nation-012": ("ammu-standard", ["Moneymaker W-10"]),
    "ammu-nation-013": ("ammu-standard", ["Neon Sunset Type 9"]),
    "ammu-nation-014": ("ammu-standard", ["Little Cuba Hind"]),
    "ammu-nation-015": ("ammu-standard", ["Spangled Vatra"]),
    "ammu-nation-016": ("ammu-standard", []),
    "ammu-nation-017": ("ammu-standard", ["Rogue Alpha DRX"]),
    "ammu-nation-018": ("ammu-expanded", ["Nite Raptor K17", "Nitepower AZ1200"]),
    "ammu-nation-019": ("ammu-standard", ["Backdoor Hobo"]),
    "ammu-nation-021": ("ammu-expanded", ["Vice City Heathen"]),
    "ammu-nation-022": ("ammu-standard", ["Watcher Pro Moreland 850"]),
    "ammu-nation-023": ("ammu-standard", ["Darknite Drifter"]),
    "ammu-nation-024": ("ammu-standard", ["Jack Sheepe H&L .38"]),
    "ammu-nation-025": ("ammu-hunting", ["Firebreak SM-69"]),
}

def stores():
    out = {}
    for pin, (cat, ex) in AMMU.items():
        rows = [P(e) if isinstance(e, str) else P(e[0], e[1]) for e in ex]
        out[pin] = {"catalogs": [cat], "exclusives": rows,
                    "exclusives_note": "Store exclusives are one-off versions that can't be modified, priced above the standard gun." if rows else "No store exclusive here."}
    return out

def main():
    pins = {p["i"] for p in json.loads((ROOT / "app/data/pins.json").read_text())}
    data = {"updated": "2026-12-27", "catalogs": CATALOGS, "stores": stores()}
    missing = [k for k in data["stores"] if k not in pins]
    assert not missing, missing
    assert all(c in CATALOGS for s in data["stores"].values() for c in s["catalogs"])
    (ROOT / "app/data/stock.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    print(len(data["stores"]), "stores,", len(CATALOGS), "catalogs")

if __name__ == "__main__":
    main()
