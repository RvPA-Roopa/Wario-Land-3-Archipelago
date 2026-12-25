"""
Wario Land 3 — Archipelago BizHawk Client

Works with connector_bizhawkclient_mgba.lua loaded in mGBA.

Setup:
  1. Patch your ROM:   python3 patch_wl3_rando.py original.gbc seed.apwl3
  2. Open the patched .gbc in mGBA
  3. In mGBA: Tools → Scripting → Load Script → connector_bizhawkclient_mgba.lua
  4. Launch ArchipelagoBizHawkClient.exe and connect to your AP server
"""

import base64
import logging
import time
from typing import TYPE_CHECKING, Optional

from NetUtils import ClientStatus
from worlds._bizhawk import read, write, guarded_write, RequestFailedError
from worlds._bizhawk.client import BizHawkClient

if TYPE_CHECKING:
    from worlds._bizhawk.context import BizHawkClientContext

logger = logging.getLogger("Client")

# AP ID bases (must match items.py / locations.py)
BASE_LOC_ID  = 7770300
BASE_ITEM_ID = 7770000

# Progressive item AP IDs → tier treasure IDs (in order: tier1, tier2)
PROGRESSIVE_ITEMS = {
    BASE_ITEM_ID + 200: [0x0C, 0x0D],  # Progressive Overalls: Lead → Super Jump Slam
    BASE_ITEM_ID + 201: [0x0B, 0x09],  # Progressive Grab:     Grab Glove → Super Grab
    BASE_ITEM_ID + 202: [0x07, 0x06],  # Progressive Flippers: Swimming → Prince Frog's
}

def _i(tid: int) -> int:
    return BASE_ITEM_ID + tid


# Combined unlock item AP IDs → all component treasure IDs to grant
# (active when slot_data["combined_items"] selects overworld/in_level/both)
COMBINED_GRANTS = {
    # Overworld pairs
    BASE_ITEM_ID + 203: [0x0F, 0x10],        # Lantern & Magical Flame
    BASE_ITEM_ID + 204: [0x12, 0x13],        # Gears
    BASE_ITEM_ID + 205: [0x17, 0x1C],        # Blue Book & Magic Wand
    BASE_ITEM_ID + 206: [0x1A, 0x19],        # Trident & Yellow Book
    BASE_ITEM_ID + 207: [0x1D, 0x1E],        # Skull Ring
    BASE_ITEM_ID + 208: [0x1F, 0x20],        # Tablets
    BASE_ITEM_ID + 209: [0x22, 0x23],        # Scroll
    BASE_ITEM_ID + 210: [0x24, 0x25, 0x26],  # Tusk Set
    # In-level pairs
    BASE_ITEM_ID + 211: [0x49, 0x47],        # Storm Pouch (Pouch + Eye of the Storm)
    BASE_ITEM_ID + 212: [0x27, 0x28],        # Chemicals (Blue + Red)
    BASE_ITEM_ID + 213: [0x43, 0x42],        # Glass Eyes (Left + Right)
    BASE_ITEM_ID + 214: [0x41, 0x40],        # Golden Eyes (Left + Right)
    BASE_ITEM_ID + 215: [0x45, 0x46],        # Sun Medallion (Top + Bottom)
    BASE_ITEM_ID + 216: [0x33, 0x34],        # Key Cards (Red + Blue)
}

# Level unlock table for combined mode (single item per level)
COMBINED_LEVEL_UNLOCK_ITEMS: dict[int, list[int]] = {
    2:  [_i(0x1b)],              # Peaceful Village — Axe
    3:  [_i(0x1b)],              # Vast Plain — Axe
    4:  [_i(0x02)],              # Bank of Wild River — Blue Music Box
    5:  [_i(0x02)],              # Tidal Coast — Blue Music Box
    6:  [_i(0x0a)],              # Sea Turtle Rocks — Garlic
    7:  [BASE_ITEM_ID + 208],    # Desert Ruins — Tablets
    8:  [BASE_ITEM_ID + 209],    # Volcano's Base — Scroll
    9:  [_i(0x15)],              # Pool of Rain — Jar
    10: [_i(0x15)],              # Town in Chaos — Jar
    11: [_i(0x04)],              # Beneath the Waves — Red Music Box
    12: [BASE_ITEM_ID + 210],    # West Crater — Tusk Set
    13: [BASE_ITEM_ID + 204],    # Grasslands — Gears
    14: [_i(0x01)],              # Big Bridge — Yellow Music Box
    15: [BASE_ITEM_ID + 207],    # Tower of Revival — Skull Ring
    16: [BASE_ITEM_ID + 206],    # Steep Canyon — Trident & Yellow Book
    17: [_i(0x03)],              # Cave of Flames — Green Music Box
    18: [_i(0x18)],              # Above the Clouds — Sky Key
    19: [_i(0x21)],              # Stagnant Swamp — Ornamental Fan
    20: [BASE_ITEM_ID + 205],    # Frigid Sea — Blue Book & Magic Wand
    21: [BASE_ITEM_ID + 203],    # Castle of Illusions — Lantern & Magical Flame
    22: [BASE_ITEM_ID + 210],    # Colossal Hole — Tusk Set
    23: [_i(0x14)],              # Warped Void — Warp Compact
    24: [_i(0x16)],              # East Crater — Treasure Map
    25: [_i(0x11)],              # Forest of Fear — Torch
}

# WRAM0 addresses — always accessible via System Bus (0xC000–0xCFFF)
ADDR_LEVEL = 0xC458   # wLevel:         (owlevel-1)*8 + state
ADDR_ROOM         = 0xC0C9   # wRoom (room ID, the last byte of room_data)
ADDR_WARIO_POS    = 0xC4B5   # wWarioYPos (2 bytes) + wWarioXPos (2 bytes) — /where readout
ADDR_OBJECT_GROUP = 0xC0C8   # wObjectGroup (vanilla wgid 0x00-0x91 or enemizer 0x92+)
ADDR_END_SCREEN     = 0xCED4   # wLevelEndScreen: 0=idle, 0x81–0x84=chest collecting
ADDR_GAME_MODE = 0xC491   # wGameModeFlags:  bit 0 = MODE_GAME_CLEARED (final boss defeated)
ADDR_CHEST_AP_KEY   = 0x2E58   # wChestAPKey (WRAM domain, bank 2 $DE58): chest-gave-key signal (1-4)

# wTreasuresCollected and wUnlockedLevels are in WRAMX bank 2.
# Use the "WRAM" domain (all 32 KB across all banks) for reliable bank-2 access.
# GBC WRAM layout: bank 0 at offset 0x0000, bank 1 at 0x1000, bank 2 at 0x2000, …
ADDR_TREASURES_WRAM     = 0x2000   # WRAM domain offset for wTreasuresCollected (bank 2, 0xD000)
# "AP Persistent" section is PINNED to WRAMX[$d163], BANK[1] in wram.asm.
# Do NOT let it drift — ROM readers/writers assume bank 1.
ADDR_UNLOCKED_LEVELS_WRAM = 0x1163 # wUnlockedLevels    (bank 1, 0xD163)
ADDR_LEVEL_KEYS_WRAM      = 0x117C # wLevelKeys         (bank 1, 0xD17C)
ADDR_KEY_INVENTORY_WRAM   = 0x1195 # wKeyInventory      (bank 1, 0xD195)
ADDR_OVERWORLD_MSGS_ROM = 0x05BFEF  # APOverworldMsgs, ROM file offset (rom.py AP_OVERWORLD_MSGS_OFFSET)
ADDR_AUTH_TOKEN_ROM = 0x05BFF0  # APAuthToken, ROM file offset (rom.py AP_AUTH_TOKEN_OFFSET)
ADDR_OPENED_CHESTS_WRAM = 0x11AE # wOpenedChests        (bank 1, 0xD1AE)
                                   # (in AP Persistent to escape pause-menu collection screen wipe of $D800-$DFFF)
ADDR_MSG_BUFFER_WRAM = 0x11BB # wMsgBuffer (bank 1, 0xD1BB) 96 bytes; scrolling marquee uses first ~40 as flat glyphs
ADDR_MSG_TIMER_WRAM = 0x121B # wMsgTimer (bank 1, 0xD21B) 1 byte, unused in scroll mode
ADDR_MSG_READY_WRAM = 0x121C # wMsgReady (bank 1, 0xD21C) 1 byte, set to 1 to trigger
ADDR_MSG_ACTIVE_WRAM = 0x121D # wMsgActive (bank 1, 0xD21D) 1 byte, ROM sets to 1 while msg scrolling
ADDR_MSG_ROWS_WRAM = 0x121E # wMsgRows (bank 1, 0xD21E) 1 byte; scrolling marquee = char count 0..40
ADDR_MSG_SHOWN_INDEX_SRAM = 0x006D # sMsgShownIndex (SRAM bank 0 $A06D, 2 bytes u16 LE) — persistent "already-shown item index" counter used to suppress catch-up msg banners after reconnect

# Layout of the OAM-sprite message renderer.
# - MSG_OAM_MAX_COLS chars per row × MSG_OAM_MAX_ROWS rows.
# - Each char renders as one 8x16 sprite (4-wide glyph + drop shadow).
#   The PPU's 10-sprites-per-scanline limit caps each row at 10 chars.
MSG_OAM_MAX_COLS = 10
MSG_OAM_MAX_ROWS = 3
ADDR_PENDING_TRAP_WRAM = 0x1227 # wPendingTrap (1 byte — AP trap queue, bank 1 0xD227)
ADDR_PAR_HINT_REQUEST_WRAM = 0x1228 # wParHintRequest (1 byte — Golf Building par hint trigger, bank 1 0xD228)
ADDR_ALL_PAR_THIS_COURSE_WRAM = 0x1229 # wAllParThisCourse (1 byte — ROM-internal per-course tracker, bank 1 0xD229)
ADDR_TRANSFORM_UNLOCKS_WRAM = 0x122A # wTransformUnlocks  (bank 1 0xD22A)
ADDR_TRANSFORM_UNLOCKS2_WRAM = 0x122B # wTransformUnlocks2 (bank 1 0xD22B)
ADDR_CLIENT_HEARTBEAT_WRAM = 0x149F # wClientHeartbeat (bank 1 0xD49F) — write
                                       # ~30 each poll; ROM decrements per frame
                                       # and suppresses ROM-initiated pickup
                                       # messages while it's > 0.
ADDR_TRANSFORM_FROM_TRAP_WRAM = 0x14A0 # wTransformFromTrap (bank 1 0xD4A0) — set
                                       # to 1 alongside wPendingTrap when delivering
                                       # a trap so ROM blocks Select-cancel; ROM
                                       # clears it when transformation ends.
ADDR_FORCE_GAME_OVER_WRAM = 0x14A1  # wForceGameOver (bank 1 0xD4A1) — write 1
                                       # on inbound DeathLink; ROM main state
                                       # poll flips wState to ST_GAME_OVER and
                                       # clears the byte.
ADDR_BOSS_DEFEATED_FLAGS_WRAM = 0x14D3  # wBossDefeatedFlags (bank 1 0xD4D3) — 2 bytes,
                                        # 10 bits (0-9) for the 10 boss-defeat checks.
ADDR_ITEM_POPUP_TIMER_WRAM = 0x14D5     # wItemPopupTimer     (bank 1 0xD4D5) — 1 byte.
ADDR_ITEM_POPUP_TILE_ID_WRAM = 0x14D6   # wItemPopupTileID    (bank 1 0xD4D6) — 1 byte.
ADDR_SHOP_SLOTS_BOUGHT_WRAM = 0x14DE    # wShopSlotsBought    (bank 1 0xD4DE) — 2 bytes,
                                        # 10 bits (0-9) for the 10 shop slot checks.
                                        # Client writes TileID FIRST, then Timer, so ROM
                                        # never observes stale (id, timer) mid-write.
ADDR_SHOP_APRESS_COUNTER_WRAM = 0x14E1  # wShopAPressCounter (bank 1 0xD4E1) — u8, ROM increments on every shop A press
ADDR_SHOP_APRESS_SLOT_WRAM    = 0x14E2  # wShopAPressSlot    (bank 1 0xD4E2) — u8, slot idx (0-9) of that press
ADDR_SHOP_MODE_WRAM = 0x14E0            # wShopMode (bank 1 0xD4E0) — 1 byte, $A5 while
                                        # the shop scene is active. Client watches for the
                                        # transition-into-$A5 to auto-hint all 10 shop slots.
SHOP_MODE_MAGIC = 0xA5

BOSS_DEFEAT_POPUP_FRAMES = 180          # ~3 seconds at 60fps
ADDR_COIN_FLAGS_WRAM = 0x14A2  # wCoinFlags (bank 1 0xD4A2) — 25 bytes,
                                       # 1 bit per musical coin per level
                                       # (200 total). Bit (level-1)*8+idx
                                       # set on coinsanity pickup.
ADDR_COLOUR_COIN_BLOCK_FLAGS_WRAM = 0x14E3  # wColourCoinBlockFlags (bank 1
                                       # 0xD4E3) — 25 bytes, 1 bit per
                                       # "always colour coin" block per
                                       # level (up to 8).
ADDR_DOOR_SIGN_FLAGS_WRAM = 0x1772    # wDoorSignFlags (bank 1, right after
                                       # wDoorUsedFlags) — 17 bytes, bit N set
                                       # when door N's signpost was read
                                       # (BlockFunc_ReadSign).
ADDR_DOOR_KEY_FLAGS_WRAM = 0x1750     # wDoorKeyFlags (bank 1 0xD750, pinned
                                       # "Door State" section) — 17 bytes, one
                                       # bit per locked door; bit N = door
                                       # index N (DOOR_* in ROM, item ap_id -
                                       # ROOM_KEY_BASE_ITEM_ID). Client sets it
                                       # on receive so keys found anywhere
                                       # (other worlds, !getitem, starting
                                       # inventory) still unlock the door.
ADDR_OBJ_TABLE_WRAM = 0x1000  # wObj1Flags (bank 1 0xD000) — 8 objects x 32
                               # bytes; +0=Flags, +8=InteractionType per slot.
OBJ_STRIDE = 32
NUM_OBJECT_SLOTS = 8
ADDR_STATE_WRAM = 0x009B  # wState (WRAM0 0xC09B) — main state machine
                                       # value; 0x0C = ST_GAME_OVER (DeathLink trigger).
ADDR_NUM_COINS_WRAM = 0x0456  # wNumCoins (WRAM0 0xC456) — 2 bytes, big-endian BCD
                              # (hi = hundreds, lo = tens|ones). Max $9 $99 = 999.
COINS_PER_LEVEL = 8

# Crest treasure ID → coin count to grant when the AP client delivers one.
# The ROM's chest/coin/boss grant path (GrantTreasureByID) already handles
# offline crest pickups, but server-delivered crests (!getitem, precollected,
# foreign-player sends, hint rewards) never touch that path — client must
# grant the coins itself. Values match src/engine/clear/treasure_clear.asm.
CREST_COIN_GRANTS = {
    0x51:  1,   # CLUBS_CREST     — 1 coin
    0x52: 10,   # SPADES_CREST    — 10 coins
    0x53: 25,   # HEART_CREST     — 25 coins
    0x54: 50,   # DIAMONDS_CREST  — 50 coins
}

# AP item ID → ROM trap ID (TRAP_* constants in wario_constants.asm).
# Single source of truth lives in items.TRAP_AP_IDS (also used by
# _build_trap_chest_table for offline trap dispatch).
from .items import TRAP_AP_IDS, ITEM_TABLE, ID_TO_ITEM
from .tracker_maps import ROOM_PANELS

# AP item ID → list of (byte_idx, bit_idx) pairs to set in wTransformUnlocks[n].
# byte_idx: 0 = wTransformUnlocks, 1 = wTransformUnlocks2
TRANSFORM_UNLOCK_AP_IDS: dict[int, list[tuple[int, int]]] = {
    BASE_ITEM_ID + 500 +  0: [(0, 0)],  # Zombie Form
    BASE_ITEM_ID + 500 +  2: [(0, 2)],  # Puffy Form
    BASE_ITEM_ID + 500 +  3: [(0, 3)],  # Flat Form
    BASE_ITEM_ID + 500 +  4: [(0, 4)],  # Invisible Form
    BASE_ITEM_ID + 500 +  5: [(0, 5)],  # Fat Form
    BASE_ITEM_ID + 500 +  7: [(0, 7)],  # Ice Skatin' Form
    BASE_ITEM_ID + 500 +  8: [(1, 0)],  # Bouncy Form
    BASE_ITEM_ID + 500 +  9: [(1, 2)],  # Yarn Form
    BASE_ITEM_ID + 500 + 10: [(1, 3)],  # Snowman Form
    BASE_ITEM_ID + 500 + 11: [(1, 4)],  # Fire Form
    BASE_ITEM_ID + 500 + 12: [(1, 5)],  # Roll Form
}

# Progressive Vampire: 1st receipt sets bit 1 (Vampire), 2nd sets bit 6 (Bat).
PROGRESSIVE_VAMPIRE_AP_ID = BASE_ITEM_ID + 500 + 1
# Roll Form: the 1st copy sets wTransformUnlocks2 bit 5 (through
# TRANSFORM_UNLOCK_AP_IDS); the 2nd also sets bit 6 (rolling through the air).
ROLL_FORM_AP_ID = BASE_ITEM_ID + 500 + 12
ROLL_FORM_AIR_BIT = 6

KEY_BASE_LOC_ID  = 7_770_400        # AP location ID = KEY_BASE_LOC_ID + (owlevel-1)*4 + color
COIN_BASE_LOC_ID = 7_770_500        # AP location ID = COIN_BASE_LOC_ID + (owlevel-1)*8 + coin_idx
BOSS_DEFEAT_BASE_LOC_ID = 7_770_700  # AP loc ID = BOSS_DEFEAT_BASE_LOC_ID + boss_index (0-9)
NUM_BOSSES = 10                     # matches ROM wBossDefeatedFlags bit count
SHOP_BASE_LOC_ID = 7_770_800        # AP loc ID = SHOP_BASE_LOC_ID + shop_slot_index (0-9)
NUM_SHOP_SLOTS = 10                 # matches ROM wShopSlotsBought bit count
COIN_BLOCK_BASE_LOC_ID = 7_770_900  # AP loc ID = COIN_BLOCK_BASE_LOC_ID + (owlevel-1)*8 + block_idx
COIN_BLOCK_SLOTS_PER_LEVEL = 8       # matches ROM wColourCoinBlockFlags bit count per level
DOOR_SIGN_BASE_LOC_ID = 7_771_100   # AP loc ID = DOOR_SIGN_BASE_LOC_ID + door index
DOOR_FLAG_BYTES = 17                # 136 doors, one bit each (ROM DOOR_FLAG_BYTES)
KEY_BASE_ITEM_ID = BASE_ITEM_ID + 300  # 7_770_300
KEYRING_BASE_ITEM_ID = BASE_ITEM_ID + 800  # 7_770_800; clear of the door keys (600-735) (one per level, owlevel-1 offset)
ROOM_KEY_BASE_ITEM_ID = BASE_ITEM_ID + 600  # Room-key items (proof of concept)
COMPASS_BASE_ITEM_ID = BASE_ITEM_ID + 900   # the HUD items: + level (owlevel - 1), 25 of them
ADDR_HUD_ITEM_FLAGS_WRAM = 0x0EFC           # wHudItemFlags (WRAM0 $CEFC, pinned): 4 bytes, a bit a
                                            # level; set, the level's check counter shows

# Item name categories for GolfParHints. Matched against the item name in
# self._loc_items (populated from slot_data["loc_items"]).
# The "Progression" category is sourced from slot_data["progression_item_names"]
# (computed in apworld fill_slot_data from ItemClassification.progression),
# not hardcoded here, so the set reflects whichever items are progression
# under the player's current option mix.
MUSIC_BOX_ITEM_NAMES: set = {
    "Red Music Box", "Blue Music Box", "Yellow Music Box",
    "Green Music Box", "Gold Music Box",
}


LEVEL_NAMES: dict[int, str] = {
     1: "N1 Out of the Woods",
     2: "N2 The Peaceful Village",
     3: "N3 The Vast Plain",
     4: "N4 Bank of the Wild River",
     5: "N5 The Tidal Coast",
     6: "N6 Sea Turtle Rocks",
     7: "W1 Desert Ruins",
     8: "W2 The Volcano's Base",
     9: "W3 The Pool of Rain",
    10: "W4 A Town in Chaos",
    11: "W5 Beneath the Waves",
    12: "W6 The West Crater",
    13: "S1 The Grasslands",
    14: "S2 The Big Bridge",
    15: "S3 Tower of Revival",
    16: "S4 The Steep Canyon",
    17: "S5 Cave of Flames",
    18: "S6 Above the Clouds",
    19: "E1 The Stagnant Swamp",
    20: "E2 The Frigid Sea",
    21: "E3 Castle of Illusions",
    22: "E4 The Colossal Hole",
    23: "E5 The Warped Void",
    24: "E6 The East Crater",
    25: "E7 Forest of Fear",
}

# Level unlock conditions: level (1-25) → set of AP item IDs all required
LEVEL_UNLOCK_ITEMS: dict[int, list[int]] = {
    2:  [_i(0x1b)],                              # Peaceful Village — Axe
    3:  [_i(0x1b)],                              # Vast Plain — Axe
    4:  [_i(0x02)],                              # Bank of Wild River — Blue Music Box
    5:  [_i(0x02)],                              # Tidal Coast — Blue Music Box
    6:  [_i(0x0a)],                              # Sea Turtle Rocks — Garlic
    7:  [_i(0x1f), _i(0x20)],                   # Desert Ruins — Blue+Green Tablet
    8:  [_i(0x22), _i(0x23)],                   # Volcano's Base — Top+Bottom Scroll
    9:  [_i(0x15)],                              # Pool of Rain — Jar
    10: [_i(0x15)],                              # Town in Chaos — Jar
    11: [_i(0x04)],                              # Beneath the Waves — Red Music Box
    12: [_i(0x24), _i(0x25), _i(0x26)],         # West Crater — Tusk B+R + Green Flower
    13: [_i(0x12), _i(0x13)],                   # Grasslands — Gear 1+2
    14: [_i(0x01)],                              # Big Bridge — Yellow Music Box
    15: [_i(0x1e), _i(0x1d)],                   # Tower of Revival — Skull Ring B+R
    16: [_i(0x1a), _i(0x19)],                   # Steep Canyon — Trident + Yellow Book
    17: [_i(0x03)],                              # Cave of Flames — Green Music Box
    18: [_i(0x18)],                              # Above the Clouds — Sky Key
    19: [_i(0x21)],                              # Stagnant Swamp — Ornamental Fan
    20: [_i(0x17), _i(0x1c)],                   # Frigid Sea — Blue Book + Magic Wand
    21: [_i(0x0f), _i(0x10)],                   # Castle of Illusions — Lantern + Magical Flame
    22: [_i(0x24), _i(0x25), _i(0x26)],         # Colossal Hole — Tusk B+R + Green Flower
    23: [_i(0x14)],                              # Warped Void — Warp Compact
    24: [_i(0x16)],                              # East Crater — Treasure Map
    25: [_i(0x11)],                              # Forest of Fear — Torch
}

