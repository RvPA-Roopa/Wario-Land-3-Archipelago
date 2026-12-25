"""The level colour half of the Adjuster (adjuster.py), without any window.

A room's background is drawn with 8 palettes of 4 colours, kept together
as one of the game's 146 "room palettes" (64 bytes). A level has a few of
them: its rooms', by day and by night, and the ones a room's colours
cycle through.

A level's colours are changed as a whole, by a tint: every colour of
every room palette of the level is turned around the colour wheel by the
same amount, and made more or less vivid and bright (what the Level
Palette Shuffle option does to all levels alike). A tint is
(hue, saturation, brightness): hue 0-1 of a full turn, the other two
multipliers; (0, 1, 1) changes nothing. A level has a tint by day and
one at night, known by (level index, is it night).

The player's tints go in the patch's palette file as "level_custom":
[level, night (0 or 1), hue, saturation, brightness, [the room palettes'
places]] each; rom.py's apply_palette_shuffle recolours those palettes
from the game's own, in place of what the seed's shuffle made of them.

A room palette the level has both by day and at night (rooms that look
the same at any hour) goes with the day. Five room palettes are used by
two levels (a few rooms of The Grasslands have Out of the Woods'
colours, ...). Such a palette takes the tint of the first of its levels
that has one for it.

The pictures are rooms of the patch's ROM, drawn as the game builds them
(src/home/load_room.asm).
"""
import json

from .rom import (ANIMATED_TILES_GFX_OFFSET, ANIMATED_TILES_GROUPS_OFFSET, BLOCKSET_TILES_0_OFFSET,
                  LEVEL_HEADERS_OFFSET, LEVEL_PALETTES_OFFSET, LEVEL_ROOMS_OFFSET, LEVELS_COMMON_GFX_OFFSET,
                  MAIN_TILES_0_OFFSET, MAIN_TILES_POINTERS_OFFSET, ROOM_BLOCK_ATTRIBUTES_OFFSET,
                  ROOM_BLOCK_TILES_OFFSET, ROOM_GFX_OFFSET, ROOM_PAL_CYCLES_OFFSET, ROOM_PALS_OFFSET,
                  SPECIAL_TILES_0_OFFSET, SPECIAL_TILES_POINTERS_OFFSET, _recolor_palette)
from .wario_adjust import as_shown, from_gbc

PALETTE_FILE = "palette_params.json"
NO_TINT = (0.0, 1.0, 1.0)
# what the sliders reach; Randomize rolls as the Level Palette Shuffle option does
SATURATION = (0.3, 1.7)
BRIGHTNESS = (0.6, 1.3)
VIEW_WIDTH, VIEW_HEIGHT = 256, 144                 # the picture: a piece of a room, as tall as the game's screen
LEVEL_WIDTH = 160                                  # blocks across a level's map
CELL = 16                                          # a room is made of cells of 16 x 16 blocks
_PALETTE_SIZE = 64
_TABLES = LEVEL_ROOMS_OFFSET // 0x4000 * 0x4000 - 0x4000   # a bank address of the room tables' bank + this
_THE_TEMPLE = 0xC8                                 # its one version, after the 25 levels' eight each
# from these versions on a level's rooms are in the bank after the tables' (src/home/load_room.asm)
_SECOND_BANK_FROM, _SECOND_BANK_TOO = 0x64, 0x16

NAMES = ["N1 Out of the Woods", "N2 The Peaceful Village", "N3 The Vast Plain", "N4 Bank of the Wild River",
         "N5 The Tidal Coast", "N6 Sea Turtle Rocks", "W1 Desert Ruins", "W2 The Volcano's Base",
         "W3 The Pool of Rain", "W4 A Town in Chaos", "W5 Beneath the Waves", "W6 The West Crater",
         "S1 The Grasslands", "S2 The Big Bridge", "S3 Tower of Revival", "S4 The Steep Canyon",
         "S5 Cave of Flames", "S6 Above the Clouds", "E1 The Stagnant Swamp", "E2 The Frigid Sea",
         "E3 Castle of Illusions", "E4 The Colossal Hole", "E5 The Warped Void", "E6 The East Crater",
         "E7 Forest of Fear", "The Temple"]


