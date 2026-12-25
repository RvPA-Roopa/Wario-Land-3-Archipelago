"""What kind of song each of the other games' songs is, so a song only goes
where a song of its kind belongs in Wario Land 3: level songs to the levels,
battle songs to the bosses, fanfares to the fanfares.

The tags come from the songs' names. GUESSES lists the ones whose name does
not settle it. A song without a name has no tag; it stays where it was
(a level may still get it) until somebody listens to it.

Songs are numbered as each game's translator numbers them (hexadecimal here).
"""

# kind -> what it is, and the Wario Land 3 songs of that kind
CATEGORIES = {
    "level": "Level: places, routes, towns, dungeons (the 25 levels)",
    "boss": "Boss: battle music (boss battle, the two last battles)",
    "boss_intro": "Boss intro: an enemy or rival shows up (boss reveal)",
    "fanfare": "Fanfare: short win or item jingle (level clear, treasure, boss defeat)",
    "map": "Map: world map music (the overworld by day and night)",
    "menu": "Menu: title screen, file select (title, pause menu, treasure collection)",
    "game_over": "Game over",
    "ending": "Ending: credits and ending scenes (credits, epilogue, perfect)",
    "extra": "Power-up / minigame: a changed or invincible hero, a bonus game (Wario's transformations, golf)",
    "scene": "Scene: story and event music (intro)",
    "other": "Other: fits nothing in Wario Land 3",
    "unused": "Do not use: never put this song anywhere",
}

_TAGS = {
    "wl3": {
        "level": "01 02 03 04 05 06 07 08 09 0a 0b 0c 0d 0e 0f 10 11 12 13 14 31",
        "boss": "27 35 3a",
        "boss_intro": "2d 39",
        "fanfare": "23 24 28 29 2b",
        "map": "21 22",
        "menu": "25 2e 33 37",
        "game_over": "2a 30",
        "ending": "15 36 38",
        "extra": "16 17 18 19 1a 1b 1c 1d 1e 1f 20 26 2f",
        "scene": "2c 32 34",
    },
    "crystal": {
        "level": "02 03 04 05 0e 0f 10 12 15 16 1a 1b 1c 21 23 25 26 28 2b 2c 2d 33 34 35 36 3c 3d "
                 "3e 41 42 43 44 45 47 48 49 4d 4f 55 56 57 63 65 66",
        "boss": "06 07 08 29 2a 2e 2f 30 31 4a 5d 61 64",
        "boss_intro": "0a 0b 0c 1f 20 27 37 38 39 3a",
        "fanfare": "0d 17 18 19 4c",
        "map": "09 13 46",
        "menu": "01 5e 5f",
        "ending": "14 24 5c",
        "extra": "32 58 59",
        "scene": "11 1e 22 4e 52 53 54 62",
        "other": "1d 3f 40 50 51 5b",
        # 3b, 4b, 5a: the translation comes out wrong
        "unused": "3b 4b 5a 60",
    },
    "ages": {
        "level": "05 07 0a 0b 0c 12 13 14 15 16 17 18 19 1a 1c 20 22 24 25 26 27 28 2f 30 31 36 3e",
        "boss": "1b 1d 1e 23 2c 2d 2e 32 33 34 35 39 46",
        "fanfare": "06 10",
        "map": "03 04 0e 0f 2b",
        "menu": "01 02 11",
        "game_over": "09",
        "ending": "29 2a 38 4a",
        "extra": "0d 3c",
        "scene": "08 1f 21 3f 40",
    },
    "seasons": {
        "level": "04 05 0a 0c 12 13 14 15 16 17 18 19 1a 20 22 26 28 2c 2f 31 35 36 3d 3e",
        "boss": "1c 1d 1e 23 2d 2e 32 33 34 39",
        "fanfare": "06 10",
        "map": "03 0e 0f 1b",
        "menu": "01 02 0d 11",
        "game_over": "09",
        "ending": "29 2a 38 4a",
        "extra": "0b 25 27 2b 3c 46",
        "scene": "07 08 1f 21 3f 40",
    },
    "wl2": {
        "level": "00 01 02 03 04 05 06 07 08 09 0a 0b 0c 0d 0e 0f 10 11 12 1a 2b 2c",
        "boss": "15 16",
        "boss_intro": "1b",
        "fanfare": "24 25 26",
        "map": "28",
        "menu": "29",
        "ending": "27 2a",
        "extra": "13 14 2e",
        "unused": "17 18 19 1c 1d 1e 1f 20 21 22 23 2d",
    },
    "ladx": {
        "level": "02 04 06 08 09 0a 0b 12 13 14 15 16 17 1c 1d 1f 21 26 27 32 33 37 39 3a 40 48 49 "
                 "4b 51 52 57 58 5a 5b 61",
        "boss": "19 23 50",
        "boss_intro": "54 5c 5d 5e",
        "fanfare": "0f 10 18 1b 20 25 28 29 2a 2b 2c 2d 2e 3b 4d 55 56 5f",
        "map": "05 0c 31",
        "menu": "01 0d 11 3c 60",
        "game_over": "03",
        "ending": "3d 3f 4a 59",
        "extra": "07 53",
        "scene": "0e 1a 1e 22 24 2f 30 34 35 36 38 3e 41 42 43 44 45 46 47 4c 4e 4f",
    },
    "wl1": {
        "level": "03 04 06 09 0a 0b 0e 13 14 15 16 17 1b 1d 1e 1f 21 22 23 27",
        "boss": "11 28",
        "fanfare": "0d 0f 12 1a 1c 2b 2c 2e",
        "map": "02",
        "menu": "01 26",
        "game_over": "08 24",
        "ending": "29",
        "extra": "05 0c 18 2a",
        "other": "19",
        "unused": "07 10 2d 2f",
    },
    "sml2": {
        "level": "01 0b 10 11 13 14 17 1d 1f",
        "boss": "20 21 22 23 24 25 26 27",
        "map": "05 06 12 1b 1c 1e",
        "menu": "0d",
        "ending": "18",
        "extra": "15 28",
        "unused": "0e",
    },
}

