from typing import Dict, List, NamedTuple, Optional, Set
from BaseClasses import ItemClassification

BASE_ITEM_ID = 7_770_000

# AP item IDs:
#   Regular items:     BASE_ITEM_ID + treasure_id  (7770001 – 7770100, minus 6 progressive slots)
#   Progressive items: BASE_ITEM_ID + 200 + index  (7770200 – 7770202)
#   Combined items:    BASE_ITEM_ID + 203 + index  (7770203 – 7770210)
#   Key items:         BASE_ITEM_ID + 300 + (owlevel-1)*4 + color  (7770300 – 7770399)

KEY_BASE_ITEM_ID = BASE_ITEM_ID + 300  # 7_770_300


class WL3ItemData(NamedTuple):
    ap_id: int
    classification: ItemClassification
    # For progressive items: in-game treasure IDs per tier (index 0 = tier 1, etc.)
    # For regular items: single-element list with the treasure_id.
    # For combined items: treasure_id is the canonical display ID (first component).
    tier_ids: List[int]

    @property
    def treasure_id(self) -> Optional[int]:
        """Single treasure ID for non-progressive items."""
        return self.tier_ids[0] if len(self.tier_ids) == 1 else None


# ---------------------------------------------------------------------------
# Progressive items (3 groups, 2 tiers each = 6 item instances in the pool)
# ---------------------------------------------------------------------------

PROGRESSIVE_ITEMS: Dict[str, WL3ItemData] = {
    "Progressive Overalls": WL3ItemData(
        ap_id=BASE_ITEM_ID + 200,
        classification=ItemClassification.progression,
        tier_ids=[0x0c, 0x0d],   # Lead Overalls → Super Jump Slam Overalls
    ),
    "Progressive Grab": WL3ItemData(
        ap_id=BASE_ITEM_ID + 201,
        classification=ItemClassification.progression,
        tier_ids=[0x0b, 0x09],   # Grab Glove → Super Grab Gloves
    ),
    "Progressive Flippers": WL3ItemData(
        ap_id=BASE_ITEM_ID + 202,
        classification=ItemClassification.progression,
        tier_ids=[0x07, 0x06],   # Swimming Flippers → Prince Frog's Gloves
    ),
}

# Treasure IDs consumed by progressive items (not in TREASURE_TABLE)
_PROGRESSIVE_TREASURE_IDS = {
    tid for item in PROGRESSIVE_ITEMS.values() for tid in item.tier_ids
}

# ---------------------------------------------------------------------------
# Combined unlock items (used when CombinedItems option is on)
# Each replaces a group of individual items with a single AP item.
# tier_ids[0] is the canonical chest-display treasure ID (first component).
# The client grants all component treasure bits via COMBINED_GRANTS in client.py.
# ---------------------------------------------------------------------------

# Overworld pairs — gate level access.
COMBINED_ITEMS_OVERWORLD: Dict[str, WL3ItemData] = {
    "Lantern & Magical Flame": WL3ItemData(
        ap_id=BASE_ITEM_ID + 203,
        classification=ItemClassification.progression,
        tier_ids=[0x0f],   # display: Lantern; also grants Magical Flame (0x10)
    ),
    "Gears": WL3ItemData(
        ap_id=BASE_ITEM_ID + 204,
        classification=ItemClassification.progression,
        tier_ids=[0x12],   # display: Gear 1; also grants Gear 2 (0x13)
    ),
    "Blue Book & Magic Wand": WL3ItemData(
        ap_id=BASE_ITEM_ID + 205,
        classification=ItemClassification.progression,
        tier_ids=[0x17],   # display: Blue Book; also grants Magic Wand (0x1c)
    ),
    "Trident & Yellow Book": WL3ItemData(
        ap_id=BASE_ITEM_ID + 206,
        classification=ItemClassification.progression,
        tier_ids=[0x1a],   # display: Trident; also grants Yellow Book (0x19)
    ),
    "Skull Ring": WL3ItemData(
        ap_id=BASE_ITEM_ID + 207,
        classification=ItemClassification.progression,
        tier_ids=[0x1d],   # display: Skull Ring Blue; also grants Skull Ring Red (0x1e)
    ),
    "Tablets": WL3ItemData(
        ap_id=BASE_ITEM_ID + 208,
        classification=ItemClassification.progression,
        tier_ids=[0x1f],   # display: Blue Tablet; also grants Green Tablet (0x20)
    ),
    "Scroll": WL3ItemData(
        ap_id=BASE_ITEM_ID + 209,
        classification=ItemClassification.progression,
        tier_ids=[0x22],   # display: Top Half of Scroll; also grants Bottom Half (0x23)
    ),
    "Tusk Set": WL3ItemData(
        ap_id=BASE_ITEM_ID + 210,
        classification=ItemClassification.progression,
        tier_ids=[0x24],   # display: Tusk Blue; also grants Tusk Red (0x25) + Green Flower (0x26)
    ),
}

# In-level pairs — gate chests/keys within a level.
COMBINED_ITEMS_IN_LEVEL: Dict[str, WL3ItemData] = {
    "Storm Pouch": WL3ItemData(
        ap_id=BASE_ITEM_ID + 211,
        classification=ItemClassification.progression,
        tier_ids=[0x49],   # display: Pouch; also grants Eye of the Storm (0x47)
    ),
    "Chemicals": WL3ItemData(
        ap_id=BASE_ITEM_ID + 212,
        classification=ItemClassification.progression,
        tier_ids=[0x27],   # display: Blue Chemical; also grants Red Chemical (0x28)
    ),
    "Glass Eyes": WL3ItemData(
        ap_id=BASE_ITEM_ID + 213,
        classification=ItemClassification.progression,
        tier_ids=[0x43],   # display: Left Glass Eye; also grants Right Glass Eye (0x42)
    ),
    "Golden Eyes": WL3ItemData(
        ap_id=BASE_ITEM_ID + 214,
        classification=ItemClassification.progression,
        tier_ids=[0x41],   # display: Golden Left Eye; also grants Golden Right Eye (0x40)
    ),
    "Sun Medallion": WL3ItemData(
        ap_id=BASE_ITEM_ID + 215,
        classification=ItemClassification.progression,
        tier_ids=[0x45],   # display: Sun Medallion Top; also grants Sun Medallion Bottom (0x46)
    ),
    "Key Cards": WL3ItemData(
        ap_id=BASE_ITEM_ID + 216,
        classification=ItemClassification.progression,
        tier_ids=[0x33],   # display: Key Card Red; also grants Key Card Blue (0x34)
    ),
}