class WL3Client(BizHawkClient):
    """Wario Land 3 game client for the Archipelago BizHawk Client / mGBA."""

    game          = "Wario Land 3"
    system        = "GBC"

    patch_suffix  = ".apwl3"

    def __init__(self) -> None:
        super().__init__()
        self._prev_end_screen:  int   = 0
        self._prev_level_keys:  bytes = bytes(25)
        self._prev_coin_flags:  bytes = bytes(25)
        self._prev_boss_defeated_flags: bytes = bytes(2)
        self._prev_colour_coin_block_flags: bytes = bytes(25)
        self._prev_door_sign_flags: bytes = bytes(DOOR_FLAG_BYTES)
        self._prev_opened_chests: bytes = bytes(13)
        self._prev_shop_slots_bought: bytes = bytes(2)
        self._prev_shop_mode: int = 0        # last-seen wShopMode
        self._shop_slots_hinted: bool = False # legacy — kept for compat, no longer used
        self._shop_scouted_slots: set = set() # slots already scouted this session (per-A-press hint)
        self._prev_shop_apress_counter: int = 0  # last-seen wShopAPressCounter — delta triggers scout
        self._checked_locs:     set   = set()
        # Timestamps (time.time()) of when each loc_id was locally
        # detected as checked (chest/key/boss). Used by the
        # items_received handler to suppress duplicate msgs when the
        # server immediately reflects our own-world item back to us —
        # the chest-detection path already fired the msg.
        self._recent_check_times: dict = {}
        self._items_handled:    int  = 0
        self._caught_up:        bool = False    # False until items already in items_received at first connect have been silently re-applied
        # Persistent "highest item index already shown as msg" — stored in
        # SRAM (sMsgShownIndex at SRAM bank 0 offset $006D, 2 bytes u16 LE).
        # Loaded lazily on first tick; used to suppress msg banners for items
        # the player already saw in a prior session. Bits/traps/coins still
        # apply (idempotent); ONLY the msg banner is skipped. Root fix for
        # the /skip workaround. `None` until first SRAM read completes.
        self._msg_shown_baseline: "int | None" = None
        self._msg_shown_requested: Optional[str] = None  # data storage key asked for (wl3_msg_shown_<team>_<slot>)
        self._msg_shown_reply_ready: bool = False        # the server answered that Get
        self._msg_shown_reply: "int | None" = None       # its value; None = nothing stored yet
        self._cached_received:  set  = set()   # AP IDs received; kept between disconnects
        self._prog_counts:      dict = {}       # ap_id → count received (for progressive tiers)
        self._combined_unlocks: bool = False
        self._seeded_from_wram: bool = False    # True after wOpenedChests read into _checked_locs
        self._rom_ow_msgs: Optional[bool] = None      # this ROM shows overworld messages itself (APOverworldMsgs)
        self._rom_ok_for_seed: Optional[str] = None  # _room_seed(ctx) of the room this ROM was checked against
        self._token_login_pending: bool = False       # set_auth sent the ROM's token; no answer seen yet
        self._hinted_address: Optional[str] = None    # server address the "port may have changed" hint was shown for
        self._goal_sent:        bool = False    # True after CLIENT_GOAL sent to server
        self._cmd_registered:   bool = False    # True after /levels command registered
        self._levels_shown:     bool = False    # True after auto-print on first connect
        self._font_loaded:      bool = False    # True after font tiles written to VRAM
        self._msg_queue:        list = []       # queued messages to display one at a time
        # For paired popup+msg entries: when the msg queue pops a
        # (text, tid) with tid set, the popup is enqueued and the text
        # is stashed here so the NEXT flush cycle writes it AFTER the
        # popup timer expires. Enforces strict "icon-A → msg-A → icon-B
        # → msg-B" order across multiple items.
        self._msg_pending_after_popup: str = None
        self._saved_pal7:      bytes = None    # saved BG palette 7 to restore after message
        self._loc_items:       dict = {}       # loc_id → {"item": name, "player": slot}
        # In-game message filter (slot_data["in_game_messages"]):
        #   0 = Everything (default — show all messages)
        #   1 = Progression (own/received items only if progression; sent-to-others always)
        #   2 = Nothing (display no messages at all)
        self._in_game_msgs:     int  = 0
        # Room debug logging — tracks (wLevel, wRoom, wObjectGroup) and prints
        # whenever any of them changes. Toggled via /roomdebug client command.
        self._room_debug:     bool  = False
        self._prev_room_dbg: tuple = (None, None, None)
        # /testenemy — diagnostic slot-patch requests. Queued by the command,
        # processed by the tick loop so we can await the ROM write.
        # Tuple of (label, target_slot | None). None = blunt all-slot mode.
        self._pending_testenemy: "tuple[str, int | None] | None" = None
        # /vanillaenemies — request to restore the LAST-SEEN wgid to vanilla.
        # Applied on the next tick with wgid = self._last_seen_wgid so the
        # user gets to leave the crashy room / return to OW and still target
        # the room they were just in.
        self._pending_vanilla_enemies: bool = False
        # Last non-None wgid observed by the tick loop. Persists across OW
        # states (wObjectGroup isn't cleared) so /vanillaenemies fired from
        # the overworld still targets the last room the player was in.
        self._last_seen_wgid: "int | None" = None
        # Icon-above-Wario popup queue. Boss-defeat / cross-world item
        # receipts append treasure_ids here; the tick loop drains one at a
        # time, waiting for wItemPopupTimer to reach 0 before writing the
        # next so each icon gets its full ~3-second display window.
        self._popup_queue: "list[int]" = []
        # Manual throw-block room marks, keyed by (owlevel, wRoom_byte).
        # Value: slot 0-3 for "needs throwable in this VRAM slot", the
        # string "none" for "no throwable needed" (explicit false positive).
        # Written by /mt <slot>, loaded from / saved to a JSON file next
        # to the client executable so marks persist across sessions.
        self._manual_throw_marks: dict = {}
        self._manual_throw_marks_path: str = ""
        self._manual_throw_marks_loaded: bool = False
        # Tracker debug logging — prints each "Set" published to DataStorage
        # by _publish_current_level. The DataStorage publish itself always
        # runs (the tracker keys keep updating regardless); this flag only
        # gates the user-visible log line. Toggled via /debugtracker.
        self._tracker_debug:  bool  = False
        # When true, _show_msg logs the encoded glyph-index bytes it
        # pushes to wMsgBuffer so we can tell whether garbled in-game
        # text is a client encoding bug, a ROM render bug, or
        # something else stomping on the buffer. Toggled via /msgdump.
        self._msg_debug:      bool  = False
        self._trap_queue:      list = []       # pending ROM trap IDs waiting for a safe frame
        self._par_hints_sent:  set  = set()    # AP location IDs we've already par-hinted this session
        self._shown_hints:     set  = set()    # (item_id, loc_id, finder_slot) tuples we've already
                                                # surfaced in-game (PrintJSON Hint dedup, survives single
                                                # session — resets on reconnect)
        self._shown_sent_locs: set  = set()    # loc_ids we fired a local "_show_sent_msg" for this
                                                # session — used to gate the item-receive duplicate-msg
                                                # suppressor. Only locs in this set are considered
                                                # "already shown", so /send_location on an un-opened
                                                # loc still fires the item-receive msg.
        # --- DeathLink ---
        self._death_link_enabled: bool = False  # True when slot_data["death_link"] is on
        self._death_link_tag_sent: bool = False # True after we've added "DeathLink" to ctx.tags
        self._prev_state:      int   = 0       # last seen wState; used to edge-trigger sends
        self._suppress_next_send: bool = False  # set when an inbound DeathLink forces game over,
                                                 # cleared on the matching wState=$0C transition,
                                                 # so receiving doesn't echo a send back
        self._force_game_over_pending: bool = False  # set by on_package on inbound DeathLink;
                                                      # game_watcher writes wForceGameOver=1 and clears

        # --- Tracker autotabbing ---
        # Publishes the current "location" (level index, 0=Temple, 1-25=
        # main levels, 26=Golf Building, -1=menu/title) to AP DataStorage
        # under key f"wl3_current_level_{slot}". PopTracker / generic AP
        # trackers can SetNotify on that key to auto-tab as the player
        # enters/leaves levels.
        self._last_published_level: int = -2   # sentinel so first poll always sends
        # Wario's position for the tracker's marker, as last published under
        # f"wl3_position_{slot}": (level, x, y), None before the first; and when
        self._last_published_pos = None
        self._position_task = None              # _position_loop, started by game_watcher
        # "default", "room" or "off", typed by the player (/defaulttracking...);
        # None: what the YAML's map_tracking says
        self._position_mode: Optional[str] = None
        self._last_published_room = None        # (level, room on the map) of _last_published_pos
        self._last_published_bosses = None     # boss names last published (None: nothing yet)

    # ------------------------------------------------------------------
    # on_package — server-pushed packets (DeathLink Bounced, etc.)
    # ------------------------------------------------------------------

    def on_package(self, ctx: "BizHawkClientContext", cmd: str, args: dict) -> None:
        """Handle server packets we care about.
        - Bounced DeathLink: set _force_game_over_pending so the next watcher
          tick writes wForceGameOver=1 and ROM trips the Game Over screen.
          Also marks _suppress_next_send so the resulting wState=$0C doesn't
          echo the death back to the server.
        - PrintJSON Hint: surface a hint in-game whenever a hint involving us
          is created (either an item going to us, or one of our items being
          revealed to someone else). Deduped via self._shown_hints so server
          re-broadcasts on reconnect don't spam the player.
        - Retrieved: the stored "banners already shown" counter (game_watcher
          asks for it once per connection's slot)."""
        if cmd == "Retrieved":
            keys = args.get("keys") or {}
            if self._msg_shown_requested in keys:
                value = keys[self._msg_shown_requested]
                self._msg_shown_reply = value if isinstance(value, int) else None
                self._msg_shown_reply_ready = True
            return
        if cmd == "Bounced":
            tags = args.get("tags", []) or []
            if "DeathLink" not in tags:
                return
            data = args.get("data", {}) or {}
            src = data.get("source", "?")
            # Ignore deathlinks we sent ourselves (bounce-back).
            self_name = ctx.player_names.get(ctx.slot, "") if ctx.player_names else ""
            if src == self_name:
                return
            cause = data.get("cause", f"{src} died.")
            logger.info(f"[WL3] DeathLink: {cause}")
            self._suppress_next_send = True
            self._force_game_over_pending = True
            return

        if cmd == "PrintJSON" and args.get("type") == "Hint":
            self._handle_hint_packet(ctx, args)
            return

    def _handle_hint_packet(self, ctx: "BizHawkClientContext", args: dict) -> None:
        """Queue an in-game message for a hint involving our slot.
        Shows hints where the item is going TO us (we're the receiver), and
        also hints where the item is coming FROM our world (one of our
        locations was revealed). Skips hints that are already 'found' (the
        location was checked, so the hint is fulfilled — no actionable info).
        """
        item = args.get("item")
        receiving = args.get("receiving")
        if item is None:
            return
        # AP can send either a NetworkItem namedtuple (attribute access)
        # or a plain dict (`.get()`), depending on host version. Handle both.
        try:
            if hasattr(item, "item"):
                item_id     = int(item.item)
                location_id = int(item.location)
                finder_slot = int(item.player)
            else:
                item_id     = int(item["item"])
                location_id = int(item["location"])
                finder_slot = int(item["player"])
        except (TypeError, ValueError, KeyError, AttributeError):
            return
        # Skip already-fulfilled hints (server re-broadcasts these on connect).
        if args.get("found"):
            return
        # Only care if this hint involves us.
        is_for_us  = (receiving == ctx.slot)
        is_from_us = (finder_slot == ctx.slot)
        if not (is_for_us or is_from_us):
            return
        # Dedup so server re-broadcasts don't re-show the same hint.
        key = (item_id, location_id, finder_slot)
        if key in self._shown_hints:
            return
        self._shown_hints.add(key)

        # 2026-08-27 — suppress in-game scroll for shop-slot hints.
        # _auto_hint_shop_slots fires a batch of 10 scouts on shop entry,
        # which would flood the in-game msg queue with HINT lines. The
        # client console + external tracker still get the hint via the
        # AP PrintJSON packet — we just don't want it in the game window.
        if (is_for_us
                and SHOP_BASE_LOC_ID <= location_id < SHOP_BASE_LOC_ID + NUM_SHOP_SLOTS):
            return

        try:
            item_name = ctx.item_names.lookup_in_slot(item_id, receiving) if ctx.item_names else f"ITEM {item_id}"
        except Exception:
            item_name = f"ITEM {item_id}"
        try:
            loc_name = ctx.location_names.lookup_in_slot(location_id, finder_slot) if ctx.location_names else f"LOC {location_id}"
        except Exception:
            loc_name = f"LOC {location_id}"

        # Schedule an async coroutine to queue the messages. on_package is sync
        # but _show_msg is just a list append, so we can call it directly here
        # via the underlying _msg_queue append.
        if is_for_us:
            self._msg_queue.append(f"HINT {item_name}")
        else:
            # An item of ours is being hinted to player `receiving` — show that.
            other_name = "P?"
            if ctx.player_names and receiving in ctx.player_names:
                other_name = ctx.player_names[receiving]
            self._msg_queue.append(f"{other_name} HINT {item_name}")
        self._msg_queue.append(f"AT {loc_name}")
        logger.debug(f"[WL3] Hint shown in-game: {item_name} @ {loc_name} "
                     f"(for={is_for_us}, from={is_from_us})")

    async def validate_rom(self, ctx: "BizHawkClientContext") -> bool:
        """Return True if a patched WL3 ROM is loaded in mGBA."""
        try:
            rom_title_bytes = (await read(ctx.bizhawk_ctx, [(0x0134, 10, "ROM")]))[0]
            rom_title = bytes(b for b in rom_title_bytes if b != 0).decode("ascii", errors="ignore")
        except RequestFailedError:
            return False

        if "WARIO" not in rom_title:
            return False

        # A ROM was (re)loaded: forget what the last one's save had collected.
        self._seeded_from_wram = False
        self._checked_locs = set()
        self._rom_ok_for_seed = None
        self._msg_shown_baseline = None     # ... and ask the room again how far its banners got
        self._msg_shown_requested = None
        self._rom_ow_msgs = None

        ctx.game          = self.game
        ctx.items_handling  = 0b111   # receive all items (own world + multiworld)
        ctx.want_slot_data  = True
        ctx.watcher_timeout = 0.125   # poll ~8x per second
        return True

    async def set_auth(self, ctx: "BizHawkClientContext") -> None:
        """Log in with the ROM's own token instead of a typed slot name.

        The room only knows the token of the ROM generated for it (apworld
        modify_multidata), so a ROM from another seed is refused by the
        server even with the same slot name. A ROM patched before the token
        existed has only the bank's $ff fill there: for those the client
        asks for the slot name, as it always did."""
        try:
            token = bytes((await read(ctx.bizhawk_ctx, [(ADDR_AUTH_TOKEN_ROM, 16, "ROM")]))[0])
        except RequestFailedError:
            return
        if token in (bytes(16), b"\xff" * 16):
            return
        ctx.auth = base64.b64encode(token).decode("ascii")
        self._token_login_pending = True

    def _hint_if_connect_failed(self, ctx: "BizHawkClientContext") -> None:
        """Say why a connection most likely failed, once per address: a room's
        port changes when the room restarts, so an address stored in a patch
        file (or typed from memory) goes stale. The standard client shows the
        failure itself; this adds what to do about it."""
        if ctx.server is not None:
            if ctx.slot is not None:            # logged in: all is well
                self._token_login_pending = False
                self._hinted_address = None
            return
        address = ctx.server_address
        if self._token_login_pending:
            # Something answered at that address but didn't know this ROM.
            self._token_login_pending = False
            self._hinted_address = address
            logger.error(f"[WL3] This ROM was not recognized by the room at {address}. "
                         "Please check that the port number and the ROM are correct.")
        elif (address and address != self._hinted_address and ctx.server_task is None
              and not getattr(ctx, "disconnected_intentionally", False)):
            # Nothing answered at that address at all.
            self._hinted_address = address
            logger.error(f"[WL3] Could not reach the room at {address}. "
                         "Please ensure you have the correct patched ROM and port number.")

    async def _rom_shows_overworld_msgs(self, ctx: "BizHawkClientContext") -> bool:
        """The ROM has the message box and handles the overworld itself
        (APOverworldMsgs = 1; older ROMs have the bank's $ff fill there)."""
        if self._rom_ow_msgs is None:
            try:
                flag = (await read(ctx.bizhawk_ctx, [(ADDR_OVERWORLD_MSGS_ROM, 1, "ROM")]))[0][0]
            except RequestFailedError:
                return False
            self._rom_ow_msgs = flag == 1
        return self._rom_ow_msgs

    @staticmethod
    def _room_seed(ctx: "BizHawkClientContext") -> str:
        """The connected room's seed name ("" when it gave none). The BizHawk
        context keeps it in server_seed_name; ctx.seed_name stays None there
        (found 2026-11-29: comparing with it made the ROM check run again on
        every poll, and kept the position loop from ever sending)."""
        return getattr(ctx, "server_seed_name", None) or ctx.seed_name or ""

    async def _rom_belongs_to_room(self, ctx: "BizHawkClientContext") -> bool:
        """True once the loaded ROM is known to be the one generated for the
        connected room and slot. False: not known yet, or it is the wrong ROM
        (then the client has been disconnected) - the caller must do nothing.

        set_auth only protects a login made with the ROM's token. A typed
        slot name still gets a ROM with no token (patched before tokens
        existed) or with another seed's token into the room, so compare the
        ROM's token with the one the room sends in slot_data["auth"]. A room
        generated before tokens existed sends none: nothing to compare."""
        if self._rom_ok_for_seed is not None and self._rom_ok_for_seed == self._room_seed(ctx):
            return True
        if ctx.slot_data is None:
            return False                    # not arrived yet
        expected = ctx.slot_data.get("auth")
        if expected:
            try:
                token = bytes((await read(ctx.bizhawk_ctx, [(ADDR_AUTH_TOKEN_ROM, 16, "ROM")]))[0])
            except RequestFailedError:
                return False                # retry next poll
            if base64.b64encode(token).decode("ascii") != expected:
                logger.error("[WL3] This ROM was not generated for this room. Nothing was sent. "
                             "Load the ROM patched from this room's file, or connect to the room "
                             "this ROM belongs to.")
                ctx.auth = None
                self._hinted_address = ctx.server_address   # already explained: no port hint on top
                await ctx.disconnect()
                return False
        self._rom_ok_for_seed = self._room_seed(ctx)
        return True

    # ------------------------------------------------------------------
    # game_watcher — main poll loop
    # ------------------------------------------------------------------

    async def game_watcher(self, ctx: "BizHawkClientContext") -> None:
        # Refresh the heartbeat so ROM Show* helpers know the client is in
        # control of pickup messages. ROM ticks this down by 1 each frame in
        # TickMsgDisplay; 240 gives ~4s of headroom between client polls,
        # tolerant of BizHawk pauses / laggy hosts. If it depletes to 0 the
        # ROM's ShowTreasureMsg fires — and if the client resumes shortly
        # after, that double-fires the msg. Bigger headroom prevents that.
        #
        # GATE ON SERVER CONNECTION: if we're not connected to AP, the client
        # can't show pickup msgs (no ctx.item_names to look up), so let the
        # ROM handle its own offline msgs instead of silencing both sides.
        self._hint_if_connect_failed(ctx)
        if self._position_task is None or self._position_task.done():
            import asyncio
            self._position_task = asyncio.create_task(self._position_loop(ctx), name="WL3 position")
        if ctx.slot is None and self._msg_shown_baseline is None:
            self._msg_shown_requested = None    # connection lost before the counter arrived: ask again
        if ctx.server is not None and ctx.slot is not None:
            # Wrong ROM for this room: touch nothing, send nothing.
            if not await self._rom_belongs_to_room(ctx):
                return
            try:
                await write(ctx.bizhawk_ctx, [
                    (ADDR_CLIENT_HEARTBEAT_WRAM, bytes([240]), "WRAM"),
                ])
            except RequestFailedError:
                pass

        # Always read game state so we can detect chests even when disconnected.
        try:
            read_result = await read(ctx.bizhawk_ctx, [
                (ADDR_LEVEL,         1, "System Bus"),   # wLevel
                (ADDR_END_SCREEN,    1, "System Bus"),   # wLevelEndScreen
                (ADDR_ROOM,          1, "System Bus"),   # wRoom
                (ADDR_OBJECT_GROUP,  1, "System Bus"),   # wObjectGroup
            ])
        except RequestFailedError:
            return

        w_level    = read_result[0][0]
        end_screen = read_result[1][0]
        w_room     = read_result[2][0]
        w_obj_grp  = read_result[3][0]

        # Room debug logging (toggled via /roomdebug command). Logs each time
        # the (level, room, group) tuple changes so we can identify which
        # LevelRooms_*.room_NN the player just entered.
        # Update the cached room state EVERY tick, regardless of whether
        # /roomdebug is on. That way /mt can look up the current room
        # without requiring the user to also toggle debug on.
        cur = (w_level, w_room, w_obj_grp)
        room_changed = cur != self._prev_room_dbg
        self._prev_room_dbg = cur
        # Track last valid wgid so /vanillaenemies from OW still targets
        # the previous room. wObjectGroup stays populated across OW ticks.
        if w_obj_grp is not None:
            self._last_seen_wgid = w_obj_grp
        if self._room_debug and room_changed:
            owlevel = (w_level >> 3) + 1   # decode wLevel into 1..25 overworld level index
            # NOTE: the enemizer patches ObjectGroups[wgid][2..3] to
            # redirect enemy data to a custom slot; wObjectGroup itself
            # is NOT rewritten, so we can't tell from the byte alone
            # whether the group contents came from vanilla ROM or an
            # enemizer custom slot. wgid >= 0x92 means the ROOM's
            # enemy_group byte was rewritten (rare path); otherwise
            # the contents are decided at patch time by the enemizer.
            if w_obj_grp >= 0x92:
                routing = f"room byte rewritten -> slot {w_obj_grp - 0x92}"
            else:
                routing = "dispatch via ObjectGroups[wgid]"
            # Auto-detected throw-block flag from the shipped table
            # (from find_throw_block_rooms.py output). Absence from the
            # table = "auto-scanner didn't flag this room."
            try:
                from .throw_block_flags import THROW_BLOCK_AUTO_FLAGS
                auto = THROW_BLOCK_AUTO_FLAGS.get((owlevel, w_room), "not-flagged")
            except Exception:
                auto = "unknown"
            if auto == "not-flagged":
                auto_str = "N (not flagged)"
            elif auto is None:
                auto_str = "Y (no vanilla throwable identified)"
            else:
                auto_str = f"Y (vanilla slot {auto})"
            # Manual mark from the local JSON list.
            self._load_manual_marks()
            mark = self._manual_throw_marks.get((owlevel, w_room))
            if mark is None:
                mark_str = "unmarked"
            elif mark.get("slot") == "none":
                mark_str = "none (no throwable needed)"
            else:
                mark_str = f"slot {mark.get('slot')}"
            # Compact header — one scannable line.
            logger.info(f"[WL3 room] owlevel={owlevel} room=0x{w_room:02x} "
                        f"wgid=0x{w_obj_grp:02x}  ({routing})  "
                        f"throw:{auto_str}  mark:{mark_str}")
            # Slot table — resolve each gfx addr to a friendly name so it's
            # readable at a glance. Cross-slot encoding is decoded so the
            # table shows what enemy actually renders there.
            try:
                from .slot_gfx_names import SLOT_GFX_NAMES
                og_entry = (await read(ctx.bizhawk_ctx,
                    [(0x65062 + w_obj_grp * 4, 4, "ROM")]))[0]
                data_ptr = og_entry[2] | (og_entry[3] << 8)
                slot_rom = 0x64000 + (data_ptr - 0x4000)
                slot_head = (await read(ctx.bizhawk_ctx,
                    [(slot_rom, 21, "ROM")]))[0]
                gfxs = [slot_head[1 + i * 2] | (slot_head[2 + i * 2] << 8)
                        for i in range(4)]
                # Count total data ptrs by walking until $FFFF.
                total_data = 0
                i = 9
                while i < 21 - 1:
                    d = slot_head[i] | (slot_head[i + 1] << 8)
                    if d == 0xFFFF:
                        break
                    total_data += 1
                    i += 2
                for slot_idx, g in enumerate(gfxs):
                    if g & 0x8000:
                        native = (g >> 13) & 3
                        real_addr = (g & 0x1FFF) | 0x4000
                        name = SLOT_GFX_NAMES.get(native, {}).get(real_addr,
                            f"?@${real_addr:04x}")
                        detail = f"{name} (xslot from {native}, ${real_addr:04x})"
                    else:
                        name = SLOT_GFX_NAMES.get(slot_idx, {}).get(g,
                            f"?@${g:04x}")
                        detail = f"{name} (${g:04x})"
                    logger.info(f"  slot {slot_idx}: {detail}")
                logger.info(f"  ObjectGroup rom=${slot_rom:06x}  "
                            f"data ptrs total: {total_data}")
            except Exception as e:
                logger.info(f"[WL3 room]   (ROM inspect failed: {e})")

        # ---- /testenemy: patch current wgid's custom slot on request ----
        if self._pending_testenemy is not None:
            label, target_slot = self._pending_testenemy
            self._pending_testenemy = None
            await self._apply_testenemy(ctx, label, w_obj_grp, target_slot)

        # ---- /vanillaenemies: patch the last-seen wgid immediately so
        # ---- the user's next entry into that room loads vanilla enemies.
        if self._pending_vanilla_enemies:
            self._pending_vanilla_enemies = False
            await self._apply_vanilla_enemies(ctx, self._last_seen_wgid)

        # ---- Item popup queue drain: fire next queued icon once the
        # ---- ROM's timer has expired, so each gets its full 3-sec window.
        await self._drain_popup_queue(ctx)

        # Bit 7 is set immediately after the color byte is written (set 7, [wLevelEndScreen]),
        # so the live value is 0x81–0x84, not 0x01–0x04.  Mask it off for comparison.
        color_byte = end_screen & 0x7F

        # ---- Detect chest opening: rising edge 0 → {1,2,3,4} (ignoring bit 7) ----
        # Always accumulate into _checked_locs even if not connected — sent on reconnect.
        if self._prev_end_screen == 0 and 1 <= color_byte <= 4:
            owlevel     = (w_level >> 3) + 1          # floor(wLevel / 8) + 1
            color_index = color_byte - 1              # 0=grey, 1=red, 2=green, 3=blue
            loc_id      = BASE_LOC_ID + (owlevel - 1) * 4 + color_index

            if loc_id not in self._checked_locs:
                self._checked_locs.add(loc_id)
                self._recent_check_times[loc_id] = time.time()
                color_name = ("Grey", "Red", "Green", "Blue")[color_index]
                logger.debug(f"[WL3] Chest opened — level {owlevel} {color_name} → AP loc {loc_id}")
                await self._show_sent_msg(ctx, loc_id)

        self._prev_end_screen = end_screen

        # ---- Detect key pickups: new bits set in wLevelKeys ----
        try:
            lk_raw = (await read(ctx.bizhawk_ctx, [(ADDR_LEVEL_KEYS_WRAM, 25, "WRAM")]))[0]
            for byte_idx in range(25):
                new_bits = (~self._prev_level_keys[byte_idx]) & lk_raw[byte_idx] & 0x0F
                for bit in range(4):
                    if new_bits & (1 << bit):
                        loc_id = KEY_BASE_LOC_ID + byte_idx * 4 + bit
                        if loc_id not in self._checked_locs:
                            self._checked_locs.add(loc_id)
                            self._recent_check_times[loc_id] = time.time()
                            color_name = ("Grey", "Red", "Green", "Blue")[bit]
                            logger.debug(f"[WL3] Key pickup — L{byte_idx+1} {color_name} → AP loc {loc_id}")
                            await self._show_sent_msg(ctx, loc_id)
            self._prev_level_keys = bytes(lk_raw)
        except RequestFailedError:
            pass

        # ---- Detect coin pickups: new bits set in wCoinFlags (coinsanity) ----
        # 25 bytes, one byte per level, 8 bits each = 200 musical coins.
        # Bit (level-1)*8 + spawn_idx is set on pickup by ROM
        # (SetCoinFlagFromCurObj). We only care about rising-edge bits.
        try:
            cf_raw = (await read(ctx.bizhawk_ctx, [(ADDR_COIN_FLAGS_WRAM, 25, "WRAM")]))[0]
            for byte_idx in range(25):
                new_bits = (~self._prev_coin_flags[byte_idx]) & cf_raw[byte_idx]
                if new_bits == 0:
                    continue
                for bit in range(COINS_PER_LEVEL):
                    if new_bits & (1 << bit):
                        loc_id = COIN_BASE_LOC_ID + byte_idx * COINS_PER_LEVEL + bit
                        if loc_id not in self._checked_locs:
                            self._checked_locs.add(loc_id)
                            self._recent_check_times[loc_id] = time.time()
                            logger.debug(f"[WL3] Coin pickup — L{byte_idx+1} #{bit+1} -> AP loc {loc_id}")
                            await self._show_sent_msg(ctx, loc_id)
            self._prev_coin_flags = bytes(cf_raw)
        except RequestFailedError:
            pass

        # ---- Detect coin-block pickups: new bits set in wColourCoinBlockFlags ----
        # 25 bytes, one byte per level, 8 bits each = up to 8 "always colour
        # coin" blocks per level (44 real across all levels; unused bits
        # never get set since FindColourCoinBlockIdx only matches real
        # table entries). Set by ObjInteraction_ColourCoin on pickup.
        # Gated on slot_data["coin_blocksanity"] so old seeds without the
        # option don't send unknown-location checks.
        if bool((ctx.slot_data or {}).get("coin_blocksanity", False)):
            try:
                ccb_raw = (await read(ctx.bizhawk_ctx,
                    [(ADDR_COLOUR_COIN_BLOCK_FLAGS_WRAM, 25, "WRAM")]))[0]
                for byte_idx in range(25):
                    new_bits = (~self._prev_colour_coin_block_flags[byte_idx]) & ccb_raw[byte_idx]
                    if new_bits == 0:
                        continue
                    for bit in range(COIN_BLOCK_SLOTS_PER_LEVEL):
                        if new_bits & (1 << bit):
                            loc_id = COIN_BLOCK_BASE_LOC_ID + byte_idx * COIN_BLOCK_SLOTS_PER_LEVEL + bit
                            if loc_id not in self._checked_locs:
                                self._checked_locs.add(loc_id)
                                self._recent_check_times[loc_id] = time.time()
                                logger.debug(f"[WL3] Coin block pickup — L{byte_idx+1} "
                                             f"#{bit+1} -> AP loc {loc_id}")
                                # Offline-friendly grant — same pattern as
                                # shop purchases: apply the item NOW from
                                # _loc_items so the player gets it even if
                                # the AP server is unreachable. Only grants
                                # OWN-world items; foreign items wait for
                                # the server round-trip. _grant_item is
                                # idempotent so the server's eventual echo
                                # is a no-op.
                                info = self._loc_items.get(loc_id) if self._loc_items else None
                                if info and info.get("player") == ctx.slot:
                                    ap_id = info.get("ap_id")
                                    if ap_id is not None:
                                        try:
                                            await self._grant_item(ctx, ap_id, silent=False)
                                            self._cached_received.add(ap_id)
                                        except Exception:
                                            logger.exception(
                                                f"[WL3] Offline coin-block grant failed "
                                                f"loc={loc_id} ap_id={ap_id}"
                                            )
                                await self._show_sent_msg(ctx, loc_id)
                self._prev_colour_coin_block_flags = bytes(ccb_raw)
            except RequestFailedError:
                pass

        # ---- Detect door signposts read: new bits set in wDoorSignFlags ----
        # One bit per door index (BlockFunc_ReadSign). Gated on
        # slot_data["door_signs"] so older seeds don't send unknown checks.
        # Own-world items are granted right away, as for coin blocks.
        if bool((ctx.slot_data or {}).get("door_signs", False)):
            try:
                ds_raw = (await read(ctx.bizhawk_ctx,
                    [(ADDR_DOOR_SIGN_FLAGS_WRAM, DOOR_FLAG_BYTES, "WRAM")]))[0]
                for byte_idx in range(DOOR_FLAG_BYTES):
                    new_bits = (~self._prev_door_sign_flags[byte_idx]) & ds_raw[byte_idx]
                    for bit in range(8):
                        if not new_bits & (1 << bit):
                            continue
                        loc_id = DOOR_SIGN_BASE_LOC_ID + byte_idx * 8 + bit
                        if loc_id in self._checked_locs:
                            continue
                        self._checked_locs.add(loc_id)
                        self._recent_check_times[loc_id] = time.time()
                        logger.debug(f"[WL3] Door sign read — door {byte_idx * 8 + bit} -> AP loc {loc_id}")
                        info = self._loc_items.get(loc_id) if self._loc_items else None
                        if info and info.get("player") == ctx.slot:
                            ap_id = info.get("ap_id")
                            if ap_id is not None:
                                try:
                                    await self._grant_item(ctx, ap_id, silent=False)
                                    self._cached_received.add(ap_id)
                                except Exception:
                                    logger.exception(
                                        f"[WL3] Offline door-sign grant failed "
                                        f"loc={loc_id} ap_id={ap_id}")
                                # The icon above Wario still shows, once the
                                # message box closes (the level is frozen
                                # until then, popup timer included).
                                popup_tid = self._resolve_popup_tid(ap_id)
                                if popup_tid >= 0:
                                    self._enqueue_item_popup(popup_tid)
                        # No in-game msg: the sign's own message box already
                        # told the player. Recording the loc also keeps the
                        # server's echo of the item from showing one.
                        self._shown_sent_locs.add(loc_id)
                self._prev_door_sign_flags = bytes(ds_raw)
            except RequestFailedError:
                pass

        # ---- Detect boss defeats: new bits set in wBossDefeatedFlags ----
        # 2 bytes, 10 bits total (one per boss). ROM SetBossDefeatedBit is
        # called from each boss's defeat handler; idempotent per bit. The
        # item-received popup handles the visual reward when the AP item
        # comes back through the network. Gated on slot_data["boss_defeats"]
        # so old seeds without the option don't send unknown-location checks.
        if bool((ctx.slot_data or {}).get("boss_defeats", False)):
            try:
                bd_raw = (await read(ctx.bizhawk_ctx, [(ADDR_BOSS_DEFEATED_FLAGS_WRAM, 2, "WRAM")]))[0]
                for byte_idx in range(2):
                    new_bits = (~self._prev_boss_defeated_flags[byte_idx]) & bd_raw[byte_idx]
                    if new_bits == 0:
                        continue
                    for bit in range(8):
                        if new_bits & (1 << bit):
                            boss_idx = byte_idx * 8 + bit
                            if boss_idx >= NUM_BOSSES:
                                continue
                            loc_id = BOSS_DEFEAT_BASE_LOC_ID + boss_idx
                            if loc_id not in self._checked_locs:
                                self._checked_locs.add(loc_id)
                                self._recent_check_times[loc_id] = time.time()
                                logger.debug(f"[WL3] Boss defeat — idx {boss_idx} -> AP loc {loc_id}")
                                await self._show_sent_msg(ctx, loc_id)
                                await self._trigger_item_popup(ctx, loc_id)
                self._prev_boss_defeated_flags = bytes(bd_raw)
            except RequestFailedError:
                pass

        # ---- Detect shop purchases: new bits set in wShopSlotsBought ----
        # 2 bytes, 10 bits (0-9) for the 10 shop AP location checks. ROM shop
        # UI sets the bit when the player confirms a purchase; idempotent per
        # bit. Gated on slot_data["shopsanity"] so old seeds without the
        # option don't send unknown-location checks.
        if bool((ctx.slot_data or {}).get("shopsanity", False)):
            try:
                ss_raw = (await read(ctx.bizhawk_ctx, [(ADDR_SHOP_SLOTS_BOUGHT_WRAM, 2, "WRAM")]))[0]
                for byte_idx in range(2):
                    new_bits = (~self._prev_shop_slots_bought[byte_idx]) & ss_raw[byte_idx]
                    if new_bits == 0:
                        continue
                    for bit in range(8):
                        if new_bits & (1 << bit):
                            slot_idx = byte_idx * 8 + bit
                            if slot_idx >= NUM_SHOP_SLOTS:
                                continue
                            loc_id = SHOP_BASE_LOC_ID + slot_idx
                            if loc_id not in self._checked_locs:
                                self._checked_locs.add(loc_id)
                                self._recent_check_times[loc_id] = time.time()
                                logger.debug(f"[WL3] Shop purchase — slot {slot_idx+1} -> AP loc {loc_id}")
                                # Offline-friendly grant: apply the item NOW
                                # from _loc_items (populated at connect from
                                # slot_data) so the player gets what they
                                # bought even if the AP server is unreachable.
                                # Only grants OWN-world items; foreign items
                                # still wait for the server round-trip when
                                # it reconnects. _grant_item is idempotent so
                                # the server's eventual item echo is a no-op.
                                info = self._loc_items.get(loc_id) if self._loc_items else None
                                if info and info.get("player") == ctx.slot:
                                    ap_id = info.get("ap_id")
                                    if ap_id is not None:
                                        try:
                                            await self._grant_item(ctx, ap_id, silent=False)
                                            self._cached_received.add(ap_id)
                                        except Exception:
                                            logger.exception(
                                                f"[WL3] Offline shop grant failed slot={slot_idx} ap_id={ap_id}"
                                            )
                                await self._show_sent_msg(ctx, loc_id)
                                await self._trigger_item_popup(ctx, loc_id)
                self._prev_shop_slots_bought = bytes(ss_raw)
            except RequestFailedError:
                pass

            # ---- Per-slot shop hint on A-press (beacon-driven) ----
            # ROM increments wShopAPressCounter and writes the slot idx
            # into wShopAPressSlot on every A press inside the shop UI
            # (building.asm's .a_btn → .shop_buy path). Client polls both:
            # if the counter changed since last tick, we scout that slot
            # (create_as_hint=2). This survives the polling gap that
            # rising-edge wJoypadPressed reads miss (wJoypadPressed is
            # set for one frame; client only polls every few frames).
            # Cache scouted slots per-shop-visit so re-A-pressing the
            # same slot doesn't spam the server.
            try:
                r = await read(ctx.bizhawk_ctx, [
                    (ADDR_SHOP_MODE_WRAM,            1, "WRAM"),
                    (ADDR_SHOP_APRESS_COUNTER_WRAM,  1, "WRAM"),
                    (ADDR_SHOP_APRESS_SLOT_WRAM,     1, "WRAM"),
                ])
                sm     = r[0][0]
                cntr   = r[1][0]
                slot   = r[2][0]
                if sm == SHOP_MODE_MAGIC and cntr != self._prev_shop_apress_counter \
                        and 0 <= slot < NUM_SHOP_SLOTS \
                        and slot not in self._shop_scouted_slots:
                    loc_id = SHOP_BASE_LOC_ID + slot
                    if loc_id not in self._checked_locs:
                        try:
                            await ctx.send_msgs([{
                                "cmd": "LocationScouts",
                                "locations": [loc_id],
                                "create_as_hint": 2,
                            }])
                            self._shop_scouted_slots.add(slot)
                            logger.debug(f"[WL3] Shop A-press scout — slot {slot+1} -> loc {loc_id}")
                        except Exception as e:
                            logger.warning(f"[WL3] Shop A-press scout failed: {e}")
                    else:
                        self._shop_scouted_slots.add(slot)
                self._prev_shop_apress_counter = cntr
                # Reset scouted set on shop exit so a fresh visit next time
                # can re-scout (in case the player forgot the earlier hint).
                if sm != SHOP_MODE_MAGIC and self._prev_shop_mode == SHOP_MODE_MAGIC:
                    self._shop_scouted_slots.clear()
                self._prev_shop_mode = sm
            except RequestFailedError:
                pass

        # ---- Detect chest pickups via wOpenedChests (non-stop mode fallback) ----
        # In non-stop mode wLevelEndScreen is cleared same-frame, so the rising-edge
        # check above may miss it. Also detect newly set bits in wOpenedChests.
        # Skip while in the Temple (THE_TEMPLE = $C8, wLevel>>3 = 25) — text
        # decompression overflows into wOpenedChests at $DE00, writing garbage.
        is_temple = w_level >= 0xC8  # THE_TEMPLE and above
        if not is_temple:
            try:
                oc_raw = (await read(ctx.bizhawk_ctx, [(ADDR_OPENED_CHESTS_WRAM, 13, "WRAM")]))[0]
                # Count new bits — if too many at once, it's Temple overflow corruption.
                total_new = 0
                for byte_idx in range(13):
                    new_bits = (~self._prev_opened_chests[byte_idx]) & oc_raw[byte_idx] & 0xFF
                    total_new += bin(new_bits).count('1')
                if total_new <= 4:  # at most 4 chests per level
                    for byte_idx in range(13):
                        new_bits = (~self._prev_opened_chests[byte_idx]) & oc_raw[byte_idx] & 0xFF
                        if new_bits:
                            for bit in range(8):
                                if new_bits & (1 << bit):
                                    loc_index = byte_idx * 8 + bit
                                    if loc_index < 100:
                                        loc_id = BASE_LOC_ID + loc_index
                                        if loc_id not in self._checked_locs:
                                            self._checked_locs.add(loc_id)
                                            self._recent_check_times[loc_id] = time.time()
                                            owlevel = loc_index // 4 + 1
                                            color_name = ("Grey", "Red", "Green", "Blue")[loc_index & 3]
                                            logger.debug(f"[WL3] wOpenedChests new bit — L{owlevel} {color_name} → AP loc {loc_id}")
                                            await self._show_sent_msg(ctx, loc_id)
                self._prev_opened_chests = bytes(oc_raw)
            except RequestFailedError:
                pass

        # Refresh unlock flags from cache if we have any received items.
        # If cache is empty (never connected this session) the ROM handles it from SRAM.
        if self._cached_received:
            await self._update_level_unlocks_cached(ctx)

        # ---- Restore wLevelKeys from checked locations (works offline too) ----
        await self._update_level_keys(ctx)

        # ---- Flush message queue (one at a time, only in-level) ----
        await self._flush_msg_queue(ctx)

        if ctx.server is None or ctx.slot is None:
            return

        # Register /levels command once
        if not self._cmd_registered and hasattr(ctx, "command_processor"):
            ctx.command_processor.commands["levels"] = lambda *_: self._show_unlocked_levels(ctx)
            ctx.command_processor.commands["skip"] = lambda *_: self._skip_messages()
            ctx.command_processor.commands["keys"] = lambda *_: self._show_keys()
            # Debug commands — disabled in public builds. Uncomment to re-enable.
            # ctx.command_processor.commands["roomdebug"] = lambda *_: self._toggle_room_debug()
            # ctx.command_processor.commands["debugtracker"] = lambda *_: self._toggle_tracker_debug()
            # ctx.command_processor.commands["msgdump"] = lambda *_: self._toggle_msg_debug()
            # ctx.command_processor.commands["mt"] = lambda *args: self._mt_command(
            #     tuple(a for a in args if isinstance(a, str)))
            # ctx.command_processor.commands["testenemy"] = lambda *args: self._testenemy_command(
            #     tuple(a for a in args if isinstance(a, str)))
            ctx.command_processor.commands["vanillaenemies"] = lambda *_: self._vanillaenemies_command()
            ctx.command_processor.commands["where"] = lambda *_: self._where_command(ctx)
            ctx.command_processor.commands["defaulttracking"] = lambda *_: self._tracking_command("default")
            ctx.command_processor.commands["roomtracking"] = lambda *_: self._tracking_command("room")
            ctx.command_processor.commands["notracking"] = lambda *_: self._tracking_command("off")
            ctx.command_processor.commands["ccb"] = lambda *_: self._ccb_debug_command(ctx)
            ctx.command_processor.commands["enemizerlog"] = lambda *_: self._enemizerlog_command(ctx)
            # ctx.command_processor.commands["dbgtreasures"] = lambda *args: self._dbgtreasures_command(
            #     ctx, tuple(a for a in args if isinstance(a, str)))
            # ctx.command_processor.commands["setwlevel"] = lambda *args: self._setwlevel_command(
            #     ctx, tuple(a for a in args if isinstance(a, str)))
            self._cmd_registered = True
            # Load persisted marks lazily on first tick after connect so the
            # working directory is settled (BizHawkClient sets cwd during
            # its startup dance).
            self._load_manual_marks()

        # ---- Seed _checked_locs from wOpenedChests on first server connection ----
        # The ROM now writes wOpenedChests on every chest open and it's saved to SRAM,
        # so it accurately reflects ALL offline checks including gem/crest placeholders.
        # Also seed coin checks from wCoinFlags so coins collected offline get sent
        # on first connect.
        if not self._seeded_from_wram:
            try:
                oc_raw = (await read(ctx.bizhawk_ctx, [(ADDR_OPENED_CHESTS_WRAM, 13, "WRAM")]))[0]
                for loc_index in range(100):
                    if oc_raw[loc_index >> 3] & (1 << (loc_index & 7)):
                        self._checked_locs.add(BASE_LOC_ID + loc_index)
                cf_raw = (await read(ctx.bizhawk_ctx, [(ADDR_COIN_FLAGS_WRAM, 25, "WRAM")]))[0]
                for byte_idx in range(25):
                    for bit in range(COINS_PER_LEVEL):
                        if cf_raw[byte_idx] & (1 << bit):
                            self._checked_locs.add(COIN_BASE_LOC_ID + byte_idx * COINS_PER_LEVEL + bit)
                self._prev_coin_flags = bytes(cf_raw)
                if bool((ctx.slot_data or {}).get("boss_defeats", False)):
                    bd_raw = (await read(ctx.bizhawk_ctx, [(ADDR_BOSS_DEFEATED_FLAGS_WRAM, 2, "WRAM")]))[0]
                    for boss_idx in range(NUM_BOSSES):
                        if bd_raw[boss_idx >> 3] & (1 << (boss_idx & 7)):
                            self._checked_locs.add(BOSS_DEFEAT_BASE_LOC_ID + boss_idx)
                    self._prev_boss_defeated_flags = bytes(bd_raw)
                if bool((ctx.slot_data or {}).get("shopsanity", False)):
                    ss_raw = (await read(ctx.bizhawk_ctx, [(ADDR_SHOP_SLOTS_BOUGHT_WRAM, 2, "WRAM")]))[0]
                    for slot_idx in range(NUM_SHOP_SLOTS):
                        if ss_raw[slot_idx >> 3] & (1 << (slot_idx & 7)):
                            self._checked_locs.add(SHOP_BASE_LOC_ID + slot_idx)
                    self._prev_shop_slots_bought = bytes(ss_raw)
                if bool((ctx.slot_data or {}).get("coin_blocksanity", False)):
                    ccb_raw = (await read(ctx.bizhawk_ctx,
                        [(ADDR_COLOUR_COIN_BLOCK_FLAGS_WRAM, 25, "WRAM")]))[0]
                    for byte_idx in range(25):
                        for bit in range(COIN_BLOCK_SLOTS_PER_LEVEL):
                            if ccb_raw[byte_idx] & (1 << bit):
                                self._checked_locs.add(
                                    COIN_BLOCK_BASE_LOC_ID + byte_idx * COIN_BLOCK_SLOTS_PER_LEVEL + bit)
                    self._prev_colour_coin_block_flags = bytes(ccb_raw)
                if bool((ctx.slot_data or {}).get("door_signs", False)):
                    ds_raw = (await read(ctx.bizhawk_ctx,
                        [(ADDR_DOOR_SIGN_FLAGS_WRAM, DOOR_FLAG_BYTES, "WRAM")]))[0]
                    for door_idx in range(DOOR_FLAG_BYTES * 8):
                        if ds_raw[door_idx >> 3] & (1 << (door_idx & 7)):
                            self._checked_locs.add(DOOR_SIGN_BASE_LOC_ID + door_idx)
                    self._prev_door_sign_flags = bytes(ds_raw)
                self._seeded_from_wram = True
                logger.debug(f"[WL3] Seeded {len(self._checked_locs)} offline checks from wOpenedChests + wCoinFlags")
                self._levels_shown = False  # trigger auto-print after items are processed
            except RequestFailedError:
                pass  # retry next poll

        # ---- Send any pending location checks (including those collected offline) ----
        server_checked = set(getattr(ctx, "checked_locations", None) or set())
        pending = self._checked_locs - server_checked
        if pending:
            await ctx.send_msgs([{"cmd": "LocationChecks", "locations": list(pending)}])

        # Track combined mode and location items from slot data.
        # Overworld combine = 1 or 3 (both). Used to detect level-unlock mode.
        _ci = (ctx.slot_data or {}).get("combined_items", 0)
        self._combined_unlocks = _ci in (1, 3)
        if not self._loc_items and ctx.slot_data:
            self._loc_items = {int(k): v for k, v in (ctx.slot_data.get("loc_items") or {}).items()}
        self._in_game_msgs = int((ctx.slot_data or {}).get("in_game_messages", 0))

        # ---- DeathLink: register tag with the server once per session ----
        # slot_data["death_link"] is the player's opt-in. When true, we tell
        # the server we want to receive deaths, and we'll also broadcast our
        # own. ROM-side ObjInteraction_Jamano / golf bogey set wForceGameOver
        # which trips wState=$0C; the watcher below detects that edge and
        # sends a Bounce with tag "DeathLink".
        if not self._death_link_tag_sent and ctx.slot_data:
            self._death_link_enabled = bool(ctx.slot_data.get("death_link", False))
            if self._death_link_enabled:
                if "DeathLink" not in ctx.tags:
                    ctx.tags.add("DeathLink")
                    await ctx.send_msgs([{
                        "cmd": "ConnectUpdate",
                        "tags": list(ctx.tags),
                    }])
            self._death_link_tag_sent = True

        # ---- DeathLink: deliver pending inbound death to ROM ----
        # Set by on_package when a Bounced DeathLink packet arrives. Writing
        # wForceGameOver=1 is what tells the ROM main state poll to flip
        # wState to ST_GAME_OVER on the next tick.
        if self._force_game_over_pending:
            try:
                await write(ctx.bizhawk_ctx, [
                    (ADDR_FORCE_GAME_OVER_WRAM, bytes([1]), "WRAM"),
                ])
                self._force_game_over_pending = False
            except RequestFailedError:
                pass  # try again next tick

        # ---- DeathLink: detect local Game Over and broadcast ----
        # wState transitions to $0C (ST_GAME_OVER) when:
        #   - the player gets grabbed (DeathMode >= 1) and ROM forces a death,
        #   - the player bogeys golf (DeathMode == 2) and ROM forces a death,
        #   - or we ourselves wrote wForceGameOver in response to a received
        #     DeathLink (in which case _suppress_next_send is True so we don't
        #     loop the death back).
        if self._death_link_enabled:
            try:
                cur_state = (await read(ctx.bizhawk_ctx, [(ADDR_STATE_WRAM, 1, "WRAM")]))[0][0]
            except RequestFailedError:
                cur_state = self._prev_state
            ST_GAME_OVER = 0x0C
            if cur_state == ST_GAME_OVER and self._prev_state != ST_GAME_OVER:
                if self._suppress_next_send:
                    self._suppress_next_send = False
                else:
                    src = ctx.player_names.get(ctx.slot, "Wario") if ctx.player_names else "Wario"
                    await ctx.send_msgs([{
                        "cmd": "Bounce",
                        "tags": ["DeathLink"],
                        "data": {
                            "time": time.time(),
                            "source": src,
                            "cause": f"{src} got Game Over'd.",
                        },
                    }])
            self._prev_state = cur_state


        # If AP server reset the items list, sync handler index down to match.
        # _update_level_unlocks_cached restores all treasure bits from _cached_received.
        if len(ctx.items_received) < self._items_handled:
            self._items_handled = len(ctx.items_received)
            # Recount progressive items from scratch after a server reset.
            self._prog_counts = {}
            for net_item in ctx.items_received:
                if net_item.item in PROGRESSIVE_ITEMS or net_item.item in (PROGRESSIVE_VAMPIRE_AP_ID, ROLL_FORM_AP_ID):
                    self._prog_counts[net_item.item] = self._prog_counts.get(net_item.item, 0) + 1

        # ---- Lazy-load the persistent "already-shown item index" from SRAM ----
        # sMsgShownIndex (SRAM $A06D, 2 bytes u16 LE) survives client restarts
        # via the ROM's save file. On first tick after connect, read it. Items
        # with items_received index < baseline get their msg banner skipped
        # (bits/traps still apply — this is msg-only). Written back below as
        # items are processed. Reads that fail (e.g. SRAM not yet ready) leave
        # baseline at 0 for this tick; retried next tick.
        #
        # 2026-11-24: the counter now lives on the SERVER (data storage key
        # wl3_msg_shown_<team>_<slot>), because the index counts the room's
        # item list and the save file is the wrong place for it: loading a
        # savestate rewinds SRAM (and the old code never wrote the right
        # value back, so the next session replayed every banner since that
        # savestate), an unflushed SaveRAM loses it, and a new save starts
        # with junk in it. SRAM is now only read, once, for a game that was
        # already under way when this changed (nothing stored yet), and only
        # believed if it isn't ahead of the room's item list.
        # Until the server has answered, no items are handled (a tick or two).
        if self._msg_shown_baseline is None and ctx.slot is not None:
            key = f"wl3_msg_shown_{ctx.team}_{ctx.slot}"
            if self._msg_shown_requested != key:
                self._msg_shown_requested = key
                self._msg_shown_reply_ready = False
                try:
                    await ctx.send_msgs([{"cmd": "Get", "keys": [key]}])
                except Exception:
                    self._msg_shown_requested = None    # ask again next tick
            elif self._msg_shown_reply_ready:
                if self._msg_shown_reply is not None:
                    self._msg_shown_baseline = self._msg_shown_reply
                else:
                    try:
                        sram = (await read(ctx.bizhawk_ctx,
                            [(ADDR_MSG_SHOWN_INDEX_SRAM, 2, "SRAM")]))[0]
                        old = sram[0] | (sram[1] << 8)
                        self._msg_shown_baseline = old if old <= len(ctx.items_received) else 0
                    except RequestFailedError:
                        pass                            # retry next tick

        # ---- Grant any newly received items ----
        # `_caught_up` is False on the first call after a (re)connect — items
        # currently in items_received are "catch-up". For those we suppress
        # trap re-fires (the `silent` flag below); we ALSO suppress the msg
        # banner if this catch-up item's index is below sMsgShownIndex (i.e.,
        # already shown in a previous session).
        catch_up_boundary = len(ctx.items_received) if not self._caught_up else self._items_handled

        items_ready = self._msg_shown_baseline is not None
        while items_ready and self._items_handled < len(ctx.items_received):
            is_catch_up = self._items_handled < catch_up_boundary
            net_item = ctx.items_received[self._items_handled]
            ap_id = net_item.item
            self._cached_received.add(ap_id)
            if ap_id in PROGRESSIVE_ITEMS or ap_id in (PROGRESSIVE_VAMPIRE_AP_ID, ROLL_FORM_AP_ID):
                self._prog_counts[ap_id] = self._prog_counts.get(ap_id, 0) + 1
            # silent=True on catch-up batch only suppresses trap dispatch;
            # idempotent bit-sets (treasures, keys, transforms) still apply.
            # Own-world trap pickups are ALSO silenced — the ROM's offline
            # TrapChestTable / TrapKeyTable / TrapCoinTable already fired
            # the trap when the location was opened, so delivering it via
            # the client too would fire it twice (very visible with
            # PERFECT Trap; subtler but still wrong with Fire/Yarn/etc.).
            # Server-issued traps (!getitem, hint resolutions, etc.) carry
            # location <= 0 — those still need to be delivered live since
            # there's no offline pickup to have already fired them.
            is_own_trap = (ap_id in TRAP_AP_IDS
                           and net_item.player == ctx.slot
                           and net_item.location > 0)
            await self._grant_item(ctx, ap_id,
                                   silent=is_catch_up or is_own_trap)

            # Crest coin grant. ROM's GrantTreasureByID already granted coins
            # if this crest came from a real check I opened locally (chest,
            # coin, or boss). For any OTHER source — foreign player sent it,
            # !getitem, precollected start, hint reward — the ROM path never
            # ran, so client must grant. Same "own real check" guard as the
            # skip_msg / trap-dedup logic below.
            crest_tid = ap_id - BASE_ITEM_ID
            if crest_tid in CREST_COIN_GRANTS:
                own_real_check = (net_item.player == ctx.slot
                                  and getattr(net_item, "location", 0) > 0)
                if not own_real_check:
                    await self._add_coins(ctx, CREST_COIN_GRANTS[crest_tid])
            try:
                # Apply the in-game-messages filter for incoming items.
                # Mode 0 (Everything): always show.
                # Mode 1 (Progression): only Progression-flagged items show.
                #   net_item.flags bit 0 (= 1) is Progression per AP spec.
                # Mode 2 (Nothing): never show.
                show_received = True
                if self._in_game_msgs == 2:
                    show_received = False
                elif self._in_game_msgs == 1:
                    show_received = bool(getattr(net_item, "flags", 0) & 1)
                if show_received:
                    item_name = ctx.item_names.lookup_in_game(ap_id) if ctx.item_names else f"ITEM {ap_id}"
                    popup_tid = self._resolve_popup_tid(ap_id)
                    # -1 sentinel from _resolve_popup_tid means "no icon"
                    # (e.g. individual keys — no matching sprite exists).
                    if popup_tid < 0:
                        popup_tid = None
                    sender = net_item.player
                    # OWN-item receipt suppression: for an own item that we
                    # actually scraped locally this session (opened the chest,
                    # grabbed the coin, etc.), _show_sent_msg already fired
                    # the msg and recorded the loc in _shown_sent_locs. Skip
                    # the duplicate here. For own items the server pushed
                    # WITHOUT a local scrape (/send_location, /getitem,
                    # starting inventory, hint reward, !release — all have
                    # loc <= 0 OR loc > 0 but not in the set), fall through
                    # so the msg DOES fire. IMPORTANT: skip only the msg,
                    # not the loop iteration — `self._items_handled += 1`
                    # runs after this try, so a `continue` would hang the
                    # loop on the same item forever.
                    loc = getattr(net_item, "location", 0)
                    skip_msg = (sender == ctx.slot
                                and loc > 0
                                and loc in self._shown_sent_locs)
                    # 2026-08-27 — persistent already-shown gate. If this
                    # item's index sits below sMsgShownIndex (from SRAM),
                    # we already showed its msg in a prior session. Skip
                    # the banner (bits/traps already handled above). Root
                    # fix for the /skip workaround.
                    if (self._msg_shown_baseline is not None
                            and self._items_handled < self._msg_shown_baseline):
                        skip_msg = True
                    if not skip_msg:
                        if sender != ctx.slot and ctx.player_names:
                            sender_name = ctx.player_names.get(sender, f"P{sender}")
                            await self._show_msg(ctx, f"{item_name} FROM {sender_name}", tid=popup_tid)
                        else:
                            await self._show_msg(ctx, item_name, tid=popup_tid)
            except Exception:
                pass
            self._items_handled += 1

        # ---- Persist the high-water mark on the server so future sessions
        # ---- skip the msg banner for items already shown ("max": it can
        # ---- only ever go up, whatever order writes arrive in).
        if (self._msg_shown_baseline is not None
                and self._items_handled > self._msg_shown_baseline):
            try:
                await ctx.send_msgs([{
                    "cmd": "Set",
                    "key": self._msg_shown_requested,
                    "default": 0,
                    "want_reply": False,
                    "operations": [{"operation": "max", "value": self._items_handled}],
                }])
                self._msg_shown_baseline = self._items_handled
            except Exception:
                pass                                    # retry next tick

        if items_ready and not self._caught_up:
            self._caught_up = True

        # Keep cache in sync with full server list
        for net_item in ctx.items_received:
            self._cached_received.add(net_item.item)

        # Auto-print unlocked levels once after first connect + items processed
        if not self._levels_shown and self._seeded_from_wram:
            self._show_unlocked_levels(ctx)
            self._levels_shown = True

        # ---- Victory detection: wGameModeFlags bit 0 = MODE_GAME_CLEARED ----
        if not self._goal_sent:
            try:
                mode_byte = (await read(ctx.bizhawk_ctx, [(ADDR_GAME_MODE, 1, "System Bus")]))[0][0]
                if mode_byte & 0x01:  # MODE_GAME_CLEARED
                    await ctx.send_msgs([{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}])
                    self._goal_sent = True
                    logger.info("[WL3] Goal achieved — final boss defeated!")
            except RequestFailedError:
                pass

        # ---- Flush any queued traps (only when ROM slot is empty) ----
        if self._trap_queue:
            try:
                cur = (await read(ctx.bizhawk_ctx, [(ADDR_PENDING_TRAP_WRAM, 1, "WRAM")]))[0][0]
                if cur == 0:
                    trap_id = self._trap_queue.pop(0)
                    # Set the lock flag *before* the trap ID so ROM can never
                    # observe wPendingTrap non-zero with the lock still cleared.
                    await write(ctx.bizhawk_ctx, [
                        (ADDR_TRANSFORM_FROM_TRAP_WRAM, bytes([1]), "WRAM"),
                        (ADDR_PENDING_TRAP_WRAM, bytes([trap_id]), "WRAM"),
                    ])
                    logger.debug(f"[WL3] Wrote trap 0x{trap_id:02X} to wPendingTrap (locked)")
            except RequestFailedError:
                pass

        # ---- Poll Golf Building par-hint trigger ----
        # ROM sets wParHintRequest=1 in GolfHoleState_Cleared when the player
        # clears a hole in the Golf Building at par-or-better (frequency rules
        # per the ROM GolfParHintFrequencyOpt byte). Client picks an unhinted
        # location matching the configured GolfParHints mode and force-hints
        # it via LocationScouts, then clears the flag.
        await self._process_par_hint_trigger(ctx)

        # ---- Update opened-chest bitmask in WRAM ----
        await self._update_opened_chests(ctx)

        # ---- Same for keys, coins, coin blocks, door signs and shop slots ----
        await self._update_collected_flags(ctx)

        # ---- Re-sync transform unlock bits ----
        # WRAM gets cleared when the player goes to title and reloads, wiping
        # wTransformUnlocks/2. Rebuild the bits from cached_received every tick
        # so reload doesn't lose progress. Idempotent — only writes if changed.
        await self._resync_transform_unlocks(ctx)

        # ---- Tracker autotabbing: publish current level to DataStorage ----
        await self._publish_current_level(ctx)
        await self._publish_bosses_beaten(ctx)

    # ------------------------------------------------------------------
    # Item granting helpers
    # ------------------------------------------------------------------

    async def _grant_item(self, ctx: "BizHawkClientContext", ap_id: int, silent: bool = False) -> None:
        """Resolve an AP item ID to treasure ID(s) and apply them to the game.

        When `silent` is True (catch-up after a (re)connect), the trap queue
        is skipped so old traps don't re-fire. All other grants are
        idempotent bit-sets and run normally so the inventory stays consistent.
        """
        if ap_id in TRAP_AP_IDS:
            if silent:
                logger.debug(f"[WL3] Trap AP {ap_id} skipped (catch-up)")
                return
            trap_id = TRAP_AP_IDS[ap_id]
            self._trap_queue.append(trap_id)
            logger.debug(f"[WL3] Trap AP {ap_id} queued → ROM trap 0x{trap_id:02X}")
            return
        if ap_id == PROGRESSIVE_VAMPIRE_AP_ID:
            # 1st receipt sets Vampire (bit 1); 2nd sets Bat (bit 6).
            # Use cumulative receipt count from _prog_counts — NOT current WRAM
            # state — because the ROM may have already granted Vampire when the
            # player collected the in-game chest, and reading "vampire already
            # set" would then incorrectly grant Bat on the AP receipt.
            count = self._prog_counts.get(PROGRESSIVE_VAMPIRE_AP_ID, 0)
            cur = (await read(ctx.bizhawk_ctx, [(ADDR_TRANSFORM_UNLOCKS_WRAM, 1, "WRAM")]))[0][0]
            new = cur
            if count >= 1:
                new |= (1 << 1)
            if count >= 2:
                new |= (1 << 6)
            if new != cur:
                await write(ctx.bizhawk_ctx, [(ADDR_TRANSFORM_UNLOCKS_WRAM, bytes([new]), "WRAM")])
            logger.debug(f"[WL3] Progressive Vampire #{count} → wTransformUnlocks 0x{new:02X}")
            return
        if ap_id in TRANSFORM_UNLOCK_AP_IDS:
            # Set one or more bits in wTransformUnlocks / wTransformUnlocks2.
            for byte_idx, bit_idx in TRANSFORM_UNLOCK_AP_IDS[ap_id]:
                addr = ADDR_TRANSFORM_UNLOCKS_WRAM if byte_idx == 0 else ADDR_TRANSFORM_UNLOCKS2_WRAM
                cur = (await read(ctx.bizhawk_ctx, [(addr, 1, "WRAM")]))[0][0]
                new = cur | (1 << bit_idx)
                # Second Roll Form. Counted from what was received, not from
                # the game's bits: the ROM may have set bit 5 itself already.
                if (ap_id == ROLL_FORM_AP_ID and byte_idx == 1
                        and self._prog_counts.get(ROLL_FORM_AP_ID, 0) >= 2):
                    new |= 1 << ROLL_FORM_AIR_BIT
                if new != cur:
                    await write(ctx.bizhawk_ctx, [(addr, bytes([new]), "WRAM")])
            logger.debug(f"[WL3] Transform unlock AP {ap_id} applied")
            return
        if ap_id in PROGRESSIVE_ITEMS:
            # ROM fully handles progressive ability progression via treasure_clear.asm.
            # Client must not write these bits — doing so before a chest is opened
            # would cause the ROM's upgrade logic to fire prematurely.
            pass
        elif ap_id in COMBINED_GRANTS:
            for tid in COMBINED_GRANTS[ap_id]:
                logger.debug(f"[WL3] Combined AP {ap_id} → treasure 0x{tid:02X}")
                await self._apply_treasure(ctx, tid)
        elif BASE_ITEM_ID < ap_id <= BASE_ITEM_ID + 100:
            tid = ap_id - BASE_ITEM_ID
            logger.debug(f"[WL3] Item AP {ap_id} → treasure 0x{tid:02X}")
            await self._apply_treasure(ctx, tid)
        elif ROOM_KEY_BASE_ITEM_ID <= ap_id < ROOM_KEY_BASE_ITEM_ID + 136:
            # Door keys ("N1 - Door A Key" etc.) — set the door's bit in
            # wDoorKeyFlags. The ROM also sets it on physical pickup; this
            # covers delivery from anywhere else.
            door_idx = ap_id - ROOM_KEY_BASE_ITEM_ID
            addr = ADDR_DOOR_KEY_FLAGS_WRAM + (door_idx >> 3)
            cur = (await read(ctx.bizhawk_ctx, [(addr, 1, "WRAM")]))[0][0]
            new = cur | (1 << (door_idx & 7))
            if new != cur:
                await write(ctx.bizhawk_ctx, [(addr, bytes([new]), "WRAM")])
            logger.debug(f"[WL3] Door key AP {ap_id} → wDoorKeyFlags door {door_idx}")
        elif COMPASS_BASE_ITEM_ID <= ap_id < COMPASS_BASE_ITEM_ID + 25:
            # Compasses ("N1 - Compass" etc.) - the level's bit in
            # wHudItemFlags: its check counter shows from now on.
            level = ap_id - COMPASS_BASE_ITEM_ID
            addr = ADDR_HUD_ITEM_FLAGS_WRAM + (level >> 3)
            cur = (await read(ctx.bizhawk_ctx, [(addr, 1, "WRAM")]))[0][0]
            new = cur | (1 << (level & 7))
            if new != cur:
                await write(ctx.bizhawk_ctx, [(addr, bytes([new]), "WRAM")])
            logger.debug(f"[WL3] Compass AP {ap_id} → wHudItemFlags level {level}")
        elif KEY_BASE_ITEM_ID <= ap_id < KEY_BASE_ITEM_ID + 100:
            key_index = ap_id - KEY_BASE_ITEM_ID
            owlevel_minus1 = key_index >> 2   # // 4
            color = key_index & 3
            color_name = ("Grey", "Red", "Green", "Blue")[color]
            logger.debug(f"[WL3] Key item AP {ap_id} → L{owlevel_minus1+1} {color_name} key")
            await self._set_key_bit(ctx, owlevel_minus1, color)
        elif KEYRING_BASE_ITEM_ID <= ap_id < KEYRING_BASE_ITEM_ID + 25:
            owlevel_minus1 = ap_id - KEYRING_BASE_ITEM_ID
            logger.debug(f"[WL3] Keyring AP {ap_id} → L{owlevel_minus1+1} (all 4 keys)")
            for color in range(4):
                await self._set_key_bit(ctx, owlevel_minus1, color)
            # Signal ROM to show key portrait on clear screen if a chest is active
            try:
                cur_end = (await read(ctx.bizhawk_ctx, [(ADDR_END_SCREEN, 1, "System Bus")]))[0][0]
                chest_color = cur_end & 0x7F  # strip bit 7
                if 1 <= chest_color <= 4:
                    await write(ctx.bizhawk_ctx, [(ADDR_CHEST_AP_KEY, bytes([chest_color]), "WRAM")])
                    logger.debug(f"[WL3] wChestAPKey={chest_color} (key portrait for chest color {chest_color})")
            except RequestFailedError:
                pass

    @staticmethod
    def _encode_msg(text: str, punctuation: bool = False) -> bytes:
        """Convert a string to glyph indices for the OAM-sprite message
        renderer. MsgAssignAndLoad in ROM allocates VRAM slots dynamically
        per unique glyph — the ROM buffer holds indices, not tile IDs.
        Layout matches MsgFontTiles order:
            A..Z = 0..25, 0..9 = 26..35, space = 36, '-' = 37, '&' = 38,
            '.' = 39, apostrophe = 40.
        The last two only with `punctuation` (a ROM with the message box:
        it shows a glyph it doesn't have as a space; older ROMs don't
        check). Unknown chars render as space (36)."""
        out = bytearray()
        for ch in text.upper()[:90]:
            if 'A' <= ch <= 'Z':
                out.append(ord(ch) - ord('A'))
            elif '0' <= ch <= '9':
                out.append(26 + ord(ch) - ord('0'))
            elif ch == '-':
                out.append(37)
            elif ch == '&':
                out.append(38)
            elif ch == '.' and punctuation:
                out.append(39)
            elif ch in "'’‘`" and punctuation:
                out.append(40)
            else:
                out.append(36)
        return bytes(out)

    async def _show_sent_msg(self, ctx: "BizHawkClientContext", loc_id: int) -> None:
        """Msg for a location the player just checked. Dispatches on the
        owning player of the item at that location:
          - Own item → just the treasure name (chest animation already
            shows the pickup sprite; no icon popup needed).
          - Other player's item → 'SENT X TO Y' with icon popup.
        Skips silently if the location isn't in _loc_items (offline mode
        or unknown loc) or msgs are off."""
        if not self._loc_items or loc_id not in self._loc_items:
            return
        if self._in_game_msgs == 2:
            return  # msgs off
        info = self._loc_items[loc_id]
        item_name = info["item"]
        # Record that we fired a msg for this loc so the item-receive
        # path knows to skip its own duplicate when the server echoes
        # the item back. /send_location on an un-opened loc never
        # reaches this function, so its loc stays OUT of the set and
        # the item-receive msg DOES fire.
        self._shown_sent_locs.add(loc_id)
        if info["player"] == ctx.slot:
            await self._show_msg(ctx, item_name)
            return
        # Item for another player — msg only, no icon-above-Wario.
        # The icon would either mismatch the other player's actual item
        # graphic (their item isn't in our ROM) or fall back to the
        # generic gift-box tile, which reads as "you got a gift" and
        # confuses the intent of a SENT msg.
        player_name = ctx.player_names.get(info["player"], f"P{info['player']}") if ctx.player_names else f"P{info['player']}"
        await self._show_msg(ctx, f"SENT {item_name} TO {player_name}")

    async def _trigger_item_popup(self, ctx: "BizHawkClientContext", loc_id: int) -> None:
        """Kick off the icon-above-Wario popup for a location the player
        just checked. Only fires when the location holds an OWN-world item
        (so the sprite in the corner shows the treasure they got). For
        items sent to another player, _show_sent_msg already ties its own
        popup to the SENT message text — firing here would double-pop."""
        info = self._loc_items.get(loc_id) if self._loc_items else None
        if not info or info.get("player") != ctx.slot:
            return
        tid = 0
        data = ITEM_TABLE.get(info["item"])
        if data is not None:
            first_tid = data.tier_ids[0] if data.tier_ids else None
            if isinstance(first_tid, int) and (0 <= first_tid <= 0x65 or first_tid in (0x74, 0x76)):
                tid = first_tid   # a treasure, the door key icon or the compass
        self._enqueue_item_popup(tid)

    # Form (TRANSFORM_UNLOCK_ITEMS) — tier_ids there stores (byte_idx, bit_idx)
    # pairs for the wTransformUnlocks bits, NOT a treasure_id, so we can't
    # read it directly. Map each Form's AP ID to its TREASURE_*_FORM tid
    # ($67-$72 per treasure_constants.asm).
    _FORM_AP_TO_TID = {
        BASE_ITEM_ID + 500 + 0:  0x67,  # Zombie Form
        BASE_ITEM_ID + 500 + 2:  0x71,  # Puffy Form
        BASE_ITEM_ID + 500 + 3:  0x70,  # Flat Form
        BASE_ITEM_ID + 500 + 4:  0x6a,  # Invisible Form
        BASE_ITEM_ID + 500 + 5:  0x6b,  # Fat Form
        BASE_ITEM_ID + 500 + 7:  0x6f,  # Ice Skatin' Form
        BASE_ITEM_ID + 500 + 8:  0x6d,  # Bouncy Form
        BASE_ITEM_ID + 500 + 9:  0x6e,  # Yarn Form
        BASE_ITEM_ID + 500 + 10: 0x6c,  # Snowman Form
        BASE_ITEM_ID + 500 + 11: 0x68,  # Fire Form
        BASE_ITEM_ID + 500 + 12: 0x72,  # Roll Form
    }
    _KEY_AP_ID_MIN  = 7_770_300      # KEY_BASE_ITEM_ID
    _KEY_AP_ID_MAX  = 7_770_399      # 100 keys (25 levels × 4 colors)
    _KEYRING_AP_ID_MIN = 7_770_800   # KEYRING_BASE_ITEM_ID
    _KEYRING_AP_ID_MAX = 7_770_824   # 25 keyrings

    def _resolve_popup_tid(self, ap_id: int) -> int:
        """Map an AP item id → TreasureGfx index for the popup sprite.
        Returns 0 (dummy) if we have no better match."""
        # Progressive items — show the tier just delivered. _prog_counts
        # was incremented by the outer loop right before this fires, so
        # count is a 1-based tier number.
        if ap_id in PROGRESSIVE_ITEMS or ap_id == PROGRESSIVE_VAMPIRE_AP_ID:
            count = self._prog_counts.get(ap_id, 1)
            if ap_id == PROGRESSIVE_VAMPIRE_AP_ID:
                # No dedicated Vampire treasure sprite; both tiers show Bat.
                return 0x69  # TREASURE_BAT_FORM
            data = ID_TO_ITEM.get(ap_id)
            if data and data.tier_ids:
                idx = max(0, min(len(data.tier_ids) - 1, count - 1))
                tid = data.tier_ids[idx]
                if isinstance(tid, int) and 0 <= tid <= 0x72:
                    return tid
            return 0
        # Form (TRANSFORM_UNLOCK) items.
        if ap_id in self._FORM_AP_TO_TID:
            return self._FORM_AP_TO_TID[ap_id]
        # Individual keys — no dedicated key sprite in TreasureGfx; the
        # game uses a separate spinning-key animation for pickups. Return
        # -1 to signal the caller to SKIP the popup entirely (msg text
        # already says "GREY KEY", "RED KEY", etc.).
        if self._KEY_AP_ID_MIN <= ap_id <= self._KEY_AP_ID_MAX:
            return -1
        # Full keyrings — TREASURE_KEYRING sprite is actually a keyring,
        # so it's accurate here.
        if self._KEYRING_AP_ID_MIN <= ap_id <= self._KEYRING_AP_ID_MAX:
            return 0x66
        # Door keys — the locked door's handle (TreasureDoorKeyGfx).
        if ROOM_KEY_BASE_ITEM_ID <= ap_id < ROOM_KEY_BASE_ITEM_ID + 136:
            return 0x74
        # Compasses - the overworld compass (TreasureCompassGfx).
        if COMPASS_BASE_ITEM_ID <= ap_id < COMPASS_BASE_ITEM_ID + 25:
            return 0x76
        # Regular treasure / combined item — tier_ids[0] IS the display tid.
        data = ID_TO_ITEM.get(ap_id)
        if data and data.tier_ids:
            tid = data.tier_ids[0]
            if isinstance(tid, int) and 0 <= tid <= 0x72:
                return tid
        # Traps + unknown → gift-box.
        return 0

    def _enqueue_item_popup(self, tid: int) -> None:
        """Queue an icon-above-Wario popup so back-to-back triggers each
        get their full display window instead of clobbering one another.
        The tick loop's _drain_popup_queue writes the next TileID + Timer
        to WRAM when the ROM's wItemPopupTimer reaches 0."""
        self._popup_queue.append(tid & 0xFF)

    async def _drain_popup_queue(self, ctx: "BizHawkClientContext") -> None:
        """If the ROM's popup timer has expired AND no msg is scrolling,
        write the next queued icon's TileID + Timer to WRAM. Called each
        tick. Waiting on wMsgActive ensures the item-msg pair for item X
        finishes fully before item Y's popup fires, so the user sees a
        clean 'X icon → X msg → Y icon → Y msg' sequence instead of all
        icons stacked, then all msgs."""
        if not self._popup_queue:
            return
        try:
            state = await read(ctx.bizhawk_ctx, [
                (ADDR_ITEM_POPUP_TIMER_WRAM, 1, "WRAM"),
                (ADDR_MSG_ACTIVE_WRAM, 1, "WRAM"),
            ])
            cur_timer = state[0][0]
            msg_active = state[1][0]
            if cur_timer != 0 or msg_active != 0:
                return  # Popup on-screen OR msg scrolling — wait.
            tid = self._popup_queue.pop(0)
            # TileID first, then Timer, so the ROM's TryDrawItemPopup never
            # sees a non-zero timer pointing at a stale tile.
            await write(ctx.bizhawk_ctx, [
                (ADDR_ITEM_POPUP_TILE_ID_WRAM, [tid], "WRAM"),
                (ADDR_ITEM_POPUP_TIMER_WRAM, [BOSS_DEFEAT_POPUP_FRAMES], "WRAM"),
            ])
        except RequestFailedError:
            pass

    def _skip_messages(self) -> None:
        """Clear the message queue. Called by /skip command."""
        count = len(self._msg_queue)
        self._msg_queue.clear()
        logger.info(f"[WL3] Skipped {count} queued message(s).")

    def _toggle_room_debug(self) -> None:
        """Toggle room change logging. Called by /roomdebug command. Each
        time wLevel / wRoom / wObjectGroup changes, prints a line with the
        new values (decimal + hex). Use it to identify exactly which
        LevelRooms_*.room_NN you're in when something looks wrong."""
        self._room_debug = not self._room_debug
        state = "ON" if self._room_debug else "OFF"
        logger.info(f"[WL3] Room debug logging: {state}")
        if self._room_debug:
            logger.info("[WL3] Format: lvl=0x<hex>(owlevel=<n>) room=0x<hex> "
                        "wgid=0x<hex> [routing]  auto_throw:<Y/N/slot>  "
                        "manual_mark:<slot|none|unmarked>")
            # Reset so the next poll always emits an initial line.
            self._prev_room_dbg = (None, None, None)

    # ------------------------------------------------------------------
    # Manual throw-block marking (/mt)
    # ------------------------------------------------------------------

    def _manual_marks_file(self) -> str:
        """Path to the JSON file that stores the player's manual throw-block
        room list. Same directory as the running client binary/script."""
        if self._manual_throw_marks_path:
            return self._manual_throw_marks_path
        import os as _os
        # Default: sit next to the client's cwd (BizHawkClient usually runs
        # from C:/ProgramData/Archipelago/), so marks persist per install.
        self._manual_throw_marks_path = _os.path.abspath(
            "manual_throw_block_rooms.json")
        return self._manual_throw_marks_path

    def _load_manual_marks(self) -> None:
        """Load persisted marks from disk into self._manual_throw_marks.
        Idempotent — safe to call multiple times."""
        if self._manual_throw_marks_loaded:
            return
        self._manual_throw_marks_loaded = True
        import json, os
        path = self._manual_marks_file()
        if not os.path.exists(path):
            return
        try:
            data = json.load(open(path, "r", encoding="utf-8"))
            for entry in data.get("rooms", []):
                key = (int(entry["owlevel"]), int(entry["wRoom"]))
                self._manual_throw_marks[key] = {
                    "slot":  entry.get("slot"),
                    "wgid":  entry.get("wgid"),
                    "note":  entry.get("note", ""),
                }
            logger.info(f"[WL3] Loaded {len(self._manual_throw_marks)} manual "
                        f"throw-block marks from {path}")
        except Exception as e:
            logger.warning(f"[WL3] Failed to load manual throw-block marks "
                           f"from {path}: {e}")

    def _save_manual_marks(self) -> None:
        """Serialize self._manual_throw_marks to the JSON file. Called after
        every /mt update so marks survive client restart."""
        import json
        path = self._manual_marks_file()
        rooms = []
        for (ow, wr), info in sorted(self._manual_throw_marks.items()):
            rooms.append({
                "owlevel": ow,
                "wRoom":   wr,
                "slot":    info.get("slot"),
                "wgid":    info.get("wgid"),
                "note":    info.get("note", ""),
            })
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"rooms": rooms}, f, indent=2)
        except Exception as e:
            logger.error(f"[WL3] Failed to save manual throw-block marks: {e}")

    # Set of throwable enemy names PER VRAM slot. Kept in sync with
    # enemizer.py's THROWABLE_GFX_BY_SLOT so a `(throwable)` badge shows
    # in the /mt slot listing.
    _MT_THROWABLE_NAMES = {
        0: {"Silky", "Spearhead"},
        1: {"ParaGoom"},
        2: {"Doughnuteer", "Rock", "SpearBot"},
        3: {"BeamBot", "FireBot", "Barrel"},
    }

    def _room_slot_names(self, w_obj_grp: int) -> "list[tuple[str, bool]] | None":
        """Return [(enemy_name, is_throwable), ...] for the 4 VRAM slots
        of the given wgid's vanilla ObjectGroup, or None if the wgid
        can't be resolved. Names come from slot_gfx_names.SLOT_GFX_NAMES
        (built from warioland3.sym at apworld-build time)."""
        try:
            from . import enemizer_data
            from .slot_gfx_names import SLOT_GFX_NAMES
        except Exception:
            return None
        gid = enemizer_data.WGID_TO_REAL_GID.get(w_obj_grp)
        if gid is None:
            return None
        rec = enemizer_data.OBJECT_GROUPS.get(gid)
        if rec is None:
            return None
        gfx_addrs = rec.get("gfx_addrs", [])
        out = []
        for slot in range(4):
            addr = gfx_addrs[slot] if slot < len(gfx_addrs) else None
            if addr is None:
                out.append(("?", False))
                continue
            name = SLOT_GFX_NAMES.get(slot, {}).get(addr, f"?@0x{addr:04X}")
            is_throwable = name in self._MT_THROWABLE_NAMES.get(slot, set())
            out.append((name, is_throwable))
        return out

    def _print_room_slots(self, w_level: int, w_room: int, w_obj_grp: int) -> None:
        """Log the 4-slot layout of the current room. Marks throwables with
        a `(throwable)` badge so the player can pick the right slot to
        replace with /mt <slot>."""
        owlevel = (w_level >> 3) + 1
        slots = self._room_slot_names(w_obj_grp)
        logger.info(f"[WL3] /mt: current room owlevel={owlevel} "
                    f"wRoom=0x{w_room:02x} wgid=0x{w_obj_grp:02x} — "
                    f"vanilla slots:")
        if slots is None:
            logger.info("  (could not resolve wgid — group data may be a "
                        "boss group or otherwise not in the enemizer table)")
            return
        for i, (name, is_throwable) in enumerate(slots):
            badge = "  (throwable)" if is_throwable else ""
            logger.info(f"  slot {i}: {name}{badge}")
        logger.info("  Use `/mt <slot>` (0-3) to mark this room as needing "
                    "a throwable in that slot,")
        logger.info("  or `/mt none` if no throwable is needed here.")

    def _setwlevel_command(self, ctx, args) -> None:
        """/setwlevel <hex> — write directly to wLevel ($C458) for debugging
        the variant-dispatch bug. Reads back to confirm."""
        import asyncio
        if not args or not args[0]:
            logger.error("[WL3] /setwlevel: pass a hex value (e.g. 'C6' for FoF night V3)")
            return
        try:
            val = int(args[0], 16) & 0xFF
        except ValueError:
            logger.error(f"[WL3] /setwlevel: bad hex '{args[0]}'")
            return

        async def _do():
            try:
                await write(ctx.bizhawk_ctx, [(0x0458, bytes([val]), "WRAM")])
                back = (await read(ctx.bizhawk_ctx, [(0x0458, 1, "WRAM")]))[0][0]
                logger.info(f"[WL3] /setwlevel wrote 0x{val:02X}; readback 0x{back:02X}"
                            f"  ({'stuck' if back == val else 'CLOBBERED — something wrote back'})")
            except Exception as e:
                logger.error(f"[WL3] /setwlevel: {e}")

        asyncio.create_task(_do())

    def _dbgtreasures_command(self, ctx, args) -> None:
        """/dbgtreasures [<hex_id>] — dump wTreasuresCollected bit state
        for debugging variant unlocks. With an id, checks just that bit
        (e.g. `/dbgtreasures 39` for Mystery Handle).
        Also cross-checks against ap_bits (what the client THINKS should
        be there per received AP items) so we can see if the ROM is
        clearing a bit the client set."""
        import asyncio
        try:
            from . import items as _items_mod
        except Exception:
            _items_mod = None

        async def _do():
            try:
                reads = await read(ctx.bizhawk_ctx, [
                    (ADDR_TREASURES_WRAM, 13, "WRAM"),
                    (0x0458, 1, "WRAM"),        # wLevel (WRAM0 $C458)
                    (0x200F, 1, "WRAM"),        # wOWLevel (WRAM2 $D00F)
                    (0x048D, 1, "WRAM"),        # wDayNight (WRAM0 $C48D)
                ])
                cur, wlevel_b, wowlevel_b, wdaynight_b = reads
                wlevel = wlevel_b[0]
                wowlevel = wowlevel_b[0]
                wdaynight = wdaynight_b[0]
                base = ((wowlevel - 1) & 0xFF) * 8 if wowlevel else 0
                logger.info(f"[WL3] wOWLevel={wowlevel} (0x{wowlevel:02X})"
                            f"  wLevel={wlevel} (0x{wlevel:02X})"
                            f"  wDayNight={wdaynight} (0x{wdaynight:02X}, bit0={wdaynight & 1})"
                            f"  base=(wOWLevel-1)*8={base}"
                            f"  variant={wlevel - base if wlevel >= base else '?'}"
                            f"  (0=V1,1=V2,2=V3,3=V4, +4=night)")
            except Exception as e:
                logger.error(f"[WL3] /dbgtreasures: read failed: {e}")
                return
            # Build ap_bits from cached received items (mirrors
            # _update_level_unlocks_cached).
            ap_bits = bytearray(13)
            for ap_id in self._cached_received:
                tid = ap_id - BASE_ITEM_ID
                if 0 <= tid < 0x65:
                    ap_bits[tid >> 3] |= 1 << (tid & 7)
                elif ap_id in COMBINED_GRANTS:
                    for tid2 in COMBINED_GRANTS[ap_id]:
                        ap_bits[tid2 >> 3] |= 1 << (tid2 & 7)
            # Optional treasure_id → name lookup (skip failures gracefully).
            id_to_name = {}
            if _items_mod is not None:
                for row in getattr(_items_mod, "_REGULAR", ()):
                    try:
                        tid, _cls, name = row[0], row[1], row[2]
                        id_to_name[tid] = name
                    except Exception:
                        pass

            # Single-bit query mode
            if args and args[0]:
                try:
                    tid = int(args[0], 16)
                except ValueError:
                    logger.error(f"[WL3] /dbgtreasures: bad id '{args[0]}'"
                                 " (expected hex like '39')")
                    return
                byte_i, bit_i = tid >> 3, tid & 7
                rom_bit = bool(cur[byte_i] & (1 << bit_i))
                cli_bit = bool(ap_bits[byte_i] & (1 << bit_i))
                name = id_to_name.get(tid, "?")
                logger.info(f"[WL3] treasure 0x{tid:02X} ({name}):"
                            f" ROM_bit={rom_bit}  client_expected={cli_bit}"
                            f"  byte[{byte_i}]=ROM:0x{cur[byte_i]:02X}"
                            f" / client:0x{ap_bits[byte_i]:02X}")
                return

            # Full dump: list all set bits with names + any discrepancies
            logger.info("[WL3] /dbgtreasures — bit state")
            logger.info(f"  ROM    bytes: {' '.join(f'{b:02X}' for b in cur)}")
            logger.info(f"  client bytes: {' '.join(f'{b:02X}' for b in ap_bits)}")
            missing_in_rom = []
            extra_in_rom = []
            for tid in range(0x65):
                byte_i, bit_i = tid >> 3, tid & 7
                r = bool(cur[byte_i] & (1 << bit_i))
                c = bool(ap_bits[byte_i] & (1 << bit_i))
                if c and not r:
                    missing_in_rom.append(tid)
                elif r and not c:
                    extra_in_rom.append(tid)
            if missing_in_rom:
                logger.warning("  MISSING in ROM (client has, ROM doesn't):")
                for tid in missing_in_rom:
                    logger.warning(f"    0x{tid:02X} {id_to_name.get(tid,'?')}")
            if extra_in_rom:
                logger.info("  Extra in ROM (ROM has, client didn't add — likely local pickup):")
                for tid in extra_in_rom:
                    logger.info(f"    0x{tid:02X} {id_to_name.get(tid,'?')}")
            if not missing_in_rom and not extra_in_rom:
                logger.info("  ROM and client bit views agree.")

        asyncio.create_task(_do())

    def _mt_command(self, args) -> None:
        """/mt [<slot>|none|clear|list] — mark whether the current room
        needs a throwable enemy.

          /mt           → show the current room's 4 vanilla slots and
                          their enemy names, so you can decide which slot
                          to replace with the throwable.
          /mt <0..3>    → mark this room as needing a throwable in that
                          specific VRAM slot (that slot's vanilla enemy
                          gets replaced by a throwable at seed-gen time).
          /mt none      → this room does NOT need a throwable (false pos).
          /mt clear     → remove the current room from the list.
          /mt list      → dump all recorded marks by owlevel.

        Uses the last-seen (owlevel, wRoom, wgid) from every-tick room
        state — /roomdebug does NOT need to be on."""
        self._load_manual_marks()

        arg = ""
        if args and args[0]:
            arg = str(args[0]).strip().lower()

        if arg == "list":
            self._mt_list()
            return

        cur = self._prev_room_dbg
        if cur == (None, None, None):
            logger.warning("[WL3] /mt: no room seen yet. Enter a level, then "
                           "try again. (You do not need /roomdebug on.)")
            return
        w_level, w_room, w_obj_grp = cur
        owlevel = (w_level >> 3) + 1
        key = (owlevel, w_room)

        if arg == "clear":
            if key in self._manual_throw_marks:
                del self._manual_throw_marks[key]
                self._save_manual_marks()
                logger.info(f"[WL3] /mt cleared: owlevel={owlevel} "
                            f"wRoom=0x{w_room:02x}")
            else:
                logger.info(f"[WL3] /mt clear: owlevel={owlevel} "
                            f"wRoom=0x{w_room:02x} was not marked")
            return

        if arg == "none":
            self._manual_throw_marks[key] = {
                "slot": "none", "wgid": w_obj_grp, "note": ""}
            self._save_manual_marks()
            logger.info(f"[WL3] /mt: owlevel={owlevel} wRoom=0x{w_room:02x} "
                        f"wgid=0x{w_obj_grp:02x} -> no throwable needed")
            return

        # /mt with no arg → show the slot layout and stop.
        if arg == "":
            self._print_room_slots(w_level, w_room, w_obj_grp)
            return

        # Numeric slot 0-3 → mark this room needing a throwable in that slot.
        try:
            slot = int(arg)
        except ValueError:
            slot = None
        if slot is not None and 0 <= slot <= 3:
            slots = self._room_slot_names(w_obj_grp)
            slot_name = "?"
            if slots is not None and slot < len(slots):
                slot_name = slots[slot][0]
            self._manual_throw_marks[key] = {
                "slot": slot, "wgid": w_obj_grp, "note": ""}
            self._save_manual_marks()
            logger.info(f"[WL3] /mt: owlevel={owlevel} wRoom=0x{w_room:02x} "
                        f"wgid=0x{w_obj_grp:02x} -> needs throwable in slot "
                        f"{slot} (replacing {slot_name})")
            return

        logger.info(f"[WL3] /mt usage: /mt (show slots) | /mt <0-3> | "
                    f"/mt none | /mt clear | /mt list   "
                    f"(got arg={arg!r})")

    def _mt_list(self) -> None:
        """Print every recorded mark grouped by owlevel."""
        self._load_manual_marks()
        if not self._manual_throw_marks:
            logger.info("[WL3] /mt list: no marks recorded yet")
            return
        from collections import defaultdict
        by_lvl = defaultdict(list)
        for (ow, wr), info in sorted(self._manual_throw_marks.items()):
            by_lvl[ow].append((wr, info))
        logger.info(f"[WL3] Manual throw-block marks ({len(self._manual_throw_marks)} "
                    f"total across {len(by_lvl)} owlevels):")
        for ow in sorted(by_lvl):
            rooms = by_lvl[ow]
            summary = ", ".join(
                f"0x{wr:02x}={info['slot']}" for wr, info in rooms)
            logger.info(f"  owlevel {ow}: {summary}")
        logger.info(f"[WL3] JSON file: {self._manual_marks_file()}")

    def _testenemy_command(self, args) -> None:
        """/testenemy [list|<EnemyGfxLabel> [slot]] — patch the current
        room's ObjectGroup so a chosen enemy spawns for testing.

          /testenemy               → show usage
          /testenemy list          → list all available enemy Gfx labels
          /testenemy <Label>       → BLUNT: replace all 4 gfx entries and
                                     all data ptrs with <Label>. Every
                                     spawn in this wgid becomes <Label>.
          /testenemy <Label> <N>   → NARROW: cross-slot <Label> into VRAM
                                     slot N (0-3) with tile-offset encoding.
                                     Only slot N's gfx + the flat data ptr
                                     at position N are replaced; the other
                                     three slots stay vanilla, so you get
                                     ONE test enemy alongside the room's
                                     usual crew. Cleaner for behaviour
                                     isolation but assumes vanilla layout
                                     has slot-N data at flat position N
                                     (true for gid 37 / OG37; verify others
                                     with /roomdebug's data_ptrs dump).

        Writes go to BizHawk's ROM domain — patches the running image
        only, doesn't touch the seed on disk. Every room sharing the
        current wgid is affected until the emulator resets."""
        if not args or not args[0]:
            logger.info("[WL3] Usage: /testenemy list  |  "
                        "/testenemy <EnemyGfxLabel> [slot 0-3]")
            return
        arg = str(args[0]).strip()
        if arg.lower() == "list":
            try:
                from . import enemy_registry as er
                slot_pkgs = [
                    ("slot 0", er.SLOT_0_PACKAGES),
                    ("slot 1", er.SLOT_1_PACKAGES),
                    ("slot 2", er.SLOT_2_PACKAGES),
                    ("slot 3", er.SLOT_3_PACKAGES),
                ]
                logger.info("[WL3] /testenemy available enemies (grouped by "
                            "vanilla native slot — but ALL can be cross-"
                            "slotted via /testenemy <label> <slot>):")
                for slot_name, pkg in slot_pkgs:
                    names = ", ".join(sorted(pkg.keys()))
                    logger.info(f"  {slot_name}: {names}")
            except Exception as e:
                logger.info(f"[WL3] /testenemy list failed: {e}")
            return
        target_slot: "int | None" = None
        if len(args) >= 2 and args[1]:
            try:
                target_slot = int(str(args[1]))
            except ValueError:
                logger.info(f"[WL3] /testenemy: slot arg must be 0-3, got '{args[1]}'")
                return
            if not 0 <= target_slot <= 3:
                logger.info(f"[WL3] /testenemy: slot arg out of range (0-3): {target_slot}")
                return
        self._pending_testenemy = (arg, target_slot)
        mode = f"slot {target_slot} only" if target_slot is not None else "all 4 slots"
        logger.info(f"[WL3] /testenemy queued: {arg} → {mode}. Next tick "
                    f"will patch current wgid; leave + re-enter the room "
                    f"to see it.")

    def _where_command(self, ctx: "BizHawkClientContext") -> None:
        """/where — print the current level / variant / room / wario coords
        so we can identify a spot the user is standing in. Pure client — no
        ROM change; reads wLevel (0xC458), wRoom (0xC0C9), wWarioYPos /
        wWarioXPos (0xC4B5, 4 bytes). Use to name boss rooms, wave rooms,
        etc. when triaging bugs."""
        async def _do():
            try:
                results = await read(ctx.bizhawk_ctx, [
                    (ADDR_LEVEL,        1, "System Bus"),
                    (ADDR_ROOM,         1, "System Bus"),
                    (ADDR_WARIO_POS,    4, "System Bus"),
                    (ADDR_OBJECT_GROUP, 1, "System Bus"),
                    (0xC0A0,            1, "System Bus"),  # wLevelRoomID
                    (0xC4BD,            1, "System Bus"),  # wDirection
                ])
                w_level = results[0][0]
                w_room  = results[1][0]
                pos     = results[2]
                w_wgid  = results[3][0]
                w_slot  = results[4][0]
                w_dir   = results[5][0]
                # wWarioYPos/wWarioXPos are stored HIGH byte first (see
                # update_pos_y/update_pos_x in src/macros/pos.asm — they
                # copy hYPosHi/hXPosHi into +0, hYPosLo/hXPosLo into +1).
                # Previously unpacked as little-endian here, which silently
                # produced garbage values (e.g. y=61441 instead of ~496).
                y = (pos[0] << 8) | pos[1]
                x = (pos[2] << 8) | pos[3]
                owlevel = (w_level >> 3) + 1
                variant = w_level & 0x07
                name    = LEVEL_NAMES.get(owlevel, "(unknown)")
                logger.info(f"[WL3] where: {name} — wLevel=${w_level:02x} "
                            f"(owlevel={owlevel}, variant={variant}) "
                            f"room=${w_room:02x} slot={w_slot} dir={w_dir} "
                            f"wgid=${w_wgid:02x} "
                            f"x=${x:04x} y=${y:04x}")
            except Exception as e:
                logger.warning(f"[WL3] /where read failed: {e}")
        import asyncio
        asyncio.create_task(_do())

    def _ccb_debug_command(self, ctx: "BizHawkClientContext") -> None:
        """/ccb — debug readout for coin_blocksanity. Dumps
        wColourCoinBlockFlags (25 bytes, bit per idx per level) plus the
        current Wario position, so breaking one of the 44 tracked blocks
        and running /ccb confirms: (1) the block's idx resolved correctly
        (FindColourCoinBlockIdx's position-extraction math), and (2) the
        flag bit actually got set on pickup. Cross-check x>>4, y>>4
        (block-grid coords) against the broken block's known (abs_x,
        abs_y) from color_coin_positions.py. The real send/grant path
        (separate from this readout) is the "Detect coin-block pickups"
        block above, gated on slot_data["coin_blocksanity"]."""
        async def _do():
            try:
                wram_results = await read(ctx.bizhawk_ctx, [
                    (ADDR_COLOUR_COIN_BLOCK_FLAGS_WRAM, 25, "WRAM"),
                    (ADDR_OBJ_TABLE_WRAM, OBJ_STRIDE * NUM_OBJECT_SLOTS, "WRAM"),
                ])
                sysbus_results = await read(ctx.bizhawk_ctx, [
                    (ADDR_LEVEL,     1, "System Bus"),
                    (ADDR_WARIO_POS, 4, "System Bus"),
                ])
                flags = wram_results[0]
                obj_table = wram_results[1]
                w_level = sysbus_results[0][0]
                pos = sysbus_results[1]
                # wWarioYPos/wWarioXPos are HIGH byte first — see the fix
                # note on the same unpacking in _where_command above.
                y = (pos[0] << 8) | pos[1]
                x = (pos[2] << 8) | pos[3]
                owlevel = (w_level >> 3) + 1
                block_x = x >> 4
                block_y = y >> 4
                set_levels = [(i + 1, f"{b:08b}") for i, b in enumerate(flags) if b != 0]
                logger.info(
                    f"[WL3 ccb] current: owlevel={owlevel} wario_px=({x},{y}) "
                    f"block_grid=({block_x},{block_y})"
                )
                if set_levels:
                    for lvl, bits in set_levels:
                        logger.info(f"[WL3 ccb]   owlevel {lvl}: bits={bits}")
                else:
                    logger.info("[WL3 ccb]   no bits set yet in any level")
                for slot in range(NUM_OBJECT_SLOTS):
                    base = slot * OBJ_STRIDE
                    oflags = obj_table[base]
                    itype = obj_table[base + 8]
                    if oflags != 0 or itype != 0:
                        logger.info(
                            f"[WL3 ccb]   obj slot {slot}: flags=0x{oflags:02x} "
                            f"interaction_type=0x{itype:02x}"
                        )
            except Exception as e:
                logger.warning(f"[WL3] /ccb read failed: {e}")
        import asyncio
        asyncio.create_task(_do())

    def _vanillaenemies_command(self) -> None:
        """/vanillaenemies — restore the LAST room's wgid to vanilla
        enemies. If a random enemizer pick crashed a room, leave/reset
        back to the overworld and run this — the last wgid the client
        saw (usually the room you just crashed in) gets patched. Walk
        back into that room; vanilla enemies load and it's safe.

        If you run it while already in the target room, the patch still
        applies to that wgid; leave + re-enter to see the vanilla enemies
        spawn.

        Every room sharing this wgid is affected until the emulator
        reloads the ROM file. BizHawk CPU-reset preserves the patch."""
        self._pending_vanilla_enemies = True
        logger.info("[WL3] /vanillaenemies queued for last-seen wgid "
                    f"(0x{self._last_seen_wgid:02x}). Applying on the "
                    "next tick; leave + re-enter the target room."
                    if self._last_seen_wgid is not None else
                    "[WL3] /vanillaenemies queued but no wgid seen yet. "
                    "Enter a level first, then re-run.")

    async def _apply_vanilla_enemies(self, ctx: "BizHawkClientContext",
                                      w_obj_grp: int) -> None:
        """Rebuild the current wgid's custom slot bytes so the room reverts
        to its vanilla enemy composition (same logic as the enemizer's
        _emit_vanilla_identical_slot). Palette bytes are left alone."""
        try:
            from . import enemizer_data as ed
            if w_obj_grp is None:
                logger.info("[WL3] /vanillaenemies: no current wgid — enter a level first.")
                return
            real_gid = ed.WGID_TO_REAL_GID.get(w_obj_grp)
            if real_gid is None:
                logger.info(f"[WL3] /vanillaenemies: no gid mapping for wgid "
                            f"0x{w_obj_grp:02x}.")
                return
            rec = ed.OBJECT_GROUPS.get(real_gid)
            if rec is None:
                logger.info(f"[WL3] /vanillaenemies: no OBJECT_GROUPS entry "
                            f"for gid {real_gid}.")
                return
            # Reconstruct vanilla bytes — mirrors enemizer._emit_vanilla_identical_slot.
            # Leading DummyObjectData is prepended iff data_slot_addrs[0] is
            # empty (see feedback_vanilla_identical_leading_dummy).
            VANILLA_DUMMY = 0x441c
            out = bytearray()
            out.append(0x00)  # bank_offset
            for addr in rec["gfx_addrs"]:
                out.append(addr & 0xff)
                out.append((addr >> 8) & 0xff)
            if not rec["data_slot_addrs"][0]:
                out.append(VANILLA_DUMMY & 0xff)
                out.append((VANILLA_DUMMY >> 8) & 0xff)
            for i in range(4):
                for addr in rec["data_slot_addrs"][i]:
                    out.append(addr & 0xff)
                    out.append((addr >> 8) & 0xff)
            out.append(0xff)
            out.append(0xff)
            # Compute custom slot ROM offset.
            og_bytes = (await read(ctx.bizhawk_ctx,
                [(0x65062 + w_obj_grp * 4, 4, "ROM")]))[0]
            data_ptr = og_bytes[2] | (og_bytes[3] << 8)
            slot_rom = 0x64000 + (data_ptr - 0x4000)
            await write(ctx.bizhawk_ctx,
                [(slot_rom, bytes(out), "ROM")])
            logger.info(f"[WL3] /vanillaenemies applied: wgid 0x{w_obj_grp:02x} "
                        f"(gid {real_gid}) restored to vanilla at "
                        f"${slot_rom:06x}, {len(out)} bytes. Leave + re-enter room.")
        except Exception as e:
            logger.info(f"[WL3] /vanillaenemies failed: {e}")

    def _enemizerlog_command(self, ctx: "BizHawkClientContext") -> None:
        """/enemizerlog — dump the current seed's per-level enemy composition
        to `enemizer_room_map.txt` in the working directory. Reads ObjectGroups
        + enemizer slot bytes from the running ROM (no server round-trips)."""
        async def _do():
            import os as _os
            try:
                from .level_room_wgids import LEVEL_ROOM_WGIDS
                try:
                    from .slot_gfx_names import SLOT_GFX_NAMES
                except Exception:
                    SLOT_GFX_NAMES = {i: {} for i in range(4)}

                OG_TABLE = 0x65062
                ENEMIZER_SLOT_BASE_BANK19 = 0x6B58
                ENEMIZER_ROM_BASE = 0x66B58
                SLOT_SIZE = 64

                # Read the entire ObjectGroups+enemizer slot region as one
                # bank (0x64000..0x67FFF = 16 KB) so subsequent decoding is
                # in-process. If bizhawk balks at 16 KB, split later.
                rom_start = 0x64000
                rom_len = 0x4000
                rom_bytes = (await read(ctx.bizhawk_ctx,
                    [(rom_start, rom_len, "ROM")]))[0]

                def rom_at(off: int) -> int:
                    return rom_bytes[off - rom_start]

                def _decode_dispatch(wgid: int):
                    entry_off = OG_TABLE + wgid * 4
                    og_ptr = rom_at(entry_off + 2) | (rom_at(entry_off + 3) << 8)
                    if ENEMIZER_SLOT_BASE_BANK19 <= og_ptr < (
                            ENEMIZER_SLOT_BASE_BANK19 + 82 * SLOT_SIZE):
                        slot_offset = og_ptr - ENEMIZER_SLOT_BASE_BANK19
                        rom_off = ENEMIZER_ROM_BASE + slot_offset
                        names = []
                        for i in range(4):
                            lo = rom_at(rom_off + 1 + i * 2)
                            hi = rom_at(rom_off + 2 + i * 2)
                            enc = lo | (hi << 8)
                            if enc & 0x8000:
                                source_slot = (enc >> 13) & 3
                                real_addr = ((enc & 0x1FFF) | 0x4000)
                                name = SLOT_GFX_NAMES.get(source_slot, {}).get(
                                    real_addr, f"?@0x{real_addr:04X}")
                                names.append(f"{name}*")
                            else:
                                name = SLOT_GFX_NAMES.get(i, {}).get(
                                    enc, f"?@0x{enc:04X}")
                                names.append(name)
                        return names
                    rom_off = 0x64000 + (og_ptr - 0x4000)
                    names = []
                    for i in range(4):
                        enc = rom_at(rom_off + 1 + i * 2) | (
                              rom_at(rom_off + 2 + i * 2) << 8)
                        name = SLOT_GFX_NAMES.get(i, {}).get(
                            enc, f"?@0x{enc:04X}")
                        names.append(name)
                    return names

                lines = []
                lines.append("Enemizer room map — generated on demand")
                lines.append("=" * 60)
                lines.append("")
                lines.append("Legend: each row shows a room's 4 VRAM slot enemies.")
                lines.append("        * = cross-slotted (enemy's native slot != VRAM slot)")
                lines.append("")
                for ow in sorted(LEVEL_ROOM_WGIDS):
                    display, rows = LEVEL_ROOM_WGIDS[ow]
                    lines.append(f"=== {ow:2d}. {display} ===")
                    per_wgid: "dict[int, list[int]]" = {}
                    wgid_order = []
                    for _lbl, wr, wgid in rows:
                        if wgid not in per_wgid:
                            per_wgid[wgid] = []
                            wgid_order.append(wgid)
                        if wr not in per_wgid[wgid]:
                            per_wgid[wgid].append(wr)
                    for wgid in wgid_order:
                        slots = _decode_dispatch(wgid)
                        slots_str = " / ".join(f"[{i}]{s}"
                                               for i, s in enumerate(slots))
                        wrooms = per_wgid[wgid]
                        wrooms_str = ",".join(f"0x{w:02X}" for w in wrooms)
                        lines.append(
                            f"  wgid 0x{wgid:02X}  wRoom={wrooms_str:20s}  "
                            f"{slots_str}")
                    lines.append("")

                path = _os.path.abspath("enemizer_room_map.txt")
                with open(path, "w", encoding="utf-8") as f:
                    f.write("\n".join(lines) + "\n")
                logger.info(f"[WL3] /enemizerlog wrote {path}")
            except Exception as e:
                logger.warning(f"[WL3] /enemizerlog failed: {e}")
        import asyncio
        asyncio.create_task(_do())

    async def _apply_testenemy(self, ctx: "BizHawkClientContext", label: str,
                                w_obj_grp: int,
                                target_slot: "int | None") -> None:
        """Perform the actual ROM patch queued by /testenemy.

        target_slot=None → blunt all-slot swap (every gfx/data becomes label).
        target_slot=N    → narrow swap: cross-slot label into VRAM slot N
                            with tile-offset encoding, replace flat data ptr
                            at position N, leave other slots vanilla."""
        try:
            from . import enemy_registry as er
            all_pkgs = [er.SLOT_0_PACKAGES, er.SLOT_1_PACKAGES,
                        er.SLOT_2_PACKAGES, er.SLOT_3_PACKAGES]
            entry = None
            native_slot = None
            for slot_idx, pkg in enumerate(all_pkgs):
                if label in pkg:
                    entry = pkg[label]
                    native_slot = slot_idx
                    break
            if entry is None:
                logger.info(f"[WL3] /testenemy: unknown enemy label '{label}'. "
                            f"Try /testenemy list.")
                return
            if w_obj_grp is None:
                logger.info("[WL3] /testenemy: no current wgid — enter a level first.")
                return
            gfx_addr = entry["gfx_addr"]
            data_addr = entry["data_addrs"][0]
            # Cross-slot encoding limit: enemies whose gfx_addr sits above
            # 0x5FFF can't be cross-slotted (the encoded 13-bit form truncates).
            # Only guard the narrow path — the blunt path writes at each
            # VRAM slot's own gfx pointer position with the raw address, so
            # no encoding is needed.
            CROSS_SLOT_GFX_MAX = 0x5FFF
            if target_slot is not None and target_slot != native_slot \
                    and gfx_addr > CROSS_SLOT_GFX_MAX:
                logger.info(f"[WL3] /testenemy: {label} (gfx=${gfx_addr:04x}) "
                            f"can't cross-slot into slot {target_slot} "
                            f"(gfx > $5FFF). Try its native slot {native_slot}, "
                            f"or use the blunt form without a slot arg.")
                return
            # ObjectGroups[wgid] lives at ROM 0x65062 + wgid*4. Bytes [2:4]
            # hold the data_ptr into bank $19; the custom slot starts at
            # 0x64000 + (data_ptr - 0x4000).
            og_bytes = (await read(ctx.bizhawk_ctx,
                [(0x65062 + w_obj_grp * 4, 4, "ROM")]))[0]
            data_ptr = og_bytes[2] | (og_bytes[3] << 8)
            slot_rom = 0x64000 + (data_ptr - 0x4000)

            def _encode(addr: int, tile_offset_index: int) -> int:
                """load_objects.asm encoded form: bit 15 = encoded flag,
                bits 13-14 = tile_offset_index (0-3 → VRAM slot), bits 0-12
                = low bits of the address."""
                return 0x8000 | ((tile_offset_index & 3) << 13) | (addr & 0x1FFF)

            if target_slot is None:
                # Blunt mode — rewrite the whole slot: 1 bank_offset +
                # 4×gfx (raw, native at each slot) + 4×same data ptr +
                # $FFFF terminator. Palette bytes downstream untouched.
                new_bytes = bytearray()
                new_bytes.append(0x00)
                for _ in range(4):
                    new_bytes.append(gfx_addr & 0xff)
                    new_bytes.append((gfx_addr >> 8) & 0xff)
                for _ in range(4):
                    new_bytes.append(data_addr & 0xff)
                    new_bytes.append((data_addr >> 8) & 0xff)
                new_bytes.append(0xff)
                new_bytes.append(0xff)
                await write(ctx.bizhawk_ctx,
                    [(slot_rom, bytes(new_bytes), "ROM")])
                logger.info(f"[WL3] /testenemy applied (all slots): "
                            f"wgid 0x{w_obj_grp:02x} slot@${slot_rom:06x} → "
                            f"{label} (gfx=${gfx_addr:04x} "
                            f"data=${data_addr:04x}). Leave + re-enter room.")
                return

            # Narrow mode — patch only slot N's gfx pointer + the flat data
            # ptr at position N. Read the current 64-byte slot, mutate two
            # 16-bit fields in place, write back.
            slot_head = bytearray(
                (await read(ctx.bizhawk_ctx, [(slot_rom, 64, "ROM")]))[0])
            enc_gfx = _encode(gfx_addr, native_slot) \
                if native_slot != target_slot else gfx_addr
            enc_data = _encode(data_addr, target_slot) \
                if native_slot != target_slot else data_addr
            gfx_off = 1 + target_slot * 2   # after bank_offset, per-slot 2 bytes
            data_off = 9 + target_slot * 2  # after 8 gfx bytes, flat position N
            slot_head[gfx_off]     = enc_gfx & 0xff
            slot_head[gfx_off + 1] = (enc_gfx >> 8) & 0xff
            slot_head[data_off]     = enc_data & 0xff
            slot_head[data_off + 1] = (enc_data >> 8) & 0xff
            await write(ctx.bizhawk_ctx,
                [(slot_rom, bytes(slot_head), "ROM")])
            xslot_note = "" if native_slot == target_slot \
                else f" (cross-slot from native {native_slot})"
            logger.info(f"[WL3] /testenemy applied (slot {target_slot}"
                        f"{xslot_note}): wgid 0x{w_obj_grp:02x} "
                        f"gfx@${slot_rom + gfx_off:06x}=${enc_gfx:04x} "
                        f"data@${slot_rom + data_off:06x}=${enc_data:04x}. "
                        f"Leave + re-enter room.")
        except Exception as e:
            logger.info(f"[WL3] /testenemy failed: {e}")

    def _toggle_msg_debug(self) -> None:
        """Toggle the [WL3 msg] console log line that prints the encoded
        wMsgBuffer bytes whenever a message is dispatched. Use it when
        in-game text renders garbled — the log shows the exact glyph
        indexes (A=0..Z=25, 0=26..9=35, space=36, dash=37, &=38, $FF=
        empty cell) so we can tell client encoding vs ROM rendering
        bugs apart."""
        self._msg_debug = not self._msg_debug
        state = "ON" if self._msg_debug else "OFF"
        logger.info(f"[WL3] Message buffer debug logging: {state}")

    def _toggle_tracker_debug(self) -> None:
        """Toggle the [WL3 tracker] console log line that fires whenever
        _publish_current_level pushes a new value to AP DataStorage. The
        DataStorage publish itself is ALWAYS on — PopTracker / generic AP
        trackers need that key (`wl3_current_level_{slot}`) regardless —
        this flag only gates the user-visible log line so it doesn't spam
        the console during normal play. Use it to verify what level the
        client thinks you're in when a tracker isn't auto-tabbing right."""
        self._tracker_debug = not self._tracker_debug
        state = "ON" if self._tracker_debug else "OFF"
        logger.info(f"[WL3] Tracker debug logging: {state}")

    def _show_keys(self) -> None:
        """Print held keys grouped by level. Called by /keys command."""
        COLOR_NAMES = ["Grey", "Red", "Green", "Blue"]
        # Collect keys per level as a set of color indices
        level_keys: dict[int, set[int]] = {}
        for ap_id in self._cached_received:
            if KEY_BASE_ITEM_ID <= ap_id < KEY_BASE_ITEM_ID + 100:
                key_index = ap_id - KEY_BASE_ITEM_ID
                level = (key_index >> 2) + 1  # 1-25
                color = key_index & 3
                level_keys.setdefault(level, set()).add(color)
            elif KEYRING_BASE_ITEM_ID <= ap_id < KEYRING_BASE_ITEM_ID + 25:
                level = (ap_id - KEYRING_BASE_ITEM_ID) + 1
                level_keys.setdefault(level, set()).update({0, 1, 2, 3})
        if not level_keys:
            logger.info("[WL3] No keys held.")
            return
        logger.info("=== Held Keys ===")
        for level in sorted(level_keys):
            prefix = LEVEL_NAMES[level].split(" ")[0]
            keys_str = " | ".join(f"{COLOR_NAMES[c]} Key" for c in range(4) if c in level_keys[level])
            logger.info(f"  {prefix} {keys_str}")

    async def _show_msg(self, ctx: "BizHawkClientContext", text: str, tid: int = None) -> None:
        """Queue a message for in-game display. If `tid` is given, the
        matching icon-above-Wario popup fires when this message is
        flushed to ROM — keeping msg text and popup icon in sync.

        One queue entry per message: the ROM's message box (MsgDrawBox,
        msg_font_module.asm) runs the text through as a ticker and makes
        each letter's tile as the letter enters, so a message can have any
        number of different letters. (Until 2026-11-28 all of a message's
        letters were loaded up front into 14 tile slots, and longer ones
        were split into pages here.)"""
        self._msg_queue.append((text, tid))

    async def _flush_msg_queue(self, ctx: "BizHawkClientContext") -> None:
        """Send the next queued message if in-level and previous message is done."""
        # Nothing to fire = neither a fresh queue entry nor a stashed msg
        # from the popup-then-msg two-phase pop. Without this second half
        # of the guard, an item whose popup has already fired would never
        # get its msg written until an unrelated new item bumps the queue.
        #
        # (Not returned on here any more: on the overworld the tidying-up
        # after a message is done by this function, and it has to happen
        # after the LAST message too, when the queue is empty. The return
        # is below, after that.)
        nothing_to_send = not self._msg_queue and self._msg_pending_after_popup is None
        import time
        try:
            # Must be in level (state 2), past init (substate >= 2), not Temple
            state_data = await read(ctx.bizhawk_ctx, [
                (0xC09B, 1, "System Bus"),               # wState
                (0xC09C, 1, "System Bus"),               # wSubState
                (ADDR_MSG_ACTIVE_WRAM, 1, "WRAM"),       # wMsgActive
                (ADDR_ITEM_POPUP_TIMER_WRAM, 1, "WRAM"), # wItemPopupTimer
                (0xC1A8, 1, "System Bus"),               # wMsgRestorePending (WRAM0)
                (0xFF97, 1, "System Bus"),               # hMsgStatPhase (HRAM)
            ])
            restore_pending = state_data[4][0]
            stat_phase = state_data[5][0]
            if nothing_to_send and state_data[0][0] != 1:
                return                      # only the overworld needs the tidying-up
            game_state = state_data[0][0]
            sub_state = state_data[1][0]
            msg_active = state_data[2][0]
            popup_timer = state_data[3][0]
            # Messages are shown in levels (ST_LEVEL=2, past init: sub_state
            # >= 2) and, with a ROM that can, on the overworld's map screens.
            # Everything queued anywhere else waits.
            #
            # The overworld: every screen change there reloads the sprite
            # tiles and palettes a message borrows. A ROM with the message
            # box (2026-11-28; it says so in APOverworldMsgs) gives them back
            # and takes them again around each change by itself. Older ROMs
            # showed overworld messages as bits of overworld art, so for
            # those nothing is sent there (as from 2026-11-24).
            if game_state == 2:
                if sub_state < 2:
                    return
            elif game_state == 1 and await self._rom_shows_overworld_msgs(ctx):
                if popup_timer != 0:
                    # the item popup's timer only counts down in levels, and
                    # a message doesn't start while it is running
                    try:
                        await write(ctx.bizhawk_ctx, [(ADDR_ITEM_POPUP_TIMER_WRAM, bytes([0]), "WRAM")])
                        popup_timer = 0
                    except RequestFailedError:
                        pass
                # only on a settled map screen: $07 the world map, $0B a map side
                if nothing_to_send or sub_state not in (0x07, 0x0B):
                    return
            elif game_state == 1:
                # Overworld, older ROM. It ticks the message system here, so
                # a message that was scrolling when the level was left would
                # carry on over the overworld's tiles: stop it, and clear
                # what its end would have left behind (levels do that in
                # their VBlank; nothing does on the overworld) - the
                # "restore pending" flag, and the flag that hides the
                # compass. Also the item popup's timer, which only counts
                # down in levels.
                try:
                    writes = []
                    if msg_active != 0:
                        writes.append((ADDR_MSG_ACTIVE_WRAM, bytes([0]), "WRAM"))
                    if restore_pending != 0:
                        writes.append((0xC1A8, bytes([0]), "System Bus"))   # wMsgRestorePending (WRAM0)
                    if stat_phase != 0:
                        writes.append((0xFF97, bytes([0]), "System Bus"))   # hMsgStatPhase (HRAM)
                    if popup_timer != 0:
                        writes.append((ADDR_ITEM_POPUP_TIMER_WRAM, bytes([0]), "WRAM"))
                    if writes:
                        await write(ctx.bizhawk_ctx, writes)
                except RequestFailedError:
                    pass
                return
            else:
                return
            # Wait for the previous scrolling message to finish before firing
            # the next one — otherwise we'd overwrite wMsgBuffer mid-scroll.
            if msg_active != 0:
                return
            # Also wait for any active icon-above-Wario popup to finish.
            # The msg system tints OBP6 with white/black glyph colours,
            # which would tint any treasure whose native palette also
            # uses OBP6 (green treasures in particular). Delaying msg
            # until the popup expires lets the icon render with its true
            # colours first.
            if popup_timer != 0:
                return
            # Small post-msg gap so back-to-back messages don't visually
            # merge into one long stream.
            now = time.time()
            if hasattr(self, '_last_msg_time') and now - self._last_msg_time < 0.5:
                return
            # Suppress messages in Temple — IN-LEVEL only. On the OW, wOWLevel
            # == 0 just means the cursor is hovering the Temple node, which
            # shouldn't block msgs. (The ROM's TickMsgDisplay has its own
            # Temple suppression via wLevel == THE_TEMPLE for the actual
            # boss fight.)
            if game_state == 2:
                try:
                    owlevel = (await read(ctx.bizhawk_ctx, [(0x200F, 1, "WRAM")]))[0][0]
                    if owlevel == 0:
                        return  # Temple level — suppress messages
                except RequestFailedError:
                    pass
        except RequestFailedError:
            return
        if nothing_to_send:
            return

        # Two-phase pop: if a prior flush enqueued a popup, its msg is
        # stashed in _msg_pending_after_popup. Now that both timers
        # are 0, write that msg — the popup has finished displaying.
        if self._msg_pending_after_popup is not None:
            text = self._msg_pending_after_popup
            self._msg_pending_after_popup = None
            popup_tid = None
        else:
            entry = self._msg_queue.pop(0)
            if isinstance(entry, tuple):
                text, popup_tid = entry
            else:
                text, popup_tid = entry, None
            # If this msg has a tied popup, fire the popup and stash
            # the msg for the NEXT flush cycle. Icon renders alone
            # (~3s), THEN msg starts scrolling — sequential per item.
            # OW: the icon-above-Wario popup doesn't render on the
            # overworld (that routine is level-only), so skip the
            # two-phase stashing and just fire the msg immediately.
            # The icon would otherwise be a silent 3s delay with no
            # visible output.
            if popup_tid is not None and game_state != 1:
                self._enqueue_item_popup(popup_tid)
                self._msg_pending_after_popup = text
                return
        self._last_msg_time = time.time()

        # Scrolling marquee: send the whole message as one flat glyph
        # stream (up to 40 chars). ROM scrolls it across the screen
        # right-to-left. wMsgRows = character count (repurposed).
        MSG_MAX_CHARS = 90          # wMsgBuffer holds 96; the ROM's end-of-message count allows ~100
        flat_text = text.upper().replace("\n", " ").strip()
        # Collapse multiple spaces to one.
        while "  " in flat_text:
            flat_text = flat_text.replace("  ", " ")
        # Truncate; overflow goes to next queue entry as another scroll.
        if len(flat_text) > MSG_MAX_CHARS:
            head = flat_text[:MSG_MAX_CHARS]
            tail = flat_text[MSG_MAX_CHARS:]
            # Try to break at a space near the boundary.
            space_pos = head.rfind(" ")
            if space_pos > MSG_MAX_CHARS // 2:
                head = flat_text[:space_pos]
                tail = flat_text[space_pos + 1:]
            self._msg_queue.insert(0, (tail, popup_tid))
            flat_text = head
        packed = self._encode_msg(flat_text, await self._rom_shows_overworld_msgs(ctx))
        num_rows = len(packed)

        if self._msg_debug:
            packed_hex = " ".join(f"{b:02X}" for b in packed)
            logger.info(
                f"[WL3 msg]   rows={num_rows} lines={text_lines} bytes={packed_hex}"
            )

        # ROM's TickMsgDisplay is now window-layer based (font at $9200-$96DF,
        # tilemap at $9C00, rWY toggle). WRAM interface unchanged.
        try:
            await write(ctx.bizhawk_ctx, [
                (ADDR_MSG_BUFFER_WRAM, bytes(packed), "WRAM"),
                (ADDR_MSG_ROWS_WRAM,   bytes([num_rows]), "WRAM"),
                (ADDR_MSG_READY_WRAM,  bytes([1]), "WRAM"),
            ])
        except RequestFailedError:
            pass

    async def _apply_treasure(self, ctx: "BizHawkClientContext", tid: int) -> None:
        """Set wTreasuresCollected bit. The ROM derives all ability vars from
        wTreasuresCollected every frame via UpdateAbilitiesFromTreasures."""
        await self._set_treasure_bit(ctx, tid)

    async def _add_coins(self, ctx: "BizHawkClientContext", amount: int) -> None:
        """Add `amount` to wNumCoins (BCD, big-endian, capped at 999).

        Mirrors GiveCoins in treasure_transition.asm — used for AP-delivered
        crests where the ROM's chest/coin/boss grant path never runs.
        """
        try:
            data = (await read(ctx.bizhawk_ctx,
                               [(ADDR_NUM_COINS_WRAM, 2, "WRAM")]))[0]
            hi, lo = data[0], data[1]
            # Decode BCD → integer (hi = hundreds; lo = tens|ones nibbles).
            cur = ((hi >> 4) * 1000 + (hi & 0xF) * 100
                   + (lo >> 4) * 10 + (lo & 0xF))
            new = min(cur + amount, 999)
            # Encode integer → BCD (2-byte, big-endian). Only hi's low nibble
            # is used in practice since we cap at 999.
            hundreds = new // 100
            rem      = new % 100
            tens     = rem // 10
            ones     = rem % 10
            new_hi = hundreds & 0x0F           # single digit
            new_lo = ((tens & 0xF) << 4) | (ones & 0xF)
            await write(ctx.bizhawk_ctx,
                        [(ADDR_NUM_COINS_WRAM, bytes([new_hi, new_lo]), "WRAM")])
            logger.debug(f"[WL3] +{amount} coins → wNumCoins {cur}→{new}")
        except RequestFailedError as e:
            logger.warning(f"[WL3] Failed to add {amount} coins: {e}")

    async def _set_key_bit(self, ctx: "BizHawkClientContext", owlevel_minus1: int, color: int) -> None:
        """Set a key bit in wKeyInventory (WRAMX bank 2) — key item received from AP."""
        addr = ADDR_KEY_INVENTORY_WRAM + owlevel_minus1
        bit_mask = 1 << color
        try:
            cur = (await read(ctx.bizhawk_ctx, [(addr, 1, "WRAM")]))[0][0]
            new_val = cur | bit_mask
            await write(ctx.bizhawk_ctx, [(addr, bytes([new_val]), "WRAM")])
        except RequestFailedError as e:
            logger.warning(f"[WL3] Failed to set key L{owlevel_minus1+1} color {color}: {e}")

    async def _set_treasure_bit(self, ctx: "BizHawkClientContext", treasure_id: int) -> None:
        """Set the collected bit for treasure_id in wTreasuresCollected (WRAMX bank 2)."""
        if not (1 <= treasure_id <= 100):
            return
        byte_idx = treasure_id >> 3        # matches IsTreasureCollected: tid / 8
        bit_mask = 1 << (treasure_id & 7)  # matches IsTreasureCollected: tid % 8
        addr     = ADDR_TREASURES_WRAM + byte_idx
        try:
            cur = (await read(ctx.bizhawk_ctx, [(addr, 1, "WRAM")]))[0][0]
            new_val = cur | bit_mask
            await write(ctx.bizhawk_ctx, [(addr, bytes([new_val]), "WRAM")])
            logger.debug(f"[WL3] Set treasure 0x{treasure_id:02X}: WRAM[0x{addr:04X}] 0x{cur:02X}→0x{new_val:02X}")
        except RequestFailedError as e:
            logger.warning(f"[WL3] Failed to set treasure 0x{treasure_id:02X}: {e}")

    async def _publish_bosses_beaten(self, ctx: "BizHawkClientContext") -> None:
        """Publish the bosses beaten so far (wBossDefeatedFlags, which the
        ROM sets on every boss kill whatever the options) as a list of
        names under ``wl3_bosses_beaten_{slot}``. Universal Tracker uses it
        in seeds won by beating bosses that have no boss-defeat checks, to
        mark a boss done (WL3World.reconnect_found_entrances). Sent only
        when the list changes, and never before the save is loaded."""
        if ctx.server is None or ctx.slot is None or not self._seeded_from_wram:
            return
        from .locations import BOSS_DEFEAT_LOCATION_TABLE
        try:
            raw = (await read(ctx.bizhawk_ctx, [(ADDR_BOSS_DEFEATED_FLAGS_WRAM, 2, "WRAM")]))[0]
        except RequestFailedError:
            return
        beaten = sorted(data.boss_name for data in BOSS_DEFEAT_LOCATION_TABLE.values()
                        if raw[data.boss_index >> 3] & (1 << (data.boss_index & 7)))
        if beaten == self._last_published_bosses:
            return
        self._last_published_bosses = beaten
        try:
            await ctx.send_msgs([{
                "cmd": "Set",
                "key": f"wl3_bosses_beaten_{ctx.slot}",
                "default": [],
                "want_reply": False,
                "operations": [{"operation": "replace", "value": beaten}],
            }])
        except Exception:
            pass                            # never break the watcher loop on a publish error

    async def _publish_current_level(self, ctx: "BizHawkClientContext") -> None:
        """Publish the player's current level to AP DataStorage as
        ``wl3_current_level_{slot}`` so PopTracker (or any AP tracker)
        can auto-tab on the matching level.

        Value semantics:
          * -1  : not connected / no slot known
          *  0  : not inside a level (overworld hovering, Temple, title,
                  menu, cutscene, etc.) — tracker untabs
          * 1-25: main level index (matches LEVEL_OUT_OF_THE_WOODS .. ,
                  per src/constants/level_constants.asm)
          * 26  : Golf Building

        Edge-triggered: only sends a Set msg when the computed value
        changes since the last publish.
        """
        if ctx.server is None or ctx.slot is None:
            return
        try:
            data = await read(ctx.bizhawk_ctx, [
                (0xC09B, 1, "System Bus"),   # wState
                (ADDR_LEVEL, 1, "System Bus"),   # wLevel  (in-level byte)
            ])
        except RequestFailedError:
            return
        state    = data[0][0]
        w_level  = data[1][0]

        ST_TITLE      = 0x00
        ST_OVERWORLD  = 0x01
        ST_LEVEL      = 0x02
        if state == ST_LEVEL:
            if w_level == 0xC8:        # THE_TEMPLE
                level = 0
            elif w_level == 0xFF:      # GOLF_BUILDING
                level = 26
            else:
                level = (w_level >> 3) + 1   # (wLevel / 8) + 1, 1-based
        elif state in (ST_TITLE, ST_OVERWORLD):
            level = 0          # really out of the level → overworld tab
        else:
            # Every other state is a screen the game shows on top of a
            # level and then returns from (pause menu, key-collect screen,
            # treasure viewer, minigame, level clear, game over). Keep the
            # last published level so the tracker doesn't flick to the
            # overworld tab and back (seen on key pickups, 2026-11-22).
            return

        if level == self._last_published_level:
            return
        self._last_published_level = level
        key = f"wl3_current_level_{ctx.slot}"
        try:
            await ctx.send_msgs([{
                "cmd": "Set",
                "key": key,
                "default": 0,
                "want_reply": False,
                "operations": [{"operation": "replace", "value": level}],
            }])
            # Always publish the tracker key (autotabbing must keep working).
            # Only emit the visible log line when /debugtracker is on so we
            # don't spam the console for typical play sessions.
            if self._tracker_debug:
                logger.info(f"[WL3 tracker] {key} = {level}")
        except Exception:
            # never break the watcher loop on a publish error
            pass

    # Wario's marker on the tracker's map. game_watcher's own round takes too
    # long for a marker that follows him (it reads a lot), so his position
    # has a loop of its own: one small read every POSITION_INTERVAL seconds,
    # and a message to the server only when he has moved.
    #
    # How often is our own choice: neither Universal Tracker's docs nor the
    # network protocol's say (looked 2026-11-29), and the server has no limit
    # (each Set replaces the one value; it saves on a timer). At most 2 a
    # second, the same as the Elden Ring client (its
    # MAP_POSITION_UPDATE_INTERVAL). (25 a second was tried and is much
    # smoother, but is a lot to send to a shared server.) The player picks
    # how much is sent: the YAML's map_tracking (default / room / off), and
    # while playing, until the client is closed:
    #   /defaulttracking  his position, at most 2 a second while he moves
    #   /roomtracking     his position only when he comes into another room
    #                     (or changes form: the marker shows the form he is in)
    #   /notracking       nothing; the marker is taken off the map
    POSITION_INTERVAL = 0.5
    _TRACKING_MODES = ("default", "room", "off")     # map_tracking's values 0, 1, 2

    _TRACKING_NOTES = {
        "default": "Wario's position goes to the tracker up to 2 times a second while he moves.",
        "room":    "Wario's position goes to the tracker only when he enters another room.",
        "off":     "off. Wario's position is not sent, and his marker is taken off the map.",
    }

    def _tracking_command(self, mode: str) -> None:
        """/defaulttracking, /roomtracking, /notracking - how much of Wario's
        position goes to the server for the tracker's marker."""
        self._position_mode = mode
        logger.info(f"[WL3] Tracker marker: {self._TRACKING_NOTES[mode]}")

    @staticmethod
    def _position_room(pos: tuple):
        """(level, room) of a position for /roomtracking: the room is its
        place in the level's ROOM_PANELS, the same rooms the tracker draws
        (__init__.py _tracker_wario_marker). (0, -1) for the hidden position,
        None for a spot outside every room on the map."""
        level, x, y = pos[:3]
        if not level:
            return (0, -1)
        if level <= len(ROOM_PANELS):
            for n, (x0, y0, x1, y1, _px, _py) in enumerate(ROOM_PANELS[level - 1]):
                if x0 <= x < x1 and y0 <= y - 1 < y1:
                    return (level, n)
        return None

    # The form Wario is in, for the marker's picture: wTransformation's low
    # 5 bits (0: none; TRANSFORMATION_* in wario_constants.asm), and two
    # numbers of our own for what the game has no transformation for: rolling
    # (Roll Form; a state of plain Wario) and the bat (a state of Vampire).
    # The pictures: tools/build_tracker_pack.py FORM_PICTURES.
    FORM_ROLL, FORM_BAT = 0x40, 0x41
    _WST_ROLLING = (0x28, 0x29)                      # WST_ROLLING, WST_ROLLING_AIRBORNE
    _WST_BAT     = (0xA0, 0xA1, 0xA3, 0xA4)          # WST_BAT_TRANSFORMING, _IDLING, _FLYING, _FALLING

    def _position_form(self, wario_state: int, transformation: int) -> int:
        if wario_state in self._WST_BAT:
            return self.FORM_BAT
        form = transformation & 0x1F
        if not form and wario_state in self._WST_ROLLING:
            return self.FORM_ROLL
        return form

    async def _position_loop(self, ctx: "BizHawkClientContext") -> None:
        """Publish Wario's position to AP DataStorage as
        ``wl3_position_{slot}`` = [level, x, y, facing, form], for the
        tracker's marker (__init__.py _tracker_wario_marker): the level 1-25,
        his position in level pixels (y: his feet), the way he faces (1
        right, 0 left) and the form he is in (_position_form). [0, 0, 0, 1,
        0] on the title screen and the
        overworld and in the Temple and the Golf Building, which hides it.
        Runs until the client is closed or another ROM takes over."""
        import asyncio
        hidden = (0, 0, 0, 1, 0)
        while not ctx.exit_event.is_set() and ctx.client_handler is self:
            await asyncio.sleep(self.POSITION_INTERVAL)
            mode = self._position_mode
            if mode is None:                         # (a seed without the option: default)
                n = int((ctx.slot_data or {}).get("map_tracking", 0))
                mode = self._TRACKING_MODES[n] if 0 <= n < 3 else "default"
            # only for the ROM of this room (game_watcher checks it:
            # _rom_belongs_to_room), and only while connected
            if (ctx.server is None or ctx.slot is None
                    or self._rom_ok_for_seed != self._room_seed(ctx)):
                self._last_published_pos = None
                self._last_published_room = None
                continue
            if mode == "off":
                pos = hidden                             # nothing is read; one last write hides it
            else:
                try:
                    data = await read(ctx.bizhawk_ctx, [
                        (0xC09B, 1, "System Bus"),           # wState
                        (ADDR_LEVEL, 1, "System Bus"),       # wLevel
                        # wWarioYPos, wWarioXPos (high byte first) ... wDirection ($C4BD)
                        # ... wWarioState ($C4D7) ... wTransformation ($C4E2)
                        (ADDR_WARIO_POS, 0x2E, "System Bus"),
                    ])
                except Exception:
                    continue
                state, w_level, raw = data[0][0], data[1][0], data[2]
                if state == 0x02 and w_level < 25 * 8:       # ST_LEVEL, one of the 25 levels
                    pos = ((w_level >> 3) + 1, (raw[2] << 8) | raw[3], (raw[0] << 8) | raw[1],
                           1 if raw[8] else 0, self._position_form(raw[0x22], raw[0x2D]))
                elif state in (0x00, 0x01, 0x02):            # title, overworld; Temple, Golf Building
                    pos = hidden
                else:
                    continue                                 # a screen over the level (pause...): keep it
            if pos == self._last_published_pos:
                continue
            room = self._position_room(pos)
            last = self._last_published_pos
            if (mode == "room" and (room is None or room == self._last_published_room)
                    and not (room is not None and last and last[4] != pos[4])):
                continue                                 # still the room the marker is in, and the same form
            self._last_published_pos = pos
            self._last_published_room = room
            try:
                await ctx.send_msgs([{
                    "cmd": "Set",
                    "key": f"wl3_position_{ctx.slot}",
                    "default": [0, 0, 0, 1, 0],
                    "want_reply": False,
                    "operations": [{"operation": "replace", "value": list(pos)}],
                }])
            except Exception:
                pass                            # a publish error must not end the loop


    async def _resync_transform_unlocks(self, ctx: "BizHawkClientContext") -> None:
        """Rebuild wTransformUnlocks/2 from cached_received in case the player
        went to title and reloaded (which clears WRAM). Idempotent."""
        # Compute target bits
        want1 = 0
        want2 = 0
        for ap_id in self._cached_received:
            if ap_id == PROGRESSIVE_VAMPIRE_AP_ID:
                continue   # handled below via _prog_counts (set can't track count)
            pairs = TRANSFORM_UNLOCK_AP_IDS.get(ap_id)
            if not pairs:
                continue
            for byte_idx, bit_idx in pairs:
                if byte_idx == 0:
                    want1 |= (1 << bit_idx)
                else:
                    want2 |= (1 << bit_idx)
        # Progressive Vampire: 1st copy = bit 1 (Vampire), 2nd copy = bit 6 (Bat).
        # _cached_received is a set and can't see count>1, so use _prog_counts.
        prog_vamp_count = self._prog_counts.get(PROGRESSIVE_VAMPIRE_AP_ID, 0)
        if prog_vamp_count >= 1:
            want1 |= (1 << 1)
        if prog_vamp_count >= 2:
            want1 |= (1 << 6)
        # Roll Form: the 2nd copy is rolling through the air.
        if self._prog_counts.get(ROLL_FORM_AP_ID, 0) >= 2:
            want2 |= (1 << ROLL_FORM_AIR_BIT)

        if want1 == 0 and want2 == 0:
            return  # nothing to sync
        try:
            cur1 = (await read(ctx.bizhawk_ctx, [(ADDR_TRANSFORM_UNLOCKS_WRAM, 1, "WRAM")]))[0][0]
            cur2 = (await read(ctx.bizhawk_ctx, [(ADDR_TRANSFORM_UNLOCKS2_WRAM, 1, "WRAM")]))[0][0]
            new1 = cur1 | want1
            new2 = cur2 | want2
            if new1 != cur1:
                await write(ctx.bizhawk_ctx, [(ADDR_TRANSFORM_UNLOCKS_WRAM, bytes([new1]), "WRAM")])
            if new2 != cur2:
                await write(ctx.bizhawk_ctx, [(ADDR_TRANSFORM_UNLOCKS2_WRAM, bytes([new2]), "WRAM")])
        except RequestFailedError:
            pass

    async def _process_par_hint_trigger(self, ctx: "BizHawkClientContext") -> None:
        """ROM sets wParHintRequest=1 when the player clears a Golf Building
        hole at par-or-better (per_hole frequency) or a whole course at
        par-or-better (per_course frequency). Read the flag; if set, clear it
        and dispatch a free hint for an unhinted location matching the
        configured GolfParHints mode. Falls back to 'anything' if the chosen
        category has no unhinted candidates left."""
        if not ctx.slot_data:
            return
        try:
            cur = (await read(ctx.bizhawk_ctx, [(ADDR_PAR_HINT_REQUEST_WRAM, 1, "WRAM")]))[0][0]
        except RequestFailedError:
            return
        if cur == 0:
            return
        # Clear the flag first so we don't fire again on the next tick if
        # something downstream fails. Idempotent: a missed hint is better
        # than a runaway loop.
        try:
            await write(ctx.bizhawk_ctx, [(ADDR_PAR_HINT_REQUEST_WRAM, bytes([0]), "WRAM")])
        except RequestFailedError:
            return

        mode = int(ctx.slot_data.get("golf_par_hints", 0))
        if mode == 0:  # Nothing
            return

        candidates = self._gather_par_hint_candidates(ctx, mode)
        if not candidates and mode != 3:
            # Configured category is exhausted — fall back to Anything.
            candidates = self._gather_par_hint_candidates(ctx, 3)
        if not candidates:
            await self._show_msg(ctx, "NO HINTS LEFT")
            return

        import random
        loc_id = random.choice(sorted(candidates))
        info = self._loc_items.get(str(loc_id)) or self._loc_items.get(loc_id)
        if not info:
            return
        item_name = info["item"]
        loc_name = None
        try:
            if ctx.location_names:
                loc_name = ctx.location_names.lookup_in_game(loc_id)
        except Exception:
            loc_name = None

        # Force-create a hint on the AP server for the picked location.
        # create_as_hint=2 ignores the hint-point cost. The server will
        # broadcast a PrintJSON Hint packet that our on_package handler
        # picks up and shows in-game — no need to duplicate the message
        # here. Records local dedup so we don't re-scout the same location.
        try:
            await ctx.send_msgs([{
                "cmd": "LocationScouts",
                "locations": [loc_id],
                "create_as_hint": 2,
            }])
            self._par_hints_sent.add(loc_id)
        except Exception as e:
            logger.warning(f"[WL3] Par-hint LocationScouts send failed: {e}")
        logger.info(f"[WL3] Par hint requested: {item_name} at {loc_name or f'loc {loc_id}'}")

    async def _auto_hint_shop_slots(self, ctx: "BizHawkClientContext") -> None:
        """Called on the first shop-entry of the session. Scouts every
        not-yet-bought shop slot with create_as_hint=2 so the server
        creates a hint (free of hint-point cost) for each. Resulting
        PrintJSON Hint packets flow through _handle_hint_packet, which
        appends the coin price to the location text for shop-slot hints
        (using slot_data["shop_prices"] — same list rom.py patches into
        the ROM). No separate summary needed."""
        if not bool((ctx.slot_data or {}).get("shopsanity", False)):
            return
        scout_locs = [
            SHOP_BASE_LOC_ID + i for i in range(NUM_SHOP_SLOTS)
            if (SHOP_BASE_LOC_ID + i) not in self._checked_locs
        ]
        if not scout_locs:
            return
        try:
            await ctx.send_msgs([{
                "cmd": "LocationScouts",
                "locations": scout_locs,
                "create_as_hint": 2,
            }])
        except Exception as e:
            logger.warning(f"[WL3] Shop auto-hint LocationScouts failed: {e}")

    def _gather_par_hint_candidates(self, ctx: "BizHawkClientContext", mode: int) -> set:
        """Return the set of AP location IDs that match the category,
        are still unchecked, and have an item in our loc_items map.
        mode: 1=music boxes, 2=progression items, 3=anything.
        For mode 2, the progression set comes from slot_data (computed in
        apworld fill_slot_data) so it reflects ItemClassification.progression
        for the actual seed."""
        if not self._loc_items:
            return set()
        progression_set: set = set()
        if mode == 2 and ctx.slot_data:
            progression_set = set(ctx.slot_data.get("progression_item_names") or [])
        candidates: set = set()
        missing = ctx.missing_locations or set()
        for loc_key, info in self._loc_items.items():
            loc_id = int(loc_key) if isinstance(loc_key, str) else loc_key
            if loc_id not in missing:
                continue   # already checked → can't hint
            if loc_id in self._par_hints_sent:
                continue   # already par-hinted this session → don't repeat
            item_name = info.get("item", "")
            if mode == 1 and item_name not in MUSIC_BOX_ITEM_NAMES:
                continue
            if mode == 2 and item_name not in progression_set:
                continue
            # mode == 3 (anything): no category filter
            candidates.add(loc_id)
        return candidates

    async def _update_opened_chests(self, ctx: "BizHawkClientContext") -> None:
        """Write wOpenedChests (13 bytes) based on which AP locations are checked.

        loc_index = (owlevel - 1) * 4 + color_index  (matches ROM chest table layout)
        Bit (loc_index & 7) of byte (loc_index >> 3) is set for each checked chest.
        The ROM reads this for gem/crest placeholder IDs ($4E-$54) to decide whether
        a chest should appear pre-opened on level entry.
        """
        # Combine all available sources of checked locations:
        #   ctx.locations_checked  — AP framework set (current session RoomUpdates)
        #   self._checked_locs     — our own tracking (current session sends)
        #   ctx.checked_locations  — server record from Connected message (includes prior sessions)
        all_checked = set(ctx.locations_checked or set())
        all_checked |= self._checked_locs
        all_checked |= set(getattr(ctx, "checked_locations", None) or set())
        opened = bytearray(13)
        for loc_id in all_checked:
            loc_index = loc_id - BASE_LOC_ID
            if 0 <= loc_index < 100:
                opened[loc_index >> 3] |= 1 << (loc_index & 7)
        try:
            cur = (await read(ctx.bizhawk_ctx, [(ADDR_OPENED_CHESTS_WRAM, 13, "WRAM")]))[0]
            # Temple text decompression overflows into wOpenedChests ($DE00+),
            # writing garbage. Skip OR-merge when in the Temple to avoid
            # picking up corrupted bits; just write server-known state.
            level_byte = (await read(ctx.bizhawk_ctx, [(ADDR_LEVEL, 1, "System Bus")]))[0][0]
            is_temple = level_byte >= 0xC8
            if is_temple:
                # Don't merge ROM bits — just write what AP knows about.
                if bytes(opened) != bytes(cur):
                    await write(ctx.bizhawk_ctx, [(ADDR_OPENED_CHESTS_WRAM, bytes(opened), "WRAM")])
            else:
                # OR-merge: preserve any bits the ROM set locally (e.g. non-stop chests)
                merged = bytes(a | b for a, b in zip(cur, opened))
                if merged != bytes(cur):
                    await write(ctx.bizhawk_ctx, [(ADDR_OPENED_CHESTS_WRAM, merged, "WRAM")])
        except RequestFailedError:
            pass

    async def _update_collected_flags(self, ctx: "BizHawkClientContext") -> None:
        """Mark in the game every key, musical coin, coin block, door sign and
        shop slot the SERVER has as checked (another player's !collect, a
        !release, a co-op partner), as _update_opened_chests does for chests.

        The game hides a key or coin whose flag is set, shows a shop slot as
        sold, and treats a sign as read before (no second grant). Boss defeats
        are left alone: that flag is the fight's outcome, not just a check.

        Only the server's own record is used (ctx.checked_locations), and the
        ids go into _checked_locs BEFORE the flags are written, so the pickup
        detection above sees them as known: no message, popup or local grant.

        Each changed byte is written with a guard on the value just read, in
        the same emulator request, so a bit the game set in between (a coin
        picked up this frame) is never overwritten; a failed guard is retried
        on the next poll.
        """
        server_checked = set(getattr(ctx, "checked_locations", None) or set())
        if not server_checked or not self._seeded_from_wram:
            return
        # (address, bytes, base location id, bits used per byte)
        tables = (
            (ADDR_LEVEL_KEYS_WRAM, 25, KEY_BASE_LOC_ID, 4),
            (ADDR_COIN_FLAGS_WRAM, 25, COIN_BASE_LOC_ID, COINS_PER_LEVEL),
            (ADDR_COLOUR_COIN_BLOCK_FLAGS_WRAM, 25, COIN_BLOCK_BASE_LOC_ID, COIN_BLOCK_SLOTS_PER_LEVEL),
            (ADDR_DOOR_SIGN_FLAGS_WRAM, DOOR_FLAG_BYTES, DOOR_SIGN_BASE_LOC_ID, 8),
            (ADDR_SHOP_SLOTS_BOUGHT_WRAM, 2, SHOP_BASE_LOC_ID, 8),
        )
        for addr, size, base, bits in tables:
            want = bytearray(size)
            known = set()
            for loc_id in server_checked:
                idx = loc_id - base
                if 0 <= idx < size * bits:
                    want[idx // bits] |= 1 << (idx % bits)
                    known.add(loc_id)
            if not known:
                continue
            self._checked_locs |= known
            try:
                cur = (await read(ctx.bizhawk_ctx, [(addr, size, "WRAM")]))[0]
                for i in range(size):
                    merged = cur[i] | want[i]
                    if merged != cur[i]:
                        await guarded_write(
                            ctx.bizhawk_ctx,
                            [(addr + i, bytes([merged]), "WRAM")],
                            [(addr + i, bytes([cur[i]]), "WRAM")])
            except RequestFailedError:
                return

    async def _update_level_keys(self, ctx: "BizHawkClientContext") -> None:
        """Write wLevelKeys (visited slots) and wKeyInventory (held keys) each poll.
        Mirrors _update_opened_chests — self-healing if WRAM is cleared on level load.
        wLevelKeys  ← which key LOCATIONS have been checked (suppresses key objects).
        wKeyInventory ← which key ITEMS have been received (grants chest access)."""
        # wLevelKeys: set from visited key locations (object suppression)
        level_keys = bytearray(25)
        all_checked = set(ctx.locations_checked or set())
        all_checked |= self._checked_locs
        all_checked |= set(getattr(ctx, "checked_locations", None) or set())
        for loc_id in all_checked:
            key_index = loc_id - KEY_BASE_LOC_ID
            if 0 <= key_index < 100:
                level_keys[key_index >> 2] |= 1 << (key_index & 3)
        # wKeyInventory: set from received key items (held keys for chest access)
        key_inventory = bytearray(25)
        for ap_id in self._cached_received:
            if KEY_BASE_ITEM_ID <= ap_id < KEY_BASE_ITEM_ID + 100:
                key_index = ap_id - KEY_BASE_ITEM_ID
                key_inventory[key_index >> 2] |= 1 << (key_index & 3)
            elif KEYRING_BASE_ITEM_ID <= ap_id < KEYRING_BASE_ITEM_ID + 25:
                key_inventory[ap_id - KEYRING_BASE_ITEM_ID] |= 0x0F
        try:
            # OR with current WRAM to preserve ROM-written bits
            cur = (await read(ctx.bizhawk_ctx, [
                (ADDR_KEY_INVENTORY_WRAM, 25, "WRAM"),
            ]))
            for i in range(25):
                key_inventory[i] |= cur[0][i]
            # Only write if data changed — avoids constant WRAM writes
            # that may interfere with ROM during bank switches
            if bytes(key_inventory) != bytes(cur[0]):
                await write(ctx.bizhawk_ctx, [
                    (ADDR_KEY_INVENTORY_WRAM, bytes(key_inventory), "WRAM"),
                ])
        except RequestFailedError:
            pass

    def _show_unlocked_levels(self, ctx: "BizHawkClientContext") -> None:
        """Print which levels are currently unlocked based on received items."""
        unlock_table = COMBINED_LEVEL_UNLOCK_ITEMS if self._combined_unlocks else LEVEL_UNLOCK_ITEMS
        unlocked = []
        for level in range(1, 26):
            name = LEVEL_NAMES[level]
            required = unlock_table.get(level)
            if required is None or all(item in self._cached_received for item in required):
                unlocked.append(name)
        logger.info("=== Unlocked Levels ===")
        for name in unlocked:
            logger.info(f"  {name}")

    async def _update_level_unlocks_cached(self, ctx: "BizHawkClientContext") -> None:
        """Stamp AP-received treasure IDs into wTreasuresCollected (OR-merge) so the
        ROM's UpdateLevelUnlocks (which reads wTreasuresCollected) correctly computes
        wUnlockedLevels on every map transition. wTreasuresCollected is SRAM-saved, so
        this persists across reloads without the client. wUnlockedLevels is intentionally
        NOT written here — the ROM is the sole authority on that derived array."""
        # Build the treasure-bit mask for every AP item received and OR it into
        # wTreasuresCollected so the ROM can recompute unlocks from the save alone.
        ap_bits = bytearray(13)
        for ap_id in self._cached_received:
            tid = ap_id - BASE_ITEM_ID
            if 0 <= tid < 0x65:                          # regular treasure ID
                ap_bits[tid >> 3] |= 1 << (tid & 7)
            elif ap_id in COMBINED_GRANTS:               # combined item — expand
                for tid2 in COMBINED_GRANTS[ap_id]:
                    ap_bits[tid2 >> 3] |= 1 << (tid2 & 7)
        # Progressive abilities: set tier bits based on how many have been received.
        # count >= 1 → tier 1 bit; count >= 2 → tier 2 bit.
        # Skip during chest animation (wLevelEndScreen != 0) — the ROM owns the upgrade
        # logic in .do_collect and must see the pre-chest WRAM state unmodified.
        # After the animation ends (_prev_end_screen returns to 0), we write the bits;
        # by then the ROM has already set them so the write is a no-op.
        if self._prev_end_screen == 0:
            for ap_id, count in self._prog_counts.items():
                # _prog_counts also tracks PROGRESSIVE_VAMPIRE_AP_ID (which is
                # NOT in PROGRESSIVE_ITEMS — it sets transformation bits, not
                # treasure tier bits). Skip it here.
                tier_ids = PROGRESSIVE_ITEMS.get(ap_id)
                if tier_ids is None:
                    continue
                if count >= 1:
                    t = tier_ids[0]
                    ap_bits[t >> 3] |= 1 << (t & 7)
                if count >= 2:
                    t = tier_ids[1]
                    ap_bits[t >> 3] |= 1 << (t & 7)
        try:
            cur = (await read(ctx.bizhawk_ctx, [(ADDR_TREASURES_WRAM, 13, "WRAM")]))[0]
            merged = bytes(a | b for a, b in zip(cur, ap_bits))
            # Only write bytes where we're adding new bits.
            # Writing bytes unchanged would race against the ROM setting progressive
            # ability bits (e.g., Swimming Flippers) in the same byte — a stale read
            # followed by a write-back would clear the ROM's freshly-set bit.
            writes = [(ADDR_TREASURES_WRAM + i, bytes([merged[i]]), "WRAM")
                      for i in range(13) if merged[i] != cur[i]]
            if writes:
                await write(ctx.bizhawk_ctx, writes)
        except RequestFailedError:
            pass