class Room:
    """One room of one version of a level, as far as its picture needs."""

    def __init__(self, version, bounds, spawn, gfx, anim, night):
        self.version = version      # the level version whose map it is drawn from
        self.bounds = bounds        # (x0, x1, y0, y1) in cells, the ends not included
        self.spawn = spawn          # (x, y): the cell Wario comes in at
        self.gfx = gfx              # (block tiles, block attributes, main tiles, special tiles, room palette)
        self.anim = anim            # its animated tiles
        self.night = night

    @property
    def palette(self) -> int:
        return self.gfx[4]


class Level:
    def __init__(self, index: int):
        self.index = index
        self.name = NAMES[index]
        self.palettes = []          # its room palettes, by number
        self.by_time = [[], []]     # the same, split: by day (and those of any hour), at night only
        self.shared = {}            # one of them -> the other levels that use it too
        self.rooms = []             # its rooms that look different from each other
        self.places = []            # [(room by day, room by night)] a place in the level; either may be None


def _word(rom, at: int) -> int:
    return rom[at] | (rom[at + 1] << 8)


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


def palette_offset(number: int) -> int:
    """where a room palette is in the ROM"""
    return LEVEL_PALETTES_OFFSET + _PALETTE_SIZE * number


def survey(rom: bytes) -> list:
    """-> the 25 levels and The Temple. ValueError if the ROM's room
    tables are not where this apworld expects them (a patch made by
    another version)."""
    first = _word(rom, ROOM_PALS_OFFSET)
    if LEVEL_PALETTES_OFFSET % 0x4000 + 0x4000 != first:
        raise ValueError("this patch was made by another version of the apworld")
    levels = [Level(i) for i in range(len(NAMES))]
    users: dict = {}
    for level in levels:
        versions = [_THE_TEMPLE] if level.index == 25 else range(level.index * 8, level.index * 8 + 8)
        seen, hours = set(), {}
        for version in versions:
            night = level.index < 25 and version % 8 >= 4
            table = _word(rom, LEVEL_ROOMS_OFFSET + 2 * version)
            base = _TABLES + (0x4000 if version >= _SECOND_BANK_FROM or version == _SECOND_BANK_TOO else 0)
            # the table: a pointer a room slot, then the rooms' data
            slots, at, end = [], base + table, 0x8000
            while at - base < end and len(slots) < 64:
                pointer = _word(rom, at)
                slots.append(pointer)
                if 0x4000 <= pointer < 0x8000:
                    end = min(end, pointer)
                at += 2
            for pointer in slots:
                if not 0x4000 <= pointer < 0x8000:
                    continue
                data = rom[base + pointer:base + pointer + 8]
                gfx_at = _TABLES + _word(rom, ROOM_GFX_OFFSET + 2 * data[7])
                gfx = tuple(rom[gfx_at:gfx_at + 5])
                used = {gfx[4]}
                cycle = _TABLES + _word(rom, ROOM_PAL_CYCLES_OFFSET + 2 * data[6])
                if rom[cycle + 8]:                     # a cycle that takes no time is none
                    used |= set(rom[cycle:cycle + 8])
                for number in used:
                    users.setdefault(number, [])
                    if level.index not in users[number]:
                        users[number].append(level.index)
                    if number not in level.palettes:
                        level.palettes.append(number)
                    hours.setdefault(number, set()).add(night)
                bounds = (data[2] >> 4, data[2] & 15, data[1] >> 4, data[1] & 15)
                look = (bounds, gfx)
                if look not in seen and bounds[0] < bounds[1] and bounds[2] < bounds[3]:
                    seen.add(look)
                    level.rooms.append(Room(version, bounds, (data[0] & 15, data[0] >> 4), gfx, data[5], night))
        level.palettes.sort()
        level.by_time = [[n for n in level.palettes if False in hours[n]],
                         [n for n in level.palettes if False not in hours[n]]]
        places: dict = {}
        for room in level.rooms:                       # the first look of a place by day, and by night
            pair = places.setdefault(room.bounds, [None, None])
            if pair[room.night] is None:
                pair[room.night] = room
        level.places = [tuple(pair) for pair in places.values()]
    for level in levels:
        level.shared = {n: [levels[i].name for i in users[n] if i != level.index]
                        for n in level.palettes if len(users[n]) > 1}
    return levels