# Combined union (for ITEM_TABLE lookup, classification, etc.)
COMBINED_ITEMS: Dict[str, WL3ItemData] = {**COMBINED_ITEMS_OVERWORLD, **COMBINED_ITEMS_IN_LEVEL}

# Full component treasure-ID lists for each combined item.
# Source of truth for both rom.py (offline pre-grant bits at patch time) and
# client.py (live grants via COMBINED_GRANTS). Keep in sync.
COMBINED_COMPONENTS: Dict[str, List[int]] = {
    "Lantern & Magical Flame": [0x0F, 0x10],
    "Gears":                   [0x12, 0x13],
    "Blue Book & Magic Wand":  [0x17, 0x1C],
    "Trident & Yellow Book":   [0x1A, 0x19],
    "Skull Ring":              [0x1D, 0x1E],
    "Tablets":                 [0x1F, 0x20],
    "Scroll":                  [0x22, 0x23],
    "Tusk Set":                [0x24, 0x25, 0x26],
    "Storm Pouch":             [0x49, 0x47],
    "Chemicals":               [0x27, 0x28],
    "Glass Eyes":              [0x43, 0x42],
    "Golden Eyes":             [0x41, 0x40],
    "Sun Medallion":           [0x45, 0x46],
    "Key Cards":               [0x33, 0x34],
}

# Individual items absorbed by overworld combines (8 combined items replace 17 individuals).
INDIVIDUAL_OVERWORLD_NAMES: Set[str] = {
    "Lantern", "Magical Flame",
    "Gear 1", "Gear 2",
    "Blue Book", "Magic Wand",
    "Yellow Book", "Trident",
    "Skull Ring Blue", "Skull Ring Red",
    "Blue Tablet", "Green Tablet",
    "Top Half of Scroll", "Bottom Half of Scroll",
    "Tusk Blue", "Tusk Red", "Green Flower",
}

# Individual items absorbed by in-level combines (6 combined items replace 12 individuals).
INDIVIDUAL_IN_LEVEL_NAMES: Set[str] = {
    "Pouch", "Eye of the Storm",
    "Blue Chemical", "Red Chemical",
    "Left Glass Eye", "Right Glass Eye",
    "Golden Left Eye", "Golden Right Eye",
    "Sun Medallion Top", "Sun Medallion Bottom",
    "Key Card Red", "Key Card Blue",
}

# Union for backwards-compat with existing code that checks "is this replaced?"
INDIVIDUAL_MULTI_ITEM_NAMES: Set[str] = INDIVIDUAL_OVERWORLD_NAMES | INDIVIDUAL_IN_LEVEL_NAMES

# ---------------------------------------------------------------------------
# Regular (non-progressive) items — one AP item per treasure ID
# ---------------------------------------------------------------------------

_REGULAR: List[tuple] = [
    # music boxes (goal)
    (0x01, ItemClassification.progression, "Yellow Music Box"),
    (0x02, ItemClassification.progression, "Blue Music Box"),
    (0x03, ItemClassification.progression, "Green Music Box"),
    (0x04, ItemClassification.progression, "Red Music Box"),
    (0x05, ItemClassification.progression, "Gold Music Box"),

    # standalone abilities
    (0x08, ItemClassification.progression, "High Jump Boots"),
    (0x0a, ItemClassification.progression, "Garlic"),
    (0x0e, ItemClassification.progression, "Spiked Helmet"),

    # overworld event items
    (0x0f, ItemClassification.progression, "Lantern"),
    (0x10, ItemClassification.progression, "Magical Flame"),
    (0x11, ItemClassification.progression, "Torch"),
    (0x12, ItemClassification.progression, "Gear 1"),
    (0x13, ItemClassification.progression, "Gear 2"),
    (0x14, ItemClassification.progression, "Warp Compact"),
    (0x15, ItemClassification.progression, "Jar"),
    (0x16, ItemClassification.progression, "Treasure Map"),
    (0x17, ItemClassification.progression, "Blue Book"),
    (0x18, ItemClassification.progression, "Sky Key"),
    (0x19, ItemClassification.progression, "Yellow Book"),
    (0x1a, ItemClassification.progression, "Trident"),
    (0x1b, ItemClassification.progression, "Axe"),
    (0x1c, ItemClassification.progression, "Magic Wand"),
    (0x1d, ItemClassification.progression, "Skull Ring Blue"),
    (0x1e, ItemClassification.progression, "Skull Ring Red"),
    (0x1f, ItemClassification.progression, "Blue Tablet"),
    (0x20, ItemClassification.progression, "Green Tablet"),
    (0x21, ItemClassification.progression, "Ornamental Fan"),
    (0x22, ItemClassification.progression, "Top Half of Scroll"),
    (0x23, ItemClassification.progression, "Bottom Half of Scroll"),
    (0x24, ItemClassification.progression, "Tusk Blue"),
    (0x25, ItemClassification.progression, "Tusk Red"),
    (0x26, ItemClassification.progression, "Green Flower"),

    # items that open / change levels or level variants
    (0x27, ItemClassification.progression, "Blue Chemical"),
    (0x28, ItemClassification.progression, "Red Chemical"),
    (0x29, ItemClassification.progression, "Air Pump"),
    (0x2a, ItemClassification.progression, "Sapling of Growth"),
    (0x2b, ItemClassification.progression, "Night Vision Scope"),
    (0x2c, ItemClassification.progression, "Electric Fan Propeller"),
    (0x2d, ItemClassification.progression, "Rust Spray"),
    (0x2e, ItemClassification.progression, "Statue"),
    (0x2f, ItemClassification.progression, "Explosive Plunger Box"),
    (0x30, ItemClassification.progression, "Scissors"),
    (0x31, ItemClassification.progression, "Castle Brick"),
    (0x32, ItemClassification.progression, "Warp Removal Apparatus"),
    (0x33, ItemClassification.progression, "Key Card Red"),
    (0x34, ItemClassification.progression, "Key Card Blue"),
    (0x35, ItemClassification.progression, "Jackhammer"),
    (0x36, ItemClassification.progression, "Pick Axe"),
    (0x37, ItemClassification.filler,      "Rocket"),
    (0x38, ItemClassification.filler,      "Pocket Pet"),
    (0x39, ItemClassification.progression, "Mystery Handle"),
    (0x3a, ItemClassification.progression, "Demon's Blood"),
    (0x3b, ItemClassification.progression, "Gold Magic"),
    (0x3c, ItemClassification.filler,      "Fighter Mannequin"),
    (0x3d, ItemClassification.progression, "Truck Wheel"),
    (0x3e, ItemClassification.progression, "Flute"),
    (0x3f, ItemClassification.progression, "Foot of Stone"),
    (0x40, ItemClassification.progression, "Golden Right Eye"),
    (0x41, ItemClassification.progression, "Golden Left Eye"),
    (0x42, ItemClassification.progression, "Right Glass Eye"),
    (0x43, ItemClassification.progression, "Left Glass Eye"),
    (0x44, ItemClassification.progression, "Scepter"),
    (0x45, ItemClassification.progression, "Sun Medallion Top"),
    (0x46, ItemClassification.progression, "Sun Medallion Bottom"),
    (0x47, ItemClassification.progression, "Eye of the Storm"),
    (0x48, ItemClassification.progression, "Magic Seeds"),
    (0x49, ItemClassification.progression, "Pouch"),
    (0x4a, ItemClassification.progression, "Full Moon Gong"),
    (0x4b, ItemClassification.filler,      "Telephone"),
    (0x4c, ItemClassification.filler,      "Crown"),
    (0x4d, ItemClassification.useful,      "Day or Night Spell"),
    # Crest slots repurposed as coin bundles. Each of the 4 ex-crest
    # treasure IDs grants a fixed coin amount when collected — the
    # sprite is the vanilla regular coin, tinted per denomination via
    # TreasureOBPals ($51 yellow, $52 red, $53 green, $54 silver/grey).
    (0x51, ItemClassification.filler,      "1 Coin"),
    (0x52, ItemClassification.filler,      "10 Coins"),
    (0x53, ItemClassification.filler,      "25 Coins"),
    (0x54, ItemClassification.filler,      "50 Coins"),
    (0x55, ItemClassification.filler,      "Earthen Figure"),
    (0x56, ItemClassification.filler,      "Saber"),
    (0x57, ItemClassification.filler,      "Goblet"),
    (0x58, ItemClassification.filler,      "Teapot"),
    (0x59, ItemClassification.useful,      "Magnifying Glass"),
    (0x5a, ItemClassification.filler,      "UFO"),
    (0x5b, ItemClassification.filler,      "Minicar"),
    (0x5c, ItemClassification.filler,      "Locomotive"),
    (0x5d, ItemClassification.progression, "Fire Drencher"),

    # crayons
    (0x5e, ItemClassification.filler,      "Red Crayon"),
    (0x5f, ItemClassification.filler,      "Brown Crayon"),
    (0x60, ItemClassification.filler,      "Yellow Crayon"),
    (0x61, ItemClassification.filler,      "Green Crayon"),
    (0x62, ItemClassification.filler,      "Cyan Crayon"),
    (0x63, ItemClassification.filler,      "Blue Crayon"),
    (0x64, ItemClassification.filler,      "Pink Crayon"),
]

