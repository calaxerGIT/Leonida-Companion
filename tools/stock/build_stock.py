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

# ---------- Clothing, shoes, souvenirs, thrift ----------
SRC_AT = {"url": "https://allthings.how/gta-6-clothing-store-locations-slinger-nola-tequesta/", "note": "Item prices at Slinger, Nola, Drip Drops, Alpha Sports, This / That, MID, Ferruccio Tucci, Eris, Urban Legendz, Key Lento Kahuna and Hamlet Thrift"}
SRC_RB = {"url": "https://rankedboost.com/gta/clothes/", "note": "Item counts and price ranges per store"}
SRC_TAB = {"url": "https://thetab.com/2026/11/25/every-single-clothes-store-and-beauty-salon-in-gta-6-and-what-they-actually-sell", "note": "What each store sells"}
SRC_SHOES = {"url": "https://allthings.how/gta-6-where-to-buy-shoes/", "note": "Shoe price ranges by store"}
SRC_WHS = {"url": "https://allthings.how/gta-6-whs-we-have-shoes-lucia-prices/", "note": "WHS Little Cuba stock for Lucia"}
SRC_DEX = {"url": "https://www.dexerto.com/wikis/gta-6/clothing/tag/store-podium-sports/", "note": "Podium Sports shoes and prices"}
SRC_FR = {"url": "https://www.gamingdeputy.com/france/gta-6-baskets-retro-high-top/", "note": "Retro High Top Sneakers price"}
SRC_EZ = {"url": "https://thegameswiki.com/gta6/wiki/jerseys", "note": "Endzone jerseys and prices"}
SRC_EZ2 = {"url": "https://allthings.how/gta-6-endzone-clothing-store/", "note": "Endzone price range"}
SRC_NS = {"url": "https://nerdsnack.com/gta-6-clothing-stores/", "note": "Brands, branch counts and De'luge bikinis"}
SRC_GW = {"url": "https://thegameswiki.com/gta6/wiki/callus", "note": "Callus and Endzone shoe stock"}
SRC_TN = {"url": "https://www.dexerto.com/wikis/gta-6/clothing/shoes/classic-tennis-shoes/", "note": "Classic Tennis Shoes prices"}

CLOTH_NOTES = [
    "Every branch of a brand stocks mostly the same rack. Bigger branches can carry more.",
    "Jason and Lucia each have their own racks, and you can switch between them in the store menu.",
    "Many items come in several colors. A price range covers the colors.",
    "GTA+ members get 10% off at some stores. The menu then shows the member price, with the full price struck through.",
]
PARTIAL = "Partial list: these are the items guides have priced so far."

def cloth(title, summary, items, sources, extra_notes=(), count=None, price_range=None, partial=True):
    c = {"title": title, "summary": summary, "sections": [{"name": "Items Seen", "items": items}] if items else [],
         "notes": list(extra_notes) + CLOTH_NOTES, "sources": sources, "partial": partial}
    if count: c["count"] = count
    if price_range: c["range"] = price_range
    return c

