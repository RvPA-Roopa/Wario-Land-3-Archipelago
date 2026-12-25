"""The overworld map half of the Adjuster (adjuster.py), without any
window.

The map has four sides (North, West, South, East). A side is drawn with
8 palettes of 4 colours, and has them five times over, for the hours the
sky passes through: day, sunset, dusk, night, dawn (40 palettes, a
"block"). North and West have a second block, used once all crayons are
found.

The player's choice for a side is (look, hue, saturation, brightness):
the look is what the side starts from: the seed's own colours ("seed"),
the game's own ("game") or a season ("spring", "summer", "fall",
"winter", the same as the Overworld Palette Shuffle option's); the other
three are a tint over that look, as level_adjust.py's (0, 1, 1 changes
nothing). One choice covers all five hours.

The choices go in the patch's palette file as "overworld_custom":
[side, look, hue, saturation, brightness] each; rom.py's
apply_palette_shuffle makes the side's blocks from them (side_blocks)
after the seed's own overworld colours are in the ROM.
"""
import json

from .ow_season_data import OW_SEASON_BLOCK_SIDE, OW_SEASON_PATCHES
from .rom import (OVERWORLD_GFX_OFFSETS, OVERWORLD_COMMON_GFX_OFFSET, OVERWORLD_MAP_OFFSETS,
                  OVERWORLD_PALETTES_OFFSET, _recolor_palette)
from .wario_adjust import _tokens, as_shown, from_gbc

PALETTE_FILE = "palette_params.json"
TOKEN_FILE = "token_data.bin"
SIDES = ["North", "West", "South", "East"]
LOOKS = [("seed", "The seed's own"), ("game", "The game's own"), ("spring", "Spring"), ("summer", "Summer"),
         ("fall", "Fall"), ("winter", "Winter")]
NO_CHOICE = ("seed", 0.0, 1.0, 1.0)
BLOCK_SIZE = 40 * 8
DAY, NIGHT = 0, 3                                   # which of a block's five sets of 8 palettes
VIEW_WIDTH, VIEW_HEIGHT = 160, 144                  # what the screen shows of a side's map
_MAP_WIDTH = 32


def block_offset(block: int) -> int:
    return OVERWORLD_PALETTES_OFFSET + block * BLOCK_SIZE


def blocks_of(side: int) -> list:
    """a side's blocks: its own, and for North and West the all-crayons one"""
    return [block for block, of in enumerate(OW_SEASON_BLOCK_SIDE) if of == side]


def side_blocks(seeded, vanilla, side: int, choice) -> dict:
    """-> {a block's place in the ROM: its 320 bytes} for a side with the
    player's choice. seeded: the ROM (or anything that slices like it)
    with the seed's own overworld colours in; vanilla: with the game's."""
    look, hue, sat, val = choice
    out = {}
    for block in blocks_of(side):
        at = block_offset(block)
        if look == "seed":
            data = bytearray(seeded[at:at + BLOCK_SIZE])
        else:
            data = bytearray(vanilla[at:at + BLOCK_SIZE])
            for offset, colours in OW_SEASON_PATCHES.get(look, {}).get(block, ()):
                data[offset - at:offset - at + len(colours)] = colours
        if (hue, sat, val) != NO_CHOICE[1:]:
            data = _recolor_palette(bytes(data), None, fixed_hue_rotate=hue, sat_mul=sat, val_mul=val)
        out[at] = bytes(data)
    return out


def seeded_palettes(files: dict, rom: bytes) -> bytes:
    """The overworld's six blocks as the seed makes them (rom: the
    patch's ROM without the seed's data, whose overworld palettes are the
    game's): the seasons are in the patch's tokens, the full shuffle in
    its palette file."""
    start, end = block_offset(0), block_offset(len(OW_SEASON_BLOCK_SIDE))
    data = bytearray(rom[start:end])
    for kind, offset, body in _tokens(files[TOKEN_FILE]):
        if kind == 0 and start <= offset and offset + len(body) <= end:
            data[offset - start:offset - start + len(body)] = body
    params = json.loads(files[PALETTE_FILE].decode("utf-8"))
    for entry in params.get("overworld_bg", []):
        offset, length = entry["offset"], entry["length"]
        if entry.get("source") == "rom" or not (start <= offset and offset + length <= end):
            continue
        data[offset - start:offset - start + length] = _recolor_palette(
            bytes(rom[offset:offset + length]), None, fixed_hue_rotate=entry["group_hue"],
            sat_mul=entry.get("group_sat_mul", 1.0), val_mul=entry.get("group_val_mul", 1.0))
    return bytes(data)