# ---------------------------------------------------------------------------
# Trap items — ap_id = BASE_ITEM_ID + 400 + trap_id
# tier_ids[0] is the ROM-side TRAP_* constant written to wPendingTrap.
# ---------------------------------------------------------------------------

TRAP_BASE_ITEM_ID = BASE_ITEM_ID + 400  # 7_770_400

TRAP_ITEMS: Dict[str, WL3ItemData] = {
    "Fire Trap": WL3ItemData(
        ap_id=TRAP_BASE_ITEM_ID + 0x01,
        classification=ItemClassification.trap,
        tier_ids=[0x01],  # TRAP_FIRE
    ),
    "Yarn Trap": WL3ItemData(
        ap_id=TRAP_BASE_ITEM_ID + 0x02,
        classification=ItemClassification.trap,
        tier_ids=[0x02],  # TRAP_YARN — Ball-O-String Wario
    ),
    "Bouncy Trap": WL3ItemData(
        ap_id=TRAP_BASE_ITEM_ID + 0x03,
        classification=ItemClassification.trap,
        tier_ids=[0x03],  # TRAP_BOUNCY
    ),
    "Electric Trap": WL3ItemData(
        ap_id=TRAP_BASE_ITEM_ID + 0x04,
        classification=ItemClassification.trap,
        tier_ids=[0x04],  # TRAP_ELECTRIC
    ),
    "Ice Skate Trap": WL3ItemData(
        ap_id=TRAP_BASE_ITEM_ID + 0x05,
        classification=ItemClassification.trap,
        tier_ids=[0x05],  # TRAP_ICE_SKATE
    ),
    "Darkness Trap": WL3ItemData(
        ap_id=TRAP_BASE_ITEM_ID + 0x0F,
        classification=ItemClassification.trap,
        tier_ids=[0x0F],  # TRAP_DARKNESS — 5-second screen blackout
    ),
    "PERFECT Trap": WL3ItemData(
        ap_id=TRAP_BASE_ITEM_ID + 0x10,
        classification=ItemClassification.trap,
        tier_ids=[0x10],  # TRAP_PERFECT — forced PERFECT screen + boot to overworld
    ),
}

