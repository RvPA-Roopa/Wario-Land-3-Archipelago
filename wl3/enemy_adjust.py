"""The enemy colour half of the Adjuster (adjuster.py), without any window.

The game keeps its enemies and moving objects in groups of four: four
compressed tile sheets, the objects made of them, and four palettes of
four colours (the first is see-through), one palette a sheet. The same
enemy is in many groups, with a copy of its palette in each.

This walks the groups in the patch's ROM (the player's ROM with the
patch's base on it), and gives one "enemy" per sheet and palette: its
name, every place its palette is kept, and a picture of it read from the
ROM. A sheet that has two different palettes in the game (a few have)
is two enemies here, "Spearhead" and "Spearhead (2)". Sheets numbered in
the game (the bosses are made of up to four: "Wolfenboss 1" to "4") are
one entry of the list with a part for each, so a boss is recoloured as a
whole.

The player's own colours go in the patch's palette file as
"enemy_custom": [offset, the palette's 8 bytes as hex] for every copy;
rom.py's apply_palette_shuffle writes them over whatever else the seed
does to enemy colours.

A palette here is its 8 bytes as the game keeps them.
"""
import json
import random
import re

from .enemy_names import ENEMY_CODE_PALETTES, ENEMY_EXTRA_PALETTES, ENEMY_NAMES, ENEMY_PICTURES
from .rom import OBJECT_GROUP_0_OFFSET, OBJECT_GROUPS_OFFSET, _recolor_palette
from .wario_adjust import as_shown, from_gbc, to_gbc

PALETTE_FILE = "palette_params.json"
_GROUP_BANK = OBJECT_GROUPS_OFFSET // 0x4000
_GROUP_BASE = _GROUP_BANK * 0x4000 - 0x4000        # a bank address + this = its place in the ROM
_GFX_BANK = 0x68                                   # "Enemy Gfx 1 Slot 1"; a slot a bank from there
_OAM_BANK = 0x60                                   # "Objects OAM 1"
_PLACEHOLDER = bytes.fromhex("00001f00e003003c")   # the palette of a slot nothing uses (dummy.pal)
_MAX_SIZE = 64                                     # a picture's sides, at most
# a sheet the game has in two colour schemes, named for what each is (the most common first)
_SCHEME_NAMES = {"Hand": ("Sand Hand", "Water Hand")}


class Enemy:
    """One sheet of tiles with one palette."""

    def __init__(self, key, name: str, slot: int, own: bytes):
        self.key = key              # (bank, address of the sheet, its own palette): what the Adjuster knows it by
        self.name = name
        self.slot = slot            # 0-3: which of a group's four it is
        self.own = own              # its palette in the ROM
        self.offsets = []           # every copy of that palette
        self.groups = []            # the groups it is in (their palettes' place)
        self.objects = {}           # object -> [groups it is in with this enemy, place in the list, group, frames]
        self.dimmed = []            # [(a darker copy of the palette, how bright)]: the steps it fades in through
        self.extra = []             # the copies of the palette its own code writes from during a fight
        self.drawn = []             # the group palettes its pictures are drawn with, when they are not `offsets`


class Entry:
    """What the list shows: an enemy, or a boss made of several. Its
    picture is one frame of one object, drawn with a group's sheets."""

    def __init__(self, name: str, parts: list):
        self.name = name
        self.parts = parts          # its Enemy objects, one a palette
        self.group = None           # (bank offset, the four sheets, the four palettes' place)
        self.frame = None           # [(y, x, tile, attributes)]


def _word(rom, at: int) -> int:
    return rom[at] | (rom[at + 1] << 8)


def _decompress(rom, at: int) -> bytes:
    """a tile sheet (WL3's run lengths, ended by a zero)"""
    out = bytearray()
    while len(out) < 0x1000:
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
    return bytes(out) + bytes(0x400)


