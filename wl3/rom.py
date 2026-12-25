"""
WL3 patch class — builds the .apwl3 patch file using AP's APProcedurePatch system.

Procedure (runs at patch-application time, not generation):
  1. capture_vanilla        — snapshot vanilla ROM on self for steps 4-5
  2. apply_bsdiff4          — vanilla → hacked base
  3. apply_tokens           — write seeded tables (chest, key, options, wario palettes, …)
  4. apply_form_icons       — extract Form icons from snapshot, encode, write
  5. apply_palette_shuffle  — recolor enemy/level-bg palettes from snapshot using
                              per-palette seeds bundled in palette_params.json

Form icon extraction and palette shuffle are deferred so generation never reads
the user's vanilla ROM. Hosts can produce multiworld zips for upload without
owning the ROM; the player applying the .apwl3 supplies their own.
"""
import colorsys
import os
import zipfile
from typing import TYPE_CHECKING

from settings import get_settings
from worlds.Files import APProcedurePatch, APPatchExtension, APTokenMixin, APTokenTypes

if TYPE_CHECKING:
    from . import WL3World

CROSS_LEVEL_DOOR_TABLE_OFFSET = 0x06A300   # CrossLevelDoorTable (bank $1a, pinned at $6300; 2100 bytes reserved; 7-byte entries + $FF terminator)
SIDE_TRANSITION_TABLE_OFFSET  = 0x06AB34   # SideTransitionTable (bank $1a, after it; 1400 bytes reserved; 7-byte entries + $FF terminator — L/R scroll shuffle)
CHEST_TABLE_OFFSET = 0x001B16   # LevelTreasureIDs_WithoutTemple (100 bytes)
KEYSANITY_MODE_OFFSET = 0x001B7A   # KeysanityMode (1 byte: 0=vanilla, 1=simple, 2=full)
KEY_TABLE_OFFSET = 0x001B7B   # LevelKeyPool (100 bytes; ITEM_KEY_BASE + index = vanilla)
CHEST_KEY_PAL_OFFSET = 0x001BDF   # ChestKeyPalettes (100 bytes; $FF=not key, 4-7=palette)
LEVEL_ENTRANCE_MAP_OFFSET = 0x001C43   # LevelEntranceMap (26 bytes; entries 0-24 are regular positions, entry 25 is the Temple slot; identity default)
KEY_PAL_OVERRIDE_OFFSET = 0x001C5D   # KeyPaletteOverrides (100 bytes; $FF=default, else OBPAL) — shifted +26 by LevelEntranceMap
CHEST_KEYRING_OFFSET = 0x001CC1   # ChestKeyringTargets (100 bytes; $FF=not keyring, 1-25=target owlevel) — shifted +26
KEY_KEYRING_OFFSET = 0x001D25   # KeyKeyringTargets   (100 bytes; same format, but for key slots) — shifted +26
INITIAL_TREASURES_OFFSET = 0x001D89   # InitialTreasuresBits (13 bytes; OR'd into wTreasuresCollected at new-game init) — shifted +26
INITIAL_KEYS_OFFSET = 0x001D96   # InitialKeysBits      (25 bytes; OR'd into wKeyInventory      at new-game init) — shifted +26
INITIAL_TRANSFORM_UNLOCKS_OFFSET = 0x001DAF   # InitialTransformUnlocks  (1 byte; OR'd into wTransformUnlocks  at new-game init) — shifted +26
INITIAL_TRANSFORM_UNLOCKS2_OFFSET = 0x001DB0   # InitialTransformUnlocks2 (1 byte; OR'd into wTransformUnlocks2 at new-game init) — shifted +26
TRAP_CHEST_TABLE_OFFSET = 0x001DB1   # TrapChestTable (100 bytes; 0=no trap, 1-5=TRAP_* — offline trap dispatch from chests) — shifted +26
TRAP_KEY_TABLE_OFFSET = 0x001E15   # TrapKeyTable   (100 bytes; same encoding — offline trap dispatch from key slots) — shifted +26
LEVEL_COIN_ITEMS_OFFSET          = 0x05836C   # LevelCoinItems       (200 bytes; bank $16 — display treasure ID per coin slot, $FF=plain)
COIN_PAL_OVERRIDE_OFFSET         = 0x058434   # CoinPaletteOverrides (200 bytes; bank $16 — OBPAL per coin, $FF=default)
TRAP_COIN_TABLE_OFFSET           = 0x0584FC   # TrapCoinTable        (200 bytes; bank $16 — 0=no trap, 1-5=TRAP_* — offline trap dispatch from coins)
COIN_KEYRING_TARGETS_OFFSET      = 0x0585C4   # CoinKeyringTargets   (200 bytes; bank $16 — $FF=not keyring, 1-25=target owlevel)
LEVEL_COLOUR_COIN_BLOCK_ITEMS_OFFSET        = 0x02B904  # LevelColourCoinBlockItems       (200 bytes; same encoding as LevelCoinItems, separate 200-entry space for coin blocksanity)
COLOUR_COIN_BLOCK_PAL_OVERRIDE_OFFSET       = 0x02B9CC  # ColourCoinBlockPaletteOverrides (200 bytes; OBPAL per block, $FF=default; not consumed by ROM yet — portrait system not wired)
TRAP_COLOUR_COIN_BLOCK_TABLE_OFFSET         = 0x02BA94  # TrapColourCoinBlockTable        (200 bytes; 0=no trap, 1-5=TRAP_* — offline trap dispatch from coin blocks)
COLOUR_COIN_BLOCK_KEYRING_TARGETS_OFFSET    = 0x02BB5C  # ColourCoinBlockKeyringTargets   (200 bytes; $FF=not keyring, 1-25=target owlevel; read by GrantColourCoinBlockItem)
LEVEL_BOSS_ITEMS_OFFSET          = 0x05868C   # LevelBossItems       (10 bytes;  bank $16 — same encoding as LevelCoinItems)
SIGN_ITEMS_OFFSET                = 0x05874B   # SignItems            (136 bytes; bank $16 — door signpost item per door index, LevelCoinItems encoding)
SIGN_MESSAGES_OFFSET             = 0x13C800   # SignMessages         (136 * 96 bytes; SignFont glyphs per door signpost)
TRAP_SIGN_TABLE_OFFSET           = 0x0587D3   # TrapSignTable        (136 bytes; bank $16 — 0, TRAP_* or DOOR_KEY_CODE_BASE + door index)
SIGN_KEYRING_TARGETS_OFFSET      = 0x05901E   # SignKeyringTargets   (136 bytes; bank $16 pinned — per door index, a signpost keyring's owlevel 1-25, $FF=none)
# What a shop slot hands over when bought with no client attached
# (GrantShopItem, door_key_page.asm; pinned at bank $16 $5000).
SHOP_GRANT_ITEMS_OFFSET          = 0x059000   # ShopGrantItems       (10 bytes; LevelCoinItems encoding, $FF=nothing)
SHOP_KEYRING_TARGETS_OFFSET      = 0x05900A   # ShopKeyringTargets   (10 bytes; $FF=not keyring, 1-25=target owlevel)
TRAP_SHOP_TABLE_OFFSET           = 0x059014   # TrapShopTable        (10 bytes; 0, TRAP_* or DOOR_KEY_CODE_BASE + door index)
TRAP_BOSS_TABLE_OFFSET           = 0x058696   # TrapBossTable        (10 bytes;  bank $16 — 0=no trap, 1-5=TRAP_*)
BOSS_KEYRING_TARGETS_OFFSET      = 0x0586A0   # BossKeyringTargets   (10 bytes;  bank $16 — $FF=not keyring, 1-25=target owlevel)
TREASURE_DUMMY_TILE_OFFSET       = 0x099940   # TreasureGfx[$65] — 64 bytes (4 tiles, 2bpp)
TREASURE_ZOMBIE_TILE_OFFSET      = 0x0999c0   # TreasureZombieFormGfx    — 64 bytes (4 tiles, 2bpp)
TREASURE_FIRE_TILE_OFFSET        = 0x099a00   # TreasureFireFormGfx      — 64 bytes (4 tiles, 2bpp)
TREASURE_BAT_TILE_OFFSET         = 0x099a40   # TreasureBatFormGfx       — 64 bytes (4 tiles, 2bpp)
TREASURE_INVISIBLE_TILE_OFFSET   = 0x099a80   # TreasureInvisibleFormGfx — 64 bytes (4 tiles, 2bpp)
TREASURE_FAT_TILE_OFFSET         = 0x099ac0   # TreasureFatFormGfx       — 64 bytes (4 tiles, 2bpp)
TREASURE_SNOWMAN_TILE_OFFSET     = 0x099b00   # TreasureSnowmanFormGfx   — 64 bytes (4 tiles, 2bpp)
TREASURE_BOUNCY_TILE_OFFSET      = 0x099b40   # TreasureBouncyFormGfx    — 64 bytes (4 tiles, 2bpp)
TREASURE_YARN_TILE_OFFSET        = 0x099b80   # TreasureYarnFormGfx      — 64 bytes (4 tiles, 2bpp)
TREASURE_ICE_SKATIN_TILE_OFFSET  = 0x099bc0   # TreasureIceSkatinFormGfx — 64 bytes (4 tiles, 2bpp)
TREASURE_FLAT_TILE_OFFSET        = 0x099c00   # TreasureFlatFormGfx      — 64 bytes (4 tiles, 2bpp)
TREASURE_PUFFY_TILE_OFFSET       = 0x099c40   # TreasurePuffyFormGfx     — 64 bytes (4 tiles, 2bpp)
TREASURE_ROLL_TILE_OFFSET        = 0x099c80   # TreasureRollFormGfx      — 64 bytes (4 tiles, 2bpp)
TREASURE_DOOR_KEY_TILE_OFFSET    = 0x099d00   # TreasureDoorKeyGfx       — 64 bytes (4 tiles, 2bpp)
TREASURE_DOOR_UNLOCK_TILE_OFFSET = 0x099d40   # TreasureDoorUnlockGfx    — 64 bytes (4 tiles, 2bpp)
TREASURE_COMPASS_TILE_OFFSET     = 0x099d80   # TreasureCompassGfx       — 64 bytes (4 tiles, 2bpp)

# Vanilla Form icon extractions. Each entry:
#   (kind, offset, length, crop_x, crop_y, dest_offset)
# kind values:
#   "sprite":     RLE-compressed 8x16 sprite-pair sheet
#                 (src/gfx/enemies/*.2bpp.rle, src/gfx/cutscenes/*.2bpp.rle)
#   "sprite_raw": uncompressed 8x16 sprite-pair sheet
#                 (src/gfx/wario/*.2bpp — built with rgbgfx --interleave)
#   "tilemap":   uncompressed row-major 8x8 sheet
#                 (src/gfx/levels/main_tiles*.2bpp)
# Width is always 16 tiles; height is inferred from sheet size.
FORM_ICON_EXTRACTIONS = (
    ("sprite",     0x1a8a8a, 824,    96,  0, TREASURE_ZOMBIE_TILE_OFFSET),
    ("sprite",     0x1a945b, 544,    53,  0, TREASURE_BAT_TILE_OFFSET),
    ("sprite",     0x0a5ebd, 3175,   88,  0, TREASURE_INVISIBLE_TILE_OFFSET),
    ("sprite",     0x1a85b3, 854,    72, 16, TREASURE_FAT_TILE_OFFSET),
    ("sprite_raw", 0x1e8000, 2048,    1, 48, TREASURE_SNOWMAN_TILE_OFFSET),
    ("sprite",     0x0a5ebd, 3175,  108, 62, TREASURE_BOUNCY_TILE_OFFSET),
    ("sprite",     0x1a090d, 844,   108,  0, TREASURE_YARN_TILE_OFFSET),
    ("sprite_raw", 0x025000, 2048,  104,  0, TREASURE_FLAT_TILE_OFFSET),
    ("sprite_raw", 0x027000, 2048,   97, 33, TREASURE_PUFFY_TILE_OFFSET),
)

# Form icons built by horizontally mirroring a half-sprite into a full icon.
# Each entry: (kind, offset, length, crop_x, crop_y, half_w, half_h, dest_offset)
# Pipeline: decode source, crop a half_w x half_h region at (crop_x, crop_y),
# stitch it next to its horizontal flip to form a (2*half_w) x half_h full
# image, center-pad that onto a 16x16 white canvas, encode as 4 tiles.
FORM_ICON_MIRRORED_EXTRACTIONS = (
    # Ice Skatin' Form — half-snowflake from brrr_bear (game mirrors it at runtime too).
    ("sprite", 0x1ad4ea, 887, 122, 2, 6, 12, TREASURE_ICE_SKATIN_TILE_OFFSET),
    # Fire Form — half-flame from fire_bot, mirrored to form a full flame shape.
    ("sprite", 0x1ac234, 988,  97, 0, 7, 15, TREASURE_FIRE_TILE_OFFSET),
)

# Form icons built by cropping a full 16x16 region and horizontally flipping
# it. Same shape as FORM_ICON_EXTRACTIONS but the encoder mirrors the pixels
# left-to-right before encoding as tiles.
FORM_ICON_FLIPPED_EXTRACTIONS = (
    # Roll Form — Wario face-rolling frame from the slide sheet, mirrored so
    # motion trail is on the right (matches rolling right visually).
    ("sprite_raw", 0x025000, 2048, 112, 32, TREASURE_ROLL_TILE_OFFSET),
)
# Graphics built from the user's vanilla font (RLE, 16 tiles wide) at patch
# time, so none ship: the signpost box's down arrow (SignFontArrow: 2 1bpp
# glyphs, see _build_sign_arrow) and the message/key tracker fonts' letters
# (see _build_vanilla_font_tiles).
VANILLA_FONT_SOURCE = (0x1f1d5d, 3685)
SIGN_ARROW_GLYPHS_OFFSET         = 0x052C82   # SignFontArrow
MSG_FONT_TILES_OFFSET            = 0x027800   # MsgFontTiles — 32 bytes per glyph
TITLE_SMALL_FONT_OFFSET          = 0x09AC92   # TitleSmallFontGfx — 16 bytes per tile
CHECKS_EXTRA_TILES_OFFSET        = 0x09AAF2   # ChecksExtraTilesGfx — 16 bytes per tile

# Door key icon: the locked door's handle and keyhole, cut out of the vanilla
# door tiles (main_tiles38, plain 16-tile-wide sheet) — see _build_door_key_icon.
DOOR_KEY_ICON_SOURCE = (0x157000, 2048)
# The "!" bubble's left half: WarioClearGfx (bank $0b, $7000) tile $48 and
# the one below it (8x16 OBJ pair) — see _build_door_unlock_icon.
DOOR_UNLOCK_ICON_SOURCE = 0x02f000 + 0x48 * 16

TREASURE_DUMMY_PAL_OFFSET        = 0x09BD45   # TreasureOBPals[$65] — 1 byte (palette index)
TREASURE_GFX_BASE                = 0x098000   # TreasureGfx[0] — each entry 64 bytes
TREASURE_PAL_BASE                = 0x09BCE0   # TreasureOBPals[0] — each entry 1 byte
KEY_COLOR_PALS = [0x08, 0x05, 0x06, 0x07]    # OBPAL: grey, red, green, blue
OBPAL_TREASURE_PURPLE = 0x09
# Combined unlock items: blue (OBPAL_TREASURE_BLUE). Purple until 2026-11-29;
# in a level purple and yellow pictures share one sprite palette, so no item
# is purple any more (see PatchCoinPicturePalettes, key_labels.asm).
COMBINED_ITEM_PAL = 0x07

# Coin-bundle items (repurposed crest treasure IDs $51-$54). Each gets its
# own OBPAL_TREASURE_* so wherever the coin bundle lands (chest / key /
# coin slot) the ROM's palette override system renders the sprite in the
# denomination's intended color instead of whatever the slot's default
# palette holds (usually the slot color = grey/red/green/blue).
COIN_BUNDLE_PALS = {
    "1 Coin":    0x04,   # OBPAL_TREASURE_YELLOW
    "10 Coins":  0x05,   # OBPAL_TREASURE_RED
    "25 Coins":  0x06,   # OBPAL_TREASURE_GREEN
    "50 Coins":  0x08,   # OBPAL_TREASURE_GREY (silver)
}

def _wl3_rle_decompress(src: bytes) -> bytes:
    """WL3 run-length encoding. Command byte: high bit set = copy N literal
    bytes; clear = repeat next byte N times. Terminates on end of input."""
    out = bytearray()
    pos = 0
    while pos < len(src):
        cmd = src[pos]
        pos += 1
        if pos >= len(src):
            break
        length = cmd & 0x7F
        if cmd & 0x80:
            out.extend(src[pos:pos + length])
            pos += length
        else:
            out.extend([src[pos]] * length)
            pos += 1
    return bytes(out)


def _decode_2bpp_tile(tile16: bytes):
    """Decode a 16-byte 2bpp tile into an 8x8 grid of palette indices (0-3)."""
    grid = [[0] * 8 for _ in range(8)]
    for y in range(8):
        lo, hi = tile16[y * 2], tile16[y * 2 + 1]
        for x in range(8):
            bit = 7 - x
            grid[y][x] = ((lo >> bit) & 1) | (((hi >> bit) & 1) << 1)
    return grid


def _decode_sprite_sheet(sheet_2bpp: bytes, width_tiles: int = 16):
    """Decode an rgbgfx --interleave sheet (8x16 sprite-pair tile order).
    Sprite (col, row) occupies tiles 2*(col+width*row) (top, y=0..7) and
    2*(col+width*row)+1 (bottom, y=8..15). Height is inferred from sheet size.
    Returns a pixel grid of shape (sprite_rows*16) x (width_tiles*8)."""
    num_tiles = len(sheet_2bpp) // 16
    sprite_rows = num_tiles // (width_tiles * 2)
    pixels = [[0] * (width_tiles * 8) for _ in range(sprite_rows * 16)]
    for row in range(sprite_rows):
        for col in range(width_tiles):
            base = 2 * (col + width_tiles * row)
            top = _decode_2bpp_tile(sheet_2bpp[base * 16:(base + 1) * 16])
            bot = _decode_2bpp_tile(sheet_2bpp[(base + 1) * 16:(base + 2) * 16])
            for yy in range(8):
                for xx in range(8):
                    pixels[row * 16 + yy][col * 8 + xx] = top[yy][xx]
                    pixels[row * 16 + 8 + yy][col * 8 + xx] = bot[yy][xx]
    return pixels


def _decode_tilemap(sheet_2bpp: bytes, width_tiles: int):
    """Decode a plain row-major 8x8 tile sheet (no --interleave). Returns a
    pixel grid sized (height * 8) x (width_tiles * 8), where height is derived
    from sheet size."""
    num_tiles = len(sheet_2bpp) // 16
    height_tiles = num_tiles // width_tiles
    pixels = [[0] * (width_tiles * 8) for _ in range(height_tiles * 8)]
    for ti in range(num_tiles):
        row, col = divmod(ti, width_tiles)
        tile = _decode_2bpp_tile(sheet_2bpp[ti * 16:(ti + 1) * 16])
        for yy in range(8):
            for xx in range(8):
                pixels[row * 8 + yy][col * 8 + xx] = tile[yy][xx]
    return pixels


def _encode_icon_from_pixels(pixels, crop_x: int, crop_y: int,
                             flip_h: bool = False) -> bytes:
    """Crop a 16x16 region from a pixel grid and encode as 4 tiles of 2bpp
    in rgbgfx --interleave order (TL, BL, TR, BR). Returns 64 bytes.
    When flip_h is True, the 16x16 region is horizontally mirrored before
    encoding (so an icon designed as "facing right" becomes "facing left")."""
    def px(y: int, x: int) -> int:
        if flip_h:
            return pixels[crop_y + y][crop_x + 15 - x]
        return pixels[crop_y + y][crop_x + x]
    def encode_tile(ty: int, tx: int) -> bytes:
        out = bytearray()
        for y in range(8):
            lo = hi = 0
            for x in range(8):
                v = px(ty * 8 + y, tx * 8 + x)
                bit = 7 - x
                lo |= (v & 1) << bit
                hi |= ((v >> 1) & 1) << bit
            out += bytes([lo, hi])
        return bytes(out)

    return encode_tile(0, 0) + encode_tile(1, 0) + encode_tile(0, 1) + encode_tile(1, 1)


def _build_door_key_icon(pixels) -> bytes:
    """The door key popup icon: the handle and keyhole drawn on the vanilla
    padlock door (main_tiles38 tiles 26/42, sheet pixels x 80-86, y 11-23),
    cut out of the door panel and centred on a 16x16 canvas.
      - door-panel pixels (colour 2) reachable from the crop's edge become
        transparent, as do the 2 door-frame pixels the crop catches;
      - colour 0 (the knob's shine, the keyhole ring) becomes 1, as 0 is
        transparent in an icon; 1 becomes 2."""
    x0, y0, w, h = 80, 11, 7, 13
    crop = [[pixels[y0 + y][x0 + x] for x in range(w)] for y in range(h)]
    panel = set()
    stack = [(y, x) for y in range(h) for x in range(w)
             if y in (0, h - 1) or x in (0, w - 1)]
    while stack:
        y, x = stack.pop()
        if not (0 <= y < h and 0 <= x < w) or (y, x) in panel or crop[y][x] != 2:
            continue
        panel.add((y, x))
        stack += [(y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)]
    panel |= {(0, 5), (12, 5)}  # door frame
    remap = {0: 1, 1: 2, 2: 2, 3: 3}
    canvas = [[0] * 16 for _ in range(16)]
    for y in range(h):
        for x in range(w):
            if (y, x) not in panel:
                canvas[1 + y][4 + x] = remap[crop[y][x]]
    return _encode_icon_from_pixels(canvas, 0, 0)


def _build_door_unlock_icon(tiles: bytes) -> bytes:
    """The underwater door unlock popup icon: the vanilla "!" bubble (the
    chest-opening pose's), 2 stacked tiles of its left half, the right half
    their mirror image (as the game draws it, with OAM_XFLIP)."""
    canvas = [[0] * 16 for _ in range(16)]
    for t in range(2):
        for r in range(8):
            lo, hi = tiles[t * 16 + r * 2], tiles[t * 16 + r * 2 + 1]
            for c in range(8):
                p = ((lo >> (7 - c)) & 1) | (((hi >> (7 - c)) & 1) << 1)
                canvas[t * 8 + r][c] = p
                canvas[t * 8 + r][15 - c] = p
    return _encode_icon_from_pixels(canvas, 0, 0)