# Shop-slot trap disguise labels — when a same-player trap ends up in a
# shop slot, the shop UI would otherwise print the raw item name (e.g.
# "FIRE TRAP") and telegraph the trap. Instead, rom.py picks ONE entry
# from this SHARED pool (via world.random, deterministic per seed) —
# no per-trap-type mapping, so any trap can wear any disguise.
#
# NOTE: this only rewrites the IN-GAME shop label + sprite. Other players
# scouting the location and this player's tracker/hints still see the
# real name ("Fire Trap" etc.) so multiworld routing and progression
# classification stay intact. Matches the OoT ice-trap pattern: deceive
# at the render layer, keep AP metadata honest.
#
# Format: (label, sprite_treasure_id) tuples.
#   - label: ≤10 chars, uppercase A-Z + digits + spaces (msg-font safe)
#   - sprite_treasure_id: real WL3 treasure ID (0x01-0x64) whose sprite
#     the shop should render alongside the label. Match the label's
#     implied item so the visual + text look consistent (e.g. "GARE 1"
#     ships with the Gear 1 sprite = 0x12).
TRAP_SHOP_DISGUISE_POOL: List[tuple] = [
    # Music boxes (non-real colors) → music box sprites
    ("PURP M BOX", 0x01), ("CYAN M BOX", 0x02), ("PNK M. BOX", 0x03),
    ("WHT M. BOX", 0x04), ("BLK M. BOX", 0x05), ("GREY M BOX", 0x01),
    ("BRN M. BOX", 0x02), ("TEAL M BOX", 0x03),
    # Abilities
    ("BOTS", 0x08), ("SHOES", 0x08), ("LACES", 0x08),
    ("GARLICK", 0x0a), ("GARLIK", 0x0a), ("ONION", 0x0a),
    ("SUN HAT", 0x0e), ("BOWLER", 0x0e),
    # Overworld unlock items
    ("SHINE", 0x0f), ("LAMP", 0x0f), ("BULB", 0x0f),
    ("HOT THING", 0x10), ("CAMPFIRE", 0x10),
    ("BIG FLAME", 0x11), ("FLASHLIGHT", 0x11),
    ("GARE 1", 0x12), ("GEER 1", 0x12), ("GARE 2", 0x13), ("GEER 2", 0x13),
    ("WARPY", 0x14), ("JOR", 0x15), ("COMPASS", 0x16),
    ("GREY BOOK", 0x17), ("EARTH KEY", 0x18), ("NOT A BOOK", 0x19),
    ("FORK", 0x1a), ("AEX", 0x1b), ("STICK", 0x1c),
    ("THE RING", 0x1d), ("NOT A RING", 0x1e),
    ("A. TEBLET", 0x1f), ("Y. TEBLET", 0x20),
    ("FAAAAAN", 0x21),
    ("TOP SKRILL", 0x22), ("BOT SKRILL", 0x23),
    ("TUSK GRY", 0x24), ("TUSK GRN", 0x25),
    ("FLOWEY", 0x26),
    # Level / variant items
    ("GRY CHEMKL", 0x27), ("GRN CHEMKL", 0x28),
    ("WOOOOSH", 0x29), ("EAT SAP", 0x2a),
    ("3D GLASSES", 0x2b),
    ("WOOSH", 0x2c), ("WD 40", 0x2d),
    ("MICHAEL", 0x2e), ("BANG", 0x2f),
    ("SKISSORS", 0x30), ("BRINK", 0x31),
    ("WARP B GON", 0x32),
    ("R CARDKEY", 0x33), ("B CARDKEY", 0x34),
    ("JACKWRENCH", 0x35), ("PICK A AXE", 0x36),
    ("SPACESHIP", 0x37), ("NOTPIKACHU", 0x38),
    ("HANDEL", 0x39), ("BMON BLOOD", 0x3a),
    ("SAPMAGIC", 0x3b), ("MANNEGWEN", 0x3c),
    ("WEEL", 0x3d), ("TRUMPET", 0x3e),
    ("ROCK FOOT", 0x3f),
    ("GLD I", 0x40), ("GLD AYE", 0x41), ("GLES AYE", 0x43), ("GLES I", 0x42),
    ("SUSCEPTER", 0x44),
    ("BRIGHT TOP", 0x45), ("BRIGHT BOT", 0x46),
    ("THUNDER", 0x47), ("BEANSTALK", 0x48),
    ("PURSE", 0x49), ("CYMBAL", 0x4a),
    ("CELL PHONE", 0x4b),
    ("HAT 2", 0x4c), ("DAY THING", 0x4d),
    # Coin bundles (COIN(S) → EUROS/DOLLARS/BUCKS/MONEY) — coin sprites
    ("1 EURO", 0x51), ("1 DOLLAR", 0x51), ("1 BUCK", 0x51), ("1 MONEY", 0x51),
    ("10 EUROS", 0x52), ("10 DOLLARS", 0x52), ("10 BUCKS", 0x52), ("10 MONEY", 0x52),
    ("25 EUROS", 0x53), ("25 DOLLARS", 0x53), ("25 BUCKS", 0x53), ("25 MONEY", 0x53),
    ("50 EUROS", 0x54), ("50 DOLLARS", 0x54), ("50 BUCKS", 0x54), ("50 MONEY", 0x54),
    # Junk collectibles
    ("DOLL", 0x55), ("SWORD", 0x56), ("GOLBET", 0x57), ("COFFEE", 0x58),
    ("GLESS", 0x59), ("BIGCAR", 0x5b), ("TRAIN", 0x5c), ("WATER", 0x5d),
    # Crayons (CRAYON → CROWN/CREYON/CRAN)
    ("RED CROWN", 0x5e), ("RED CREYON", 0x5e), ("RED CRAN", 0x5e),
    ("BRN CROWN", 0x5f), ("BRN CREYON", 0x5f), ("BRN CRAN", 0x5f),
    ("YEL CROWN", 0x60), ("YEL CREYON", 0x60), ("YEL CRAN", 0x60),
    ("GRN CROWN", 0x61), ("GRN CREYON", 0x61), ("GRN CRAN", 0x61),
    ("CYN CROWN", 0x62), ("CYN CREYON", 0x62), ("CYN CRAN", 0x62),
    ("BLU CROWN", 0x63), ("BLU CREYON", 0x63), ("BLU CRAN", 0x63),
    ("PNK CROWN", 0x64), ("PNK CREYON", 0x64), ("PNK CRAN", 0x64),
    # Progressives — use tier 1 sprite (Overalls / Grab Glove / Swim Flippers)
    ("OVERALS", 0x0d), ("OVER ALL", 0x0d),
    ("STRENGTH", 0x0b), ("GREB", 0x0b), ("GLOVE", 0x0b),
    ("SWIM", 0x07),
    # Keys (color → YEL/PNK/CYAN/BRN, across levels) — DUMMY sprite (portrait)
    ("N1 YEL", 0x65), ("N2 PNK", 0x65), ("N3 CYAN", 0x65), ("N4 BRN", 0x65),
    ("N5 YEL", 0x65), ("N6 PNK", 0x65),
    ("W1 CYAN", 0x65), ("W2 BRN", 0x65), ("W3 YEL", 0x65), ("W4 PNK", 0x65),
    ("W5 CYAN", 0x65), ("W6 BRN", 0x65),
    ("S1 YEL", 0x65), ("S2 PNK", 0x65), ("S3 CYAN", 0x65), ("S4 BRN", 0x65),
    ("S5 YEL", 0x65), ("S6 PNK", 0x65),
    ("E1 CYAN", 0x65), ("E2 BRN", 0x65), ("E3 YEL", 0x65), ("E4 PNK", 0x65),
    ("E5 CYAN", 0x65), ("E6 BRN", 0x65), ("E7 YEL", 0x65),
    # Combined items — use first-component sprite
    ("BIG FIRE", 0x0f), ("GARES", 0x12), ("DEF A BOOK", 0x17),
    ("SKOOL RNG", 0x1d), ("TEBLETS", 0x1f), ("SKROLL", 0x22), ("TASK SAT", 0x24),
    ("STRM PURSE", 0x49), ("CHEMKALS", 0x27),
    ("GLESS AYES", 0x43), ("GLDN AYES", 0x41),
    ("WEDALLION", 0x45), ("CARD KEYS", 0x33),
]