# ------------------------------------------------------------ the tints

def tinted(rom: bytes, number: int, tint) -> bytes:
    """a room palette of the ROM with a tint on it"""
    at = palette_offset(number)
    data = bytes(rom[at:at + _PALETTE_SIZE])
    if tint is None or tuple(tint) == NO_TINT:
        return data
    return _recolor_palette(data, None, fixed_hue_rotate=tint[0], sat_mul=tint[1], val_mul=tint[2])


def random_tint(rng) -> tuple:
    """as the Level Palette Shuffle option rolls it"""
    return (rng.uniform(0.1, 0.9), rng.uniform(0.55, 1.5), rng.uniform(0.75, 1.15))


def seed_tints(files: dict) -> dict:
    """-> {room palette: tint} for what the seed's own Level Palette
    Shuffle does"""
    out = {}
    params = json.loads(files[PALETTE_FILE].decode("utf-8"))
    for entry in params.get("level_bg", []):
        tint = (entry["group_hue"], entry.get("group_sat_mul", 1.0), entry.get("group_val_mul", 1.0))
        for at in range(entry["offset"], entry["offset"] + entry["length"], _PALETTE_SIZE):
            out[(at - LEVEL_PALETTES_OFFSET) // _PALETTE_SIZE] = tint
    return out


def palette_tints(custom: dict, levels: list, seed: dict = None) -> dict:
    """-> {room palette: tint} with the player's tints ({(level index,
    night): tint}) over the seed's. A palette of two levels takes the
    tint of the first of them that has one for it."""
    out = dict(seed or {})
    for level in reversed(levels):
        for night in (True, False):
            if (level.index, night) in custom:
                out.update({number: tuple(custom[(level.index, night)]) for number in level.by_time[night]})
    return out


def read_custom(files: dict) -> dict:
    """-> {(level index, night): tint} as the patch has them"""
    params = json.loads(files[PALETTE_FILE].decode("utf-8"))
    return {(row[0], bool(row[1])): (row[2], row[3], row[4]) for row in params.get("level_custom", [])}


def write_custom(custom: dict, levels: list, files: dict) -> dict:
    """-> {the palette file: its bytes with these tints}; the rest of the
    file is kept. custom: {(level index, night): tint}."""
    params = json.loads(files[PALETTE_FILE].decode("utf-8"))
    rows, taken = [], set()
    for level in levels:
        for night in (False, True):
            tint = custom.get((level.index, night))
            if tint is None:
                continue
            own = [n for n in level.by_time[night] if n not in taken]    # a shared one goes with the first level
            taken.update(own)
            rows.append([level.index, int(night)] + [float(v) for v in tint] + [[palette_offset(n) for n in own]])
    params["level_custom"] = rows
    if not rows:
        del params["level_custom"]
    return {PALETTE_FILE: json.dumps(params).encode("utf-8")}


# ------------------------------------------------------------ the picture

_cache: dict = {}


def _kept(rom, key, make):
    key = (id(rom),) + key
    if key not in _cache:
        if len(_cache) > 300:
            _cache.clear()
        _cache[key] = make()
    return _cache[key]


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


def _level_map(rom, version: int) -> bytes:
    """a level version's blocks, LEVEL_WIDTH a row"""
    header = _TABLES + _word(rom, LEVEL_HEADERS_OFFSET + 2 * version)
    at = rom[header + 2] * 0x4000 - 0x4000 + _word(rom, header)
    return _unpack(rom, at, LEVEL_WIDTH * 64)


def _blocks(rom, room: Room) -> list:
    """the room's 128 kinds of block -> each 256 numbers, 0-31: the
    palette (0-7) * 4 + the colour, row by row"""
    function_table, blockset, main, special, _palette = room.gfx
    bank = BLOCKSET_TILES_0_OFFSET // 0x4000 * 0x4000 - 0x4000 + function_table // 6 * 0x4000
    tile_ids = rom[bank + _word(rom, ROOM_BLOCK_TILES_OFFSET + 2 * function_table):][:512]
    attributes = _unpack(rom, bank + _word(rom, ROOM_BLOCK_ATTRIBUTES_OFFSET + 2 * blockset), 512) + bytes(512)
    at = MAIN_TILES_0_OFFSET - 0x4000 + main // 8 * 0x4000 + _word(rom, MAIN_TILES_POINTERS_OFFSET + 2 * main)
    main_tiles = _kept(rom, ("main", main), lambda: _tiles(rom[at:at + 0x800]))
    common = _kept(rom, ("common",), lambda: _tiles(rom[LEVELS_COMMON_GFX_OFFSET:LEVELS_COMMON_GFX_OFFSET + 0x800]))

    def special_tiles():
        pointer = _word(rom, SPECIAL_TILES_POINTERS_OFFSET + 2 * special)
        if not pointer:
            return [bytearray(64)] * 128
        start = SPECIAL_TILES_0_OFFSET - 0x4000 + special // 8 * 0x4000 + pointer
        data = bytearray(rom[start:start + 0x800])
        # the room's animated tiles, in their first frame, are 8 of them
        frames = ANIMATED_TILES_GFX_OFFSET + 0x200 * rom[ANIMATED_TILES_GROUPS_OFFSET + 2 * room.anim + 1]
        data[0x700:0x780] = rom[frames:frames + 0x80]
        return _tiles(data)

    bank1 = _kept(rom, ("special", special, room.anim), special_tiles)
    empty = bytearray(64)
    out = []
    for block in range(128):
        pixels = bytearray(256)
        for part, (left, top) in enumerate(((0, 0), (8, 0), (0, 8), (8, 8))):
            tile_id, attr = tile_ids[block * 4 + part], attributes[block * 4 + part]
            if attr & 8:                               # the second tile bank: the special tiles
                tile = bank1[tile_id] if tile_id < 0x80 else empty
            else:
                tile = main_tiles[tile_id] if tile_id < 0x80 else common[tile_id - 0x80]
            shade = (attr & 7) * 4
            for line in range(8):
                src = (7 - line if attr & 0x40 else line) * 8
                row = tile[src:src + 8]
                if attr & 0x20:
                    row = row[::-1]
                to = (top + line) * 16 + left
                pixels[to:to + 8] = bytes(value + shade for value in row)
        out.append(pixels)
    return out


def view(rom: bytes, room: Room) -> list:
    """The room's picture -> VIEW_HEIGHT rows of VIEW_WIDTH numbers 0-31
    (colours() says which colour each is): the cell Wario comes into the
    room at, its lowest rows."""
    def make():
        blocks = _kept(rom, ("blocks",) + room.gfx + (room.anim,), lambda: _blocks(rom, room))
        level = _kept(rom, ("map", _word(rom, LEVEL_HEADERS_OFFSET + 2 * room.version)),
                      lambda: _level_map(rom, room.version))
        x0, x1, y0, y1 = room.bounds
        cx, cy = room.spawn
        if not (x0 <= cx < x1 and y0 <= cy < y1):
            cx, cy = x0, y1 - 1
        rows = []
        first = cy * CELL + CELL - VIEW_HEIGHT // 16
        for by in range(first, first + VIEW_HEIGHT // 16):
            line = [blocks[level[by * LEVEL_WIDTH + bx] & 0x7F] if by * LEVEL_WIDTH + bx < len(level)
                    else blocks[0] for bx in range(cx * CELL, cx * CELL + VIEW_WIDTH // 16)]
            for y in range(16):
                rows.append(b"".join(block[y * 16:y * 16 + 16] for block in line))
        return rows
    return _kept(rom, ("view", room.version, room.bounds, room.gfx, room.anim), make)


def colours(palette: bytes) -> list:
    """a room palette -> its 32 colours as a screen shows them"""
    return [as_shown(from_gbc(palette[i:i + 2])) for i in range(0, _PALETTE_SIZE, 2)]
