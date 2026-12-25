"""The Wario colour half of the Adjuster (adjuster.py), without any window.

Wario is drawn with three colours: a light one (his hat, shirt, gloves
and the whites of his eyes: the option calls it "shirt"), his skin, and
a dark one (his overalls and his outline: "overalls"). The seed's choice
of the light and the dark one is in the patch's token file as two bytes
written over each place the game keeps that colour (rom.py,
WARIO_SHIRT_OFFSETS / WARIO_OVERALLS_OFFSETS). This reads them, writes
them back, and gives the picture of Wario the window shows: his standing
sprite, read from the player's own ROM.

A colour is (red, green, blue), each 0-255, or None for the game's own.
"""
import colorsys
import struct

from .rom import WARIO_OVERALLS_OFFSETS, WARIO_SHIRT_OFFSETS

PARTS = {"shirt": WARIO_SHIRT_OFFSETS, "overalls": WARIO_OVERALLS_OFFSETS}
# A few places are in both lists. The generator writes the overalls first and
# the shirt after, so the shirt's colour is the one those places end up with.
_WRITE_ORDER = ("overalls", "shirt")
PART_NAMES = {"shirt": "Hat, shirt and gloves", "overalls": "Overalls and outline"}
TOKEN_FILE = "token_data.bin"

# in the player's Wario Land 3 ROM
_IDLE_GFX = 0x10000              # WarioIdleGfx, 04:4000: the tiles
_IDLE_OAM = 0x14000              # OAM_14000, 05:4000: the frames made of them
_DEFAULT_PAL = 0x0C800           # WarioDefaultPal, 03:4800: two palettes of four colours
WIDTH, HEIGHT = 24, 32


# ---------------------------------------------------------------- colours

def to_gbc(colour) -> bytes:
    """-> the two bytes the game keeps the colour as (5 bits a channel)"""
    r, g, b = [(c * 31 + 127) // 255 for c in colour]
    value = (b << 10) | (g << 5) | r
    return bytes([value & 0xFF, value >> 8])


def from_gbc(data: bytes) -> tuple:
    value = data[0] | (data[1] << 8)
    return tuple(((value >> shift) & 31) * 255 // 31 for shift in (0, 5, 10))


def as_shown(colour) -> tuple:
    """the colour as the game can show it (the nearest of its 32768)"""
    return from_gbc(to_gbc(colour))


def hex_text(colour) -> str:
    return "#%02x%02x%02x" % tuple(colour)


def random_colour(part: str, rng) -> tuple:
    """a colour as the Wario Palette Shuffle option would pick it"""
    if part == "shirt":
        hsv = rng.uniform(0.0, 1.0), rng.uniform(0.45, 0.95), rng.uniform(0.65, 1.0)
    else:
        hsv = rng.uniform(0.0, 1.0), rng.uniform(0.55, 1.0), rng.uniform(0.20, 0.55)
    return as_shown([int(round(c * 255)) for c in colorsys.hsv_to_rgb(*hsv)])


# ------------------------------------------------------------- the tokens

def _tokens(data: bytes) -> list:
    """the token file -> [(type, offset, the token's bytes)]"""
    count = struct.unpack_from("<I", data, 0)[0]
    at, out = 4, []
    for _ in range(count):
        kind, offset, size = struct.unpack_from("<BII", data, at)
        at += 9
        out.append((kind, offset, data[at:at + size]))
        at += size
    if at != len(data):
        raise ValueError("the patch's token file is not in the form expected")
    return out


def _pack(tokens: list) -> bytes:
    out = bytearray(struct.pack("<I", len(tokens)))
    for kind, offset, body in tokens:
        out += struct.pack("<BII", kind, offset, len(body)) + body
    return bytes(out)


def read_colours(files: dict) -> dict:
    """-> {"shirt": colour or None, "overalls": colour or None}: what the
    patch gives Wario; None where it leaves the game's own colour."""
    out = {part: None for part in PARTS}
    first = {offsets[0]: part for part, offsets in PARTS.items()}
    for kind, offset, body in _tokens(files[TOKEN_FILE]):
        if kind == 0 and offset in first and len(body) == 2:
            out[first[offset]] = from_gbc(body)
    return out


def write_colours(colours: dict, files: dict) -> dict:
    """-> {the token file: its bytes with these colours for Wario}; every
    other token is kept as it is, in its place."""
    mine = {offset for offsets in PARTS.values() for offset in offsets}
    tokens = [t for t in _tokens(files[TOKEN_FILE])
              if not (t[0] == 0 and t[1] in mine and len(t[2]) == 2)]
    for part in _WRITE_ORDER:
        if colours.get(part) is not None:
            body = to_gbc(colours[part])
            tokens += [(0, offset, body) for offset in PARTS[part]]
    return {TOKEN_FILE: _pack(tokens)}


# ------------------------------------------------------------ the picture

def wario_rom() -> bytes:
    """the player's Wario Land 3 ROM (host.yaml)"""
    from .rom import WL3ProcedurePatch
    return WL3ProcedurePatch.get_source_data()


def picture(rom: bytes, colours: dict) -> list:
    """Wario standing, with these colours -> HEIGHT rows of WIDTH colours,
    None where nothing is drawn. Read from the ROM: the first frame of
    his standing animation and the tiles it is made of."""
    palette = [from_gbc(rom[_DEFAULT_PAL + 2 * i:_DEFAULT_PAL + 2 * i + 2]) for i in range(8)]
    # the game's colour positions inside WarioDefaultPal that the two parts are written over
    for part in _WRITE_ORDER:
        if colours.get(part) is None:
            continue
        for offset in PARTS[part]:
            if _DEFAULT_PAL <= offset < _DEFAULT_PAL + 16:
                palette[(offset - _DEFAULT_PAL) // 2] = as_shown(colours[part])
    rows = [[None] * WIDTH for _ in range(HEIGHT)]
    at = _IDLE_OAM + (rom[_IDLE_OAM] | (rom[_IDLE_OAM + 1] << 8)) - 0x4000
    sprites = []
    while rom[at] != 0x80 and len(sprites) < 40:
        sprites.append(rom[at:at + 4])
        at += 4
    signed = lambda v: v - 256 if v > 127 else v
    left = min(signed(s[1]) for s in sprites)
    top = min(signed(s[0]) for s in sprites)
    for y, x, tile, attr in reversed(sprites):          # the first sprite is drawn on top
        y, x = signed(y) - top, signed(x) - left
        colours4 = palette[4:] if attr & 1 else palette[:4]
        tile &= 0xFE                                     # sprites are two tiles tall
        for line in range(16):
            src = _IDLE_GFX + tile * 16 + (15 - line if attr & 0x40 else line) * 2
            lo, hi = rom[src], rom[src + 1]
            for col in range(8):
                bit = col if attr & 0x20 else 7 - col
                value = ((lo >> bit) & 1) | (((hi >> bit) & 1) << 1)
                if value and 0 <= y + line < HEIGHT and 0 <= x + col < WIDTH:
                    rows[y + line][x + col] = colours4[value]
    return rows