class Seeded:
    """seeded_palettes' bytes, sliced by their place in the ROM"""

    def __init__(self, data: bytes):
        self.data = data

    def __getitem__(self, piece):
        return self.data[piece.start - OVERWORLD_PALETTES_OFFSET:piece.stop - OVERWORLD_PALETTES_OFFSET]


def random_choice(look: str, rng) -> tuple:
    """a tint over the look, as the Overworld Palette Shuffle option rolls it"""
    return (look, round(rng.uniform(0.1, 0.9), 3), round(rng.uniform(0.55, 1.5), 3), round(rng.uniform(0.75, 1.15), 3))


def read_custom(files: dict) -> dict:
    """-> {side: choice} as the patch has them"""
    params = json.loads(files[PALETTE_FILE].decode("utf-8"))
    return {row[0]: (row[1], row[2], row[3], row[4]) for row in params.get("overworld_custom", [])}


def write_custom(custom: dict, files: dict) -> dict:
    """-> {the palette file: its bytes with these choices}; the rest of
    the file is kept. custom: {side: choice}."""
    params = json.loads(files[PALETTE_FILE].decode("utf-8"))
    rows = [[side, custom[side][0]] + [float(v) for v in custom[side][1:]] for side in sorted(custom)]
    params["overworld_custom"] = rows
    if not rows:
        del params["overworld_custom"]
    return {PALETTE_FILE: json.dumps(params).encode("utf-8")}


# ------------------------------------------------------------ the picture

_cache: dict = {}


def _unpack(rom, at: int, most: int) -> bytes:
    """WL3's run lengths, ended by a zero"""
    out = bytearray()
    while len(out) < most:
        cmd = rom[at]
        at += 1
        if not cmd:
            break
        count = cmd & 0x7F
        if cmd & 0x80:
            out += rom[at:at + count]
            at += count
        else:
            out += bytes([rom[at]]) * count
            at += 1
    return bytes(out)


def _tiles(data: bytes) -> list:
    """tile data -> a tile's 64 colour numbers (0-3), row by row"""
    out = []
    for at in range(0, len(data) - 15, 16):
        tile = bytearray(64)
        for line in range(8):
            lo, hi = data[at + 2 * line], data[at + 2 * line + 1]
            for col in range(8):
                bit = 7 - col
                tile[line * 8 + col] = ((lo >> bit) & 1) | (((hi >> bit) & 1) << 1)
        out.append(tile)
    return out


def view(rom: bytes, side: int) -> list:
    """A side's map -> VIEW_HEIGHT rows of VIEW_WIDTH numbers 0-31: the
    palette (0-7) * 4 + the colour (colours() says which colour each is)."""
    key = (id(rom), side)
    if key in _cache:
        return _cache[key]
    own = _tiles(_unpack(rom, OVERWORLD_GFX_OFFSETS[side], 0x1800) + bytes(0x1800))
    common = _tiles(_unpack(rom, OVERWORLD_COMMON_GFX_OFFSET, 0x1800) + bytes(0x1800))
    tile_ids = _unpack(rom, OVERWORLD_MAP_OFFSETS[side][0], 0x400) + bytes(0x400)
    attributes = _unpack(rom, OVERWORLD_MAP_OFFSETS[side][1], 0x400) + bytes(0x400)
    rows = [bytearray(VIEW_WIDTH) for _ in range(VIEW_HEIGHT)]
    for ty in range(VIEW_HEIGHT // 8):
        for tx in range(VIEW_WIDTH // 8):
            tile_id, attr = tile_ids[ty * _MAP_WIDTH + tx], attributes[ty * _MAP_WIDTH + tx]
            # the background's tiles are numbered from the middle of a sheet
            tile = (common if attr & 8 else own)[tile_id if tile_id >= 0x80 else tile_id + 0x100]
            shade = (attr & 7) * 4
            for line in range(8):
                src = (7 - line if attr & 0x40 else line) * 8
                row = tile[src:src + 8]
                if attr & 0x20:
                    row = row[::-1]
                rows[ty * 8 + line][tx * 8:tx * 8 + 8] = bytes(value + shade for value in row)
    if len(_cache) > 16:
        _cache.clear()
    _cache[key] = rows
    return rows


def colours(block: bytes, hour: int) -> list:
    """one of a block's five sets of 8 palettes (DAY, NIGHT) -> its 32
    colours as a screen shows them"""
    data = block[hour * 64:hour * 64 + 64]
    return [as_shown(from_gbc(data[i:i + 2])) for i in range(0, 64, 2)]