R = lambda lo, hi: f"${lo:,} to ${hi:,}"
CATALOGS.update({
    "cl-slinger": cloth("Slinger", "Denim specialist with everyday clothes, footwear and accessories.", [
        P("Sweatshirts", 75), P("Tank Tops", 45), P("T-Shirts", note="$50 to $60, such as the Confetti Crew Neck"), P("Baseball Caps", 40),
        P("Straight Jeans", 115), P("Regular Fit Jeans", 148), P("Basic Cross Trainers", note="$85 to $115"), P("Denim Jackets", 150),
        P("Denim Shirts", 70), P("Slinger Apparel Outfit", 320)], [SRC_AT, SRC_TAB], ["Prices seen on Jason's rack."]),
    "cl-nola": cloth("Nola", "Fashion retailer selling vibrant clubwear, footwear and accessories.", [
        P("Base Layer Ringer Tank", 63), P("Single Breasted Blazer", note="$512 to $649. The cream and brown pinstripe costs the most"),
        P("Horsebit Loafers", 791), P("Classic Analog Watch", 755), P("Triple Chronograph Watch", note="$1,043 in platinum, up to $1,889 in gold chainlink. Paid from your bank account"),
        P("Jason's Shoes", note="$359 to $791: sneakers, sandals and loafers")], [SRC_AT, SRC_RB, SRC_SHOES], count=16, price_range=R(40, 1889)),
    "cl-ferruccio": cloth("Ferruccio Tucci", "The high-end label: suits, dresses, shoes and luxury accessories.", [
        P("Dresses", note="$1,350 to $2,825"), P("Ankle Strap Stilettos", note="$925 to $1,695"), P("Court Shoes", note="$1,310 to $1,950"),
        P("Balcony Bras", 220), P("Sunglasses", note="$420 to $575"), P("XL Curved Square Shades", 510), P("Eraso Analog Watches", 1450)], [SRC_AT, SRC_TAB],
        ["Prices seen at the Capri branch. Expensive items are paid from your BuckMe bank account."]),
    "cl-thisthat": cloth("This / That", "Boutique selling casual clothes, footwear and accessories for all occasions.", [
        P("This / That Apparel Outfit", 420, "Jason: long sleeve shirt and linen pants")], [SRC_AT, SRC_TAB]),
    "cl-mid": cloth("MID", "Casual everyday clothes, footwear and accessories, like checkered skirts and slip-ons.", [
        P("Canvas High Tops", 49, "Brown & Green Tiger Camo"), P("Meteorite Bar", 1, "From the candy shelf")], [SRC_AT, SRC_TAB, SRC_NS]),
    "cl-alpha": cloth("Alpha Sports", "Sportswear for workouts and everyday wear.", [
        P("Romper & Heat Hoodie Outfit", 360, "Lucia"), P("OnGuard Fleece Sweatshirt", 50, "Baby Blue, Almond or Muted Sage")], [SRC_AT]),
    "cl-endzone": cloth("Endzone", "Retail chain specializing in jerseys, with team apparel, footwear and accessories.", [
        P("Jerseys", note="$42 to $415. 24 jerseys in 31 designs"), P("Wrath Football and Corkers Baseball Outfits", 415),
        P("Topolski 15 Jersey", 130), P("San Fierro Disruptors Jacket", 179), P("Classic Tennis Shoes", note="$70 to $85 in plain white or black"),
        P("Eris Rise Low", 120, "Also at Suburban"), P("Lucia's Sneakers", note="$120 to $190, 7 designs at Ocean Beach")],
        [SRC_EZ, SRC_EZ2, SRC_GW], ["The Downtown branch has almost every jersey. The Ocean Beach branch carries fewer.",
                                     "Endzone also sells Eris pieces the Eris store doesn't: the Basketball Jersey, Cross Trainers, Rise Low and Rook 5 High."],
        price_range=R(35, 207)),
    "cl-eris": cloth("Eris", "Branded sportswear and sneakers, in a multi-level store at Sahara Arena.", [
        P("Rook 1 High Customs", 280), P("Rook 1 High Origins", 195), P("Strife 90 Customs", 335), P("Basics Dipped Leggings", 50),
        P("Elite Windbreaker", note="Lucia. $190 in black ripstop, $240 in gray camo ripstop"),
        P("Eris Elite Gear Outfit", 340, "Jason: windbreaker jacket and shorts"), P("Eris Fitness Gear Outfit", 465, "Jason: top, shorts and leggings")], [SRC_AT, SRC_TAB]),
    "cl-suburban": cloth("Suburban", "Streetwear, including masks, pants, jeans and eyewear.", [
        P("Adorn Bandana", 75), P("Classic Aviators", 599), P("Eris Rise Low", 120, "Also at Endzone")], [SRC_RB, SRC_TAB, SRC_GW], count=41, price_range=R(75, 599)),
    "cl-urban": cloth("Urban Legendz", "Streetwear and accessories in Crosstown.", [P("Crosstown Cap", 47, "Olive Camo")], [SRC_AT]),
    "cl-drip": cloth("Drip Drops", "Streetwear tees and hoodies in La Perle.", [
        P("High Tops T-Shirt", 145), P("Brase T-Shirt", 135), P("Mascot T-Shirt", 140), P("Pullover Hoodie", 152)], [SRC_AT]),
    "cl-stock305": cloth("Stock 305", "Skate store selling contemporary streetwear, footwear and accessories. Every piece is exclusive to it.", [],
        [SRC_RB, SRC_TAB], ["Only open with the Ultimate Edition.", "Sells tops, sweatshirts, jackets, pants, dresses, sneakers, heels, eyewear, caps, jewelry and masks."],
        count=38, price_range=R(65, 840)),
    "cl-deluge": cloth("De'luge Swimwear", "High-end store selling swimwear and casual wear.", [
        P("Bikinis", note="$100 to $200, upstairs on the right wall")], [SRC_NS, SRC_TAB]),
    "cl-souvenir": cloth("Souvenir Shop", "Souvenir store selling summer wear and accessories: tees, tanks, caps and sunglasses.", [],
        [SRC_TAB, SRC_AT], ["Souvenir shops share a similar mix. See Key Lento Kahuna and Billie's Gift Shop for prices seen so far."], price_range=R(18, 41)),
    "cl-kahuna": cloth("Key Lento Kahuna", "Waterside souvenir store selling accessories and summer wear.", [
        P("Sports Wrap Shades", 21), P("VC Graphic Cap", 39), P("VC Stylized Cap", 41)], [SRC_AT]),
    "cl-billies": cloth("Billie's Gift Shop", "Roadside souvenir store selling summer wear and accessories.", [
        P("Vice City Graphic Tank", 39), P("T-Shirt", 35)], [SRC_RB, SRC_TAB]),
    "cl-hamletthrift": cloth("Hamlet Thrift", "Vintage store with cheap clothes, footwear and accessories.", [
        P("Takio Digital Watch", note="$27 to $39"), P("T-Shirts", note="$9 to $17"), P("Pre-Owned Straight Jeans", note="$14 to $23"),
        P("Distressed Denim Shirt", 23), P("Sneakers", note="$23 to $41")], [SRC_AT, SRC_TAB]),
    "cl-froogal": cloth("Dr Froogal", "Vintage clothing, footwear and accessories at bargain prices.", [
        P("Fudo Baseball Cap", 32), P("Vintage Denim Jacket", 58)], [SRC_RB, SRC_TAB], count=8, price_range=R(32, 89)),
    "cl-bargain": cloth("Bargain World", "Vintage store with cheap clothes, footwear and accessories.", [
        P("Pre-Loved T-Shirt", 14, "Lucia"), P("Holey Sweatshirt", 14, "Jason"), P("Low Tops", 14, "Jason"), P("Satin Slip Dress", 22, "Lucia"),
        P("Skull Patches Jacket", 35, "Lucia"), P("Hockey Masks", note="Wings of Flame and Metallic Stars")], [SRC_RB, SRC_SHOES, SRC_TAB], count=7, price_range=R(14, 35)),
    "cl-thrift": cloth("Thrift Store", "Thrift and vintage clothing, footwear and accessories at bargain prices.", [], [SRC_TAB]),
    "sh-podium": cloth("Podium Sports", "Sneakers and accessories.", [
        P("Classic Low Tops", note="$32 to $130, 14 colors"), P("Classic High Tops", note="$145 to $180"), P("Retro High Top Sneakers", 145, "6 colors"),
        P("Center Seam Sneakers", 230), P("Cushioned Runners", 230), P("Heat Cushioned Runners"), P("Eris Rook 5 High")], [SRC_DEX, SRC_FR, SRC_TAB],
        ["The Ocean Beach branch at Sixth & Harper carries the full range."], price_range=R(32, 230)),
    "sh-whs": cloth("WHS (We Have Shoes)", "Discount sneakers, boots and sandals.", [
        P("High Tops", 23, "Lucia, the cheapest pair"), P("Mesh & Rubber Sneakers", 32), P("Espadrilles", 35), P("Ankle Cushion Logger Boots", 95)],
        [SRC_WHS, SRC_RB, SRC_SHOES], ["Lucia has 38 pairs here, from $23 to $95, across five racks and three tables."], price_range=R(23, 95)),
    "sh-callus": cloth("Callus", "The pricey shoe chain: dress shoes, boots, heels and high tops.", [
        P("Jason's High Tops and Dress Shoes", note="$508 to $738"), P("Classic Tennis Shoes", note="$365 in black leather and white, $725 in black gator and white"),
        P("Lucia's Heels, Boots and High Tops")], [SRC_SHOES, SRC_GW, SRC_TN], ["Callus and WHS have the widest choice of shoes."]),
    "sh-flipflop": cloth("Flip Flop House", "Low-end sandals, trainers and accessories.", [], [SRC_TAB]),
    "gun-clothes-phils": cloth("Clothes at Phil's", "Phil's also sells army-style clothing.", [P("Army Cap", 17), P("Cuffed Utility Cargos", 52)],
        [SRC_RB], ["Also sells masks, T-shirts and shorts."], count=30, price_range=R(17, 52)),
    "gun-clothes-ironoak": cloth("Clothes at Iron & Oak", "Iron & Oak also sells tactical clothing.", [P("Bandana", 23), P("Tactical Cargos", 60), P("Lightweight Tactical Boots", 180)],
        [SRC_RB], count=20, price_range=R(23, 180)),
    "gun-clothes-quickscope": cloth("Clothes at Quickscope", "Quickscope also sells casual clothing.", [P("Scoop Neck Tank", 16), P("Quickscope Cap", 29)],
        [SRC_RB], ["Also sells T-shirts and shorts."], count=23, price_range=R(16, 29)),
})