def _build_compass_icon(rom: bytes) -> bytes:
    """The Compass icon (the HUD items): the overworld map's compass as the
    North map shows it, from the ROM being patched - the rose from the
    map's own tiles ($170-$178, 24x24: its darkest colour), the sprite that
    fills it (the common sheet's tile pair $46, and its mirror image) and
    the "N" on top (pair $48). An icon is 16x16, so it is the middle of
    the 24x24: the face, without the arrow tips. Colours: 1 the letter,
    2 the face, 3 the lines."""
    from . import overworld_adjust as oa
    own = oa._tiles(oa._unpack(rom, OVERWORLD_NORTH_GFX_OFFSET, 0x1800) + bytes(0x1800))
    common = oa._tiles(oa._unpack(rom, OVERWORLD_COMMON_GFX_OFFSET, 0x1800) + bytes(0x1800))
    big = [[0] * 24 for _ in range(24)]
    for i in range(9):
        for p, value in enumerate(own[0x170 + i]):
            if value == 3:
                big[(i // 3) * 8 + p // 8][(i % 3) * 8 + p % 8] = 3

    def pair(tile: int) -> list:
        """an 8x16 sprite: 16 rows of 8"""
        return [list(common[tile + t][y * 8:y * 8 + 8]) for t in range(2) for y in range(8)]

    face = [row + row[::-1] for row in pair(0x46)]
    for y in range(16):
        for x in range(16):
            if face[y][x] and not big[4 + y][4 + x]:
                big[4 + y][4 + x] = 2
    for y, row in enumerate(pair(0x48)):
        for x, value in enumerate(row):
            if value:
                big[4 + y][8 + x] = 1 if value == 1 else 3
    for y, x in ((4, 4), (4, 19), (19, 4), (19, 19)):     # a stray dot of an arrow in each corner
        big[y][x] = 0
    return _encode_icon_from_pixels(big, 4, 4)


def _build_sign_arrow(pixels) -> bytes:
    """The message box's down arrow: the vanilla font's (tile 13, 21; text =
    its 2 lightest colours) as 2 1bpp glyphs, left then right half, shifted
    so it centres on the line between them (the box's middle)."""
    rows = [sum((pixels[21 * 8 + r][13 * 8 + c] < 2) << (7 - c) for c in range(8))
            for r in range(8)]
    arrow = [row << 3 for row in rows]  # 5 wide at 1-5 -> 6-10 of 16
    return bytes(v >> 8 for v in arrow) + bytes(v & 0xFF for v in arrow)


def _build_vanilla_font_tiles(font: bytes) -> "list[tuple[int, bytes]]":
    """(offset, bytes) writes for the hack's fonts' letters, which are the
    vanilla font's (font.2bpp: digits $130, A-P $140, Q-Z $150, dash $15A;
    ink = colour 0):
      - MsgFontTiles (tools/build_msg_font.py): 8x16 sprite pairs, ink as
        colour 1 with a colour-2 drop shadow one pixel down-right, in the
        order A-Z, 0-9, space, -, &, . (space, & and . are hand-made);
      - TitleSmallFontGfx / ChecksExtraTilesGfx: 8x8 tiles, ink as colour 3
        with a colour-2 shadow one pixel down-right."""
    def ink(tile: int) -> "list[int]":
        b = font[tile * 16:tile * 16 + 16]
        return [~(b[2 * r] | b[2 * r + 1]) & 0xFF for r in range(8)]

    def letter(ch: str) -> int:
        if ch.isdigit():
            return 0x130 + int(ch)
        if ch == "-":
            return 0x15A
        return 0x140 + ord(ch) - ord("A")

    def sprite_pair(tile: int) -> bytes:
        body = ink(tile) + [0] * 8                      # 8x16, rows of colour 1
        shadow = [((body[r - 1] >> 1) & ~body[r]) & 0xFF if r else 0 for r in range(16)]
        return bytes(x for r in range(16) for x in (body[r], shadow[r]))

    def small(tile: int) -> bytes:
        k = ink(tile)
        return bytes(x for r in range(8)
                     for x in (k[r], k[r] | ((k[r - 1] >> 1) if r else 0)))

    writes = []
    for i, ch in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -"):
        if ch != " ":
            writes.append((MSG_FONT_TILES_OFFSET + i * 32, sprite_pair(letter(ch))))
    for i, ch in enumerate("KEYS,BOCHT"):
        if ch != ",":
            writes.append((TITLE_SMALL_FONT_OFFSET + i * 16, small(letter(ch))))
    for i, ch in ((2, "W"), (3, "N"), (5, "D"), (6, "G"), (7, "R")):
        writes.append((CHECKS_EXTRA_TILES_OFFSET + i * 16, small(letter(ch))))
    return writes


def _build_mirrored_icon(pixels, crop_x: int, crop_y: int, half_w: int, half_h: int) -> bytes:
    """Build a 16x16 icon by horizontally mirroring a half-sprite:
      1. Take a half_w x half_h crop at (crop_x, crop_y) from the source grid.
      2. Produce its horizontal flip.
      3. Stitch the two halves into a (2*half_w) x half_h full image.
      4. Center-pad that onto a 16x16 canvas (palette index 0 = white).
      5. Encode as 4 tiles.
    Pal 0 is used for padding because our treasure icons treat it as the
    background/transparent color."""
    full_w = 2 * half_w
    assert full_w <= 16 and half_h <= 16, "mirrored icon must fit in 16x16"
    canvas = [[0] * 16 for _ in range(16)]
    offset_x = (16 - full_w) // 2
    offset_y = (16 - half_h) // 2
    for y in range(half_h):
        row = pixels[crop_y + y]
        for x in range(half_w):
            v = row[crop_x + x]
            canvas[offset_y + y][offset_x + x] = v
            canvas[offset_y + y][offset_x + full_w - 1 - x] = v
    return _encode_icon_from_pixels(canvas, 0, 0)


def _build_key_portrait() -> bytes:
    """Generate 16x16 key icon portrait (4 tiles, 2bpp) programmatically.
    Color 1=highlight, 2=fill (themed), 3=outline. No embedded game assets."""
    # 16x16 pixel grid: 0=transparent, 1=highlight, 2=fill, 3=outline
    rows = [
        "00000333" "33300000",  # row 0
        "00033112" "22233000",  # row 1
        "00311222" "22222300",  # row 2
        "00312333" "33322300",  # row 3
        "00322333" "33322300",  # row 4
        "00322222" "22222300",  # row 5
        "00033222" "22233000",  # row 6
        "00000333" "33300000",  # row 7
        "00000031" "23000000",  # row 8
        "00000003" "30000000",  # row 9
        "00000031" "23330000",  # row 10
        "00000032" "22213000",  # row 11
        "00000032" "23330000",  # row 12
        "00000032" "23330000",  # row 13
        "00000032" "22213000",  # row 14
        "00000003" "33330000",  # row 15
    ]
    # Convert to 4 tiles (top-left, bottom-left, top-right, bottom-right)
    out = bytearray()
    for ty, tx in [(0, 0), (8, 0), (0, 8), (8, 8)]:
        for y in range(8):
            lo = hi = 0
            for x in range(8):
                px = int(rows[ty + y][tx + x])
                bit = 7 - x
                lo |= (px & 1) << bit
                hi |= ((px >> 1) & 1) << bit
            out.append(lo)
            out.append(hi)
    return bytes(out)

KEY_PORTRAIT_TILES = _build_key_portrait()
LEVEL_MUSIC_OFFSET               = 0x03FE40   # LevelMusic table (25 levels × 16 bytes = 400 bytes)
SOUND_HEADERS_OFFSET             = 0x031566   # SoundHeaders (8 bytes a sound; sound id N is entry N-1)
IMPORTED_MUSIC_OFFSET            = 0x174000   # ImportedMusic1: banks $5d-$5f, kept empty for apply_wl2_music
CONVERTED_MUSIC_OFFSET           = 0x168000   # ConvertedMusic1: the first of CONVERTED_MUSIC_BANKS
WAVE_SAMPLES_EXT_OFFSET          = 0x033B48   # WaveSamplesExt: the wave channel's waveforms, 16 bytes each;
                                              # 12 of the game's ($10-$1b), then 36 spare slots:
                                              # $1c-$25 Pokemon Crystal's, $26-$3f handed out as needed
WAVEFORM_FIRST_FREE      = 0x26
WAVEFORM_LAST            = 0x3f
# banks the build keeps empty ($ff) for translated songs (audio.asm, ConvertedMusic1-15)
CONVERTED_MUSIC_BANKS    = (0x5a, 0x5b, 0x5c, 0x59, 0x4a, 0x4b, 0x4c, 0x4d,
                            0x1b, 0x1c, 0x1d, 0x1e, 0x1f, 0x66, 0x67)
CONVERTED_FIRST_MUSIC_ID = 0x6a               # the unused sound headers after Wario Land II's
CONVERTED_LAST_MUSIC_ID  = 0x100


def _place_converted_song(rom: bytearray, convert):
    """Put a translated song in the next free space of the converted-music
    banks and give it the next unused sound header. convert(address) ->
    (bytes, header offset, channel count, loops); it may raise ValueError.
    -> the song's sound id, or None when there is no room left. Keeps no
    state of its own (it reads the ROM), so every music option can use it."""
    first = bytes(rom[SOUND_HEADERS_OFFSET:SOUND_HEADERS_OFFSET + 8])
    sound_id = None
    for candidate in range(CONVERTED_FIRST_MUSIC_ID, CONVERTED_LAST_MUSIC_ID + 1):
        entry = SOUND_HEADERS_OFFSET + 8 * (candidate - 1)
        if bytes(rom[entry:entry + 8]) == first:          # still the build's filler header
            sound_id = candidate
            break
    if sound_id is None:
        return None
    # Wario Land II Music's three banks too, unless its step filled them
    # (told by its first sound header, a filler header until then)
    banks = CONVERTED_MUSIC_BANKS
    entry = SOUND_HEADERS_OFFSET + 8 * (WL2_FIRST_MUSIC_ID - 1)
    if bytes(rom[entry:entry + 8]) == first:
        banks = banks + tuple(WL3_IMPORT_BANK + i for i in range(len(WL2_MUSIC_BANKS)))
    bank_index, used = 0, 0
    for i, bank in enumerate(banks):
        data = bytes(rom[bank * 0x4000:(bank + 1) * 0x4000]).rstrip(b"\xff")
        if data:
            bank_index, used = i, len(data)
    size = len(convert(0x4000)[0])        # the size does not depend on the address
    if used + size > 0x4000:
        bank_index, used = bank_index + 1, 0
    if bank_index >= len(banks):
        return None
    blob, header_at, channels, _loops = convert(0x4000 + used)
    dst = banks[bank_index] * 0x4000 + used
    rom[dst:dst + len(blob)] = blob
    addr = 0x4000 + used + header_at
    entry = SOUND_HEADERS_OFFSET + 8 * (sound_id - 1)
    rom[entry:entry + 8] = bytes([addr & 0xFF, addr >> 8, banks[bank_index],
                                  first[3], first[4], first[5], channels, 0])
    return sound_id


# Wario Land 3's own songs that a music option's "slots" give another game's
# song of the same kind (music_categories.py): (sound id, kind, longest).
# longest None: the song goes round until the game stops it (or the game cuts
# it off), so any song of the kind will do, one that goes round by preference.
# A number: a jingle the game leaves that many seconds for, so only a song
# that plays once and is no longer than that.
MUSIC_SLOTS = (
    (0x27, "boss", None),              # the bosses' battle
    (0x35, "boss", None),              # the hidden figure, first battle
    (0x3a, "boss", None),              # the hidden figure, second battle
    (0x23, "fanfare", None),           # level clear, no treasure
    (0x28, "fanfare", None),           # level clear, with a treasure
    (0x29, "fanfare", None),           # boss defeated
    (0x24, "fanfare", 8.5),            # a chest's treasure (4.8 seconds)
    (0x2b, "fanfare", 3.0),            # golf hole cleared, and an item picked up (2.0 seconds)
    (0x2d, "boss_intro", None),        # a boss shows up
    (0x16, "extra", None),             # Hot Wario
    (0x17, "extra", None),             # Fat Wario
    (0x18, "extra", None),             # Bouncy Wario
    (0x19, "extra", None),             # Zombie Wario
    (0x1a, "extra", None),             # Flat Wario
    (0x1b, "extra", None),             # Crazy Wario
    (0x1c, "extra", None),             # Invisible Wario
    (0x1d, "extra", None),             # Snowman Wario
    (0x1e, "extra", None),             # Owl Wario
    (0x1f, "extra", None),             # Ball o' String Wario
    (0x20, "extra", None),             # Vampire Wario
    (0x26, "extra", None),             # golf, a hole being played
    (0x2f, "extra", None),             # the golf lobby
    (0x2a, "game_over", None),         # golf lost (a 2.2 second jingle; the Game Over screen starts with it too)
    (0x39, "boss_intro", None),        # the hidden figure shows up
    (0x21, "map", None),               # the overworld by day
    (0x22, "map", None),               # the overworld by night
    (0x33, "menu", None),              # title screen
    (0x37, "menu", None),              # treasure collection
    (0x2e, "menu", None),              # action help
    (0x30, "game_over", None),         # the Game Over screen, after its jingle
    (0x34, "scene", None),             # intro
    (0x32, "scene", None),             # the temple (the hidden figure speaks)
    (0x2c, "scene", None),             # the music boxes play
    (0x15, "ending", None),            # credits
    (0x38, "ending", None),            # epilogue
    (0x36, "ending", None),            # perfect
)
GAME_OVER_JINGLE_SLOT = 0x2a


# The jingle an item picked up on the move plays (a Non-Stop chest's too),
# and the ROM byte with the frames the level's music waits for it
# (ItemJingleFrames, door_key_page.asm).
# Wario palette offsets (also read by the Adjuster, wario_adjust.py) — hand-curated list of positions in each
# WarioXxxPal palette that contain visually-impactful colors.
# OVERALLS_OFFSETS points at black/dark outline slots; SHIRT_OFFSETS at
# white/highlight slots. These are the ONLY positions that demonstrably
# affect Wario's rendered sprite — sub-palette B positions (where
# logical "shirt yellow" and "overalls purple" live in vanilla) appear
# to be loaded but unused by Wario's sprite tiles.
# NOTE: This means changing "shirt" affects eye whites + gloves; changing
# "overalls" affects the outline.
WARIO_OVERALLS_OFFSETS = [
    0xc806, 0xc812, 0xc826, 0xc82e, 0xc836, 0xc83e, 0xc846, 0xc84e,
    0xc856, 0xc85a, 0xc85e, 0xc866, 0xc86e, 0xc876, 0xc87e, 0xc886,
    0xc89e, 0xc8ae, 0xc8be, 0xc8c6, 0xc8ce, 0xc8d6, 0xc8de, 0xc8ee,
    0xc8fe, 0xc90e, 0xc916, 0xc936, 0xc942, 0xc956, 0xc95e, 0xc96e,
    0xc97e, 0xc996, 0xc99e, 0xc9a6, 0xc9ae, 0xc9c6, 0xc9d6, 0xc9e6,
]
WARIO_SHIRT_OFFSETS = [off - 4 for off in WARIO_OVERALLS_OFFSETS]


# The enemy groups, for the Adjuster's Enemies tab (enemy_adjust.py), which
# finds every enemy's picture and palettes by walking them: ObjectGroups is a
# table of 4-byte entries (two pointers; the second to the group) that ends
# where the first group, ObjectGroup0, begins.
OBJECT_GROUPS_OFFSET      = 0x065062
OBJECT_GROUP_0_OFFSET     = 0x0653F2

# The sound driver's way in, for the Adjuster's song preview (song_preview.py),
# which runs the driver itself: InitAudio once, a sound id (high byte,
# low byte) in hMusicID, then HandleSound once a frame.
# the level data the Adjuster draws its room pictures from (level_adjust.py)
LEVEL_HEADERS_OFFSET          = 0x0C0305
LEVEL_ROOMS_OFFSET            = 0x0C055E
ROOM_GFX_OFFSET               = 0x0C06F0
ROOM_BLOCK_TILES_OFFSET       = 0x0C0B4C
ROOM_BLOCK_ATTRIBUTES_OFFSET  = 0x0C0C10
MAIN_TILES_POINTERS_OFFSET    = 0x0C0CD4
SPECIAL_TILES_POINTERS_OFFSET = 0x0C0D36
ROOM_PALS_OFFSET              = 0x0C0D5A
ROOM_PAL_CYCLES_OFFSET        = 0x0C0E90
ANIMATED_TILES_GROUPS_OFFSET  = 0x0C0F24
ANIMATED_TILES_GFX_OFFSET     = 0x0D0071
LEVELS_COMMON_GFX_OFFSET      = 0x00C000
BLOCKSET_TILES_0_OFFSET       = 0x0E2C0B
MAIN_TILES_0_OFFSET           = 0x144000
SPECIAL_TILES_0_OFFSET        = 0x138000
LEVEL_PALETTES_OFFSET         = 0x0CC000
# the overworld map the Adjuster draws (overworld_adjust.py)
OVERWORLD_PALETTES_OFFSET       = 0x084000
OVERWORLD_NORTH_TILEMAP_OFFSET  = 0x085BEF
OVERWORLD_NORTH_ATTRMAP_OFFSET  = 0x085D79
OVERWORLD_WEST_TILEMAP_OFFSET   = 0x085F07
OVERWORLD_WEST_ATTRMAP_OFFSET   = 0x0860FF
OVERWORLD_SOUTH_TILEMAP_OFFSET  = 0x086292
OVERWORLD_SOUTH_ATTRMAP_OFFSET  = 0x086417
OVERWORLD_EAST_TILEMAP_OFFSET   = 0x086546
OVERWORLD_EAST_ATTRMAP_OFFSET   = 0x086700
OVERWORLD_NORTH_GFX_OFFSET      = 0x088000
OVERWORLD_WEST_GFX_OFFSET       = 0x088D13
OVERWORLD_COMMON_GFX_OFFSET     = 0x08A15C
OVERWORLD_SOUTH_GFX_OFFSET      = 0x08C000
OVERWORLD_EAST_GFX_OFFSET       = 0x08D363
# by side: North, West, South, East
OVERWORLD_MAP_OFFSETS = [(OVERWORLD_NORTH_TILEMAP_OFFSET, OVERWORLD_NORTH_ATTRMAP_OFFSET),
                         (OVERWORLD_WEST_TILEMAP_OFFSET, OVERWORLD_WEST_ATTRMAP_OFFSET),
                         (OVERWORLD_SOUTH_TILEMAP_OFFSET, OVERWORLD_SOUTH_ATTRMAP_OFFSET),
                         (OVERWORLD_EAST_TILEMAP_OFFSET, OVERWORLD_EAST_ATTRMAP_OFFSET)]
OVERWORLD_GFX_OFFSETS = [OVERWORLD_NORTH_GFX_OFFSET, OVERWORLD_WEST_GFX_OFFSET,
                         OVERWORLD_SOUTH_GFX_OFFSET, OVERWORLD_EAST_GFX_OFFSET]
INIT_AUDIO_ADDR           = 0x0010DC
HANDLE_SOUND_ADDR         = 0x000298
MUSIC_ID_HRAM             = 0x00FFB1
ITEM_JINGLE_SLOT          = 0x2b
ITEM_JINGLE_FRAMES_OFFSET = 0x059C47


def _give_slot_song(rom: bytearray, params: dict, slot: int, sound_id: int) -> None:
    """Make one of the game's own songs (sound id slot) play the song of
    sound_id instead: the slot's sound header becomes a copy of that song's.
    Everything that starts the slot's song then starts the other one.
    params: the music option's plan; its "jingle_frames" is how long the
    item jingle's new song lasts."""
    src = SOUND_HEADERS_OFFSET + 8 * (sound_id - 1)
    dst = SOUND_HEADERS_OFFSET + 8 * (slot - 1)
    rom[dst:dst + 8] = rom[src:src + 8]
    if slot == ITEM_JINGLE_SLOT and params.get("jingle_frames"):
        rom[ITEM_JINGLE_FRAMES_OFFSET] = max(1, min(255, int(params["jingle_frames"])))


def _alloc_waveform(rom: bytearray, data: bytes):
    """-> the WL3 timbre of a spare waveform slot holding these 16 bytes
    (copied from another game's ROM), writing them to the first empty slot
    if no slot has them yet. None: no slot left."""
    data = bytes(data)
    if len(data) != 16 or not any(data):
        return None                       # an empty slot is all zeros: it cannot hold silence
    for timbre in range(WAVEFORM_FIRST_FREE, WAVEFORM_LAST + 1):
        at = WAVE_SAMPLES_EXT_OFFSET + 16 * (timbre - 0x10)
        have = bytes(rom[at:at + 16])
        if have == data:
            return timbre
        if not any(have):
            rom[at:at + 16] = data
            return timbre
    return None

# --- Wario Land II music (apply_wl2_music) ---
# WL2 uses an earlier version of WL3's sound driver: same song format, same
# commands, same instruments. Its three music banks are copied whole from
# the player's own WL2 ROM into WL3's banks $5d-$5f, where every song keeps
# its address, and each song gets one of the unused sound headers after
# WL3's own music (ids $3b up). Nothing of WL2 is in the apworld: only where
# its songs are, for this one ROM (the hash below).
WL2_ROM_SHA1    = "ae37915058035df4ceedd72d709f91efb4878eff"   # Wario Land II (USA, Europe) GBC
WL2_MUSIC_BANKS = (0x19, 0x1a, 0x1b)          # copied to IMPORTED_MUSIC_OFFSET, in this order
WL3_IMPORT_BANK = 0x5d
WL2_FIRST_MUSIC_ID = 0x3b                     # first unused sound header (NUM_MUSICS + 1)
# (WL2 bank, address, channels, loops). Found by scanning the ROM for song
# headers whose channels read cleanly as WL3 commands; not yet named.
WL2_SONGS = [
    (0x19, 0x4545, 4, 1), (0x19, 0x47b0, 4, 1), (0x19, 0x493a, 3, 1), (0x19, 0x4d53, 4, 1),
    (0x19, 0x51af, 4, 1), (0x19, 0x54a2, 3, 1), (0x19, 0x5748, 2, 1), (0x19, 0x59fb, 3, 1),
    (0x19, 0x6012, 3, 1), (0x19, 0x63a1, 4, 1), (0x19, 0x6613, 2, 1), (0x19, 0x694a, 3, 1),
    (0x19, 0x6bcc, 4, 1), (0x19, 0x6f68, 4, 1), (0x19, 0x7216, 4, 1), (0x19, 0x745e, 3, 1),
    (0x19, 0x76e2, 2, 1), (0x19, 0x79bf, 3, 1), (0x19, 0x7af9, 3, 1), (0x19, 0x7d58, 3, 0),
    (0x19, 0x7ede, 4, 1), (0x1a, 0x4328, 4, 1), (0x1a, 0x4797, 4, 1), (0x1a, 0x4d5a, 4, 1),
    (0x1a, 0x531f, 4, 1), (0x1a, 0x53cf, 3, 0), (0x1a, 0x5516, 4, 1), (0x1a, 0x56e5, 4, 1),
    (0x1a, 0x57ba, 4, 0), (0x1a, 0x5a6b, 3, 1), (0x1a, 0x5be6, 3, 1), (0x1a, 0x5d2c, 3, 1),
    (0x1a, 0x5ebf, 3, 1), (0x1a, 0x5f97, 2, 1), (0x1a, 0x607b, 3, 1), (0x1a, 0x6200, 3, 1),
    (0x1a, 0x62a2, 2, 1), (0x1a, 0x64ba, 4, 0), (0x1a, 0x657a, 4, 0), (0x1a, 0x678b, 4, 1),
    (0x1a, 0x698d, 3, 1), (0x1a, 0x78cd, 4, 0), (0x1a, 0x7adc, 3, 1), (0x1b, 0x454d, 4, 1),
    (0x1b, 0x471c, 2, 1), (0x1b, 0x4a4d, 4, 1), (0x1b, 0x4f74, 4, 1),
]
MUSIC_BOXES_REQUIRED_OFFSET      = 0x080F85   # MusicBoxesRequired byte in Bank 20
BOSSES_REQUIRED_OFFSET           = 0x081070   # BossesRequired byte in Bank 20 (0 = boss wincon disabled)
VICTORY_CONDITION_OPT_OFFSET     = 0x081071   # VictoryConditionOpt byte in Bank 20 (0=music_boxes, 1=bosses)
TOTAL_AP_CHECKS_OFFSET           = 0x08107C   # TotalAPChecks 2-byte BCD in Bank 20 (denominator on treasure-map "NNN/MMM")
RICHTERTOFFEN_SHAKE_OFFSET       = 0x041106   # CountRichtertoffenFunc.LandShake: `jp DoGroundShake` in Bank $10 (made a `ret` with the enemizer)
AP_OVERWORLD_MSGS_OFFSET         = 0x05BFEF   # APOverworldMsgs: 1 = the ROM shows overworld messages itself (read by the client)
HUD_CHECK_LISTS_OFFSET           = 0x058900   # HudCheckLists in Bank $16 (pinned): the HUD strip's check flags per level (_hud_check_lists)
HUD_CHECK_LISTS_SIZE             = 0x580      # (treasure_constants.asm)
HUD_START_FLAGS_OFFSET           = 0x058ED5   # HudStartFlags (bank $16): 4 bytes, a bit a level (0-24) whose HUD counter shows without its compass
SONG_TITLES_OFFSET               = 0x059400   # SongTitles (bank $16, pinned): 25 levels x 40 bytes; the line the pause menu's sign scrolls
SONG_TITLES_NIGHT_OFFSET         = 0x05B840   # SongTitlesNight (bank $16, pinned): the same for the levels by night
AP_AUTH_TOKEN_OFFSET             = 0x05BFF0   # APAuthToken: the last 16 bytes of Bank $16 (pinned); the client logs in with them (client.py set_auth)
AP_CHECK_COUNT_MASK_OFFSET       = 0x004D4C   # RecomputeAPChecksCollected.mask in Bank 1 (AP_CHECKS_* bits: the kinds of check counted)
START_WITH_AXE_OFFSET            = 0x080F86   # StartWithAxeOpt byte in Bank 20
START_WITH_MAG_GLASS_OFFSET      = 0x080F87   # StartWithMagnifyingGlassOpt byte in Bank 20
ENTRANCE_SHUFFLE_OPT_OFFSET      = 0x080F88   # EntranceShuffleOpt byte in Bank 20 (0 = off, non-zero = on; gates the "?????" reveal system)
SHOP_PRICES_OFFSET               = 0x080F89   # ShopPrices table in Bank 20 (10 slots × 2 bytes BCD = 20 bytes)
SHOPSANITY_MODE_OFFSET           = 0x080F9D   # ShopsanityModeOpt byte in Bank 20 (0 = off → shop tile hidden; 1 = on)
SHOP_SLOT_ITEMS_OFFSET           = 0x080F9E   # ShopSlotItems table in Bank 20 (10 bytes = treasure ID per shop slot)
SHOP_SLOT_NAMES_OFFSET           = 0x080FA8   # ShopSlotNamesTable in Bank 20 (10 slots × 20 bytes = 200 bytes, msg-font encoded)
# ShopSlotLongNames (bank $16, pinned at $7400): each slot's full name, which
# the shop scrolls when it is longer than 10 letters. SHOP_LONG_NAME_SIZE
# glyphs a slot, from the left, padded with spaces.
SHOP_LONG_NAMES_OFFSET           = 0x05B400
SHOP_LONG_NAME_SIZE              = 56
SHOP_SLOT_KEY_COLORS_OFFSET      = 0x081072   # ShopSlotKeyColors table in Bank 20 (10 bytes, $FF = not a key, 0-3 = grey/red/green/blue)
# Locked Doors off: an end mark ($ff) at the top of each door table, so the
# door system finds no doors, plaques, signposts, palettes or padlock art
LOCKED_DOORS_TABLE_OFFSET        = 0x023A2A   # LockedDoors
DOOR_SIGNS_TABLE_OFFSET          = 0x022FA7   # DoorSigns
DOOR_PALETTES_TABLE_OFFSET       = 0x022C0E   # DoorPalettes
PADLOCK_LOADS_TABLE_OFFSET       = 0x022F19   # PadlockLoads
DOOR_KEYS_PAGE_OPT_OFFSET        = 0x09BF1D   # DoorKeysPageOpt byte in Bank 26 (1 = pause screen has the door-key pages)
HIDDEN_PASSAGES_REVEALED_OFFSET = 0x01FE3F  # HiddenPassagesRevealedOpt byte (floating ROMX section — re-check after linker shifts)
GOLF_PRICE_OPT_OFFSET            = 0x003A00   # GolfPriceOpt byte in Home bank
GOLF_BUILDING_OPT_OFFSET         = 0x003A01   # GolfBuildingOpt byte in Home bank
DISABLE_PAL_CYCLE_OFFSET         = 0x003A02   # DisablePalCycleOpt byte in Home bank
I_HATE_GOLF_OFFSET               = 0x003A03   # AutoWinGolfOpt byte in Home bank
NON_STOP_CHESTS_OFFSET           = 0x003A04   # NonStopChestsOpt byte in Home bank
COMBINED_COMPANION_TABLE_OFFSET  = 0x003A05   # CombinedCompanionTable (101 bytes, home bank)
TRANSFORMS_REQUIRE_ITEMS_OFFSET  = 0x003A6A   # TransformsRequireItems byte in Home bank
DEATH_MODE_OPT_OFFSET            = 0x003A6B   # DeathModeOpt byte in Home bank (0=none, 1=grabs, 2=grabs+golf)
BIG_COINSANITY_OPT_OFFSET        = 0x003A6C   # BigCoinsanityOpt byte in Home bank (0=vanilla coins, 1=portrait/suppress/AP-dispatch)
GOLF_PAR_HINT_FREQ_OFFSET        = 0x003A6E   # GolfParHintFrequencyOpt byte in Home bank (0=per_hole, 1=per_course)
# Rudy hit count: the number in `ld a, $04` near the top of HiddenFigureFunc
# (label HiddenFigureFunc.hit_points, 13:4d3d). Vanilla is 4; the option allows 1-10.
# tools/check_rom_offsets.py checks this address after every build.
RUDY_HIT_POINTS_OFFSET           = 0x04CD3D
TREASURE_OB_PALS_OFFSET          = 0x09BCE0   # TreasureOBPals table (indexed by treasure ID)

# Combined-item companion chains: collecting key → also grant value (chained).
# Tusk Set: $24→$25→$26 (two hops).
_COMPANION_PAIRS_OVERWORLD = {
    0x0F: 0x10,  # Lantern → Magical Flame
    0x12: 0x13,  # Gear 1 → Gear 2
    0x17: 0x1C,  # Blue Book → Magic Wand
    0x1A: 0x19,  # Trident → Yellow Book
    0x1D: 0x1E,  # Skull Ring Blue → Skull Ring Red
    0x1F: 0x20,  # Blue Tablet → Green Tablet
    0x22: 0x23,  # Top Half of Scroll → Bottom Half of Scroll
    0x24: 0x25,  # Tusk Blue → Tusk Red
    0x25: 0x26,  # Tusk Red → Green Flower (chain)
}

# In-level combined pairs.
_COMPANION_PAIRS_IN_LEVEL = {
    0x49: 0x47,  # Pouch → Eye of the Storm
    0x27: 0x28,  # Blue Chemical → Red Chemical
    0x43: 0x42,  # Left Glass Eye → Right Glass Eye
    0x41: 0x40,  # Golden Left Eye → Golden Right Eye
    0x45: 0x46,  # Sun Medallion Top → Sun Medallion Bottom
    0x33: 0x34,  # Key Card Red → Key Card Blue
}

# OBPAL constants: YELLOW=4, RED=5, GREEN=6, BLUE=7
_OBPAL_YELLOW = 4
_OBPAL_RED    = 5
_OBPAL_GREEN  = 6
_OBPAL_BLUE   = 7

# Palette overrides for combined items (applied only when combined_level_unlocks is on).
# Each entry: (treasure_id, new_palette_byte)
# Chosen to be visually distinct from the vanilla palette for that treasure.
_COMBINED_PAL_OVERRIDES = [
    (0x0F, _OBPAL_RED),    # Lantern         (vanilla: YELLOW) → RED
    (0x12, _OBPAL_GREEN),  # Gear 1          (vanilla: BLUE)   → GREEN
    (0x17, _OBPAL_RED),    # Blue Book       (vanilla: BLUE)   → RED
    (0x1A, _OBPAL_BLUE),   # Trident         (vanilla: GREEN)  → BLUE
    (0x1D, _OBPAL_RED),    # Skull Ring Blue (vanilla: BLUE)   → RED
    (0x1F, _OBPAL_GREEN),  # Blue Tablet     (vanilla: BLUE)   → GREEN
    (0x22, _OBPAL_BLUE),   # Top Half Scroll (vanilla: YELLOW) → BLUE
    (0x24, _OBPAL_YELLOW), # Tusk Blue       (vanilla: GREEN)  → YELLOW
]

# Vanilla (day_id, night_id) music pairs for each of the 25 levels, in level order.
_LEVEL_MUSIC = [
    (0x01, 0x02),  # Out of the Woods
    (0x07, 0x08),  # The Peaceful Village
    (0x0e, 0x0f),  # The Vast Plain
    (0x10, 0x10),  # Bank of the Wild River
    (0x11, 0x11),  # The Tidal Coast
    (0x11, 0x11),  # Sea Turtle Rocks
    (0x05, 0x05),  # Desert Ruins
    (0x0c, 0x0b),  # The Volcano's Base
    (0x13, 0x14),  # The Pool of Rain
    (0x07, 0x08),  # A Town in Chaos
    (0x11, 0x11),  # Beneath the Waves
    (0x0d, 0x0d),  # The West Crater
    (0x0e, 0x0f),  # The Grasslands
    (0x10, 0x10),  # The Big Bridge
    (0x05, 0x05),  # Tower of Revival
    (0x10, 0x10),  # The Steep Canyon
    (0x12, 0x12),  # Cave of Flames
    (0x09, 0x0a),  # Above the Clouds
    (0x13, 0x14),  # The Stagnant Swamp
    (0x06, 0x06),  # The Frigid Sea
    (0x0c, 0x0b),  # Castle of Illusions
    (0x12, 0x12),  # The Colossal Hole
    (0x04, 0x04),  # The Warped Void
    (0x0d, 0x0d),  # The East Crater
    (0x03, 0x03),  # Forest of Fear
]

# The songs' names by the first stage that plays each (WL2's own level
# music table, bank 2 $71e6); key = the place in WL2_SONGS. The others are
# scene music, not named yet.
WL2_SONG_NAMES = {
    0: "Hen's Nest",
    1: "S.S. Tea Cup",
    2: "Storm the Castle!",
    3: "Escape from the Woods",
    4: "Down in the Cellar",
    5: "Lost in the Ruins",
    6: "One Noisy Morning",
    7: "The Giant Faucet",
    8: "Underwater Tunnels",
    9: "Lair of the Giant Snake",
    10: "Stop That Train!",
    11: "Through the Thorny Maze",
    12: "Factory Escape",
    13: "Sunk at Ocean Bottom",
    14: "Up on the Rooftop",
    15: "Bobo's Roost",
    16: "The Underground Train",
    17: "Syrup Castle",
    18: "Submarine Pyramid",
    19: "Wario Land (Part 1)",
    20: "Wario Land (Part 2)",
    21: "Big Bad Baddie",
    22: "Anyone for B-Ball",
    26: "Matching Game",
    27: "Syrup's Gang",
    29: "Fat Wario",
    30: "Hot Wario",
    31: "Bouncy Wario",
    32: "Crazy Wario",
    33: "Zombie Wario",
    34: "Flat Wario",
    35: "Tiny Wario",
    36: "Clear!",
    37: "Victory!",
    38: "X Marks the Spot",
    39: "Farewell to Pirates",
    40: "Treasure Map",
    41: "The Journey Home",
    42: "End Assessment",
    43: "Skull Castle",
    44: "Raid of the Black Sugar Pirates",
    46: "Perfect! (Let's Get That Treasure!)",
}

_SIGN_GLYPHS = {ch: i for i, ch in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")}
_SIGN_GLYPHS.update({" ": 0x24, "-": 0x25, "&": 0x26, "'": 0x27, ".": 0x28, ",": 0x29, "!": 0x2A, "?": 0x2B})


# MsgFontTiles' glyph numbers (tools/build_msg_font.py GLYPH_ORDER)
_MSG_GLYPHS = {ch: i for i, ch in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -&.'")}


def _sign_text(text: str) -> str:
    """A name in the letters the sign has: accents dropped, brackets and "~"
    turned into dashes, anything else it cannot show left out."""
    import re
    import unicodedata
    text = unicodedata.normalize("NFKD", text).upper()
    text = text.replace("~", " - ").replace("(", " - ").replace(":", " - ").replace("/", " - ")
    text = "".join(ch for ch in text if ch in _MSG_GLYPHS)
    text = re.sub(r" +", " ", text)
    text = re.sub(r"( - )+", " - ", text)
    return text.strip(" -")


def _song_title(song: str, game: str) -> bytes:
    """A SongTitles entry (40 bytes): the line the pause menu's sign scrolls,
    "SONG - GAME" in the message font's glyphs, then $ff. The sign takes 38 letters;
    a song too long to have its game named too goes without it."""
    song, game = _sign_text(song), _sign_text(game)
    line = song + " - " + game
    if len(line) > 38:
        line = song[:38].rstrip(" -")
    out = bytes(_MSG_GLYPHS.get(ch, 0x24) for ch in line)
    return out + b"\xff" * (40 - len(out))


def _write_song_title(rom: bytearray, level: int, song: str, game: str, night: bool = False) -> None:
    dst = (SONG_TITLES_NIGHT_OFFSET if night else SONG_TITLES_OFFSET) + 40 * level
    rom[dst:dst + 40] = _song_title(song, game)


def _level_rows(params: dict):
    """A music plan's levels as (level, game or None, day song, night song).
    Rows are [level, day, night], or [level, game, day, night] for the
    Oracle games; a row with one song (a patch made before day and night
    were two songs) has it for both."""
    for row in params.get("levels", []):
        level, rest = row[0], list(row[1:])
        game = rest.pop(0) if rest and isinstance(rest[0], str) else None
        yield level, game, rest[0], rest[-1]


def _give_level_songs(rom: bytearray, level: int, day, night, sound, name, game: str) -> None:
    """Give a level its day and its night song, and the pause menu's sign
    their names. sound(song) -> its sound id, or None if it cannot be had:
    then the other song plays day and night; with neither the level keeps
    its music. name(song) -> the song's name.
    day or night None (the Adjuster: the two halves from different games):
    only the other half is given, and the None half is left as it is."""
    dst = LEVEL_MUSIC_OFFSET + 16 * level
    if day is None or night is None:
        song = night if day is None else day
        sound_id = sound(song) if song is not None else None
        if sound_id is None:
            return
        half = _build_level_music_table([(sound_id, sound_id)])
        if day is None:
            rom[dst + 8:dst + 16] = half[8:]
        else:
            rom[dst:dst + 8] = half[:8]
        _write_song_title(rom, level, name(song), game, night=day is None)
        return
    ids = {song: sound(song) for song in (day, night)}
    if ids[day] is None:
        day = night
    if ids[night] is None:
        night = day
    if ids[day] is None:
        return
    rom[dst:dst + 16] = _build_level_music_table([(ids[day], ids[night])])
    _write_song_title(rom, level, name(day), game)
    _write_song_title(rom, level, name(night), game, night=True)


def _build_level_music_table(pairs) -> bytes:
    """Encode (day_id, night_id) pairs into the LevelMusic table format.
    Each entry = 4×dw day_id + 4×dw night_id (16 bytes, little-endian)."""
    out = bytearray()
    for day_id, night_id in pairs:
        for _ in range(4):
            out.append(day_id & 0xFF)
            out.append(0x00)
        for _ in range(4):
            out.append(night_id & 0xFF)
            out.append(0x00)
    return bytes(out)


def _other_rom(game: str, title: str, rom_name: str, log):
    """The player's ROM of another game, for its music step: the bytes, or
    None (with a warning) if there is none. Found by rom_finder.py: the file
    set under wl3_options, or the one another Archipelago world is set up
    with, or one in the Archipelago folder."""
    from . import rom_finder
    data = rom_finder.read(game)
    if data is None:
        wrong = rom_finder.set_but_wrong(game)
        if wrong:
            log.warning("%s Music: %s (host.yaml, wl3_options: %s) is not the %s ROM.",
                        title, wrong, rom_finder.SETTINGS[game], rom_name)
        log.warning("%s Music: no %s ROM found (host.yaml, or the Archipelago folder). "
                    "Its places keep their music.", title, rom_name)
    return data


class WL3ProcedurePatch(APProcedurePatch, APTokenMixin):
    game                = "Wario Land 3"
    hash                = None   # no hash check — any WL3 ROM version accepted
    patch_file_ending   = ".apwl3"
    result_file_ending  = ".gbc"

    # Procedure order matters:
    #   1. capture_vanilla        — snapshot unmodified rom on self for later steps
    #   2. apply_bsdiff4          — vanilla → hacked base
    #   3. apply_tokens           — write seeded tables (chest/key/options/wario palettes)
    #   4. apply_form_icons       — read vanilla pixels from snapshot, re-encode, write
    #   5. apply_palette_shuffle  — read vanilla palette bytes, recolor with stored seed
    # Steps 4-5 are deferred to patch time so generation never reads the user's
    # vanilla ROM. Hosts can produce multiworld zips for upload without owning
    # the ROM; only the player applying the .apwl3 needs it.
    procedure = [
        ("capture_vanilla",       []),
        ("apply_bsdiff4",         ["base_patch.bsdiff4"]),
        ("apply_tokens",          ["token_data.bin"]),
        ("apply_form_icons",      []),
        ("apply_palette_shuffle", ["palette_params.json"]),
        # enemizer runs last so it can reuse palette_params (same seeds
        # as apply_palette_shuffle) to keep enemizer slot palettes
        # color-consistent with the vanilla rooms. enemizer_params.json
        # is only included in the .apwl3 if the Enemizer option is on.
        ("apply_enemizer",        ["enemizer_params.json", "palette_params.json"]),
        # Wario Land 3's own songs in other places (the Adjuster's choice).
        # First of the music steps: it reads the songs before any is replaced.
        ("apply_wl3_music",       ["wl3_music.json"]),
        # Wario Land II music: only does anything with the option on and a
        # WL2 ROM set in host.yaml (wl3_options.wl2_rom_file).
        ("apply_wl2_music",       ["wl2_music.json"]),
        # Pokemon Crystal music: the same, with wl3_options.crystal_rom_file.
        ("apply_crystal_music",   ["crystal_music.json"]),
        # Oracle of Ages / Seasons music: the same, with
        # wl3_options.oracle_ages_rom_file / oracle_seasons_rom_file.
        ("apply_oracle_music",    ["oracle_music.json"]),
        # Link's Awakening DX music: the same, with wl3_options.ladx_rom_file.
        ("apply_ladx_music",      ["ladx_music.json"]),
        # Super Mario Land 2 music: the same, with wl3_options.sml2_rom_file.
        ("apply_sml2_music",      ["sml2_music.json"]),
        # Wario Land (the first) music: the same, with wl3_options.wl1_rom_file.
        ("apply_wl1_music",       ["wl1_music.json"]),
    ]

    @classmethod
    def get_source_data(cls) -> bytes:
        opts = get_settings().wl3_options
        # In the patching context WL3World may not be loaded yet,
        # so opts may be a plain dict rather than a WL3Settings Group.
        rom_path = opts["rom_file"] if isinstance(opts, dict) else opts.rom_file
        with open(rom_path, "rb") as f:
            return f.read()


# Custom procedure steps for our patch. Procedure dispatch goes through
# AutoPatchExtensionRegister.get_handler(game), which finds the APPatchExtension
# subclass with matching `game`. Methods receive (caller, rom, *args) — `caller`
# is the WL3ProcedurePatch instance, used for self.get_file() and stashing
# vanilla bytes between steps.
class WL3PatchExtension(APPatchExtension):
    game = "Wario Land 3"

    @staticmethod
    def capture_vanilla(caller, rom: bytes) -> bytes:
        # Snapshot for apply_form_icons / apply_palette_shuffle, which run after
        # bsdiff has modified rom and need original bytes.
        caller._wl3_vanilla = bytes(rom)
        return rom

    @staticmethod
    def apply_form_icons(caller, rom: bytes) -> bytes:
        rom = bytearray(rom)
        vanilla = caller._wl3_vanilla
        for kind, src_offset, src_length, crop_x, crop_y, dest_offset in FORM_ICON_EXTRACTIONS:
            raw = vanilla[src_offset:src_offset + src_length]
            if kind == "sprite":
                pixels = _decode_sprite_sheet(_wl3_rle_decompress(raw), width_tiles=16)
            elif kind == "sprite_raw":
                pixels = _decode_sprite_sheet(raw, width_tiles=16)
            else:
                pixels = _decode_tilemap(raw, width_tiles=16)
            encoded = _encode_icon_from_pixels(pixels, crop_x, crop_y)
            rom[dest_offset:dest_offset + len(encoded)] = encoded
        for kind, src_offset, src_length, crop_x, crop_y, half_w, half_h, dest_offset in FORM_ICON_MIRRORED_EXTRACTIONS:
            raw = vanilla[src_offset:src_offset + src_length]
            if kind == "sprite":
                pixels = _decode_sprite_sheet(_wl3_rle_decompress(raw), width_tiles=16)
            elif kind == "sprite_raw":
                pixels = _decode_sprite_sheet(raw, width_tiles=16)
            else:
                pixels = _decode_tilemap(raw, width_tiles=16)
            encoded = _build_mirrored_icon(pixels, crop_x, crop_y, half_w, half_h)
            rom[dest_offset:dest_offset + len(encoded)] = encoded
        for kind, src_offset, src_length, crop_x, crop_y, dest_offset in FORM_ICON_FLIPPED_EXTRACTIONS:
            raw = vanilla[src_offset:src_offset + src_length]
            if kind == "sprite":
                pixels = _decode_sprite_sheet(_wl3_rle_decompress(raw), width_tiles=16)
            elif kind == "sprite_raw":
                pixels = _decode_sprite_sheet(raw, width_tiles=16)
            else:
                pixels = _decode_tilemap(raw, width_tiles=16)
            encoded = _encode_icon_from_pixels(pixels, crop_x, crop_y, flip_h=True)
            rom[dest_offset:dest_offset + len(encoded)] = encoded
        src_offset, src_length = DOOR_KEY_ICON_SOURCE
        pixels = _decode_tilemap(vanilla[src_offset:src_offset + src_length], width_tiles=16)
        encoded = _build_door_key_icon(pixels)
        rom[TREASURE_DOOR_KEY_TILE_OFFSET:TREASURE_DOOR_KEY_TILE_OFFSET + len(encoded)] = encoded
        encoded = _build_door_unlock_icon(vanilla[DOOR_UNLOCK_ICON_SOURCE:DOOR_UNLOCK_ICON_SOURCE + 32])
        rom[TREASURE_DOOR_UNLOCK_TILE_OFFSET:TREASURE_DOOR_UNLOCK_TILE_OFFSET + len(encoded)] = encoded
        encoded = _build_compass_icon(bytes(rom))
        rom[TREASURE_COMPASS_TILE_OFFSET:TREASURE_COMPASS_TILE_OFFSET + len(encoded)] = encoded
        src_offset, src_length = VANILLA_FONT_SOURCE
        font = _wl3_rle_decompress(vanilla[src_offset:src_offset + src_length])
        encoded = _build_sign_arrow(_decode_tilemap(font, width_tiles=16))
        rom[SIGN_ARROW_GLYPHS_OFFSET:SIGN_ARROW_GLYPHS_OFFSET + len(encoded)] = encoded
        for offset, data in _build_vanilla_font_tiles(font):
            rom[offset:offset + len(data)] = data
        return bytes(rom)

    @staticmethod
    def apply_wl3_music(caller, rom: bytes, params_filename: str) -> bytes:
        """Wario Land 3's own songs in places other than their own (chosen
        in the Adjuster): levels [level, day, night] and slots [slot, song],
        a song being its sound id. A slot's own song that a level is given
        gets a sound id of its own first, so the level keeps it whatever
        the slot is given by this or a later step."""
        import json
        from .wl3_music import SONG_NAMES
        try:
            raw = caller.get_file(params_filename)
        except KeyError:
            return rom
        if not raw:
            return rom
        params = json.loads(raw.decode("utf-8"))
        if not params.get("enabled"):
            return rom
        rom = bytearray(rom)
        before = bytes(rom)                    # the songs as they are now
        slot_ids = {slot for slot, _kind, _longest in MUSIC_SLOTS}
        copies: dict = {}                      # a slot's song -> its own sound id

        def header(sound_id: int) -> bytes:
            at = SOUND_HEADERS_OFFSET + 8 * (sound_id - 1)
            return before[at:at + 8]

        def sound(song):
            if song not in slot_ids:
                return song
            if song not in copies:
                filler = header(1)
                for candidate in range(0xff, CONVERTED_FIRST_MUSIC_ID - 1, -1):   # a level's song is one byte
                    at = SOUND_HEADERS_OFFSET + 8 * (candidate - 1)
                    if bytes(rom[at:at + 8]) == filler:
                        rom[at:at + 8] = header(song)
                        copies[song] = candidate
                        break
                else:
                    return None
            return copies[song]

        for level, _game, day, night in _level_rows(params):
            _give_level_songs(rom, level, day, night, sound,
                              lambda song: SONG_NAMES.get(song, "Song %d" % song), "Wario Land 3")
        for slot, song in params.get("slots", []):
            dst = SOUND_HEADERS_OFFSET + 8 * (slot - 1)
            rom[dst:dst + 8] = header(song)
            if slot == ITEM_JINGLE_SLOT and params.get("jingle_frames"):
                rom[ITEM_JINGLE_FRAMES_OFFSET] = max(1, min(255, int(params["jingle_frames"])))
        return bytes(rom)

    @staticmethod
    def apply_wl2_music(caller, rom: bytes, params_filename: str) -> bytes:
        """Wario Land II Music option: copy WL2's music banks from the
        player's own WL2 ROM and give the levels the songs the seed chose.
        Without a usable WL2 ROM nothing is changed (WL3's music plays)."""
        import hashlib
        import json
        import logging
        log = logging.getLogger("WL3")
        raw = caller.get_file(params_filename)
        if not raw:
            return rom
        params = json.loads(raw.decode("utf-8"))
        if not params.get("enabled"):
            return rom
        wl2 = _other_rom("wl2", "Wario Land II", "Wario Land II (USA, Europe) Game Boy Color", log)
        if wl2 is None:
            return rom
        rom = bytearray(rom)
        # the three music banks, unchanged
        for i, bank in enumerate(WL2_MUSIC_BANKS):
            dst = IMPORTED_MUSIC_OFFSET + i * 0x4000
            rom[dst:dst + 0x4000] = wl2[bank * 0x4000:(bank + 1) * 0x4000]
        # a sound header for each song; the fields other than the address,
        # bank and channel count are those of WL3's first song
        first = bytes(rom[SOUND_HEADERS_OFFSET:SOUND_HEADERS_OFFSET + 8])
        for i, (bank, addr, channels, _loops) in enumerate(WL2_SONGS):
            entry = SOUND_HEADERS_OFFSET + 8 * (WL2_FIRST_MUSIC_ID + i - 1)
            new_bank = WL3_IMPORT_BANK + WL2_MUSIC_BANKS.index(bank)
            rom[entry:entry + 8] = bytes([addr & 0xFF, addr >> 8, new_bank,
                                          first[3], first[4], first[5], channels, 0])
        # the levels: [level 0-24, day song, night song] (indices into WL2_SONGS)
        for level, _game, day, night in _level_rows(params):
            _give_level_songs(rom, level, day, night, lambda song: WL2_FIRST_MUSIC_ID + song,
                              lambda song: WL2_SONG_NAMES.get(song, "Song %d" % (song + 1)), "Wario Land II")
        for slot, song in params.get("slots", []):
            _give_slot_song(rom, params, slot, WL2_FIRST_MUSIC_ID + song)
        return bytes(rom)

    @staticmethod
    def apply_crystal_music(caller, rom: bytes, params_filename: str) -> bytes:
        """Pokemon Crystal Music option: translate the songs the seed chose
        from the player's own Crystal ROM (crystal_music.py) and give them
        to the levels. Without a usable Crystal ROM nothing is changed."""
        import hashlib
        import json
        import logging
        from . import crystal_music as cm
        log = logging.getLogger("WL3")
        raw = caller.get_file(params_filename)
        if not raw:
            return rom
        params = json.loads(raw.decode("utf-8"))
        if not params.get("enabled"):
            return rom
        crystal = _other_rom("crystal", "Pokemon Crystal", "Pokemon Crystal (USA, Europe) (v1.0 or Rev 1)", log)
        if crystal is None:
            return rom
        rom = bytearray(rom)
        # Crystal's waveforms, into the spare waveform slots its songs are written for
        dst = WAVE_SAMPLES_EXT_OFFSET + 16 * (cm.WAVEFORM_FIRST - 0x10)
        rom[dst:dst + 16 * cm.NUM_WAVES] = crystal[cm.WAVES:cm.WAVES + 16 * cm.NUM_WAVES]
        placed: dict = {}              # Crystal song -> WL3 sound id

        def sound(song):
            """the song's sound id, translating it first; None if it cannot be had"""
            if song not in placed:
                try:
                    sound_id = _place_converted_song(
                        rom, lambda addr, song=song: cm.convert_song(crystal, song, addr))
                except ValueError as e:
                    log.warning("Pokemon Crystal Music: song %d not translated (%s).", song, e)
                    return None
                if sound_id is None:
                    log.warning("Pokemon Crystal Music: no room left for song %d.", song)
                    return None
                placed[song] = sound_id
            return placed[song]

        for level, _game, day, night in _level_rows(params):
            _give_level_songs(rom, level, day, night, sound,
                              lambda song: cm.SONG_NAMES.get(song, "Song %d" % song), "Pokemon Crystal")
        for slot, song in params.get("slots", []):
            sound_id = sound(song)
            if sound_id is not None:
                _give_slot_song(rom, params, slot, sound_id)
        return bytes(rom)

    @staticmethod
    def apply_oracle_music(caller, rom: bytes, params_filename: str) -> bytes:
        """Oracle of Ages / Seasons Music options: translate the songs the
        seed chose from the player's own Oracle ROMs (oracle_music.py) and
        give them to the levels. A level whose game has no usable ROM set
        keeps its music."""
        import json
        import hashlib
        import logging
        from . import oracle_music as om
        log = logging.getLogger("WL3")
        raw = caller.get_file(params_filename)
        if not raw:
            return rom
        params = json.loads(raw.decode("utf-8"))
        if not params.get("enabled"):
            return rom
        roms: dict = {}                # game -> (ROM bytes, song table address) or None

        def game_rom(game: str):
            if game not in roms:
                data = _other_rom(game, "Oracle", "Oracle of %s (USA, Australia)" % game.capitalize(), log)
                roms[game] = None if data is None else (data, om.GAMES[hashlib.sha1(data).hexdigest()][1])
            return roms[game]

        rom = bytearray(rom)
        placed: dict = {}              # (game, song) -> WL3 sound id

        def sound(game, song):
            """the song's sound id, translating it first; None if it cannot be had"""
            source = game_rom(game)
            if source is None:
                return None
            if (game, song) not in placed:
                data, table = source
                try:
                    sound_id = _place_converted_song(
                        rom, lambda addr, song=song: om.convert_song(
                            data, table, song, addr, lambda wave: _alloc_waveform(rom, wave)))
                except ValueError as e:
                    log.warning("Oracle Music: %s song %d not translated (%s).", game, song, e)
                    return None
                if sound_id is None:
                    log.warning("Oracle Music: no room left for %s song %d.", game, song)
                    return None
                placed[(game, song)] = sound_id
            return placed[(game, song)]

        for level, game, day, night in _level_rows(params):
            _give_level_songs(rom, level, day, night, lambda song, game=game: sound(game, song),
                              lambda song, game=game: om.SONG_NAMES[game].get(song, "Song %d" % song),
                              "Oracle of " + game.capitalize())
        for slot, game, song in params.get("slots", []):
            sound_id = sound(game, song)
            if sound_id is not None:
                _give_slot_song(rom, params, slot, sound_id)
        return bytes(rom)

    @staticmethod
    def apply_ladx_music(caller, rom: bytes, params_filename: str) -> bytes:
        """Link's Awakening Music option: translate the songs the seed chose
        from the player's own Link's Awakening DX ROM (ladx_music.py) and
        give them to the levels. Without a usable ROM nothing is changed."""
        import json
        import logging
        from . import ladx_music as lm
        log = logging.getLogger("WL3")
        raw = caller.get_file(params_filename)
        if not raw:
            return rom
        params = json.loads(raw.decode("utf-8"))
        if not params.get("enabled"):
            return rom
        ladx = _other_rom("ladx", "Link's Awakening", "Link's Awakening DX", log)
        if ladx is None:
            return rom
        rom = bytearray(rom)
        placed: dict = {}              # Link's Awakening song -> WL3 sound id

        def sound(song):
            """the song's sound id, translating it first; None if it cannot be had"""
            if song not in placed:
                try:
                    sound_id = _place_converted_song(
                        rom, lambda addr, song=song: lm.convert_song(
                            ladx, song, addr, lambda wave: _alloc_waveform(rom, wave)))
                except ValueError as e:
                    log.warning("Link's Awakening Music: song %d not translated (%s).", song, e)
                    return None
                if sound_id is None:
                    log.warning("Link's Awakening Music: no room left for song %d.", song)
                    return None
                placed[song] = sound_id
            return placed[song]

        for level, _game, day, night in _level_rows(params):
            _give_level_songs(rom, level, day, night, sound,
                              lambda song: lm.SONG_NAMES.get(song, "Song %d" % song), "Link's Awakening")
        for slot, song in params.get("slots", []):
            sound_id = sound(song)
            if sound_id is not None:
                _give_slot_song(rom, params, slot, sound_id)
        return bytes(rom)

    @staticmethod
    def apply_sml2_music(caller, rom: bytes, params_filename: str) -> bytes:
        """Super Mario Land 2 Music option: translate the songs the seed chose
        from the player's own Super Mario Land 2 ROM (sml2_music.py) and
        give them to the levels. Without a usable ROM nothing is changed."""
        import json
        import logging
        from . import sml2_music as lm
        log = logging.getLogger("WL3")
        raw = caller.get_file(params_filename)
        if not raw:
            return rom
        params = json.loads(raw.decode("utf-8"))
        if not params.get("enabled"):
            return rom
        ladx = _other_rom("sml2", "Super Mario Land 2", "Super Mario Land 2", log)
        if ladx is None:
            return rom
        rom = bytearray(rom)
        placed: dict = {}              # Super Mario Land 2 song -> WL3 sound id

        def sound(song):
            """the song's sound id, translating it first; None if it cannot be had"""
            if song not in placed:
                try:
                    sound_id = _place_converted_song(
                        rom, lambda addr, song=song: lm.convert_song(
                            ladx, song, addr, lambda wave: _alloc_waveform(rom, wave)))
                except ValueError as e:
                    log.warning("Super Mario Land 2 Music: song %d not translated (%s).", song, e)
                    return None
                if sound_id is None:
                    log.warning("Super Mario Land 2 Music: no room left for song %d.", song)
                    return None
                placed[song] = sound_id
            return placed[song]

        for level, _game, day, night in _level_rows(params):
            _give_level_songs(rom, level, day, night, sound,
                              lambda song: lm.SONG_NAMES.get(song, "Song %d" % song), "Super Mario Land 2")
        for slot, song in params.get("slots", []):
            sound_id = sound(song)
            if sound_id is not None:
                _give_slot_song(rom, params, slot, sound_id)
        return bytes(rom)

    @staticmethod
    def apply_wl1_music(caller, rom: bytes, params_filename: str) -> bytes:
        """Wario Land 1 Music option: translate the songs the seed chose
        from the player's own Wario Land: Super Mario Land 3 ROM (wl1_music.py) and
        give them to the levels. Without a usable ROM nothing is changed."""
        import json
        import logging
        from . import wl1_music as lm
        log = logging.getLogger("WL3")
        raw = caller.get_file(params_filename)
        if not raw:
            return rom
        params = json.loads(raw.decode("utf-8"))
        if not params.get("enabled"):
            return rom
        ladx = _other_rom("wl1", "Wario Land 1", "Wario Land: Super Mario Land 3", log)
        if ladx is None:
            return rom
        rom = bytearray(rom)
        from .ladx_music import wl3_pitch_table
        pitch_table = wl3_pitch_table(rom)      # to tune the notes to the game's exact pitches
        placed: dict = {}              # Wario Land: Super Mario Land 3 song -> WL3 sound id

        def sound(song):
            """the song's sound id, translating it first; None if it cannot be had"""
            if song not in placed:
                try:
                    sound_id = _place_converted_song(
                        rom, lambda addr, song=song: lm.convert_song(
                            ladx, song, addr, lambda wave: _alloc_waveform(rom, wave), pitch_table))
                except ValueError as e:
                    log.warning("Wario Land 1 Music: song %d not translated (%s).", song, e)
                    return None
                if sound_id is None:
                    log.warning("Wario Land 1 Music: no room left for song %d.", song)
                    return None
                placed[song] = sound_id
            return placed[song]

        for level, _game, day, night in _level_rows(params):
            _give_level_songs(rom, level, day, night, sound,
                              lambda song: lm.SONG_NAMES.get(song, "Song %d" % song), "Wario Land")
        for slot, song in params.get("slots", []):
            sound_id = sound(song)
            if sound_id is not None:
                _give_slot_song(rom, params, slot, sound_id)
        return bytes(rom)

    @staticmethod
    def apply_enemizer(caller, rom: bytes, params_filename: str,
                       palette_params_filename: str) -> bytes:
        """Generate enemizer EnemizerGroups table + room patches using
        vanilla palette bytes read from the snapshot. Skipped silently
        when enemizer_params.json isn't shipped (option off)."""
        import json
        import random as _random
        raw = caller.get_file(params_filename)
        if not raw:
            return rom
        params = json.loads(raw.decode("utf-8"))
        if not params.get("enabled"):
            return rom   # Enemizer option off — skip silently
        rom = bytearray(rom)
        # CRITICAL: read palettes from the POST-BSDIFF rom (hacked layout),
        # NOT from caller._wl3_vanilla. enemizer_data.py stores HACKED-ROM
        # palette offsets — bsdiff has already relocated each vanilla
        # palette by ENEMIZER_SLOT_COUNT*4 bytes (the dispatch-table growth
        # in bank $19). Reading from the vanilla snapshot at those offsets
        # would pull non-palette bytes; rom[off] reads the correct relocated
        # palette bytes.
        # Build (offset → shuffled bytes) lookup if enemy_palette_shuffle
        # is also on. Mirrors apply_palette_shuffle's enemy loop using
        # the same per-entry seeds so colors match.
        palette_overrides: dict[int, bytes] = {}
        pp_raw = caller.get_file(palette_params_filename)
        pp = json.loads(pp_raw.decode("utf-8")) if pp_raw else {}
        # The Adjuster's own enemy colours (enemy_adjust.py), already in the
        # rom at every copy of those enemies' palettes. The enemizer is told
        # which palettes they are, so that an enemy the player recoloured
        # keeps its colours wherever it is put and no other enemy gets them.
        player_palettes = {offset for offset, _data in pp.get("enemy_custom", [])}
        palette_alias: dict = {}
        if player_palettes:
            try:
                from . import enemy_adjust as _ea
                by_sheet: dict = {}
                for entry in _ea.survey(bytes(rom)):
                    for part in entry.parts:
                        by_sheet.setdefault(part.key[:2], []).append(part)
                # an enemy in two colour schemes: the Adjuster's entry for it
                # is the commoner one. Where the enemizer's own palette for
                # the enemy is the other, the chosen colours are read instead.
                for parts in by_sheet.values():
                    main = max(parts, key=lambda part: len(part.offsets))
                    if main.offsets[0] not in player_palettes:
                        continue
                    for part in parts:
                        if part is not main and part.offsets[0] not in player_palettes:
                            palette_alias.update({offset: main.offsets[0] for offset in part.offsets})
            except Exception:              # the groups not where expected: no aliases
                palette_alias = {}
        if params.get("use_palette_overrides"):
            if pp_raw:
                for entry in pp.get("enemy", []):
                    rng = _random.Random(entry["seed"])
                    base = entry["offset"]
                    for i in range(entry["length"] // 8):
                        sub = base + i * 8
                        src = bytes(rom[sub:sub + 8])  # hacked offset
                        palette_overrides[sub] = _recolor_palette(src, rng.random)
                # the Adjuster's own colours are in the rom already
                # (apply_palette_shuffle): they are not shuffled again
                for offset, _data in pp.get("enemy_custom", []):
                    palette_overrides.pop(offset, None)

        def palette_lookup(off: int) -> bytes:
            ov = palette_overrides.get(off)
            # When override is absent, pull from the hacked-layout rom so
            # enemizer_data.py's hacked offsets resolve to the actual
            # vanilla palette bytes (relocated by bsdiff).
            return ov if ov is not None else bytes(rom[off:off + 8])

        from . import enemizer as _enemizer
        rng = _random.Random(params["seed"])
        mode = int(params.get("mode", 1))   # default 1=full for old params.json
        grouped = (mode == 2)
        for off, data in _enemizer.generate_patch_writes(
                rng, palette_lookup, grouped=grouped,
                player_palettes=player_palettes, palette_alias=palette_alias):
            rom[off:off + len(data)] = data

        # (Enemizer room map dump moved out of patch — the client's
        # /enemizerlog command generates it on demand from the running ROM
        # so we don't spam a .txt beside every seed.)
        return bytes(rom)

    @staticmethod
    def apply_palette_shuffle(caller, rom: bytes, params_filename: str) -> bytes:
        import json
        import random as _random
        params_raw = caller.get_file(params_filename)
        if not params_raw:
            return rom
        params = json.loads(params_raw.decode("utf-8"))
        rom = bytearray(rom)
        vanilla = caller._wl3_vanilla

        # ENEMY palette entries in palette_offsets.py use HACKED-ROM offsets
        # (generated by gen_palette_table.py against warioland3.sym), so read
        # source bytes from the post-bsdiff `rom` and write recolored bytes
        # back to the same offset.
        for entry in params.get("enemy", []):
            rng = _random.Random(entry["seed"])
            offset = entry["offset"]
            length = entry["length"]
            data = bytes(rom[offset:offset + length])
            result = bytearray()
            for i in range(length // 8):
                chunk = data[i * 8:(i + 1) * 8]
                result.extend(_recolor_palette(chunk, rng.random))
            rom[offset:offset + len(result)] = bytes(result)

        # A few bosses write their palettes again from a copy in their own
        # code during the fight (enemy_adjust.py, Enemy.extra): the copy
        # follows the shuffle, or the boss goes back to the game's colours.
        if params.get("enemy"):
            try:
                from . import enemy_adjust as _ea
                for entry in _ea.survey(bytes(rom)):
                    for part in entry.parts:
                        for offset in part.extra:
                            rom[offset:offset + 8] = rom[part.offsets[0]:part.offsets[0] + 8]
            except Exception:              # the groups not where expected: left as they are
                pass

        # the Adjuster's own colours for single enemy palettes
        # (enemy_adjust.py): [offset, 8 bytes as hex], over whatever the
        # shuffle made of them
        for offset, data in params.get("enemy_custom", []):
            rom[offset:offset + 8] = bytes.fromhex(data)

        # level_bg + overworld_bg share the exact same per-entry shape, so
        # process them in one loop. Each entry: offset, length, group_hue,
        # optional "source" ("vanilla" default; "rom" when the entry's
        # offsets are HACKED-ROM offsets, e.g. title palettes shifted by
        # the bank-1 growth and only present at their hacked location in
        # the post-bsdiff rom).
        for kind in ("level_bg", "overworld_bg"):
            for entry in params.get(kind, []):
                offset = entry["offset"]
                length = entry["length"]
                group_hue = entry["group_hue"]
                # sat/val multipliers default to 1.0 (identity) for backward-compat
                # with param files that only carry group_hue.
                sat_mul = entry.get("group_sat_mul", 1.0)
                val_mul = entry.get("group_val_mul", 1.0)
                src = rom if entry.get("source") == "rom" else vanilla
                data = src[offset:offset + length]
                result = bytearray()
                for i in range(length // 8):
                    chunk = data[i * 8:(i + 1) * 8]
                    # rng arg is unused when fixed_hue_rotate is supplied
                    result.extend(_recolor_palette(chunk, None,
                                                   fixed_hue_rotate=group_hue,
                                                   sat_mul=sat_mul,
                                                   val_mul=val_mul))
                rom[offset:offset + len(result)] = bytes(result)

        # the Adjuster's own look for a side of the overworld map
        # (overworld_adjust.py): [side, look, hue, saturation, brightness],
        # made from the seed's colours as they are in the rom by now, or
        # from the game's own
        if params.get("overworld_custom"):
            from . import overworld_adjust as _oa
            for side, *choice in params["overworld_custom"]:
                for offset, data in _oa.side_blocks(rom, vanilla, side, choice).items():
                    rom[offset:offset + len(data)] = data

        # the Adjuster's own tints for a level (level_adjust.py): [level,
        # night, hue, saturation, brightness, [its 64-byte room palettes]],
        # in place of what the shuffle made of those palettes
        for _level, _night, hue, sat_mul, val_mul, offsets in params.get("level_custom", []):
            for offset in offsets:
                rom[offset:offset + 64] = _recolor_palette(vanilla[offset:offset + 64], None,
                                                           fixed_hue_rotate=hue, sat_mul=sat_mul, val_mul=val_mul)

        return bytes(rom)


# --- palette helpers ---

def _gbc_to_floats(color: int):
    """15-bit GBC color → (r, g, b) as 0.0–1.0 floats."""
    r = (color & 0x1F) / 31.0
    g = ((color >> 5) & 0x1F) / 31.0
    b = ((color >> 10) & 0x1F) / 31.0
    return r, g, b

def _floats_to_gbc(r: float, g: float, b: float) -> int:
    """(r, g, b) 0.0–1.0 floats → 15-bit GBC color."""
    return round(r * 31) | (round(g * 31) << 5) | (round(b * 31) << 10)

def _recolor_palette(data: bytes, rand, fixed_hue_rotate: float = None,
                     sat_mul: float = 1.0, val_mul: float = 1.0) -> bytes:
    """Recolor an 8-byte GBC palette.

    Every color (near-gray and saturated alike) rotates by the same hue
    offset — preserves both the within-palette relationships AND the
    "shadow / edge / highlight" tones' low-saturation neutrality, so
    edges between tiles don't get jagged hue jumps.  Very dark colors
    (v < 0.15) are left unchanged so outlines stay outlines.

    If `fixed_hue_rotate` is provided, it is used as the shared rotation
    instead of a fresh random value — this lets multiple palettes in a
    palette-cycle group share a hue so cycle frames stay coherent.

    `sat_mul` / `val_mul` (both default 1.0 = identity) scale each color's
    saturation and value uniformly — lets a caller push a whole group
    vibrant / muted / brighter / darker while keeping the shared hue.
    Applied only to non-outline colors (same v >= 0.15 gate as the hue).
    """
    grouped = fixed_hue_rotate is not None
    # Hue wraps, so rand()s near 0 or 1 produce near-vanilla shifts. Clamp the
    # rolled value to [0.1, 0.9] so enemy_palette_shuffle always reads as a
    # real recolor.
    hue_rotate = fixed_hue_rotate if grouped else (0.1 + rand() * 0.8)
    # Non-grouped path (enemy shuffle): also roll per-palette sat/val
    # multipliers so different enemies vary in vibrance AND brightness,
    # not just hue. Same ranges as the grouped path. Ignores the caller's
    # sat_mul/val_mul kwargs entirely — they default to 1.0 and the enemy
    # path never overrides them.
    if not grouped:
        sat_mul = 0.55 + rand() * (1.5 - 0.55)
        val_mul = 0.75 + rand() * (1.15 - 0.75)
    out = bytearray(len(data))
    for i in range(len(data) // 2):
        color = data[i * 2] | (data[i * 2 + 1] << 8)
        r, g, b = _gbc_to_floats(color)
        h, s, v = colorsys.rgb_to_hsv(r, g, b)
        if v >= 0.15:
            h = (h + hue_rotate) % 1.0
            s = min(1.0, max(0.0, s * sat_mul))
            v = min(1.0, max(0.0, v * val_mul))
        r, g, b = colorsys.hsv_to_rgb(h, s, v)
        new = _floats_to_gbc(r, g, b)
        out[i * 2]     = new & 0xFF
        out[i * 2 + 1] = (new >> 8) & 0xFF
    return bytes(out)


def _hud_check_lists(location_ids) -> bytes:
    """HudCheckLists (door_key_page.asm), for the HUD strip's "got/total"
    of the level Wario is in: 25 words, each level's list as an offset from
    the table's start, then the lists - a word per check of that level that
    this seed has ($ffff ends a list): where its "collected" flag is, as
    (address - $d000) * 8 + bit, in WRAM bank 1. The flags are the ones the
    client watches to send the checks (client.py: same addresses, same
    bits). Shop slots belong to no level and are left out."""
    from . import client as c
    from .locations import (BASE_LOC_ID, KEY_BASE_LOC_ID, COIN_BASE_LOC_ID, COIN_BLOCK_BASE_LOC_ID,
                            BOSS_DEFEAT_LOCATION_TABLE, DOOR_SIGN_LOCATION_TABLE, LEVEL_LIST)
    level_of_name = {name: owlevel - 1 for owlevel, name, _region in LEVEL_LIST}
    bosses = {d.ap_id: (d.owlevel - 1, d.boss_index) for d in BOSS_DEFEAT_LOCATION_TABLE.values()}
    signs = {d.ap_id: (level_of_name[d.level_name], d.door_index) for d in DOOR_SIGN_LOCATION_TABLE.values()}

    def flag(wram_offset: int, bit: int) -> int:
        """A bank-1 address as the client has it ($1000 + address - $d000) and a bit."""
        return (wram_offset - 0x1000 + bit // 8) * 8 + bit % 8

    levels = [[] for _ in range(25)]
    for loc_id in sorted(location_ids):
        if BASE_LOC_ID <= loc_id < BASE_LOC_ID + 100:                    # chests: a bit each, in level order
            i = loc_id - BASE_LOC_ID
            levels[i // 4].append(flag(c.ADDR_OPENED_CHESTS_WRAM, i))
        elif KEY_BASE_LOC_ID <= loc_id < KEY_BASE_LOC_ID + 100:          # keys: a byte per level
            i = loc_id - KEY_BASE_LOC_ID
            levels[i // 4].append(flag(c.ADDR_LEVEL_KEYS_WRAM + i // 4, i % 4))
        elif COIN_BASE_LOC_ID <= loc_id < COIN_BASE_LOC_ID + 200:        # musical coins: a byte per level
            i = loc_id - COIN_BASE_LOC_ID
            levels[i // 8].append(flag(c.ADDR_COIN_FLAGS_WRAM + i // 8, i % 8))
        elif COIN_BLOCK_BASE_LOC_ID <= loc_id < COIN_BLOCK_BASE_LOC_ID + 200:   # coin blocks: the same
            i = loc_id - COIN_BLOCK_BASE_LOC_ID
            levels[i // 8].append(flag(c.ADDR_COLOUR_COIN_BLOCK_FLAGS_WRAM + i // 8, i % 8))
        elif loc_id in bosses:
            level, boss = bosses[loc_id]
            levels[level].append(flag(c.ADDR_BOSS_DEFEATED_FLAGS_WRAM, boss))
        elif loc_id in signs:
            level, door = signs[loc_id]
            levels[level].append(flag(c.ADDR_DOOR_SIGN_FLAGS_WRAM, door))
    head, body = bytearray(), bytearray()
    for flags in levels:
        head += (2 * 25 + len(body)).to_bytes(2, "little")
        for value in flags:
            assert value < 0x4000, value
            body += value.to_bytes(2, "little")
        body += b"\xff\xff"
    table = bytes(head + body)
    assert len(table) <= HUD_CHECK_LISTS_SIZE, len(table)
    return table


# Owlevels where every door is underwater — needs Flippers/Frog to
# survive. Shuffled into their own pool so Wario only lands here if he
# came from another underwater door (i.e. already has swim ability).
_UNDERWATER_OWLEVELS = frozenset({6, 9, 11, 20})   # N6, W3, W5, E2


def _pair_pool_greedy(all_doors, rng) -> "list[tuple[int, int]]":
    """Greedy bijective cross-level pairing of a door pool.

    Input: list of (owlevel, index, door_dict) tuples. Shuffles a copy,
    then walks it: for each unpaired door, pairs it with the first
    subsequent door from a DIFFERENT owlevel. Leftovers (a door with no
    valid partner remaining) stay unpaired and fall through to vanilla.

    Returns list of (i, j) index pairs into `all_doors`."""
    rng.shuffle(all_doors)
    unpaired = list(range(len(all_doors)))
    pairs: "list[tuple[int, int]]" = []
    while unpaired:
        i = unpaired.pop(0)
        ow_i = all_doors[i][0]
        for k, j in enumerate(unpaired):
            if all_doors[j][0] != ow_i:
                pairs.append((i, j))
                unpaired.pop(k)
                break
    return pairs


def _build_unified_transition_shuffle(world: "WL3World") -> "tuple[bytes, bytes]":
    """Unified door + side-transition randomizer.

    Pools ALL cross-level exits (doors AND L/R side-scrolls) together
    and pairs them bijectively. A door can pair with a side transition
    and vice versa. Underwater levels (owlevels 6/9/11/20) form their
    own subpool so Wario, who must have Flippers to have reached an
    underwater exit, always lands somewhere his transform survives.

    Splits the paired output into the two ROM tables based on the
    SOURCE type. Destination encoding uses `dst_x = $FF` sentinel for
    "scroll-style landing" (spawn at destination room's $0F marker) —
    the hijack ASM decodes that so the destination TYPE is independent
    of the source table.

    Returns (door_table_bytes, side_transition_table_bytes)."""
    import json, pkgutil
    door_raw = pkgutil.get_data(__name__, "data/door_table.json")
    side_raw = pkgutil.get_data(__name__, "data/side_transition_table.json")
    if door_raw is None or side_raw is None:
        raise FileNotFoundError("data/{door,side_transition}_table.json missing")
    doors_by_ow = {int(k): v for k, v in json.loads(door_raw)["doors_by_owlevel"].items()}
    sides_by_ow = {int(k): v for k, v in json.loads(side_raw)["transitions_by_owlevel"].items()}

    # Unified pool entries: (owlevel, kind, entry_dict).
    # kind='door': entry has x, y, slot.
    # kind='side': entry has slot, direction, x_edge, y_min, y_max.
    regular: "list[tuple[int, str, dict]]" = []
    underwater: "list[tuple[int, str, dict]]" = []
    for ow, doors in doors_by_ow.items():
        target = underwater if ow in _UNDERWATER_OWLEVELS else regular
        for d in doors:
            target.append((ow, "door", d))
    for ow, sides in sides_by_ow.items():
        target = underwater if ow in _UNDERWATER_OWLEVELS else regular
        for s in sides:
            target.append((ow, "side", s))

    reg_pairs = _pair_pool_greedy(regular,    world.random)
    uw_pairs  = _pair_pool_greedy(underwater, world.random)

    def dst_bytes(dst_ow: int, dst_kind: str, dst_entry: dict) -> "tuple[int, int, int, int]":
        """Returns (dst_ow, dst_x, dst_y, dst_room) for the paired dest.
        For side dests, dst_x=$FF is the sentinel for "use room spawn"."""
        if dst_kind == "door":
            return (dst_ow, dst_entry["x"], dst_entry["y"], dst_entry["slot"])
        return (dst_ow, 0xFF, 0x00, dst_entry["slot"])

    door_entries: "list[bytes]" = []
    side_entries: "list[bytes]" = []

    for pool, pool_pairs in ((regular, reg_pairs), (underwater, uw_pairs)):
        for i, j in pool_pairs:
            ow_a, kind_a, e_a = pool[i]
            ow_b, kind_b, e_b = pool[j]

            # A → B
            dst_ow, dst_x, dst_y, dst_room = dst_bytes(ow_b, kind_b, e_b)
            if kind_a == "door":
                door_entries.append(bytes([ow_a, e_a["x"], e_a["y"],
                                            dst_ow, dst_x, dst_y, dst_room]))
            else:
                src_dir = 1 if e_a["direction"] == "right" else 0
                side_entries.append(bytes([ow_a, e_a["slot"], src_dir,
                                            dst_ow, dst_x, dst_y, dst_room]))

            # B → A
            dst_ow, dst_x, dst_y, dst_room = dst_bytes(ow_a, kind_a, e_a)
            if kind_b == "door":
                door_entries.append(bytes([ow_b, e_b["x"], e_b["y"],
                                            dst_ow, dst_x, dst_y, dst_room]))
            else:
                src_dir = 1 if e_b["direction"] == "right" else 0
                side_entries.append(bytes([ow_b, e_b["slot"], src_dir,
                                            dst_ow, dst_x, dst_y, dst_room]))

    door_payload = b"".join(door_entries) + b"\xFF"
    side_payload = b"".join(side_entries) + b"\xFF"
    if len(door_payload) > 2100:
        raise ValueError(f"CrossLevelDoorTable overflow: {len(door_payload)}b > 2100b")
    if len(side_payload) > 1400:
        raise ValueError(f"SideTransitionTable overflow: {len(side_payload)}b > 1400b")
    return door_payload, side_payload


def _build_cross_level_door_table(world: "WL3World") -> bytes:
    """Cross-Level Door Randomizer — bijective pairing of regular doors
    across levels, encoded into the CrossLevelDoorTable ROM table.

    Table format: 7 bytes per entry [src_ow, src_x, src_y, dst_ow, dst_x,
    dst_y, dst_room], terminated by $FF as src_ow. See
    src/engine/level/cross_level_er.asm.

    Reads doors from data/door_table.json (built by tools/enumerate_doors.py).

    Cross-level only: source and destination MUST have different owlevel.
    Uses two separate pools so a door in an underwater level only pairs
    with doors in OTHER underwater levels — that way Wario, who must
    already have Flippers/Frog to have reached the source underwater
    door, always lands somewhere his current transform survives.

    Skips odd-door-out gracefully — one door per pool may end up
    unpaired and fall through to vanilla."""
    import json, pkgutil
    raw = pkgutil.get_data(__name__, "data/door_table.json")
    if raw is None:
        raise FileNotFoundError("data/door_table.json missing from apworld")
    doors_by_ow: "dict[int, list[dict]]" = {
        int(k): v for k, v in json.loads(raw)["doors_by_owlevel"].items()
    }

    # Split into two disjoint pools.
    regular_pool: "list[tuple[int, int, dict]]" = []
    underwater_pool: "list[tuple[int, int, dict]]" = []
    for ow, doors in doors_by_ow.items():
        target = underwater_pool if ow in _UNDERWATER_OWLEVELS else regular_pool
        for i, d in enumerate(doors):
            target.append((ow, i, d))

    reg_pairs = _pair_pool_greedy(regular_pool,    world.random)
    uw_pairs  = _pair_pool_greedy(underwater_pool, world.random)

    # Encode pairs as two table entries each (A→B and B→A).
    entries: "list[bytes]" = []
    for pool, pool_pairs in ((regular_pool, reg_pairs), (underwater_pool, uw_pairs)):
        for i, j in pool_pairs:
            ow_a, _, door_a = pool[i]
            ow_b, _, door_b = pool[j]
            entries.append(bytes([ow_a, door_a["x"], door_a["y"],
                                  ow_b, door_b["x"], door_b["y"], door_b["slot"]]))
            entries.append(bytes([ow_b, door_b["x"], door_b["y"],
                                  ow_a, door_a["x"], door_a["y"], door_a["slot"]]))
    # Terminator: single $FF as src_ow.
    payload = b"".join(entries) + b"\xFF"
    if len(payload) > 2100:
        raise ValueError(f"CrossLevelDoorTable overflow: {len(payload)}b > 2100b")
    return payload


def _build_side_transition_table(world: "WL3World") -> bytes:
    """L/R side-scroll randomizer — bijective cross-level pairing of
    right-exits with left-exits, encoded into SideTransitionTable.

    Table format: 7 bytes per entry [src_ow, src_room, src_dir, dst_ow,
    dst_x, dst_y, dst_room], terminated by $FF as src_ow.
    src_dir encoding: 0 = LEFT exit, 1 = RIGHT exit (matches wDirection).

    Reads exits from data/side_transition_table.json (built by
    tools/enumerate_side_transitions.py).

    Cross-level only: source and destination MUST have different owlevel.
    Loose Y matching: destination Y is the midpoint of the dst exit's
    y_range. Wario's exit Y in the source room is ignored; he lands at
    the fixed dst midpoint. Simpler, no wall-spawn risk since dst_y sits
    inside the destination exit's valid Y range."""
    import json, pkgutil
    raw = pkgutil.get_data(__name__, "data/side_transition_table.json")
    if raw is None:
        raise FileNotFoundError("data/side_transition_table.json missing from apworld")
    by_ow: "dict[int, list[dict]]" = {
        int(k): v for k, v in json.loads(raw)["transitions_by_owlevel"].items()
    }

    # Split into right/left pools. Cross-level constraint enforced during
    # pairing (source and dest must be different owlevels).
    rights: "list[tuple[int, dict]]" = []
    lefts:  "list[tuple[int, dict]]" = []
    for ow, exits in by_ow.items():
        for e in exits:
            (rights if e["direction"] == "right" else lefts).append((ow, e))
    world.random.shuffle(rights)
    world.random.shuffle(lefts)

    # Greedy pair: walk rights, pair each with the first left from a
    # different owlevel. Leftover rights/lefts fall through to vanilla.
    lefts_avail = list(range(len(lefts)))
    pairs: "list[tuple[int, int]]" = []
    for r_idx, (ow_r, _) in enumerate(rights):
        for k, l_idx in enumerate(lefts_avail):
            if lefts[l_idx][0] != ow_r:
                pairs.append((r_idx, l_idx))
                lefts_avail.pop(k)
                break

    # Encode each pair as TWO entries (A→B and B→A) with the correct
    # source direction encoded in each entry.
    def midpoint(e: dict) -> int:
        # dst_y = midpoint of the destination exit's y-range, in blocks.
        return (e["y_min"] + e["y_max"] - 1) // 2

    def x_inside(e: dict) -> int:
        # Land Wario one block INSIDE the destination room past its
        # boundary (avoids re-triggering the same edge). For a left
        # exit (Wario entered from the right side of dst room),
        # x_edge is the LEFT column of the dst room, so land at x_edge+1.
        # For a right exit (Wario entered from the left side of dst),
        # x_edge is the RIGHT column, so land at x_edge-1.
        if e["direction"] == "left":
            return e["x_edge"] + 1
        return e["x_edge"] - 1

    entries: "list[bytes]" = []
    for r_idx, l_idx in pairs:
        ow_r, right = rights[r_idx]   # source is a RIGHT exit
        ow_l, left  = lefts[l_idx]    # source is a LEFT exit
        # Entering the RIGHT of the source (rights[r_idx]) → land in
        # the left-side-entry of the paired dst (lefts[l_idx]).
        entries.append(bytes([
            ow_r, right["slot"], 1,               # src: right exit
            ow_l, x_inside(left), midpoint(left), left["slot"],
        ]))
        # Entering the LEFT of the source (lefts[l_idx]) → land in the
        # right-side-entry of the paired dst (rights[r_idx]).
        entries.append(bytes([
            ow_l, left["slot"], 0,                # src: left exit
            ow_r, x_inside(right), midpoint(right), right["slot"],
        ]))

    payload = b"".join(entries) + b"\xFF"
    if len(payload) > 1400:
        raise ValueError(f"SideTransitionTable overflow: {len(payload)}b > 1400b")
    return payload


def plan_music(world: "WL3World") -> dict:
    """The seed's choice of other games' songs for the levels.
    -> {"wl2" / "crystal" / "oracle" / "ladx" / "sml2" / "wl1": what the patch step of that
    name reads}. With more than one game chosen (Other Games' Music), the 25 levels are dealt
    out between the games in turn (as evenly as 25 divides), so every level
    belongs to one game and each patch step only touches its own levels."""
    from .options import OTHER_MUSIC_GAMES
    chosen = {name.casefold() for name in world.options.other_games_music.value}
    on = [game for name, game in OTHER_MUSIC_GAMES.items() if name.casefold() in chosen]
    owner: dict = {}                   # level -> game
    if on:
        order = list(on)
        world.random.shuffle(order)
        levels = list(range(25))
        if len(on) > 1:
            world.random.shuffle(levels)
        for i, level in enumerate(levels):
            owner[level] = order[i % len(order)]

    # A level only gets a level song (music_categories.py), never a battle
    # song or a fanfare.
    from .music_categories import level_songs

    def levels_of(*games):
        return [level for level in range(25) if owner.get(level) in games]

    def day_and_night(game, songs, first=None):
        """[level, day song, night song] for each of the game's levels: the
        game's songs in a random order, two a level, round again when they
        run out. first: the song the first level has by day."""
        songs = list(songs)
        world.random.shuffle(songs)
        if first is not None:
            songs.insert(0, first)
        return [[level, songs[(2 * n) % len(songs)], songs[(2 * n + 1) % len(songs)]]
                for n, level in enumerate(levels_of(game))]

    # Every level has a day song and a night song, both of its game.
    # Wario Land II Music: WL2's looping level songs.
    wl2_levels = []
    if "wl2" in on:
        wl2_levels = day_and_night("wl2", level_songs("wl2", [i for i, s in enumerate(WL2_SONGS) if s[3]]))
    # Pokemon Crystal Music. Alone, the first level has Goldenrod City by day.
    crystal_levels = []
    if "crystal" in on:
        from .crystal_music import GOLDENROD_CITY, NUM_SONGS
        crystal_levels = day_and_night(
            "crystal", level_songs("crystal", [s for s in range(1, NUM_SONGS) if s != GOLDENROD_CITY]),
            GOLDENROD_CITY if len(on) == 1 else None)
    # Oracle of Ages / Seasons Music: [level, game, day song, night song].
    oracle_levels = []
    if "ages" in on or "seasons" in on:
        from .oracle_music import LEVEL_SONGS
        for game in ("ages", "seasons"):
            oracle_levels += [[level, game, day, night] for level, day, night
                              in day_and_night(game, level_songs(game, LEVEL_SONGS[game]))]
        oracle_levels.sort()
    # Link's Awakening, Super Mario Land 2 and Wario Land 1 Music.
    ladx_levels, sml2_levels, wl1_levels = [], [], []
    if "ladx" in on:
        from .ladx_music import LEVEL_SONGS as LADX_LEVEL_SONGS
        ladx_levels = day_and_night("ladx", level_songs("ladx", LADX_LEVEL_SONGS))
    if "sml2" in on:
        from .sml2_music import LEVEL_SONGS as SML2_LEVEL_SONGS
        sml2_levels = day_and_night("sml2", level_songs("sml2", SML2_LEVEL_SONGS))
    if "wl1" in on:
        from .wl1_music import LEVEL_SONGS as WL1_LEVEL_SONGS
        wl1_levels = day_and_night("wl1", level_songs("wl1", WL1_LEVEL_SONGS))
    # Wario Land 3's other songs (MUSIC_SLOTS): each gets a song of its kind
    # from one of the games, the games taking turns within a kind and no
    # song twice. A game with no song left that fits takes no turn; if no
    # game has one, the song stays Wario Land 3's.
    from .music_categories import slot_songs, plays_once
    slots: dict = {game: [] for game in ("wl2", "crystal", "oracle", "ladx", "sml2", "wl1")}
    turn = list(on)
    world.random.shuffle(turn)
    used: set = set()                  # (game, song)
    jingle: dict = {}                  # game -> frames the item jingle's song lasts
    next_turn: dict = {}               # kind -> whose turn it is (index into turn)
    for slot, kind, longest in MUSIC_SLOTS if turn else ():
        for n in range(len(turn)):
            game = turn[(next_turn.get(kind, 0) + n) % len(turn)]
            songs = [song for song in slot_songs(game, kind, longest) if (game, song) not in used]
            if longest is None:
                loops = [song for song in songs if plays_once(game, song) is None]
                # a transformation's song has to go round: one that stops would leave silence
                if kind == "extra":
                    songs = loops
                elif slot == GAME_OVER_JINGLE_SLOT:    # in a jingle's place: one that stops, if there is one
                    songs = [song for song in songs if song not in loops] or songs
                else:
                    songs = loops or songs
            if not songs:
                continue
            song = world.random.choice(songs)
            used.add((game, song))
            next_turn[kind] = (next_turn.get(kind, 0) + n + 1) % len(turn)
            if game in ("ages", "seasons"):
                slots["oracle"].append([slot, game, song])
            else:
                slots[game].append([slot, song])
            if slot == ITEM_JINGLE_SLOT:
                # the level's music waits until the jingle is over, and a little longer
                jingle[("oracle" if game in ("ages", "seasons") else game)] = int(plays_once(game, song) * 60) + 12
            break

    def part(game, levels):
        return {"enabled": bool(levels or slots[game]), "levels": levels, "slots": slots[game],
                "jingle_frames": jingle.get(game, 0)}

    return {"wl2": part("wl2", wl2_levels), "crystal": part("crystal", crystal_levels),
            "oracle": part("oracle", oracle_levels), "ladx": part("ladx", ladx_levels),
            "sml2": part("sml2", sml2_levels), "wl1": part("wl1", wl1_levels)}


def write_tokens(world: "WL3World", patch: WL3ProcedurePatch) -> None:
    """Write the randomized chest table, key pool, and options into the patch.

    Operations that need vanilla ROM bytes (Form icon extraction, palette
    shuffle) are NOT performed here — they're deferred to patch-application
    time via the apply_form_icons / apply_palette_shuffle procedure steps.
    This lets generation run without the user's vanilla ROM."""
    # Cross-Level Door Randomizer — write the door pair table when the
    # option is on. Off: table stays all-$FF (from `ds 2100, $FF` in
    # cross_level_er.asm), so the hijack scan finds terminator at byte 0
    # and returns immediately — every door plays vanilla.
    if world.options.door_shuffle:
        door_bytes, side_bytes = _build_unified_transition_shuffle(world)
        patch.write_token(APTokenTypes.WRITE,
                          CROSS_LEVEL_DOOR_TABLE_OFFSET, door_bytes)
        patch.write_token(APTokenTypes.WRITE,
                          SIDE_TRANSITION_TABLE_OFFSET,  side_bytes)

    chest_assignments = list(world._build_chest_assignments())

    key_assignments = world._build_key_assignments()
    patch.write_token(APTokenTypes.WRITE, KEY_TABLE_OFFSET, bytes(key_assignments))

    # Coinsanity per-coin item + palette tables (200 bytes each, bank $16).
    # Same encoding as LevelKeyPool / KeyPaletteOverrides. Used by
    # LoadCoinTreasureTiles to load portrait tiles into VRAM at room entry.
    coin_items, coin_pals = world._build_coin_assignments()
    patch.write_token(APTokenTypes.WRITE, LEVEL_COIN_ITEMS_OFFSET,  bytes(coin_items))
    patch.write_token(APTokenTypes.WRITE, COIN_PAL_OVERRIDE_OFFSET, bytes(coin_pals))

    # Coin-blocksanity per-block item + palette tables (200 bytes each,
    # bank $09) — separate space from the musical-coin tables above so the
    # two options' slots never collide. GrantColourCoinBlockItem reads the
    # item table (plus the trap table below) to grant the real local item
    # on pickup, alongside the vanilla +10 coins and the AP location check.
    coin_block_items, coin_block_pals = world._build_coin_block_assignments()
    patch.write_token(APTokenTypes.WRITE, LEVEL_COLOUR_COIN_BLOCK_ITEMS_OFFSET,  bytes(coin_block_items))
    patch.write_token(APTokenTypes.WRITE, COLOUR_COIN_BLOCK_PAL_OVERRIDE_OFFSET, bytes(coin_block_pals))

    # Write keysanity mode flag (0=vanilla, 1=simple, 2=full)
    from .options import KeyShuffle
    patch.write_token(APTokenTypes.WRITE, KEYSANITY_MODE_OFFSET,
                      bytes([int(world.options.key_shuffle)]))

    # Patch TREASURE_DUMMY ($65) tile graphics with key icon.
    patch.write_token(APTokenTypes.WRITE, TREASURE_DUMMY_TILE_OFFSET, KEY_PORTRAIT_TILES)

    # Build per-chest palette override table: $FF = use default, 4-9 = override palette.
    from .items import COMBINED_ITEMS, KEY_ITEM_TABLE, KEYRING_ITEM_TABLE
    from .locations import LOCATION_TABLE
    OBPAL_TREASURE_YELLOW = 4
    pal_overrides = bytearray([0xFF] * 100)
    for loc_name, loc_data in LOCATION_TABLE.items():
        idx = loc_data.loc_index
        location = world.multiworld.get_location(loc_name, world.player)
        item = location.item
        if item is None or item.player != world.player:
            continue
        # Key items at chests → key color palette. The chest table now
        # stores AP-encoded key ids ($80+x); item.name lookup is the
        # source of truth for "is this a key".
        if item.name in KEY_ITEM_TABLE:
            color = KEY_ITEM_TABLE[item.name].color_index
            pal_overrides[idx] = KEY_COLOR_PALS[color]
        # Combined items → their own palette (COMBINED_ITEM_PAL)
        elif item.name in COMBINED_ITEMS:
            pal_overrides[idx] = COMBINED_ITEM_PAL
        # Keyrings → force yellow (default TreasureOBPals already points here,
        # but explicit override ensures non-stop chest pop-up renders correctly).
        elif item.name in KEYRING_ITEM_TABLE:
            pal_overrides[idx] = OBPAL_TREASURE_YELLOW
        # Coin bundles → force the denomination's own palette so the sprite
        # renders in its intended color regardless of which slot it lands at.
        elif item.name in COIN_BUNDLE_PALS:
            pal_overrides[idx] = COIN_BUNDLE_PALS[item.name]
    patch.write_token(APTokenTypes.WRITE, CHEST_KEY_PAL_OFFSET, bytes(pal_overrides))

    # Per-key palette overrides: in full keysanity, combined items at key
    # slots render with COMBINED_ITEM_PAL (same as chest treatment). Index
    # into KeyPaletteOverrides = (owlevel-1)*4 + color_index (matches
    # LevelKeyPool layout). Values: 0xFF = default (use item's own palette),
    # else an OBPAL_TREASURE_* constant.
    from .locations import KEY_LOCATION_TABLE
    key_pal_overrides = bytearray([0xFF] * 100)
    if world.options.key_shuffle == KeyShuffle.option_full:
        for loc_name, loc_data in KEY_LOCATION_TABLE.items():
            location = world.multiworld.get_location(loc_name, world.player)
            item = location.item
            if item is None or item.player != world.player:
                continue
            if item.name in COMBINED_ITEMS:
                idx = (loc_data.owlevel - 1) * 4 + loc_data.color_index
                key_pal_overrides[idx] = COMBINED_ITEM_PAL
            elif item.name in COIN_BUNDLE_PALS:
                idx = (loc_data.owlevel - 1) * 4 + loc_data.color_index
                key_pal_overrides[idx] = COIN_BUNDLE_PALS[item.name]
    patch.write_token(APTokenTypes.WRITE, KEY_PAL_OVERRIDE_OFFSET, bytes(key_pal_overrides))

    # --- chest + key slot keyring targets ---
    # When a slot holds a keyring (treasure ID $66), the ROM needs to know
    # which level's 4 keys to grant. Two parallel 100-byte tables: one indexed
    # by chest slot, one by key slot (both (owlevel-1)*4 + color). Lets the
    # ROM grant keyring items locally without the AP client, in either
    # location type.
    chest_keyring_targets = bytearray([0xFF] * 100)
    for loc_name, loc_data in LOCATION_TABLE.items():
        location = world.multiworld.get_location(loc_name, world.player)
        item = location.item
        if item is None or item.player != world.player:
            continue
        if item.name in KEYRING_ITEM_TABLE:
            chest_keyring_targets[loc_data.loc_index] = KEYRING_ITEM_TABLE[item.name].owlevel
    patch.write_token(APTokenTypes.WRITE, CHEST_KEYRING_OFFSET, bytes(chest_keyring_targets))

    key_keyring_targets = bytearray([0xFF] * 100)
    if world.options.key_shuffle == KeyShuffle.option_full:
        for loc_name, loc_data in KEY_LOCATION_TABLE.items():
            location = world.multiworld.get_location(loc_name, world.player)
            item = location.item
            if item is None or item.player != world.player:
                continue
            if item.name in KEYRING_ITEM_TABLE:
                idx = (loc_data.owlevel - 1) * 4 + loc_data.color_index
                key_keyring_targets[idx] = KEYRING_ITEM_TABLE[item.name].owlevel
    patch.write_token(APTokenTypes.WRITE, KEY_KEYRING_OFFSET, bytes(key_keyring_targets))

    # Coin slot keyring targets (mirror of ChestKeyringTargets / KeyKeyringTargets
    # but for coin slots — 200 bytes, indexed by (owlevel-1)*8 + coin_idx).
    coin_keyring_targets = bytearray([0xFF] * 200)
    if world.options.bigcoinsanity:
        from .locations import COIN_LOCATION_TABLE as _CLT
        for loc_name, loc_data in _CLT.items():
            location = world.multiworld.get_location(loc_name, world.player)
            item = location.item
            if item is None or item.player != world.player:
                continue
            if item.name in KEYRING_ITEM_TABLE:
                coin_keyring_targets[loc_data.loc_index] = KEYRING_ITEM_TABLE[item.name].owlevel
    patch.write_token(APTokenTypes.WRITE, COIN_KEYRING_TARGETS_OFFSET, bytes(coin_keyring_targets))

    # The same for coin blocks and door signposts, so a keyring found there
    # is granted by the ROM too (GrantColourCoinBlockItem / GrantSignItem).
    coin_block_keyring_targets = bytearray([0xFF] * 200)
    if world.options.coin_blocksanity:
        from .locations import COIN_BLOCK_LOCATION_TABLE as _CBLT
        for loc_name, loc_data in _CBLT.items():
            item = world.multiworld.get_location(loc_name, world.player).item
            if item is not None and item.player == world.player and item.name in KEYRING_ITEM_TABLE:
                coin_block_keyring_targets[loc_data.loc_index] = KEYRING_ITEM_TABLE[item.name].owlevel
    patch.write_token(APTokenTypes.WRITE, COLOUR_COIN_BLOCK_KEYRING_TARGETS_OFFSET,
                      bytes(coin_block_keyring_targets))

    from .items import MAX_LOCKED_DOORS as _MAX_DOORS
    sign_keyring_targets = bytearray([0xFF] * _MAX_DOORS)
    if world.options.locked_doors:
        from .locations import DOOR_SIGN_LOCATION_TABLE as _DSLT
        for loc_name, loc_data in _DSLT.items():
            item = world.multiworld.get_location(loc_name, world.player).item
            if item is not None and item.player == world.player and item.name in KEYRING_ITEM_TABLE:
                sign_keyring_targets[loc_data.door_index] = KEYRING_ITEM_TABLE[item.name].owlevel
    patch.write_token(APTokenTypes.WRITE, SIGN_KEYRING_TARGETS_OFFSET, bytes(sign_keyring_targets))

    # --- initial inventory bits ---
    # Precollected items (start_with_axe, random_level_starts, etc.) are usually
    # delivered by the AP client on connect. Bake them into ROM tables too so a
    # seed plays standalone without the client ever running — also lets a fresh
    # save boot on real hardware / flashcart. The ROM new-game init OR's these
    # into wTreasuresCollected / wKeyInventory.
    from .items import (
        COMBINED_COMPONENTS as _CC,
        KEY_ITEM_TABLE as _KIT,
        KEYRING_ITEM_TABLE as _KRT,
        PROGRESSIVE_ITEMS as _PI,
        TRANSFORM_UNLOCK_ITEMS as _TUI,
        ROOM_KEY_ITEMS as _RKI,
        COMPASS_ITEMS as _CI,
        COMPASS_BASE_ITEM_ID as _CBI,
        ITEM_TABLE as _IT,
    )
    # HUD option: the levels whose counter shows without a Compass
    # (HudStartFlags, a bit a level): all with Start With, none with No HUD,
    # with Shuffled the start inventory's Compasses.
    hud_start = 0x01FFFFFF if int(world.options.hud) == 0 else 0
    initial_treasures = bytearray((0x65 // 8) + 1)  # 13 bytes, matches wTreasuresCollected
    initial_keys = bytearray(25)                    # matches wKeyInventory
    initial_form_unlocks  = 0                       # OR'd into wTransformUnlocks
    initial_form_unlocks2 = 0                       # OR'd into wTransformUnlocks2
    form_copies: dict = {}                          # form name -> copies seen so far
    for pre_item in world.multiworld.precollected_items[world.player]:
        name = pre_item.name
        if name in _KRT:
            owlevel = _KRT[name].owlevel
            initial_keys[owlevel - 1] |= 0x0F   # grant all 4 keys for that level
        elif name in _KIT:
            kd = _KIT[name]
            initial_keys[kd.owlevel - 1] |= 1 << kd.color_index
        elif name in _TUI:
            # Form item: tier_ids = [byte_idx, bit_idx] (and possibly more
            # entries for progressive Vampire — first pair is the tier-1 bit).
            # Each further copy of a two-tier form gives its next pair.
            tiers = _TUI[name].tier_ids
            tier = min(form_copies.get(name, 0), len(tiers) // 2 - 1)
            form_copies[name] = form_copies.get(name, 0) + 1
            byte_idx, bit_idx = tiers[tier * 2:tier * 2 + 2]
            if byte_idx == 0:
                initial_form_unlocks  |= 1 << bit_idx
            else:
                initial_form_unlocks2 |= 1 << bit_idx
        elif name in _CC:
            for tid in _CC[name]:
                if 0 <= tid < 0x65:
                    initial_treasures[tid >> 3] |= 1 << (tid & 7)
        elif name in _RKI:
            pass  # door key: tier_ids is a gem placeholder; AP client delivers
        elif name in _CI:
            if int(world.options.hud) == 1:
                hud_start |= 1 << (_CI[name].ap_id - _CBI)
        elif name in _PI:
            # Progressive start: grant tier 1 (matches AP "one precollected = first tier").
            tid = _PI[name].tier_ids[0]
            initial_treasures[tid >> 3] |= 1 << (tid & 7)
        elif name in _IT:
            tid = _IT[name].tier_ids[0]
            if 0 <= tid < 0x65:
                initial_treasures[tid >> 3] |= 1 << (tid & 7)
    patch.write_token(APTokenTypes.WRITE, INITIAL_TREASURES_OFFSET, bytes(initial_treasures))
    patch.write_token(APTokenTypes.WRITE, INITIAL_KEYS_OFFSET, bytes(initial_keys))
    patch.write_token(APTokenTypes.WRITE, HUD_START_FLAGS_OFFSET, hud_start.to_bytes(4, "little"))
    patch.write_token(APTokenTypes.WRITE, INITIAL_TRANSFORM_UNLOCKS_OFFSET,  bytes([initial_form_unlocks]))
    patch.write_token(APTokenTypes.WRITE, INITIAL_TRANSFORM_UNLOCKS2_OFFSET, bytes([initial_form_unlocks2]))

    patch.write_token(APTokenTypes.WRITE, CHEST_TABLE_OFFSET, bytes(chest_assignments))

    # Trap dispatch table (offline). Chest table holds Red Gem ($4E) for trap
    # slots so the popup graphic stays consistent; this parallel table tells
    # the ROM "this slot is actually trap N (1-5)" so SetTreasureTransitionParam
    # can queue the trap into wPendingTrap and skip the gem grant.
    trap_chest_table = list(world._build_trap_chest_table())
    patch.write_token(APTokenTypes.WRITE, TRAP_CHEST_TABLE_OFFSET, bytes(trap_chest_table))

    # Same dispatch for traps placed at key locations (Full keysanity).
    # SaveKeyToInventory reads TrapKeyTable; LevelKeyPool keeps a gem
    # placeholder so the visual pickup still works.
    trap_key_table = list(world._build_trap_key_table())
    patch.write_token(APTokenTypes.WRITE, TRAP_KEY_TABLE_OFFSET, bytes(trap_key_table))

    # Same dispatch for traps placed at coin locations (bigcoinsanity).
    # GrantCoinItem reads TrapCoinTable; LevelCoinItems keeps a gem
    # placeholder so the portrait/popup stays consistent.
    trap_coin_table = list(world._build_trap_coin_table())
    patch.write_token(APTokenTypes.WRITE, TRAP_COIN_TABLE_OFFSET, bytes(trap_coin_table))

    # Same dispatch for traps placed at coin-block locations (coin
    # blocksanity). GrantColourCoinBlockItem reads TrapColourCoinBlockTable;
    # LevelColourCoinBlockItems keeps a gem/disguise placeholder.
    trap_coin_block_table = list(world._build_trap_coin_block_table())
    patch.write_token(APTokenTypes.WRITE, TRAP_COLOUR_COIN_BLOCK_TABLE_OFFSET, bytes(trap_coin_block_table))

    # Door signpost tables (GrantSignItem, bank $16), indexed by door index.
    sign_items, trap_sign_table = world._build_sign_assignments()
    patch.write_token(APTokenTypes.WRITE, SIGN_ITEMS_OFFSET, bytes(sign_items))
    patch.write_token(APTokenTypes.WRITE, TRAP_SIGN_TABLE_OFFSET, bytes(trap_sign_table))
    patch.write_token(APTokenTypes.WRITE, SIGN_MESSAGES_OFFSET, world._build_sign_messages())

    # Boss-defeat item tables (offline grant). Only populated when the
    # boss_defeats option is on; otherwise all three tables ship as
    # defaults ($FF / $00 / $FF) and GrantBossItem's ret-on-$FF path
    # makes it a no-op.
    boss_items, boss_keyring_targets, boss_traps = world._build_boss_item_assignments()
    patch.write_token(APTokenTypes.WRITE, LEVEL_BOSS_ITEMS_OFFSET,     bytes(boss_items))
    patch.write_token(APTokenTypes.WRITE, BOSS_KEYRING_TARGETS_OFFSET, bytes(boss_keyring_targets))
    patch.write_token(APTokenTypes.WRITE, TRAP_BOSS_TABLE_OFFSET,      bytes(boss_traps))

    music_boxes_required = int(world.options.music_boxes_required)
    patch.write_token(APTokenTypes.WRITE, MUSIC_BOXES_REQUIRED_OFFSET,
                      bytes([music_boxes_required]))

    bosses_required = int(world.options.bosses_required)
    patch.write_token(APTokenTypes.WRITE, BOSSES_REQUIRED_OFFSET,
                      bytes([bosses_required]))

    victory_condition = int(world.options.victory_condition)
    patch.write_token(APTokenTypes.WRITE, VICTORY_CONDITION_OPT_OFFSET,
                      bytes([victory_condition]))

    # Total AP-eligible checks in this seed — displayed as the denominator
    # on the treasure-map pause screen (NNN/MMM). Mirrors the location
    # attachment rules in regions.py: chests + keys always 100 each;
    # coins/bosses/shops gated by their options. Written as 2-byte BCD,
    # big-endian ([hundreds nibble][tens|ones]) matching the ROM's
    # PrintAPCheckDualCount reader.
    # count_mask: the same kinds as bits (AP_CHECKS_*, treasure_constants.asm),
    # so the collected count (pause screen and credits) leaves out flags of
    # checks this seed doesn't have (boss kills with Boss Defeats off, ...).
    from .locations import DOOR_SIGN_LOCATION_TABLE
    total_checks = 100 + 100  # chests + keys (always)
    count_mask = 0b000001
    if world.options.bigcoinsanity:
        total_checks += 200
        count_mask |= 0b000010
    if world.options.boss_defeats:
        total_checks += 10
        count_mask |= 0b000100
    if world.options.shopsanity:
        total_checks += 10
        count_mask |= 0b001000
    if world.options.coin_blocksanity:
        total_checks += 44
        count_mask |= 0b010000
    if world.options.locked_doors:
        total_checks += len(DOOR_SIGN_LOCATION_TABLE)   # a signpost per locked door that has one
        count_mask |= 0b100000
    patch.write_token(APTokenTypes.WRITE, AP_CHECK_COUNT_MASK_OFFSET, bytes([count_mask]))
    # The HUD strip: the checks of each level, for its "got/total".
    patch.write_token(APTokenTypes.WRITE, HUD_CHECK_LISTS_OFFSET, _hud_check_lists(
        loc.address for loc in world.multiworld.get_locations(world.player) if loc.address is not None))
    # Enemizer: Count Richtertoffen's landing no longer shakes the ground.
    # The shake stuns Wario and drops him off ladders, and the enemizer can
    # put him in a room where a ladder is the only way on. `jp DoGroundShake`
    # becomes `ret` (+ 2 unused bytes): he lands with the sound, no shake.
    if world.options.enemizer:
        patch.write_token(APTokenTypes.WRITE, RICHTERTOFFEN_SHAKE_OFFSET, bytes([0xC9, 0x00, 0x00]))
    # This ROM's login token (WL3World.generate_basic / modify_multidata).
    patch.write_token(APTokenTypes.WRITE, AP_AUTH_TOKEN_OFFSET, world.auth)
    hundreds = total_checks // 100
    tens_ones = total_checks % 100
    bcd_hi = hundreds & 0x0F           # e.g. 4 → 0x04
    bcd_lo = ((tens_ones // 10) << 4) | (tens_ones % 10)  # 20 → 0x20
    patch.write_token(APTokenTypes.WRITE, TOTAL_AP_CHECKS_OFFSET,
                      bytes([bcd_hi, bcd_lo]))

    # -----------------------------------------------------------------
    # Entrance Shuffle (EXPERIMENTAL — Phase A: ROM plumbing only).
    #
    # LevelEntranceMap is a 26-byte table in the home bank. Entries
    # 0-24 correspond to overworld positions 1-25 (regular levels);
    # entry 25 is the Temple slot (wOWLevel = 0). Each byte holds the
    # target owlevel index:
    #     0-24 → run the regular level with that 0-indexed owlevel
    #     25   → route to the Temple (SelectLevel jumps to .the_temple)
    #
    # Default (option off) leaves the identity map already built into
    # the ROM: entry[i] = i. Options "on" and "with_temple" replace it
    # with a random permutation. Rules.py is NOT yet aware of the
    # shuffle — this seed will likely not be beatable when the option
    # is on. Phase B will thread the shuffle through rules.
    # Entrance Shuffle — read the permutation generated in generate_early
    # (world.entrance_map) so rules.py and the ROM patch are in perfect
    # sync. Both the LevelEntranceMap bytes and the option flag get
    # patched only when the option is non-off.
    # Entrance shuffle is temporarily disabled — the option isn't wired
    # into WL3Options right now so world.options.entrance_shuffle doesn't
    # exist. Skip the patch writes entirely; the ROM defaults
    # (LevelEntranceMap = identity, EntranceShuffleOpt = 0) are already
    # correct for vanilla behaviour. Re-enable by restoring the block
    # below and re-adding entrance_shuffle to WL3Options.
    # entrance_shuffle_opt = int(world.options.entrance_shuffle)
    # if entrance_shuffle_opt != 0:
    #     patch.write_token(APTokenTypes.WRITE, LEVEL_ENTRANCE_MAP_OFFSET,
    #                       bytes(world.entrance_map))
    #     patch.write_token(APTokenTypes.WRITE, ENTRANCE_SHUFFLE_OPT_OFFSET,
    #                       bytes([entrance_shuffle_opt]))

    # -----------------------------------------------------------------
    # Shopsanity — 10 slot prices, 2 bytes each (2-byte BCD, big-endian
    # matching wNumCoins layout). All tiers randomize prices per-seed:
    #   cheap:     1-50   (very affordable)
    #   normal:    25-200 (default)
    #   expensive: 50-500 (steep — 500 is the wallet-cap ceiling)
    # Distribution within each tier: 2 slots in the bottom 15% of the
    # range, 2 slots in the top 15%, 6 slots randomly in the middle 70%.
    # Slot order is shuffled so price doesn't correlate with slot index.
    def _to_bcd_2byte(v: int) -> tuple[int, int]:
        v = max(0, min(999, int(v)))
        hi = v // 100                          # 0-9
        mid = (v // 10) % 10                   # 0-9
        lo = v % 10                            # 0-9
        return hi, (mid << 4) | lo             # matches wNumCoins big-endian BCD

    # Prices are picked once in generate_early (world.shop_prices) so both
    # this ROM patch and fill_slot_data agree — the client uses the same
    # list to show a coin-amount hint when the player enters the shop.
    price_ladder = world.shop_prices

    price_bytes = bytearray()
    for coins in price_ladder:
        hi, lo = _to_bcd_2byte(coins)
        price_bytes.append(hi)
        price_bytes.append(lo)
    patch.write_token(APTokenTypes.WRITE, SHOP_PRICES_OFFSET, bytes(price_bytes))

    # Shopsanity mode flag. Off → InitNorthMapSide skips the shop tile +
    # traversal arrows so the tile is invisible AND unwalkable, and
    # .shop_entry silently no-ops as defense. On → shop is drawn and
    # A-press launches the shop scene.
    shopsanity_on = 1 if bool(world.options.shopsanity) else 0
    patch.write_token(APTokenTypes.WRITE, SHOPSANITY_MODE_OFFSET,
                      bytes([shopsanity_on]))

    # Shopsanity per-slot treasure IDs — 10 bytes, one per shop slot.
    # ROM reads this at shop init to render a treasure icon per window.
    # Mirrors _build_chest_assignments: own placement → real treasure id;
    # foreign item → gem placeholder ($4E-$50) based on classification;
    # anything else (key, keyring, form, trap) → sensible fallback icon.
    # Default $65 (TREASURE_DUMMY) when shopsanity is off or the location
    # somehow has no item.
    from BaseClasses import ItemClassification
    from .locations import SHOP_LOCATION_TABLE, NUM_SHOP_SLOTS
    from .items import ITEM_TABLE, KEY_ITEM_TABLE

    # msg-font charmap (matches src/data/msg_names.asm): A..Z = 0..25,
    # 0..9 = 26..35, space = 36, dash = 37, ampersand = 38, period = 39.
    # Encode a plain ASCII string as msg-font bytes for the shop name
    # cache. Anything not in this map falls back to space so we never
    # write a byte that would decode as garbage in the sprite tile.
    def _encode_msgfont(text: str) -> bytes:
        out = bytearray()
        for ch in text.upper():
            if 'A' <= ch <= 'Z':
                out.append(ord(ch) - ord('A'))
            elif '0' <= ch <= '9':
                out.append(0x1A + (ord(ch) - ord('0')))
            elif ch == ' ':
                out.append(0x24)
            elif ch == '-':
                out.append(0x25)
            elif ch == '&':
                out.append(0x26)
            elif ch == '.':
                out.append(0x27)
            elif ch in "'’‘`":
                out.append(0x28)
            else:
                out.append(0x24)   # unknown → blank
        return bytes(out)

    def _long_name(text: str) -> bytes:
        """A shop slot's full name for ShopSlotLongNames: runs of spaces
        (and of characters the font lacks) closed up, cut to the slot's
        size, padded with spaces."""
        enc = _encode_msgfont(" ".join(text.split()))
        while b"\x24\x24" in enc:
            enc = enc.replace(b"\x24\x24", b"\x24")
        enc = enc.strip(b"\x24")[:SHOP_LONG_NAME_SIZE].rstrip(b"\x24")
        return enc + b"\x24" * (SHOP_LONG_NAME_SIZE - len(enc))

    # Compact per-item shop labels. Anything not listed here uses its
    # AP item name, uppercased and truncated to 10 chars.
    _SHOP_SHORT = {
        # Combined items (when combined_items option is on, the AP pool
        # uses the combined name — NOT the component names below).
        "Lantern & Magical Flame": "LTRN+FLAME",
        "Gears":                   "GEARS",
        "Blue Book & Magic Wand":  "BOOK+WAND",
        "Trident & Yellow Book":   "TRD+BOOK",
        "Skull Ring":              "SKULL RING",
        "Tablets":                 "TABLETS",
        "Scroll":                  "SCROLL",
        "Tusk Set":                "TUSK SET",
        "Storm Pouch":             "STRM POUCH",
        "Chemicals":               "CHEMICALS",
        "Glass Eyes":              "GLASS EYES",
        "Golden Eyes":             "GOLDEN EYE",
        "Sun Medallion":           "MEDALLION",
        "Key Cards":               "KEY CARDS",
        # Uncombined (one component per AP item)
        "Yellow Music Box":  "YEL M. BOX",
        "Blue Music Box":    "BLU M. BOX",
        "Green Music Box":   "GRN M. BOX",
        "Red Music Box":     "RED M. BOX",
        "Gold Music Box":    "GLD M. BOX",
        "Progressive Flippers": "FLIPPERS",
        "Progressive Grab":  "GRAB",
        "Progressive Overalls": "OVERALLS",
        "High Jump Boots":   "BOOTS",
        "Spiked Helmet":     "HELMET",
        "Magical Flame":     "FLAME",
        "Warp Compact":      "COMPACT",
        "Treasure Map":      "MAP",
        "Yellow Book":       "Y. BOOK",
        "Blue Tablet":       "B. TABLET",
        "Green Tablet":      "G. TABLET",
        "Ornamental Fan":    "FAN",
        "Skull Ring Blue":   "BLU SKLRNG",
        "Skull Ring Red":    "RED SKLRNG",
        "Top Half of Scroll":    "TOP SCROLL",
        "Bottom Half of Scroll": "BOT SCROLL",
        "Green Flower":      "FLOWER",
        "Blue Chemical":     "BLU CHEMCL",
        "Red Chemical":      "RED CHEMCL",
        "Sapling of Growth": "SAPLING",
        "Night Vision Scope": "NIGHTSCOPE",
        "Electric Fan Propeller": "PROPELLER",
        "Explosive Plunger Box": "PLUNGER",
        "Castle Brick":      "BRICK",
        "Warp Removal Apparatus": "W. REMOVAL",
        "Key Card Red":      "RED KEYCRD",
        "Key Card Blue":     "BLU KEYCRD",
        "Mystery Handle":    "HANDLE",
        "Demon's Blood":     "DMON BLOOD",
        "Fighter Mannequin": "MANNEQUIN",
        "Truck Wheel":       "WHEEL",
        "Foot of Stone":     "STONE FOOT",
        "Golden Right Eye":  "GLD R EYE",
        "Golden Left Eye":   "GLD L EYE",
        "Right Glass Eye":   "GLS R EYE",
        "Left Glass Eye":    "GLS L EYE",
        "Sun Medallion Top":    "MEDAL TOP",
        "Sun Medallion Bottom": "MEDAL BOT",
        "Eye of the Storm":  "STORM EYE",
        "Magic Seeds":       "MAGIC SEED",
        "Full Moon Gong":    "GONG",
        "Day or Night Spell": "DAY SPELL",
        "Earthen Figure":    "FIGURE",
        "Magnifying Glass":  "MAGNIFIER",
        "Fire Drencher":     "DRENCHER",
        "Red Crayon":        "RED CRAYON",
        "Brown Crayon":      "BRN CRAYON",
        "Yellow Crayon":     "YEL CRAYON",
        "Green Crayon":      "GRN CRAYON",
        "Cyan Crayon":       "CYN CRAYON",
        "Blue Crayon":       "BLU CRAYON",
        "Pink Crayon":       "PNK CRAYON",
        # Coin bundles (repurposed crest slots)
        "1 Coin":    "1 COIN",
        "10 Coins":  "10 COINS",
        "25 Coins":  "25 COINS",
        "50 Coins":  "50 COINS",
        # Transformation-unlock items — drop the " Form" suffix so the
        # short label doesn't truncate to "X FOR". Progressive Vampire
        # keeps its own short.
        "Zombie Form":         "ZOMBIE",
        "Fire Form":           "FIRE",
        "Invisible Form":      "INVISIBLE",
        "Fat Form":            "FAT",
        "Snowman Form":        "SNOWMAN",
        "Bouncy Form":         "BOUNCY",
        "Yarn Form":           "YARN",
        "Ice Skatin' Form":    "ICE SKATE",
        "Flat Form":           "FLAT",
        "Puffy Form":          "PUFFY",
        "Roll Form":           "ROLL",
        "Progressive Vampire": "VAMPIRE",
    }

    # Map owlevel index (1-25) → 2-char abbreviation for shop labels
    # (level_id + 1..6/7 within its map side, matches the LevelAbbrevs
    # table used by the in-level KEYRING message).
    _OW_ABBREV = (
        ["N1", "N2", "N3", "N4", "N5", "N6"] +
        ["W1", "W2", "W3", "W4", "W5", "W6"] +
        ["S1", "S2", "S3", "S4", "S5", "S6"] +
        ["E1", "E2", "E3", "E4", "E5", "E6", "E7"]
    )
    # Full color names for key shop labels (e.g. "N1 GREY", "E7 GREEN").
    # Longest label "E7 GREEN" is 8 chars — fits in the 10-char shop UI.
    _COLOR_ABBREV = ["GREY", "RED", "GREEN", "BLUE"]  # color_index 0..3

    from .items import TRAP_SHOP_DISGUISE_POOL, TRAP_ITEMS

    def _pick_trap_disguise():
        """Roll one (label, sprite_tid) tuple from the shared pool for a
        trap in a shop slot. Deterministic per seed via world.random."""
        if not TRAP_SHOP_DISGUISE_POOL:
            return None
        return world.random.choice(TRAP_SHOP_DISGUISE_POOL)

    def _shop_label_for(item) -> str:
        """Return the ≤10-char label to display in the shop for `item`
        (from the same player). Falls back to the item name uppercased +
        truncated when we don't have a canonical short form.

        NOTE: for TRAPS the label is handled inline in the shop-slot
        builder below (paired with sprite_tid from the same roll), NOT
        here — this function is called for non-trap same-player items."""
        # Level keys aren't in ITEM_TABLE — format as "N1 GREY" (dropped
        # the trailing " KEY" so the color name can be spelled out).
        key_data = KEY_ITEM_TABLE.get(item.name)
        if key_data is not None:
            ow = _OW_ABBREV[key_data.owlevel - 1]
            col = _COLOR_ABBREV[key_data.color_index]
            return f"{ow} {col}"
        # Keyrings — format as "N1 KEYRING" (level abbrev + KEYRING).
        # Full item name is "{level_name} Keyring" which would truncate
        # to garbage. 10 chars exact fits the shop slot.
        keyring_data = KEYRING_ITEM_TABLE.get(item.name)
        if keyring_data is not None:
            ow = _OW_ABBREV[keyring_data.owlevel - 1]
            return f"{ow} KEYRING"
        short = _SHOP_SHORT.get(item.name)
        if short is not None:
            return short
        # Anything else: uppercase + truncate. Better than a blank slot.
        return item.name.upper()[:10]

    def _center_pad(label: str) -> bytes:
        """Encode label to msg-font, then centre-pad to 20 bytes with
        msg-font spaces. Matches how TreasureMsgNames entries are laid
        out so the ROM's draw code can share code paths."""
        label = label[:20]
        enc = _encode_msgfont(label)
        pad = 20 - len(enc)
        lead = pad // 2
        trail = pad - lead
        return b'\x24' * lead + enc + b'\x24' * trail

    from .items import (
        KEY_ITEM_TABLE, KEYRING_ITEM_TABLE,
        TRANSFORM_UNLOCK_ITEMS, TRANSFORM_UNLOCK_TREASURE_ID,
        KEYRING_TREASURE_ID,
    )
    shop_slot_items = bytearray([0x65] * NUM_SHOP_SLOTS)
    shop_slot_names = bytearray(b'\x24' * (NUM_SHOP_SLOTS * 20))
    shop_long_names = bytearray(b'\x24' * (NUM_SHOP_SLOTS * SHOP_LONG_NAME_SIZE))

    def set_long_name(slot: int, text: str) -> None:
        at = slot * SHOP_LONG_NAME_SIZE
        shop_long_names[at:at + SHOP_LONG_NAME_SIZE] = _long_name(text)
    shop_slot_key_colors = bytearray([0xFF] * NUM_SHOP_SLOTS)  # FF = not a key
    if shopsanity_on:
        for loc_name, loc_data in SHOP_LOCATION_TABLE.items():
            try:
                location = world.multiworld.get_location(loc_name, world.player)
            except KeyError:
                continue
            item = location.item
            if item is None:
                continue
            slot = loc_data.slot_index
            if item.player != world.player:
                cls = item.classification
                if cls in (ItemClassification.progression,
                           ItemClassification.progression_skip_balancing):
                    shop_slot_items[slot] = 0x4E  # Red Gem
                elif cls == ItemClassification.useful:
                    shop_slot_items[slot] = 0x50  # Blue Gem
                else:
                    shop_slot_items[slot] = 0x4F  # Green Gem
                shop_slot_names[slot*20:slot*20+20] = _center_pad("AP ITEM")
                set_long_name(slot, f"{item.name} for {world.multiworld.get_player_name(item.player)}")
                continue
            # Traps get a disguised sprite + matching label rolled from
            # the shared pool so the shop doesn't visibly telegraph a
            # trap slot. AP metadata stays honest — see items.py's
            # TRAP_SHOP_DISGUISE_POOL comment.
            if item.name in TRAP_ITEMS:
                disguise = _pick_trap_disguise()
                if disguise is not None:
                    label, sprite_tid = disguise
                    shop_slot_items[slot] = sprite_tid if 0 < sprite_tid < 0x65 else 0x65
                    shop_slot_names[slot*20:slot*20+20] = _center_pad(label[:10])
                    set_long_name(slot, label)    # the disguise's name, not the trap's
                    continue
                # Empty pool → fall through to the normal (revealing) path.
            # Same-player item — pick tile ID + short label.
            # Transform-unlock items (forms) have tier_ids of (bank,bit)
            # for wTransformUnlocks — not treasure IDs — so map them
            # explicitly to the corresponding TREASURE_*_FORM sprite
            # ($67-$72). Without this they'd fall through to the
            # 0x65 DUMMY key portrait.
            if item.name in TRANSFORM_UNLOCK_ITEMS:
                shop_slot_items[slot] = TRANSFORM_UNLOCK_TREASURE_ID.get(item.name, 0x65)
            elif item.name in KEYRING_ITEM_TABLE:
                # Keyrings aren't in ITEM_TABLE; use the keyring sprite.
                shop_slot_items[slot] = KEYRING_TREASURE_ID
            elif item.code is not None and (7_770_600 <= item.code < 7_770_736       # a door key (ROOM_KEY_BASE_ITEM_ID + door index)
                                            or 7_770_900 <= item.code < 7_770_925):  # a Compass (COMPASS_BASE_ITEM_ID + level)
                # Door keys keep the gem in the shop: the shop slot's id is
                # also what a purchase grants, and the door key icon ($74)
                # is display-only.
                shop_slot_items[slot] = 0x4E
            else:
                item_data = ITEM_TABLE.get(item.name)
                if item_data is not None:
                    tid = item_data.tier_ids[0]
                    # Allow real treasure IDs 1-$64 plus keyring/form
                    # range $66-$72 through untouched; clamp everything
                    # else (trap constants, transform (bank,bit), etc.)
                    # to $65 DUMMY.
                    if 0 < tid < 0x65 or 0x66 <= tid <= 0x72:
                        shop_slot_items[slot] = tid
                    else:
                        shop_slot_items[slot] = 0x65
                else:
                    # Not in ITEM_TABLE — likely a level key. $65 = DUMMY
                    # renders the key portrait art. Tag the slot's colour
                    # so ConvertShopSlotIdsToOBPals renders the sprite in
                    # the actual key hue rather than falling back to grey.
                    shop_slot_items[slot] = 0x65
                    key_data = KEY_ITEM_TABLE.get(item.name)
                    if key_data is not None:
                        shop_slot_key_colors[slot] = key_data.color_index
            shop_slot_names[slot*20:slot*20+20] = _center_pad(_shop_label_for(item))
            set_long_name(slot, item.name)
    patch.write_token(APTokenTypes.WRITE, SHOP_SLOT_ITEMS_OFFSET,
                      bytes(shop_slot_items))
    patch.write_token(APTokenTypes.WRITE, SHOP_SLOT_NAMES_OFFSET,
                      bytes(shop_slot_names))
    patch.write_token(APTokenTypes.WRITE, SHOP_LONG_NAMES_OFFSET,
                      bytes(shop_long_names))
    patch.write_token(APTokenTypes.WRITE, SHOP_SLOT_KEY_COLORS_OFFSET,
                      bytes(shop_slot_key_colors))

    # What each slot hands over when it is bought with no client attached
    # (GrantShopItem). Not the same as shop_slot_items above, which is the
    # slot's picture: a trap shows a disguise, a door key a gem, a level
    # key the key portrait. Foreign items stay $FF (the client delivers).
    shop_grant_items = bytearray([0xFF] * NUM_SHOP_SLOTS)
    shop_keyring_targets = bytearray([0xFF] * NUM_SHOP_SLOTS)
    trap_shop_table = bytearray(NUM_SHOP_SLOTS)
    if shopsanity_on:
        from .items import SIDE_TABLE_CODES
        for loc_name, loc_data in SHOP_LOCATION_TABLE.items():
            try:
                location = world.multiworld.get_location(loc_name, world.player)
            except KeyError:
                continue
            item = location.item
            if item is None or item.player != world.player:
                continue
            slot = loc_data.slot_index
            side_code = SIDE_TABLE_CODES.get(item.code, 0)
            if side_code:                              # a trap or a door key
                trap_shop_table[slot] = side_code
            elif item.name in KEYRING_ITEM_TABLE:
                shop_grant_items[slot] = KEYRING_TREASURE_ID
                shop_keyring_targets[slot] = KEYRING_ITEM_TABLE[item.name].owlevel
            else:
                shop_grant_items[slot] = world._side_item_display(item)[0]
    patch.write_token(APTokenTypes.WRITE, SHOP_GRANT_ITEMS_OFFSET, bytes(shop_grant_items))
    patch.write_token(APTokenTypes.WRITE, SHOP_KEYRING_TARGETS_OFFSET, bytes(shop_keyring_targets))
    patch.write_token(APTokenTypes.WRITE, TRAP_SHOP_TABLE_OFFSET, bytes(trap_shop_table))

    # Rudy (Hidden Figure) hit points — patch the immediate byte in
    # HiddenFigureFunc's initializer so a player-chosen 1-10 controls
    # how many hits Wario needs to land. ROM layout unchanged.
    rudy_hit_points = int(world.options.rudy_hit_points)
    patch.write_token(APTokenTypes.WRITE, RUDY_HIT_POINTS_OFFSET,
                      bytes([rudy_hit_points]))

    # `start_with` is a 4-value choice (nothing / axe / magnifying_glass / both);
    # split into the two ROM bytes the engine reads.
    from .options import StartWith as _SW
    sw = int(world.options.start_with)
    patch.write_token(APTokenTypes.WRITE, START_WITH_AXE_OFFSET,
                      bytes([1 if sw in (_SW.option_axe, _SW.option_both) else 0]))
    patch.write_token(APTokenTypes.WRITE, START_WITH_MAG_GLASS_OFFSET,
                      bytes([1 if sw in (_SW.option_magnifying_glass, _SW.option_both) else 0]))

    golf_price = int(world.options.golf_price)
    patch.write_token(APTokenTypes.WRITE, GOLF_PRICE_OPT_OFFSET,
                      bytes([golf_price]))

    golf_building = int(world.options.golf_building)
    patch.write_token(APTokenTypes.WRITE, GOLF_BUILDING_OPT_OFFSET,
                      bytes([golf_building]))

    i_hate_golf = int(world.options.i_hate_golf)
    patch.write_token(APTokenTypes.WRITE, I_HATE_GOLF_OFFSET,
                      bytes([i_hate_golf]))

    non_stop_chests = int(world.options.non_stop_chests)
    patch.write_token(APTokenTypes.WRITE, NON_STOP_CHESTS_OFFSET,
                      bytes([non_stop_chests]))

    # The ROM only asks "on or off" (TransformsRequireItems); the QoL forms
    # choice (2) differs in the item pool, not in the ROM.
    transformation_shuffle = 1 if int(world.options.transformation_shuffle) else 0
    patch.write_token(APTokenTypes.WRITE, TRANSFORMS_REQUIRE_ITEMS_OFFSET,
                      bytes([transformation_shuffle]))

    # DeathMode drives the ROM-side intercepts (Jamano grab / golf bogey).
    # The DeathLink Toggle is purely client-side; this byte controls what
    # the ROM treats as a local death.
    death_mode = int(world.options.death_mode)
    patch.write_token(APTokenTypes.WRITE, DEATH_MODE_OPT_OFFSET,
                      bytes([death_mode]))

    # Big Coinsanity flag — gates MusicalCoinFunc's portrait/suppression
    # logic. Off (0) = vanilla coin sprite, no AP item dispatch.
    bigcoinsanity = int(world.options.bigcoinsanity)
    patch.write_token(APTokenTypes.WRITE, BIG_COINSANITY_OPT_OFFSET,
                      bytes([bigcoinsanity]))

    # Golf Building par-hint frequency (0=per_hole, 1=per_course).
    # Controls when the ROM sets wParHintRequest in GolfHoleState_Cleared.
    # The hint MODE (nothing / music_boxes / progressive / anything) is
    # client-side only, dispatched from the GolfParHints option.
    # Both category and frequency come from the single combined GolfParHints
    # choice — this pulls the frequency half via golf_par_hints_split.
    from .options import golf_par_hints_split
    _, golf_par_hint_freq = golf_par_hints_split(int(world.options.golf_par_hints))
    patch.write_token(APTokenTypes.WRITE, GOLF_PAR_HINT_FREQ_OFFSET,
                      bytes([golf_par_hint_freq]))

    # --- combined item companion table ---
    from .options import CombinedItems as _CI
    ci_mode = int(world.options.combined_items)
    combine_overworld = ci_mode in (_CI.option_overworld, _CI.option_both)
    combine_in_level  = ci_mode in (_CI.option_in_level,  _CI.option_both)

    if combine_overworld or combine_in_level:
        companion_table = bytearray(101)
        if combine_overworld:
            for trigger, companion in _COMPANION_PAIRS_OVERWORLD.items():
                companion_table[trigger] = companion
        if combine_in_level:
            for trigger, companion in _COMPANION_PAIRS_IN_LEVEL.items():
                companion_table[trigger] = companion
        patch.write_token(APTokenTypes.WRITE, COMBINED_COMPANION_TABLE_OFFSET,
                          bytes(companion_table))

    # --- combined item palette overrides ---
    if combine_overworld:
        for tid, pal in _COMBINED_PAL_OVERRIDES:
            patch.write_token(APTokenTypes.WRITE, TREASURE_OB_PALS_OFFSET + tid, bytes([pal]))

    # --- music shuffle ---
    music_shuffle = int(world.options.music_shuffle)
    if music_shuffle == 1:  # split: day with day, night with night
        days   = [d for d, _ in _LEVEL_MUSIC]
        nights = [n for _, n in _LEVEL_MUSIC]
        world.random.shuffle(days)
        world.random.shuffle(nights)
        patch.write_token(APTokenTypes.WRITE, LEVEL_MUSIC_OFFSET,
                          _build_level_music_table(zip(days, nights)))
    elif music_shuffle == 2:  # full: all 50 track slots shuffled freely
        pool = [d for d, _ in _LEVEL_MUSIC] + [n for _, n in _LEVEL_MUSIC]
        world.random.shuffle(pool)
        patch.write_token(APTokenTypes.WRITE, LEVEL_MUSIC_OFFSET,
                          _build_level_music_table(zip(pool[:25], pool[25:])))

    # --- disable palette cycling when any palette shuffle or reduce flashing is active ---
    if (world.options.reduce_flashing or
            world.options.enemy_palette_shuffle or
            world.options.level_bg_palette_shuffle or
            world.options.wario_palette_shuffle):
        # NOTE: overworld_bg_palette_shuffle intentionally NOT here. The
        # DisablePalCycleOpt flag gates the in-level palette tick. Including
        # it for the overworld shuffle was causing a freeze on day/night
        # transitions even though the cycle code only affects level rooms —
        # likely an indirect interaction. Re-enable only with a repro.
        patch.write_token(APTokenTypes.WRITE, DISABLE_PAL_CYCLE_OFFSET, bytes([1]))

    # --- palette shuffle: deferred to patch time ---
    # Per-palette seeds are rolled here (consumes world.random deterministically),
    # then bundled into palette_params.json. apply_palette_shuffle reads vanilla
    # palette bytes from the snapshot at patch time and runs the recolors with
    # these seeds. Vanilla palette bytes are NOT stored in the apworld.
    import json as _json
    from .palette_offsets import (ENEMY_PALETTES, LEVEL_BG_PALETTES,
                                    OVERWORLD_BG_PALETTES)

    palette_params: dict = {"enemy": [], "level_bg": [], "overworld_bg": []}

    if world.options.enemy_palette_shuffle:
        for offset, length, _group in ENEMY_PALETTES:
            palette_params["enemy"].append({
                "offset": offset,
                "length": length,
                "seed":   world.random.getrandbits(32),
            })

    if world.options.level_bg_palette_shuffle:
        # Same shared-hue trick as the overworld: rotate every level BG
        # palette by ONE seed-rolled hue so adjacent palette regions within
        # a level/room don't get independently rotated and produce jagged
        # color edges. Trade-off: all levels become tinted the same family,
        # but within each level everything stays coherent.
        # Clamp away from 0/1 — hue wraps, so values near either end produce
        # near-vanilla rotations. [0.1, 0.9] guarantees a visible shift.
        # Saturation + value multipliers rolled once and shared: some seeds
        # skew vibrant, others muted, others darker/brighter — same variety
        # trick as the overworld shuffle.
        shared_level_hue     = world.random.uniform(0.1, 0.9)
        shared_level_sat_mul = world.random.uniform(0.55, 1.5)
        shared_level_val_mul = world.random.uniform(0.75, 1.15)
        for offset, length, _group in LEVEL_BG_PALETTES:
            palette_params["level_bg"].append({
                "offset": offset,
                "length": length,
                "group_hue": shared_level_hue,
                "group_sat_mul": shared_level_sat_mul,
                "group_val_mul": shared_level_val_mul,
            })

    # Overworld Palette Shuffle: one choice per map side (north, west, south,
    # east): vanilla, full_shuffle or a season
    from .options import overworld_palette_sides
    ow_sides = overworld_palette_sides(world.options.overworld_bg_palette_shuffle, world.random)
    ow_all_full = all(v == "full_shuffle" for v in ow_sides)
    if "full_shuffle" in ow_sides:
        # All overworld palettes share ONE hue rotation so adjacent terrain
        # types (mountain / ground / grass / etc — each in its own palette
        # entry) stay thematically related instead of rotating independently
        # and clashing at tile borders. Whole map gets uniformly tinted.
        # Saturation + value multipliers are also rolled once and shared, so
        # some seeds skew vibrant, others muted, others darker/brighter.
        shared_ow_hue     = world.random.uniform(0.1, 0.9)
        shared_ow_sat_mul = world.random.uniform(0.55, 1.5)
        shared_ow_val_mul = world.random.uniform(0.75, 1.15)
        # OVERWORLD_BG_PALETTES includes labels that the engine ALSO uses as
        # OBJ palette sources (loaded into wTempPals2). Recoloring those
        # corrupts overworld OBJ palettes (star indicator, map-side OBJ
        # tints) and softlocks the day/night transition — keep them vanilla.
        # Sourced by grepping `ld hl, Pals_84xxx` followed by wTempPals2 /
        # OBPI / rOBPI in src/engine/overworld/*.asm.
        OW_OBJ_PALETTE_OFFSETS = {0x848e0, 0x84900, 0x84980, 0x84a20}
        sorted_entries = sorted(OVERWORLD_BG_PALETTES, key=lambda e: e[0])
        for i, (offset, length, _group) in enumerate(sorted_entries):
            if offset in OW_OBJ_PALETTE_OFFSETS:
                continue
            # a map side's own palettes (six 40-palette blocks from Pals_84000:
            # the four sides, then North's and West's all-crayons versions)
            # follow that side's choice; everything else on the overworld is
            # only shuffled when all four sides are
            if 0x84000 <= offset < 0x84000 + 6 * 0x140:
                if ow_sides[[0, 1, 2, 3, 0, 1][(offset - 0x84000) // 0x140]] != "full_shuffle":
                    continue
            elif not ow_all_full:
                continue
            if i + 1 < len(sorted_entries):
                next_off = sorted_entries[i + 1][0]
                length = min(length, next_off - offset)
            palette_params["overworld_bg"].append({
                "offset": offset,
                "length": length,
                "group_hue": shared_ow_hue,
                "group_sat_mul": shared_ow_sat_mul,
                "group_val_mul": shared_ow_val_mul,
            })
        # Title screen palettes — 4 × 64-byte sets (Pals_4f82/_4fc2/_5002/
        # _5042). 4f82+5002 feed wTempPals1 (BG); 4fc2+5042 feed wTempPals2
        # (OBJ). Including all 4 gives a coherent title recolor that matches
        # the overworld's hue shift. Offsets are HACKED-ROM positions (bank
        # 1 grew ~542 bytes vs vanilla), so they're flagged source="rom" to
        # tell apply_palette_shuffle to read from the post-bsdiff rom.
        # UPDATE THESE any time bank-1 layout shifts (grep warioland3.sym
        # for Pals_4f82 / Pals_4fc2 / Pals_5002 / Pals_5042). The old
        # offsets 0x51a0/0x51e0/0x5220/0x5260 collided with
        # LevelTreasureRequirements after a section shift — writing here
        # smashed the treasure requirements table for owlevels 22-25
        # (Colossal Hole, Warped Void, East Crater, Forest of Fear),
        # forcing every high-level variant to fail its treasure check.
        TITLE_PALETTE_OFFSETS = [0x536a, 0x53aa, 0x53ea, 0x542a]
        for offset in (TITLE_PALETTE_OFFSETS if ow_all_full else ()):
            palette_params["overworld_bg"].append({
                "offset": offset,
                "length": 64,
                "group_hue": shared_ow_hue,
                "group_sat_mul": shared_ow_sat_mul,
                "group_val_mul": shared_ow_val_mul,
                "source": "rom",
            })

    # Always write the file (even if both shuffles disabled) so apply_palette_shuffle
    # can self.get_file() without erroring.
    patch.write_file("palette_params.json",
                     _json.dumps(palette_params).encode("utf-8"))

    def _hex_to_gbc_bytes(s):
        """Parse #RRGGBB / RRGGBB / #RGB / RGB into 2 bytes of GBC BGR555,
        snapping each 8-bit channel to the nearest 5-bit value. Returns None
        if the string is empty / malformed."""
        s = s.strip().lstrip('#')
        if not s:
            return None
        if len(s) == 3:
            # Short form: each char expands to two (e.g. #f80 -> #ff8800)
            s = s[0]*2 + s[1]*2 + s[2]*2
        if len(s) != 6:
            return None
        try:
            r8, g8, b8 = int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
        except ValueError:
            return None
        # Quantize 0-255 -> 0-31 with rounding to nearest.
        r5 = (r8 * 31 + 127) // 255
        g5 = (g8 * 31 + 127) // 255
        b5 = (b8 * 31 + 127) // 255
        gbc = (b5 << 10) | (g5 << 5) | r5
        return bytes([gbc & 0xFF, (gbc >> 8) & 0xFF])

    # WarioPaletteShuffle: 0 off, 1 shirt, 2 overalls, 3 both.
    # Color priority per slot (highest first):
    #   custom hex (wario_colors dict) > shuffle > vanilla (no write).
    wario_pal = int(world.options.wario_palette_shuffle)

    wc = world.options.wario_colors.value or {}
    custom_overalls = _hex_to_gbc_bytes(str(wc.get("overalls", "")))
    custom_shirt    = _hex_to_gbc_bytes(str(wc.get("shirt", "")))

    def _hsv_to_gbc_bytes(h: float, s: float, v: float) -> bytes:
        """HSV (0-1 each) -> 2 bytes GBC BGR555. Sampling in HSV space
        (hue + saturation + value rolled independently) guarantees
        every seed lands on a distinct, clearly-saturated color instead
        of clustering in mid-gray like independent-RGB rolls do."""
        r, g, b = colorsys.hsv_to_rgb(h, s, v)
        r5 = min(31, round(r * 31))
        g5 = min(31, round(g * 31))
        b5 = min(31, round(b * 31))
        gbc = (b5 << 10) | (g5 << 5) | r5
        return bytes([gbc & 0xFF, (gbc >> 8) & 0xFF])

    # Overalls slot: darker, saturated accent. Sample in HSV so every seed
    # gets a distinct hue at real saturation, not a mid-gray from
    # independent RGB rolls.
    if custom_overalls is not None:
        overalls_bytes = custom_overalls
    elif wario_pal in (2, 3):  # overalls or both shuffle
        overalls_bytes = _hsv_to_gbc_bytes(
            h=world.random.uniform(0.0, 1.0),
            s=world.random.uniform(0.55, 1.0),
            v=world.random.uniform(0.20, 0.55),
        )
    else:
        overalls_bytes = None
    if overalls_bytes is not None:
        for off in WARIO_OVERALLS_OFFSETS:
            patch.write_token(APTokenTypes.WRITE, off, overalls_bytes)

    # Shirt slot: brighter, saturated accent. Same HSV-space sampling.
    if custom_shirt is not None:
        shirt_bytes = custom_shirt
    elif wario_pal in (1, 3):  # shirt or both shuffle
        shirt_bytes = _hsv_to_gbc_bytes(
            h=world.random.uniform(0.0, 1.0),
            s=world.random.uniform(0.45, 0.95),
            v=world.random.uniform(0.65, 1.0),
        )
    else:
        shirt_bytes = None
    if shirt_bytes is not None:
        for off in WARIO_SHIRT_OFFSETS:
            patch.write_token(APTokenTypes.WRITE, off, shirt_bytes)

    # Hidden Passages Revealed — flip the ROM flag byte; the in-ROM
    # RevealHiddenBlocksInRoom routine runs at room load and overlays
    # cracked-block tile indices onto hidden block slots in
    # wRoomBlockTiles. Behavior/IDs unchanged, only the rendered tiles.
    # 0 = vanilla, 1 = reveal hidden blocks, 2 = reveal + tint always-colour-coin blocks
    patch.write_token(APTokenTypes.WRITE, HIDDEN_PASSAGES_REVEALED_OFFSET,
                      bytes([int(world.options.hidden_passages_revealed)]))

    # Overworld Palette Shuffle, seasons — write each season's colours over
    # its map side's palettes (only the colours it changes; see
    # tools/build_ow_seasons.py).
    from .ow_season_data import OW_SEASON_BLOCK_SIDE, OW_SEASON_PATCHES
    for block, side in enumerate(OW_SEASON_BLOCK_SIDE):
        for offset, data in OW_SEASON_PATCHES.get(ow_sides[side], {}).get(block, ()):
            patch.write_token(APTokenTypes.WRITE, offset, data)

    # Locked Doors off — end every door table at its first row: no door is
    # locked and no padlock, plaque or signpost is drawn.
    if not world.options.locked_doors:
        for offset in (LOCKED_DOORS_TABLE_OFFSET, DOOR_SIGNS_TABLE_OFFSET,
                       DOOR_PALETTES_TABLE_OFFSET, PADLOCK_LOADS_TABLE_OFFSET):
            patch.write_token(APTokenTypes.WRITE, offset, bytes([0xFF]))
        # ... and the pause screen skips its door-key pages
        patch.write_token(APTokenTypes.WRITE, DOOR_KEYS_PAGE_OPT_OFFSET, bytes([0x00]))

    # --- Random dialog text variants ---
    # tools/build_text_variants.py bundles all compiled RLE blobs from
    # src/text/en/*_variants/ into text_variants.py. We pick one per
    # seed and write it over the vanilla blob at its ROM offset. The
    # RLE decompressor stops on the first $00 byte, so shorter variants
    # naturally ignore trailing bytes from the vanilla slot.
    try:
        from . import text_variants as _tv
        if getattr(_tv, "RUDY_PRE_FIGHT", None):
            chosen = world.random.choice(_tv.RUDY_PRE_FIGHT)
            # ROM offset for TextEN_HiddenFigureReplenishPower (bank $2c addr $6424).
            patch.write_token(APTokenTypes.WRITE, 0x0B2424, chosen)
        if getattr(_tv, "OLD_MAN_THANK_YOU", None):
            chosen = world.random.choice(_tv.OLD_MAN_THANK_YOU)
            # ROM offset for TextEN_OldManThankYou (bank $57 addr $6225).
            patch.write_token(APTokenTypes.WRITE, 0x15E225, chosen)
    except ImportError:
        # text_variants.py hasn't been generated (run tools/build_text_variants.py
        # after `make`). Fall back to vanilla text silently.
        pass

    # Enemizer — deferred to patch-apply time so vanilla palette bytes
    # never ship in the apworld. Gen-time only rolls the seed; the
    # deferred apply_enemizer step does composition using vanilla bytes
    # read from the ROM snapshot. The file is always written so the
    # procedure step always has its input — `enabled: false` skips work.
    # bool() on an AP Toggle returns True/False based on its value; using
    # `Toggle and X` short-circuits to the Toggle object itself when the
    # value is falsy, which then explodes the JSON encoder.
    # Enemizer is a Choice: 0 off / 1 full / 2 grouped. Any non-zero
    # value enables randomization; the specific value is passed through
    # so generate_patch_writes can restrict substitution pools when
    # grouping is on.
    enemizer_mode = int(getattr(world.options, "enemizer", 0))
    enemizer_on = enemizer_mode != 0
    enemizer_params = {
        "enabled": enemizer_on,
        "mode": enemizer_mode,   # 0=off / 1=full / 2=grouped
        "seed": world.random.getrandbits(32) if enemizer_on else 0,
        "use_palette_overrides": enemizer_on and bool(world.options.enemy_palette_shuffle),
    }
    patch.write_file("enemizer_params.json",
                     _json.dumps(enemizer_params).encode("utf-8"))
    # The levels' music from other games (plan_music, made in generate_basic).
    # The patch steps (apply_wl2_music, apply_crystal_music, apply_oracle_music,
    # apply_ladx_music, apply_sml2_music, apply_wl1_music)
    # apply it for the games the player has a ROM set for.
    plan = getattr(world, "music_plan", None) or plan_music(world)
    for name in ("wl2", "crystal", "oracle", "ladx", "sml2", "wl1"):
        patch.write_file(name + "_music.json", _json.dumps(plan[name]).encode("utf-8"))
    # Wario Land 3's own songs in other places: none by the seed, the
    # Adjuster fills this in (apply_wl3_music).
    patch.write_file("wl3_music.json", _json.dumps(
        {"enabled": False, "levels": [], "slots": [], "jingle_frames": 0}).encode("utf-8"))
    # The seed's logic settings, for the offline debug tool's Logic page.
    patch.write_file("logic.json", _json.dumps(world.logic_settings()).encode("utf-8"))

    # Embed the base bsdiff4 patch and token data into self.files so
    # APProcedurePatch.write_contents() includes them in the output zip.
    here = os.path.dirname(os.path.abspath(__file__))
    bsdiff4_path = os.path.join(here, "data", "base_patch.bsdiff4")
    if os.path.exists(bsdiff4_path):
        with open(bsdiff4_path, "rb") as f:
            bsdiff4_data = f.read()
    else:
        # Loaded from inside an apworld zip — read via the zip archive
        archive = getattr(__loader__, "archive", None)
        if archive is None:
            raise FileNotFoundError("Cannot locate base_patch.bsdiff4")
        with zipfile.ZipFile(archive) as zf:
            bsdiff4_data = zf.read("wl3/data/base_patch.bsdiff4")
    patch.write_file("base_patch.bsdiff4", bsdiff4_data)
    patch.write_file("token_data.bin", patch.get_token_binary())