# Set of all trap AP IDs — used by _build_chest_assignments to force a
# red-gem visual instead of grabbing tier_ids[0] (which is a TRAP_* constant,
# not a real treasure ID).
TRAP_AP_IDS_SET: set = {item.ap_id for item in TRAP_ITEMS.values()}

# Map AP item ID → ROM TRAP_* constant (1-5). Used by client.py for
# AP-delivered traps and by _build_trap_chest_table for offline trap dispatch
# via TrapChestTable in ROM.
TRAP_AP_IDS: Dict[int, int] = {item.ap_id: item.tier_ids[0] for item in TRAP_ITEMS.values()}

# Treasure IDs the chest/key tables can use as VISUAL disguises for trap
# slots. The actual trap is dispatched by TrapChestTable / TrapKeyTable in
# ROM (which short-circuits before grant), so the player can't tell from
# the chest popup whether it's a real treasure or a trap. Avoid:
#   - $4E-$54 gems/crests (those are the AP logos, defeats the disguise)
#   - $65 dummy (used for key portraits in Full keysanity)
#   - $66 keyring sprite (visually distinct)
#   - $67-$71 Form sprites (visually distinct)
TRAP_DISGUISE_POOL: List[int] = (
    list(range(0x01, 0x4E))  # all "normal" treasures up to the gem gap
    + list(range(0x55, 0x65))  # past the gems, up through the crayons
)

# ---------------------------------------------------------------------------
# Transform Unlock items — player-activated abilities via Select+button combos.
# Each unlock sets one bit in wTransformUnlocks or wTransformUnlocks2.
# tier_ids[0] = byte index (0=wTransformUnlocks, 1=wTransformUnlocks2)
# tier_ids[1] = bit index (0-7)
# All are progression items — will be placed in logic by rules.py.
# ---------------------------------------------------------------------------

TRANSFORM_UNLOCK_BASE_ITEM_ID = BASE_ITEM_ID + 500  # 7_770_500

TRANSFORM_UNLOCK_ITEMS: Dict[str, WL3ItemData] = {
    "Zombie Form":          WL3ItemData(ap_id=TRANSFORM_UNLOCK_BASE_ITEM_ID + 0,  classification=ItemClassification.progression, tier_ids=[0, 0]),
    "Progressive Vampire":  WL3ItemData(ap_id=TRANSFORM_UNLOCK_BASE_ITEM_ID + 1,  classification=ItemClassification.progression, tier_ids=[0, 1, 0, 6]),  # tier 1=Vampire, tier 2=Bat (client-ordered)
    "Puffy Form":           WL3ItemData(ap_id=TRANSFORM_UNLOCK_BASE_ITEM_ID + 2,  classification=ItemClassification.progression, tier_ids=[0, 2]),
    "Flat Form":            WL3ItemData(ap_id=TRANSFORM_UNLOCK_BASE_ITEM_ID + 3,  classification=ItemClassification.progression, tier_ids=[0, 3]),
    "Invisible Form":       WL3ItemData(ap_id=TRANSFORM_UNLOCK_BASE_ITEM_ID + 4,  classification=ItemClassification.progression, tier_ids=[0, 4]),
    "Fat Form":             WL3ItemData(ap_id=TRANSFORM_UNLOCK_BASE_ITEM_ID + 5,  classification=ItemClassification.progression, tier_ids=[0, 5]),
    "Ice Skatin' Form":     WL3ItemData(ap_id=TRANSFORM_UNLOCK_BASE_ITEM_ID + 7,  classification=ItemClassification.progression, tier_ids=[0, 7]),
    "Bouncy Form":          WL3ItemData(ap_id=TRANSFORM_UNLOCK_BASE_ITEM_ID + 8,  classification=ItemClassification.progression, tier_ids=[1, 0]),
    "Yarn Form":            WL3ItemData(ap_id=TRANSFORM_UNLOCK_BASE_ITEM_ID + 9,  classification=ItemClassification.progression, tier_ids=[1, 2]),
    "Snowman Form":         WL3ItemData(ap_id=TRANSFORM_UNLOCK_BASE_ITEM_ID + 10, classification=ItemClassification.progression, tier_ids=[1, 3]),
    "Fire Form":            WL3ItemData(ap_id=TRANSFORM_UNLOCK_BASE_ITEM_ID + 11, classification=ItemClassification.progression, tier_ids=[1, 4]),
    "Roll Form":            WL3ItemData(ap_id=TRANSFORM_UNLOCK_BASE_ITEM_ID + 12, classification=ItemClassification.progression, tier_ids=[1, 5, 1, 6]),  # tier 1=roll, tier 2=keep rolling through the air (TRANSFORM_AIR_ROLL_F)
}

# Progressive Vampire: 2 copies in the pool (tier 1 = Vampire, tier 2 = Bat).
TRANSFORM_UNLOCK_PROGRESSIVE_COUNTS: Dict[str, int] = {
    "Progressive Vampire": 2,
}

# Extra copies added by Transformation Shuffle = "Transformations + QoL
# Forms": upgrades the original game doesn't have, never needed in logic.
# A further copy of a form gives its next tier (the next pair of tier_ids).
#   Roll Form: 2nd copy = keep rolling through the air while the roll
#   buttons are held (TRANSFORM_AIR_ROLL_F; TriggerRoll in the ROM).
# To add another: give the form a further tier_ids pair, handle the copy in
# the client (as ROLL_FORM_AP_ID) and in the ROM's GrantFormUnlock, and list
# it here.
QOL_FORM_EXTRA_COPIES: Dict[str, int] = {
    "Roll Form": 1,
}