BRAND = [("Slinger", "cl-slinger"), ("Nola", "cl-nola"), ("Ferruccio Tucci", "cl-ferruccio"), ("This / That", "cl-thisthat"), ("Mid", "cl-mid"),
         ("Alpha Sports", "cl-alpha"), ("Endzone", "cl-endzone"), ("Eris", "cl-eris"), ("Suburban", "cl-suburban"), ("Urban Legendz", "cl-urban"),
         ("Drip Drops", "cl-drip"), ("Stock 305", "cl-stock305"), ("De’luge", "cl-deluge"), ("Key Lento Kahuna", "cl-kahuna"),
         ("Billie’s", "cl-billies"), ("Hamlet Thrift", "cl-hamletthrift"), ("Dr Froogal", "cl-froogal"), ("Bargain World", "cl-bargain"),
         ("Aline’s Thrift", "cl-thrift"), ("Nifty Threads", "cl-thrift"),
         ("Podium Sports", "sh-podium"), ("WHS", "sh-whs"), ("Callus", "sh-callus"), ("Flip Flop House", "sh-flipflop")]
GUN_CLOTHES = {"ammu-nation-001": "gun-clothes-phils", "ammu-nation-004": "gun-clothes-ironoak", "ammu-nation-017": "gun-clothes-quickscope"}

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

