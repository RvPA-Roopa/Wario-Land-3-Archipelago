"""Translate the music of Super Mario Land 2: 6 Golden Coins into Wario Land
3's sound driver format.

Used at patch time (rom.py, apply_sml2_music) on the player's own Super Mario
Land 2 ROM. Nothing of the game is in the apworld.

The game's sound driver (bank $04) is an older copy of the one in Zelda:
Link's Awakening, so ladx_music.py does the work. What differs:
  - one driver, one song table (42 entries; four of them are placeholders)
  - a song's header has a second speed table (the faster one the game
    switches to), which is skipped
  - the noise channel's two-noises-in-a-row note is $1f, not $ff
  - no wave swell command ($94)
No Archipelago imports: the module also runs by itself for testing.
"""
from __future__ import annotations

try:
    from . import ladx_music as _l
except ImportError:                            # run by itself
    import ladx_music as _l

GAME_TITLE = b"MARIOLAND2"                     # the ROM header's title
BANK = 0x04
SONG_TABLE = 0x5244
NUM_SONGS = 42

GAME = _l.Game({BANK: (SONG_TABLE, NUM_SONGS)}, lambda song: (BANK, song), alt_speed=True, hat=0x1f)

# the songs' names, by the game's own music number (no public list names
# them by number: these are filled in as they are identified)
SONG_NAMES = {
    0x01: "Stage Music 1",
    0x05: "Macro Zone",
    0x06: "Map",
    0x0b: "Wario's Castle Stage Music",
    0x0d: "Saved Game",
    0x0e: "Wario's Castle",
    0x10: "Tree Zone",
    0x11: "Stage Music 2",
    0x12: "Turtle Zone",
    0x13: "Space Zone - Stage Music",
    0x14: "Stage Music 3",
    0x15: "Bonus Game",
    0x17: "Stage Music 4",
    0x18: "Ending & Credits",
    0x1b: "Mario Zone",
    0x1c: "Space Zone",
    0x1d: "Space Zone - Stage Music 2",
    0x1e: "Pumpkin Zone",
    0x1f: "Stage Music 5",
    0x20: "Boss",
    0x21: "Wario (Part 1)",
    0x22: "Wario (Part 2)",
    0x23: "Wario (Part 3)",
    0x24: "Boss (Alternate)",
    0x25: "Wario (Part 1) (Alternate)",
    0x26: "Wario (Part 2) (Alternate)",
    0x27: "Wario (Part 3) (Alternate)",
    0x28: "Stage Music 6 & Betting Cave",
}
# the songs that loop and have at least two channels: the ones a level can get
# (level_songs() works the list out from a ROM)
LEVEL_SONGS = [
    0x01, 0x05, 0x06, 0x0b, 0x0d, 0x0e, 0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x17, 0x18, 0x1b, 0x1c,
    0x1d, 0x1e, 0x1f, 0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28,
]


def is_sml2(rom: bytes) -> bool:
    if len(rom) < 0x80000 or bytes(rom[0x134:0x13e]) != GAME_TITLE:
        return False
    try:
        _l.tables(rom, BANK)
    except ValueError:
        return False
    at = BANK * 0x4000 + SONG_TABLE - 0x4000
    return all(0x4000 <= (rom[at + 2 * i] | rom[at + 2 * i + 1] << 8) < 0x8000 for i in range(NUM_SONGS))


def convert_song(rom: bytes, song: int, base_addr: int, alloc_wave):
    """-> (bytes to put at base_addr, header offset, channel count, loops)"""
    if not 1 <= song <= NUM_SONGS:
        raise ValueError("song $%02x does not exist" % song)
    return _l.convert_song(rom, song, base_addr, alloc_wave, GAME)


def level_songs(rom: bytes):
    return _l.level_songs(rom, range(1, NUM_SONGS + 1), GAME)


if __name__ == "__main__":
    import sys
    data = open(sys.argv[1], "rb").read()
    print("Super Mario Land 2:", is_sml2(data))
    print("level songs:", ", ".join("0x%02x" % s for s in level_songs(data)))