# Shop-sprite mapping for transform-unlock items. TRANSFORM_UNLOCK_ITEMS
# tier_ids are (bank, bit) pairs into wTransformUnlocks — NOT real
# treasure IDs — so rom.py can't derive a sprite from tier_ids[0]. This
# dict maps each transform name to the corresponding TREASURE_*_FORM ID
# ($67-$72) so the shop can render the actual form icon instead of the
# 0x65 DUMMY (key portrait) fallback. Icons live in TreasureGfx at
# id * 64 and get populated at generation time from the user's vanilla
# ROM (see bank26.asm's placeholder ds 64, $ff blocks).
TRANSFORM_UNLOCK_TREASURE_ID: Dict[str, int] = {
    "Zombie Form":         0x67,  # TREASURE_ZOMBIE_FORM
    "Progressive Vampire": 0x69,  # TREASURE_BAT_FORM (tier 2; no vanilla vampire tile)
    "Puffy Form":          0x71,  # TREASURE_PUFFY_FORM
    "Flat Form":           0x70,  # TREASURE_FLAT_FORM
    "Invisible Form":      0x6a,  # TREASURE_INVISIBLE_FORM
    "Fat Form":            0x6b,  # TREASURE_FAT_FORM
    "Ice Skatin' Form":    0x6f,  # TREASURE_ICE_SKATIN_FORM
    "Bouncy Form":         0x6d,  # TREASURE_BOUNCY_FORM
    "Yarn Form":           0x6e,  # TREASURE_YARN_FORM
    "Snowman Form":        0x6c,  # TREASURE_SNOWMAN_FORM
    "Fire Form":           0x68,  # TREASURE_FIRE_FORM
    "Roll Form":           0x72,  # TREASURE_ROLL_FORM
}

# Keyring items also aren't in ITEM_TABLE and don't have a natural treasure ID.
# TREASURE_KEYRING = $66 renders the keyring bundle sprite.
KEYRING_TREASURE_ID = 0x66

# ---------------------------------------------------------------------------
# Room-key items — proof of concept. Each key permanently unlocks one
# specific door elsewhere in the world (a shortcut/alternate path), checked
# ROM-side by block position (see BlockFunc_Door, block_functions.asm, and
# wRoomDoorFlags, wram.asm). tier_ids[0] is the ROOM_DOOR_KEY_* treasure id
# GrantTreasureByID special-cases to set the matching wRoomDoorFlags bit
# instead of a normal grant. No TreasureGfx entry exists for this id yet —
# a chest/shop/popup that tries to render its portrait will show wrong art
# until a real icon is wired up; GrantTreasureByID's own dispatch is
# bounds-safe for ids past NUM_TREASURES ($65), so this doesn't crash.
# ---------------------------------------------------------------------------
ROOM_KEY_BASE_ITEM_ID = BASE_ITEM_ID + 600  # 7_770_600

ROOM_KEY_ITEMS: Dict[str, WL3ItemData] = {
    # Named "<level> - Door <letter> Key"; letters follow wl3_door_map.csv.
    "N1 - Door A Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 0,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N2 - Door C Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 1,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N1 - Door D Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 2,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N1 - Door B Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 3,
        classification=ItemClassification.progression,  # second way to the red key area (DOOR_ALT_RULES)
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N2 - Door A Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 4,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N2 - Door B Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 5,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N2 - Door E Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 6,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N2 - Door F Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 7,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N2 - Door D Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 8,
        classification=ItemClassification.progression,  # big room is also reachable via I
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N3 - Door A Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 9,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N3 - Door B Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 10,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N4 - Door F Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 11,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N4 - Door G Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 12,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N4 - Door A Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 13,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N4 - Door B Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 14,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N4 - Door C Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 15,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N4 - Door D Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 16,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N4 - Door E Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 17,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N5 - Door A Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 18,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N5 - Door B Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 19,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N5 - Door C Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 20,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N5 - Door H Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 21,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N5 - Door F Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 22,
        classification=ItemClassification.progression,  # only leads back up: gates nothing
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N5 - Door I Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 23,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N5 - Door D Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 24,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N5 - Door E Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 25,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N6 - Door B Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 26,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N6 - Door C Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 27,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N6 - Door A Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 28,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "N6 - Door D Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 29,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W1 - Door C Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 30,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W1 - Door D Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 31,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W1 - Door B Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 32,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W1 - Door A Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 33,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W1 - Door I Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 34,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W1 - Door F Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 35,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W1 - Door E Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 36,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W1 - Door H Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 37,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W1 - Door G Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 38,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W2 - Door E Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 39,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W2 - Door A Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 40,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W2 - Door C Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 41,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W2 - Door D Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 42,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W2 - Door G Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 43,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W2 - Door B Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 44,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W3 - Door C Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 45,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W3 - Door A Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 46,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W3 - Door E Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 47,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W4 - Door A Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 48,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W4 - Door B Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 49,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W4 - Door D Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 50,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W4 - Door G Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 51,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W4 - Door C Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 52,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W4 - Door J Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 53,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W4 - Door K Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 54,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W4 - Door L Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 55,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W4 - Door H Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 56,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W4 - Door I Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 57,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W5 - Door B Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 58,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W5 - Door A Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 59,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W5 - Door G Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 60,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W5 - Door F Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 61,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W5 - Door E Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 62,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W5 - Door D Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 63,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W5 - Door C Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 64,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W6 - Door B Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 65,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W6 - Door A Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 66,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "W6 - Door C Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 67,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "S1 - Door A Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 68,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "S1 - Door B Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 69,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "S1 - Door C Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 70,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "S1 - Door D Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 71,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "S1 - Door E Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 72,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "S1 - Door G Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 73,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "S1 - Door F Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 74,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "S1 - Door I Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 75,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "S1 - Door H Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 76,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "S2 - Door E Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 77,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "S2 - Door C Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 78,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "S2 - Door D Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 79,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "S2 - Door B Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 80,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "S2 - Door A Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 81,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "S3 - Door B Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 82,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "S5 - Door A Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 83,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "S5 - Door C Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 84,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "S5 - Door D Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 85,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "S5 - Door B Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 86,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "S6 - Door A Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 87,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "S6 - Door B Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 88,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "S6 - Door F Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 89,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "S6 - Door D Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 90,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "S6 - Door C Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 91,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "E1 - Door A Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 92,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "E1 - Door D Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 94,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "E1 - Door B Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 95,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "E2 - Door A Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 96,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "E2 - Door C Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 97,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "E2 - Door B Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 98,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "E2 - Door D Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 99,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "E2 - Door E Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 100,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "E3 - Door A Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 101,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "E3 - Door B Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 102,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "E3 - Door C Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 103,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "E3 - Door D Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 104,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "E3 - Door G Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 105,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "E3 - Door F Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 106,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "E3 - Door E Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 107,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "E4 - Door D Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 108,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "E4 - Door C Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 109,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "E4 - Door A Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 110,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "E4 - Door B Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 111,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "E6 - Door A Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 112,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "E6 - Door C Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 113,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "E6 - Door B Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 114,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "E7 - Door C Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 115,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "E7 - Door A Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 116,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    "E7 - Door B Key": WL3ItemData(
        ap_id=ROOM_KEY_BASE_ITEM_ID + 117,
        classification=ItemClassification.progression,
        tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    ),
    # E5 doors off for now (2026-11-18): too many doors and locks for the logic
    # "E5 - Door A Key": WL3ItemData(
    #     ap_id=ROOM_KEY_BASE_ITEM_ID + 118,
    #     classification=ItemClassification.progression,
    #     tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    # ),
    # "E5 - Door O Key": WL3ItemData(
    #     ap_id=ROOM_KEY_BASE_ITEM_ID + 119,
    #     classification=ItemClassification.progression,
    #     tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    # ),
    # "E5 - Door D Key": WL3ItemData(
    #     ap_id=ROOM_KEY_BASE_ITEM_ID + 120,
    #     classification=ItemClassification.progression,
    #     tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    # ),
    # "E5 - Door N Key": WL3ItemData(
    #     ap_id=ROOM_KEY_BASE_ITEM_ID + 121,
    #     classification=ItemClassification.useful,  # back into the hub: gates nothing
    #     tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    # ),
    # "E5 - Door C Key": WL3ItemData(
    #     ap_id=ROOM_KEY_BASE_ITEM_ID + 122,
    #     classification=ItemClassification.progression,
    #     tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    # ),
    # "E5 - Door F Key": WL3ItemData(
    #     ap_id=ROOM_KEY_BASE_ITEM_ID + 123,
    #     classification=ItemClassification.useful,  # back into the hub: gates nothing
    #     tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    # ),
    # "E5 - Door B Key": WL3ItemData(
    #     ap_id=ROOM_KEY_BASE_ITEM_ID + 124,
    #     classification=ItemClassification.progression,
    #     tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    # ),
    # "E5 - Door K Key": WL3ItemData(
    #     ap_id=ROOM_KEY_BASE_ITEM_ID + 125,
    #     classification=ItemClassification.progression,
    #     tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    # ),
    # "E5 - Door L Key": WL3ItemData(
    #     ap_id=ROOM_KEY_BASE_ITEM_ID + 126,
    #     classification=ItemClassification.progression,
    #     tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    # ),
    # "E5 - Door M Key": WL3ItemData(
    #     ap_id=ROOM_KEY_BASE_ITEM_ID + 127,
    #     classification=ItemClassification.progression,
    #     tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    # ),
    # "E5 - Door J Key": WL3ItemData(
    #     ap_id=ROOM_KEY_BASE_ITEM_ID + 128,
    #     classification=ItemClassification.progression,
    #     tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    # ),
    # "E5 - Door I Key": WL3ItemData(
    #     ap_id=ROOM_KEY_BASE_ITEM_ID + 129,
    #     classification=ItemClassification.progression,
    #     tier_ids=[0x74],  # door key icon (TreasureDoorKeyGfx); the Trap*Table code grants the key
    # ),
}