def stores(pins):
    out = {}
    for pin, (cat, ex) in AMMU.items():
        rows = [P(e) if isinstance(e, str) else P(e[0], e[1]) for e in ex]
        out[pin] = {"catalogs": [cat], "exclusives": rows,
                    "exclusives_note": "Store exclusives are one-off versions that can't be modified, priced above the standard gun." if rows else "No store exclusive here."}
        if pin in GUN_CLOTHES:
            out[pin]["catalogs"].append(GUN_CLOTHES[pin])
    unmatched = []
    for x in pins:
        if x["u"] not in ("Clothes Shops", "Shoe Shops"):
            continue
        name = x["n"].replace("'", "’")
        cat = next((c for b, c in BRAND if name.startswith(b) or name.startswith(b.replace("’", "'"))), None)
        if not cat and "Style: Souvenir" in x.get("d", "") or not cat and x["u"] == "Clothes Shops":
            cat = "cl-souvenir" if "Thrift" not in x.get("d", "") else "cl-thrift"
            unmatched.append(x["n"])
        out[x["i"]] = {"catalogs": [cat]}
    print("souvenir/thrift by default:", len(unmatched))
    return out

import re
RANGE = re.compile(r"^(\$[\d,]*\d) (?:to|up to) (\$[\d,]*\d)[,.]?\s*(.*)$")
def tidy(item):
    m = item.get("price") is None and item.get("note") and RANGE.match(item["note"])
    if m:
        item["price"] = f"{m.group(1)}–{m.group(2)}"
        rest = m.group(3).strip()
        if rest:
            item["note"] = rest[0].upper() + rest[1:]
        else:
            item.pop("note")
    return item

def main():
    allpins = json.loads((ROOT / "app/data/pins.json").read_text())
    pins = {p["i"] for p in allpins}
    data = {"updated": "2026-12-27", "catalogs": CATALOGS, "stores": stores(allpins)}
    for c in CATALOGS.values():
        for sec in c["sections"]:
            sec["items"] = [tidy(dict(i)) for i in sec["items"]]
    missing = [k for k in data["stores"] if k not in pins]
    assert not missing, missing
    assert all(c in CATALOGS for s in data["stores"].values() for c in s["catalogs"])
    (ROOT / "app/data/stock.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    print(len(data["stores"]), "stores,", len(CATALOGS), "catalogs")

if __name__ == "__main__":
    main()