# The tags a name does not settle: somebody should listen.
_GUESSES = {
    "crystal": "1b 1e 21 56 57 5e 5f 63 65 66",
    "ages": "03 04 06 1c 2f 38",
    "seasons": "03 06 07 0d 1c 25 2f 38",
    "wl2": "16 1b 27 2a 2b 2c",
    "ladx": "05 0a 1d 20 28 29 2a 2b 2c 2d 2e 31 4a 55 59",
    "wl1": "05 18 2b",
    "sml2": "05 12 1b 1c 1e",
}


def _numbers(text: str) -> list:
    return [int(word, 16) for word in text.split()]


CATEGORY = {game: {song: kind for kind, songs in kinds.items() for song in _numbers(songs)}
            for game, kinds in _TAGS.items()}
GUESSES = {game: set(_numbers(songs)) for game, songs in _GUESSES.items()}


def category(game: str, song: int):
    """the song's kind (a key of CATEGORIES), or None for a song nobody has tagged"""
    return CATEGORY.get(game, {}).get(song)


def level_songs(game: str, songs) -> list:
    """Those of the songs a level may get: the level songs and the untagged
    ones. If that leaves nothing, all of them."""
    songs = list(songs)
    return [song for song in songs if category(game, song) in (None, "level")] or songs


# The fanfares and boss intros that play once and stop, and how many seconds
# they last once translated (measured by playing them). The other songs of
# those kinds, and every battle song, go round until something stops them.
_PLAYS_ONCE = {
    "wl3": {0x24: 4.8, 0x2a: 2.1, 0x2b: 2.0, 0x2c: 18.5, 0x32: 6.9, 0x34: 20.6, 0x39: 1.3},
    "crystal": {0x0d: 2.1},
    "ages": {0x06: 6.5, 0x10: 2.1},
    "seasons": {0x06: 6.5, 0x10: 2.1},
    "wl2": {0x13: 10.5, 0x25: 5.4, 0x26: 3.5},
    "ladx": {0x0f: 4.7, 0x10: 2.8, 0x1b: 7.4, 0x20: 8.4, 0x28: 7.0, 0x29: 5.0, 0x2a: 7.4, 0x2b: 4.5,
             0x2c: 6.7, 0x2d: 7.5, 0x2e: 3.7, 0x3b: 1.5, 0x4d: 2.4},
    "wl1": {0x08: 2.7, 0x0d: 2.0, 0x0f: 2.4, 0x12: 4.0, 0x1a: 1.6, 0x1c: 2.7, 0x24: 2.8, 0x2a: 3.2, 0x2b: 1.1, 0x2e: 1.9},
}

# Songs the translators cannot do (too long for a bank, or never ending).
_NOT_TRANSLATED = {"crystal": {0x3a}, "ladx": {0x23, 0x3d}, "wl1": {0x29}}


def plays_once(game: str, song: int):
    """seconds the song lasts if it plays once and stops, None if it goes round"""
    return _PLAYS_ONCE.get(game, {}).get(song)


def slot_songs(game: str, kind: str, longest=None) -> list:
    """The game's songs of this kind that can stand in for one of Wario Land
    3's own songs. longest None: any of them. A number: only the ones that
    play once and last at most that many seconds (for a short jingle's place)."""
    songs = [song for song, k in sorted(CATEGORY.get(game, {}).items())
             if k == kind and song not in _NOT_TRANSLATED.get(game, ())]
    if longest is not None:
        songs = [song for song in songs if (plays_once(game, song) or 1e9) <= longest]
    return songs