def _frames(rom, bank: int, table: int) -> list:
    """an object's frames: each a list of (y, x, tile, attributes)"""
    base = bank * 0x4000 - 0x4000
    count = max(1, min(48, (_word(rom, base + table) - table) // 2))
    out = []
    for i in range(count):
        at = _word(rom, base + table + 2 * i)
        if not 0x4000 <= at < 0x8000:
            break
        at += base
        sprites = []
        while rom[at] != 0x80 and len(sprites) < 40:
            sprites.append(tuple(rom[at:at + 4]))
            at += 4
        out.append(sprites)
    return out


def _own(frame: list, slot: int) -> bool:
    """is the frame drawn with this slot's tiles and palette only? (The
    sprites in the level's common palettes, 0-3, are not the enemy's.)"""
    mine = [(tile, attr) for _y, _x, tile, attr in frame if attr & 7 >= 4]
    return bool(mine) and all(tile >> 6 == slot and attr & 7 == 4 + slot for tile, attr in mine)


def survey(rom: bytes) -> list:
    """-> the entries of the list, by name. ValueError if the ROM's
    groups are not where this apworld expects them (a patch made by
    another version)."""
    structs = []
    for at in range(OBJECT_GROUPS_OFFSET, OBJECT_GROUP_0_OFFSET, 4):
        addr = _word(rom, at + 2)
        if addr not in structs:
            structs.append(addr)
    if not structs or structs[0] + _GROUP_BASE != OBJECT_GROUP_0_OFFSET:
        raise ValueError("this patch was made by another version of the apworld")
    enemies: dict = {}
    frames_of: dict = {}
    group_objects: dict = {}           # a group's palettes' place -> (the group, [its objects' frames])
    for addr in structs:
        at = addr + _GROUP_BASE
        bank_offset = rom[at]
        sheets = [_word(rom, at + 1 + 2 * i) for i in range(4)]
        if not all(0x4000 <= s < 0x8000 for s in sheets):
            continue                       # not a plain group
        objects, q = [], at + 9
        while _word(rom, q) not in (0, 0xFFFF) and len(objects) < 24:
            objects.append(_word(rom, q))
            q += 2
        palettes = q + 2
        group = (bank_offset, sheets, palettes)
        listed = []
        for obj in objects:
            if not 0x4000 <= obj < 0x8000:
                continue                   # one the enemizer wrote in its own way
            first = rom[obj + _GROUP_BASE]
            table = _word(rom, obj + _GROUP_BASE + 3)
            bank = _OAM_BANK | ((first >> 4) & 7)
            if (bank, table) not in frames_of:
                frames_of[(bank, table)] = _frames(rom, bank, table)
            if (obj, frames_of[(bank, table)]) not in listed:
                listed.append((obj, frames_of[(bank, table)]))
        group_objects[palettes] = (group, listed)
        for slot in range(4):
            own = bytes(rom[palettes + 8 * slot:palettes + 8 * slot + 8])
            if own == _PLACEHOLDER or not any(own):
                continue                   # a filler, or a group left empty for the enemizer
            # the objects made of this slot's tiles; a slot with none is a filler too
            mine = [(place, obj, frames) for place, (obj, frames) in enumerate(listed)
                    if any(tile >> 6 == slot for frame in frames for _y, _x, tile, _a in frame)]
            if not mine:
                continue
            key = (_GFX_BANK + bank_offset + slot, sheets[slot], own)
            enemy = enemies.get(key)
            if enemy is None:
                name = ENEMY_NAMES.get(key[:2], "Object at %02x:%04x" % key[:2])
                enemy = enemies[key] = Enemy(key, name, slot, own)
            enemy.offsets.append(palettes + 8 * slot)
            enemy.groups.append(palettes)
            for place, obj, frames in mine:
                seen = enemy.objects.setdefault(obj, [0, place, group, frames])
                seen[0] += 1
    # the ones whose colours their own code sets: the group's palettes are not what is seen
    for key, enemy in list(enemies.items()):
        enemy.extra = list(ENEMY_EXTRA_PALETTES.get(key[:2], ()))
        if key[:2] in ENEMY_CODE_PALETTES:
            main, steps = ENEMY_CODE_PALETTES[key[:2]]
            enemy.drawn, enemy.offsets, enemy.dimmed = enemy.offsets, [main], steps
            enemy.own = bytes(rom[main:main + 8])
            enemy.key = key[:2] + (enemy.own,)
    # sheets the game numbers ("Wolfenboss 1" to "4") are one entry, a part each
    numbered: dict = {}
    plain: dict = {}
    for enemy in enemies.values():
        m = re.match(r"(.+) (\d+)$", enemy.name)
        if m:
            numbered.setdefault(m.group(1), []).append(enemy)
        else:
            plain.setdefault(enemy.key[:2], []).append(enemy)
    out = []
    for name, parts in numbered.items():
        if not all(_editable(part.own) for part in parts):
            continue                       # nothing of it to recolour
        entry = Entry(name, sorted(parts, key=lambda e: e.name))
        _chosen_picture(entry) or _whole_picture(entry, group_objects) or _part_picture(entry, entry.parts[0])
        out.append(entry)
    # a sheet with more than one palette: an entry each, the most common first
    for same in plain.values():
        same = sorted((e for e in same if _editable(e.own)), key=lambda e: -len(e.offsets))
        schemes = _SCHEME_NAMES.get(same[0].name, ()) if same else ()
        for n, enemy in enumerate(same, start=1):
            if n <= len(schemes):
                enemy.name = schemes[n - 1]
            elif n > 1:
                enemy.name += " (%d)" % n
            entry = Entry(enemy.name, [enemy])
            _chosen_picture(entry) or _part_picture(entry, enemy)
            out.append(entry)
    return sorted((e for e in out if e.frame), key=lambda e: e.name.lower())


def _editable(palette: bytes) -> bool:
    """has the palette a colour that is not an outline?"""
    return not all(outline(colour) for colour in colours_of(palette))


def _chosen_picture(entry: Entry) -> bool:
    """The entry's picture where enemy_names.py names one."""
    for enemy in entry.parts:
        obj, index = ENEMY_PICTURES.get(enemy.key[:2], (None, 0))
        if obj in enemy.objects:
            _count, _place, group, frames = enemy.objects[obj]
            if index < len(frames) and any(attr & 7 >= 4 for _y, _x, _t, attr in frames[index]):
                entry.group, entry.frame = group, frames[index]
                return True
    return False


def _part_picture(entry: Entry, enemy: Enemy) -> bool:
    """The entry's picture from one enemy: the object it is most often
    seen as (the first of the group's list among equals), in its first
    full-sized frame drawn with the enemy's own tiles and palette alone;
    failing such a frame, the first with the most of its tiles."""
    best = None
    for obj, (count, place, group, frames) in enemy.objects.items():
        own = [f for f in frames if _own(f, enemy.slot)]
        if own:
            # an object with a few frames only is not the enemy itself (the mini-game
            # gate's sign has a frame showing several of them)
            rank = (2, len(own) >= 3, count, -place)
            # the first frame that is most of the size of its first few: not one where
            # it is hidden or still small
            most = max(len(f) for f in own[:8])
            frame = next(f for f in own if len(f) >= 0.6 * most)
        else:
            share = lambda f: sum(tile >> 6 == enemy.slot for _y, _x, tile, _a in f)
            frame = max(frames, key=share)
            rank = (1, False, count, -place)
        if best is None or rank > best[0]:
            best = (rank, group, frame)
    if best is None:
        return False
    entry.group, entry.frame = best[1], best[2]
    return True


def _whole_picture(entry: Entry, group_objects: dict) -> bool:
    """A boss's picture: in the group most of its parts are in together,
    the object with the largest frame (the boss itself, not what it
    throws), in the first frame that is most of that size (the later
    ones are it hurt or beaten)."""
    together: dict = {}
    for part in entry.parts:
        for place in part.groups:
            together[place] = together.get(place, 0) + 1
    place = max(together, key=lambda p: (together[p], -p))
    if together[place] < 2:
        return False                       # its parts are never in one group: not one thing
    group, listed = group_objects[place]
    slots = {part.slot for part in entry.parts if place in part.groups}
    mine = lambda f: sum((attr & 7) - 4 in slots for _y, _x, _t, attr in f)
    frames = max((frames for _obj, frames in listed), key=lambda fs: max(map(mine, fs), default=0))
    most = max(map(mine, frames), default=0)
    if not most:
        return False
    entry.group = group
    entry.frame = next(f for f in frames if mine(f) >= 0.6 * most)
    return True


# ------------------------------------------------------------ the colours

def colours_of(palette: bytes) -> list:
    """a palette's three colours that show -> [(r, g, b)]"""
    return [from_gbc(palette[i:i + 2]) for i in (2, 4, 6)]


def outline(colour) -> bool:
    """a colour so dark it is an outline: recolouring leaves those alone
    (rom.py, _recolor_palette), and so does the Adjuster"""
    return max(colour) / 255.0 < 0.15


def _dim(palette: bytes, part: float) -> bytes:
    """the palette at a part of its brightness"""
    out = bytearray()
    for i in range(0, 8, 2):
        value = palette[i] | (palette[i + 1] << 8)
        r, g, b = (round(((value >> shift) & 31) * part) for shift in (0, 5, 10))
        out += (r | (g << 5) | (b << 10)).to_bytes(2, "little")
    return bytes(out[:0] + palette[:2] + out[2:])


def with_colour(palette: bytes, index: int, colour) -> bytes:
    """the palette with one of its three colours (0-2) changed"""
    at = 2 + 2 * index
    return palette[:at] + to_gbc(colour) + palette[at + 2:]


def random_palettes(palettes: list, rng) -> list:
    """the palettes recoloured as the Enemy Palette Shuffle option would,
    all of them the same way (a boss's parts stay one boss)"""
    rolls = [rng.random() for _ in range(3)]            # hue, saturation, brightness
    out = []
    for palette in palettes:
        again = iter(rolls)
        out.append(palette[:2] + _recolor_palette(palette, lambda: next(again))[2:])
    return out


def seed_palettes(files: dict, rom: bytes) -> dict:
    """-> {offset: palette} for every enemy palette the seed's own Enemy
    Palette Shuffle changes, as the patch will make it"""
    out = {}
    params = json.loads(files[PALETTE_FILE].decode("utf-8"))
    for entry in params.get("enemy", []):
        rng = random.Random(entry["seed"])
        for at in range(entry["offset"], entry["offset"] + entry["length"] // 8 * 8, 8):
            out[at] = _recolor_palette(bytes(rom[at:at + 8]), rng.random)
    return out


def read_custom(files: dict, entries: list) -> dict:
    """-> {enemy key: palette} for the enemies (the entries' parts) the
    patch has the player's own colours for"""
    params = json.loads(files[PALETTE_FILE].decode("utf-8"))
    stored = {offset: bytes.fromhex(data) for offset, data in params.get("enemy_custom", [])}
    return {e.key: stored[e.offsets[0]] for entry in entries for e in entry.parts if e.offsets[0] in stored}


def write_custom(custom: dict, entries: list, files: dict) -> dict:
    """-> {the palette file: its bytes with these colours}; the rest of
    the file is kept. custom: {enemy key: palette}."""
    params = json.loads(files[PALETTE_FILE].decode("utf-8"))
    rows = []
    for entry in entries:
        for enemy in entry.parts:
            palette = custom.get(enemy.key)
            if palette is not None:
                rows += [[offset, bytes(palette).hex()] for offset in enemy.offsets]
                rows += [[offset, bytes(palette).hex()] for offset in enemy.extra]
                rows += [[offset, _dim(palette, part).hex()] for offset, part in enemy.dimmed]
    params["enemy_custom"] = sorted(rows)
    if not rows:
        del params["enemy_custom"]
    return {PALETTE_FILE: json.dumps(params).encode("utf-8")}


# ------------------------------------------------------------ the picture

_sheets: dict = {}


def picture(rom: bytes, entry: Entry, others: dict = None) -> list:
    """The entry's picture -> rows of colours, None where nothing is
    drawn. others {offset: palette}: the palettes that are not as in the
    ROM (the player's own, the seed's shuffle)."""
    bank_offset, sheets, palettes = entry.group
    others = dict(others or {})
    for part in entry.parts:                            # a palette set by the enemy's own code
        others.update({at: others.get(part.offsets[0], part.own) for at in part.drawn})
    shown = []
    for slot in range(4):
        at = palettes + 8 * slot
        data = others.get(at, rom[at:at + 8])
        shown.append([as_shown(from_gbc(data[i:i + 2])) for i in range(0, 8, 2)])
    signed = lambda v: v - 256 if v > 127 else v
    sprites = [(signed(y), signed(x), tile, attr) for y, x, tile, attr in entry.frame if attr & 7 >= 4]
    top = min(s[0] for s in sprites)
    left = min(s[1] for s in sprites)
    height = min(_MAX_SIZE, max(s[0] for s in sprites) - top + 16)
    width = min(_MAX_SIZE, max(s[1] for s in sprites) - left + 8)
    rows = [[None] * width for _ in range(height)]
    for y, x, tile, attr in reversed(sprites):          # the first sprite is drawn on top
        y, x = y - top, x - left
        slot = tile >> 6                                 # a slot's tiles are 64 of the 256
        key = (id(rom), _GFX_BANK + bank_offset + slot, sheets[slot])
        if key not in _sheets:
            if len(_sheets) > 400:
                _sheets.clear()
            _sheets[key] = _decompress(rom, key[1] * 0x4000 - 0x4000 + key[2])
        sheet = _sheets[key]
        colours = shown[(attr & 7) - 4]
        tile = (tile & 0x3E) * 16                        # sprites are two tiles tall
        for line in range(16):
            if not 0 <= y + line < height:
                continue
            src = tile + (15 - line if attr & 0x40 else line) * 2
            lo, hi = sheet[src], sheet[src + 1]
            row = rows[y + line]
            for col in range(8):
                bit = col if attr & 0x20 else 7 - col
                value = ((lo >> bit) & 1) | (((hi >> bit) & 1) << 1)
                if value and 0 <= x + col < width:
                    row[x + col] = colours[value]
    return rows