# Door keys are granted offline through the same Trap*Table side tables as
# traps: the main item table shows the tier_ids[0] Red Gem placeholder (a
# no-op grant) and the side table holds DOOR_KEY_CODE_BASE + door index,
# which the ROM hands to GrantDoorKeyCode. ap_id offset from
# ROOM_KEY_BASE_ITEM_ID must equal the ROM's DOOR_* index
# (treasure_constants.asm); the AP client uses the same mapping.
DOOR_KEY_CODE_BASE = 0x20  # DOOR_KEY_CODE_BASE, treasure_constants.asm
MAX_LOCKED_DOORS = 136     # MAX_LOCKED_DOORS, treasure_constants.asm (SignItems size)

# The HUD items (HUD option on Shuffled): one Compass a level, which makes
# that level's check counter show. Granted like a door key: the main item
# table shows COMPASS_TREASURE_ID (the compass icon, a no-op grant) and the
# side table holds COMPASS_CODE_BASE + level (owlevel - 1), which the ROM
# hands to GrantSideItemCode (its bit in wHudItemFlags). The AP client sets
# the same bit for a Compass found elsewhere.
COMPASS_BASE_ITEM_ID = BASE_ITEM_ID + 900  # 7_770_900 + (owlevel - 1)
COMPASS_CODE_BASE = DOOR_KEY_CODE_BASE + MAX_LOCKED_DOORS  # COMPASS_CODE_BASE, treasure_constants.asm
COMPASS_TREASURE_ID = 0x76                 # TREASURE_COMPASS_ICON (TreasureCompassGfx)


def _build_compass_items() -> Dict[str, WL3ItemData]:
    from .locations import LEVEL_LIST
    out, count = {}, {}
    for owlevel, _name, region in sorted(LEVEL_LIST):
        count[region] = count.get(region, 0) + 1
        out["%s%d - Compass" % (region[0], count[region])] = WL3ItemData(
            ap_id=COMPASS_BASE_ITEM_ID + owlevel - 1,
            classification=ItemClassification.useful,
            tier_ids=[COMPASS_TREASURE_ID],
        )
    return out


COMPASS_ITEMS: Dict[str, WL3ItemData] = _build_compass_items()
# the items a side table's code grants and the main table only shows
SIDE_GRANTED_ITEMS: Dict[str, WL3ItemData] = {**ROOM_KEY_ITEMS, **COMPASS_ITEMS}

# AP item id → Trap*Table side-table code (TRAP_*, door key or compass).
SIDE_TABLE_CODES: Dict[int, int] = {
    **TRAP_AP_IDS,
    **{item.ap_id: DOOR_KEY_CODE_BASE + (item.ap_id - ROOM_KEY_BASE_ITEM_ID)
       for item in ROOM_KEY_ITEMS.values()},
    **{item.ap_id: COMPASS_CODE_BASE + (item.ap_id - COMPASS_BASE_ITEM_ID)
       for item in COMPASS_ITEMS.values()},
}

# Treasures removed from the pool when Transformation Shuffle is ON.
# Each is "replaced" by the corresponding Form item in the pool.
TRANSFORM_SACRIFICED_TREASURES: Set[str] = {
    "Rocket",              # → Fire Form
    "Pocket Pet",          # → Fat Form
    "Fighter Mannequin",   # → Flat Form
    "Telephone",           # → Invisible Form
    "Crown",               # → Vampire Form
    "Earthen Figure",      # → Snowman Form
    "Saber",               # → Zombie Form
    "Goblet",              # → Bouncy Form
    "Teapot",              # → Yarn Form
    "UFO",                 # → Bat Form
    "Minicar",             # → Ice Skatin' Form
    "Locomotive",          # → Puffy Form
}

# Form name → in-chest display treasure ID (the sacrificed treasure's visual).
# Used by _build_chest_assignments so each Form has a unique icon.
# Progressive Vampire has 2 copies: both display as Crown (the sacrificed
# treasure for Vampire); UFO is sacrificed for the 2nd copy's pool slot.
FORM_DISPLAY_TREASURE: Dict[str, int] = {
    "Fire Form":           0x68,  # generated from user's rom
    "Fat Form":            0x6b,  # generated from user's rom
    "Flat Form":           0x70,  # generated from user's rom
    "Invisible Form":      0x6a,  # generated from user's rom
    "Progressive Vampire": 0x69,  # generated from user's rom (bat)
    "Snowman Form":        0x6c,  # generated from user's rom
    "Zombie Form":          0x67,  # generated from user's rom
    "Bat Form":            0x69,  # generated from user's rom
    "Bouncy Form":         0x6d,  # generated from user's rom
    "Yarn Form":           0x6e,  # generated from user's rom
    "Ice Skatin' Form":    0x6f,  # generated from user's rom
    "Puffy Form":          0x71,  # generated from user's rom
    "Roll Form":           0x72,  # dedicated TreasureRollFormGfx (extracted from slide sheet, mirrored)
}

TREASURE_TABLE: Dict[str, WL3ItemData] = {
    name: WL3ItemData(
        ap_id=BASE_ITEM_ID + tid,
        classification=cls,
        tier_ids=[tid],
    )
    for tid, cls, name in _REGULAR
}

# Sanity check: progressive treasure IDs must not appear in TREASURE_TABLE
_used = {item.tier_ids[0] for item in TREASURE_TABLE.values()}
assert not (_used & _PROGRESSIVE_TREASURE_IDS), "Progressive treasure IDs must not overlap regular table"

# Combined lookup: name → data (regular + progressive + combined + traps + transform unlocks)
ITEM_TABLE: Dict[str, WL3ItemData] = {**TREASURE_TABLE, **PROGRESSIVE_ITEMS, **COMBINED_ITEMS, **TRAP_ITEMS, **TRANSFORM_UNLOCK_ITEMS, **ROOM_KEY_ITEMS, **COMPASS_ITEMS}

# Reverse lookup by AP ID
ID_TO_ITEM: Dict[int, WL3ItemData] = {item.ap_id: item for item in ITEM_TABLE.values()}

# How many copies of each progressive item go in the pool
PROGRESSIVE_COUNTS: Dict[str, int] = {
    name: len(data.tier_ids) for name, data in PROGRESSIVE_ITEMS.items()
}

# Extra coin-bundle copies for default mode to fill the 3 slots freed by removing gems.
# TREASURE_TABLE already has 1 copy of each; these are additional copies.
CREST_DEFAULT_EXTRA_COUNTS: Dict[str, int] = {
    "1 Coin":     1,  # 1+1 = 2 total
    "25 Coins":   1,  # 1+1 = 2 total
    "50 Coins":   1,  # 1+1 = 2 total
}

# Extra coin-bundle copies added when CombinedLevelUnlocks is on, to fill the 12 freed slots.
# TREASURE_TABLE already has 1 copy of each; these are additional copies.
# ROM grants coins for these treasure IDs via GrantTreasureByID's crest branches.
CREST_EXTRA_COUNTS: Dict[str, int] = {
    "1 Coin":     6,  # 1+6 = 7 total
    "10 Coins":   1,  # 1+1 = 2 total
    "25 Coins":   2,  # 1+2 = 3 total
    "50 Coins":   3,  # 1+3 = 4 total
}

# Pool sizes:
#   Default mode:  91 (TREASURE_TABLE) + 6 (progressive) + 3 (CREST_DEFAULT_EXTRA_COUNTS) = 100
#   Combined mode: 74 (TREASURE_TABLE minus 17 individual) + 8 (combined) + 6 + 12 (extra crests) = 100
_default_total = len(TREASURE_TABLE) + sum(PROGRESSIVE_COUNTS.values()) + sum(CREST_DEFAULT_EXTRA_COUNTS.values())
assert _default_total == 100, f"Default pool size is {_default_total}, expected 100"


# ---------------------------------------------------------------------------
# Key items  (one per level × color; IDs 7_770_300 – 7_770_399)
# Locked at their corresponding key locations — not placed in the item pool.
# ---------------------------------------------------------------------------

class WL3KeyItemData(NamedTuple):
    ap_id: int
    owlevel: int
    color_index: int
    level_name: str
    color_name: str


def _build_key_item_table() -> Dict[str, WL3KeyItemData]:
    from .locations import LEVEL_LIST, COLOR_NAMES
    table: Dict[str, WL3KeyItemData] = {}
    for owlevel, level_name, _region in LEVEL_LIST:
        for color_index, color_name in enumerate(COLOR_NAMES):
            name = f"{level_name} {color_name} Key"
            ap_id = KEY_BASE_ITEM_ID + (owlevel - 1) * 4 + color_index
            table[name] = WL3KeyItemData(
                ap_id=ap_id,
                owlevel=owlevel,
                color_index=color_index,
                level_name=level_name,
                color_name=color_name,
            )
    return table


KEY_ITEM_TABLE: Dict[str, WL3KeyItemData] = _build_key_item_table()


# ---------------------------------------------------------------------------
# Keyring items — one per level. Each keyring, when received, grants all 4
# keys for that level. Activated by the KeyringCount option.
# AP IDs: BASE_ITEM_ID + 700 + (owlevel - 1)
# ---------------------------------------------------------------------------

# (was + 700, inside the door keys' range: door keys take BASE + 600 + door
# index, up to 735, so door 100 shared an id with the first keyring and was
# named "Out of the Woods Keyring")
KEYRING_BASE_ITEM_ID = BASE_ITEM_ID + 800  # 7_770_800


class WL3KeyringItemData(NamedTuple):
    ap_id: int
    owlevel: int
    level_name: str


def _build_keyring_item_table() -> Dict[str, "WL3KeyringItemData"]:
    from .locations import LEVEL_LIST
    table: Dict[str, WL3KeyringItemData] = {}
    for owlevel, level_name, _region in LEVEL_LIST:
        name = f"{level_name} Keyring"
        ap_id = KEYRING_BASE_ITEM_ID + (owlevel - 1)
        table[name] = WL3KeyringItemData(
            ap_id=ap_id,
            owlevel=owlevel,
            level_name=level_name,
        )
    return table


KEYRING_ITEM_TABLE: Dict[str, WL3KeyringItemData] = _build_keyring_item_table()
