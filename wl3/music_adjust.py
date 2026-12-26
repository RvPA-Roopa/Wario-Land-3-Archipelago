"""The music half of the Adjuster (adjuster.py), without any window.

A patch file (.apwl3) holds the seed's choice of other games' songs as
one small JSON file per music step (rom.py, plan_music): which song each
level has by day and by night, and which song stands in for each of
Wario Land 3's own songs (MUSIC_SLOTS). This reads those files into one
table of "place -> song", offers the songs each place can have, and
writes the files back. Nothing else in the patch is touched, and the
songs themselves are still copied from the player's own ROMs when the
patch is opened.

A place is ("level", level 0-24, "day" or "night") or ("slot", sound id).
A choice is (game, song), or None for the place's own song. The game
"wl3" is Wario Land 3 itself: another of its own songs (a sound id).
"""
import io
import json
import os
import shutil
import zipfile

from . import music_categories as cat
from .locations import LEVEL_LIST
from .rom import ITEM_JINGLE_SLOT, MUSIC_SLOTS, WL2_SONGS, WL2_SONG_NAMES, _LEVEL_MUSIC

# game -> (its name, the host.yaml setting with its ROM, the patch step's file)
GAMES = {
    "wl3":     ("Wario Land 3",       "rom_file",                "wl3_music.json"),
    "wl2":     ("Wario Land II",      "wl2_rom_file",            "wl2_music.json"),
    "crystal": ("Pokemon Crystal",    "crystal_rom_file",        "crystal_music.json"),
    "ages":    ("Oracle of Ages",     "oracle_ages_rom_file",    "oracle_music.json"),
    "seasons": ("Oracle of Seasons",  "oracle_seasons_rom_file", "oracle_music.json"),
    "ladx":    ("Link's Awakening",   "ladx_rom_file",           "ladx_music.json"),
    "sml2":    ("Super Mario Land 2", "sml2_rom_file",           "sml2_music.json"),
    "wl1":     ("Wario Land",         "wl1_rom_file",            "wl1_music.json"),
}
# the step files in the order the patch runs them (a later one wins)
STEP_FILES = ("wl3_music.json", "wl2_music.json", "crystal_music.json", "oracle_music.json", "ladx_music.json",
              "sml2_music.json", "wl1_music.json")
ORACLE_FILE = "oracle_music.json"

OWN = "Wario Land 3's own"

SLOT_NAMES = {
    0x27: "Boss battle",
    0x35: "Hidden figure, first battle",
    0x3a: "Hidden figure, second battle",
    0x2d: "A boss appears",
    0x23: "Level clear, no treasure",
    0x28: "Level clear, with a treasure",
    0x29: "Boss defeated",
    0x24: "Chest treasure fanfare",
    0x2b: "Item jingle / golf hole cleared",
    0x16: "Hot Wario",
    0x17: "Fat Wario",
    0x18: "Bouncy Wario",
    0x19: "Zombie Wario",
    0x1a: "Flat Wario",
    0x1b: "Crazy Wario",
    0x1c: "Invisible Wario",
    0x1d: "Snowman Wario",
    0x1e: "Owl Wario",
    0x1f: "Ball o' String Wario",
    0x20: "Vampire Wario",
    0x26: "Golf",
    0x2f: "Golf lobby",
    0x2a: "Golf lost / Game Over jingle",
    0x39: "The hidden figure appears",
    0x21: "Overworld - Day",
    0x22: "Overworld - Night",
    0x33: "Title screen",
    0x37: "Treasure collection",
    0x2e: "Action help",
    0x30: "Game Over",
    0x34: "Intro",
    0x32: "The temple",
    0x2c: "The music boxes play",
    0x15: "Credits",
    0x38: "Epilogue",
    0x36: "Perfect",
}
_GROUP_OF_KIND = {"boss": "Bosses", "boss_intro": "Bosses", "fanfare": "Fanfares",
                  "map": "Overworld and Menus", "menu": "Overworld and Menus", "game_over": "Overworld and Menus",
                  "scene": "Scenes and Ending", "ending": "Scenes and Ending"}
GROUPS = ("Levels", "Bosses", "Fanfares", "Transformations", "Golf", "Overworld and Menus", "Scenes and Ending")


def _level_names() -> list:
    """'N1 Out of the Woods' ... for levels 0-24"""
    names, count = [], {}
    for _owlevel, name, region in sorted(LEVEL_LIST):
        count[region] = count.get(region, 0) + 1
        names.append("%s%d %s" % (region[0], count[region], name))
    return names


LEVEL_NAMES = _level_names()


def places() -> list:
    """Every place a song can be chosen for: (place, group, name), in the
    order they are listed."""
    out = []
    for level, name in enumerate(LEVEL_NAMES):
        for time in ("day", "night"):
            out.append((("level", level, time), "Levels", "%s - %s" % (name, time.capitalize())))
    for group in GROUPS[1:]:
        for slot, kind, _longest in MUSIC_SLOTS:
            if _slot_group(slot, kind) == group:
                out.append((("slot", slot), group, SLOT_NAMES.get(slot, "Song $%02x" % slot)))
    return out


def _slot_group(slot: int, kind: str) -> str:
    if 0x16 <= slot <= 0x20:
        return "Transformations"
    if slot in (0x26, 0x2f, 0x2a):
        return "Golf"
    return _GROUP_OF_KIND.get(kind, "Fanfares")


def own_song(place) -> int:
    """the Wario Land 3 song (sound id) the place has in the game itself"""
    if place[0] == "slot":
        return place[1]
    return _LEVEL_MUSIC[place[1]][1 if place[2] == "night" else 0]


def _names(game: str) -> dict:
    if game == "wl3":
        from .wl3_music import SONG_NAMES
        return SONG_NAMES
    if game == "wl2":
        return WL2_SONG_NAMES
    if game == "crystal":
        from .crystal_music import SONG_NAMES
        return SONG_NAMES
    if game in ("ages", "seasons"):
        from .oracle_music import SONG_NAMES
        return SONG_NAMES[game]
    if game == "ladx":
        from .ladx_music import SONG_NAMES
        return SONG_NAMES
    if game == "sml2":
        from .sml2_music import SONG_NAMES
        return SONG_NAMES
    from .wl1_music import SONG_NAMES
    return SONG_NAMES


def song_name(game: str, song: int) -> str:
    return _names(game).get(song, "Song %d" % (song + 1 if game == "wl2" else song))


def choice_text(choice) -> str:
    """what the list shows for a choice"""
    if choice is None:
        return OWN
    game, song = choice
    return "%s: %s" % (GAMES[game][0], song_name(game, song))


def _level_base(game: str) -> list:
    """the game's songs a level can have at all (they go round)"""
    if game == "wl3":
        from .wl3_music import LEVEL_SONGS
        return list(LEVEL_SONGS)
    if game == "wl2":
        return [i for i, s in enumerate(WL2_SONGS) if s[3]]
    if game == "crystal":
        from .crystal_music import NUM_SONGS
        return list(range(1, NUM_SONGS))
    if game in ("ages", "seasons"):
        from .oracle_music import LEVEL_SONGS
        return list(LEVEL_SONGS[game])
    if game == "ladx":
        from .ladx_music import LEVEL_SONGS
        return list(LEVEL_SONGS)
    if game == "sml2":
        from .sml2_music import LEVEL_SONGS
        return list(LEVEL_SONGS)
    from .wl1_music import LEVEL_SONGS
    return list(LEVEL_SONGS)


def _usable(game: str) -> list:
    """every song of the game that may be used somewhere"""
    songs = set(_names(game)) | set(cat.CATEGORY.get(game, {}))
    if game == "wl2":
        songs &= set(range(len(WL2_SONGS)))
    return sorted(song for song in songs
                  if cat.category(game, song) != "unused"
                  and song not in cat._NOT_TRANSLATED.get(game, ()))


def candidates(place, games, every_kind: bool = False) -> list:
    """The songs the place can have, of the given games: [(game, song)],
    by game and then by name. every_kind: not only the songs tagged for
    this kind of place (music_categories.py). Two rules hold either way:
    a jingle with a fixed time gets a song that stops within it, and a
    transformation gets a song that goes round."""
    out = []
    for game in games:
        if place[0] == "level":
            base = _level_base(game)
            songs = [s for s in base if s in set(_usable(game))] if every_kind else cat.level_songs(game, base)
        else:
            slot = place[1]
            kind, longest = next((k, l) for s, k, l in MUSIC_SLOTS if s == slot)
            songs = _usable(game) if every_kind else cat.slot_songs(game, kind, longest)
            if longest is not None:
                songs = [s for s in songs if (cat.plays_once(game, s) or 1e9) <= longest]
            elif kind == "extra":
                songs = [s for s in songs if cat.plays_once(game, s) is None]
                if game == "wl2":
                    songs = [s for s in songs if WL2_SONGS[s][3]]
        if game == "wl3":                      # its own song is the first choice in the list
            songs = [s for s in songs if s != own_song(place)]
        out += sorted(((game, s) for s in songs), key=lambda c: song_name(*c).lower())
    return out


# ---------------------------------------------------------------- the patch

def read_patch(path: str) -> dict:
    """-> the patch's files {name: bytes}"""
    with zipfile.ZipFile(path) as z:
        return {name: z.read(name) for name in z.namelist()}


def read_plan(files: dict) -> dict:
    """-> {place: (game, song)} for every place the patch gives another
    game's song; a place that is not in it keeps Wario Land 3's own."""
    plan = {}
    for name in STEP_FILES:
        raw = files.get(name)
        if not raw:
            continue
        params = json.loads(raw.decode("utf-8"))
        if not params.get("enabled"):
            continue
        own = [g for g, v in GAMES.items() if v[2] == name][0]
        for row in params.get("levels", []):
            level, rest = row[0], list(row[1:])
            game = rest.pop(0) if rest and isinstance(rest[0], str) else own
            for time, song in (("day", rest[0]), ("night", rest[-1])):
                if song is not None:
                    plan[("level", level, time)] = (game, song)
        for row in params.get("slots", []):
            slot, rest = row[0], list(row[1:])
            game = rest.pop(0) if rest and isinstance(rest[0], str) else own
            plan[("slot", slot)] = (game, rest[0])
    return plan


def write_plan(plan: dict, files: dict) -> dict:
    """-> the step files {name: bytes} that give every place in plan its
    song. files: the patch's files, for what else the old ones hold."""
    out = {}
    for name in STEP_FILES:
        games = [g for g, v in GAMES.items() if v[2] == name]
        oracle = name == ORACLE_FILE
        levels, slots, jingle = [], [], 0
        for level in range(25):
            day, night = plan.get(("level", level, "day")), plan.get(("level", level, "night"))
            for game in games:
                d = day[1] if day and day[0] == game else None
                n = night[1] if night and night[0] == game else None
                if d is None and n is None:
                    continue
                levels.append([level, game, d, n] if oracle else [level, d, n])
        for slot, _kind, _longest in MUSIC_SLOTS:
            choice = plan.get(("slot", slot))
            if not choice or choice[0] not in games:
                continue
            slots.append([slot, choice[0], choice[1]] if oracle else [slot, choice[1]])
            if slot == ITEM_JINGLE_SLOT:
                # the level's music waits until the jingle is over, and a little longer
                jingle = int((cat.plays_once(*choice) or 2.0) * 60) + 12
        try:
            params = json.loads(files[name].decode("utf-8"))
        except (KeyError, ValueError):
            params = {}
        params.update({"enabled": bool(levels or slots), "levels": levels, "slots": slots,
                       "jingle_frames": jingle})
        out[name] = json.dumps(params).encode("utf-8")
    manifest = _with_wl3_step(files.get(MANIFEST))
    if manifest is not None:
        out[MANIFEST] = manifest
    return out


MANIFEST = "archipelago.json"
NEEDS = "v0.8.0"            # the first release whose patches the Adjuster can change


def too_old(files: dict) -> bool:
    """Was the patch made by a release before NEEDS? Those carry an older
    build of the game, with no room for other songs and no steps that place
    them (rom.py: every patch since has the apply_..._music steps)."""
    try:
        steps = [step[0] for step in json.loads(files[MANIFEST])["procedure"]]
    except (KeyError, ValueError, TypeError, IndexError):
        return True
    return "apply_wl1_music" not in steps


def _with_wl3_step(raw):
    """A patch made before Wario Land 3's own songs could be chosen has no
    step for them (rom.py, apply_wl3_music) in its list of steps: -> the
    patch's manifest with the step added before the other music steps,
    None if nothing needs to change."""
    try:
        manifest = json.loads(raw.decode("utf-8"))
        steps = manifest["procedure"]
    except (AttributeError, KeyError, TypeError, ValueError):
        return None
    names = [step[0] for step in steps]
    if "apply_wl3_music" in names:
        return None
    at = min([i for i, name in enumerate(names) if name.endswith("_music")] or [len(steps)])
    steps.insert(at, ["apply_wl3_music", ["wl3_music.json"]])
    return json.dumps(manifest).encode("utf-8")


def save_patch(path: str, files: dict, changed: dict, out_path: str = None) -> str:
    """Write the patch with the changed files in place of the old ones.
    Saving over the patch keeps the first original beside it (.bak).
    -> the path written."""
    out_path = out_path or path
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=3) as z:
        for name, data in files.items():
            z.writestr(name, changed.get(name, data))
        for name, data in changed.items():
            if name not in files:
                z.writestr(name, data)
    if os.path.abspath(out_path) == os.path.abspath(path) and not os.path.exists(path + ".bak"):
        shutil.copy2(path, path + ".bak")
    with open(out_path, "wb") as f:
        f.write(buf.getvalue())
    return out_path


def rom_paths() -> dict:
    """-> {game: the path of the player's ROM of it, '' if there is none}.
    The other games' ROMs are found by rom_finder.py: set in host.yaml for
    this world or for another one, or lying in the Archipelago folder."""
    from . import rom_finder
    out = {}
    for game in GAMES:
        out[game] = "Wario Land 3" if game == "wl3" else rom_finder.find(game)
    return out


# ------------------------------------------------------------ the preview

PREVIEW_SLOT = 0x27           # the song a previewed song stands in for (any slot would do)


def base_rom(files: dict) -> bytes:
    """-> the patch's ROM before any seed data: the player's Wario Land 3
    ROM with the patch's base patch on it. Enough to hear songs with."""
    import bsdiff4
    from .rom import WL3ProcedurePatch
    return bsdiff4.patch(WL3ProcedurePatch.get_source_data(), files["base_patch.bsdiff4"])


class _OneFile:
    """what a patch step asks its patch for: its file"""
    def __init__(self, files: dict):
        self.files = files

    def get_file(self, name: str) -> bytes:
        return self.files[name]


def preview_rom(base: bytes, place, choice) -> tuple:
    """-> (a ROM image, the sound id to play in it) to hear what the place
    would play with this choice. Another game's song is put there by the
    patch's own step, from the player's ROM of that game, exactly as it
    will be when the patch is opened. ValueError: the song cannot be had."""
    from .rom import LEVEL_MUSIC_OFFSET, SOUND_HEADERS_OFFSET, WL3PatchExtension
    if choice is None:                         # Wario Land 3's own
        if place[0] == "slot":
            return base, place[1]
        at = LEVEL_MUSIC_OFFSET + 16 * place[1] + (8 if place[2] == "night" else 0)
        return base, base[at] | (base[at + 1] << 8)
    if choice[0] == "wl3":                     # another of its own: it is in the ROM as it is
        return base, choice[1]
    name = GAMES[choice[0]][2]
    files = write_plan({("slot", PREVIEW_SLOT): choice}, {})
    step = getattr(WL3PatchExtension, "apply_" + name[:-len(".json")])
    rom = step(_OneFile(files), base, name)
    header = slice(SOUND_HEADERS_OFFSET + 8 * (PREVIEW_SLOT - 1), SOUND_HEADERS_OFFSET + 8 * PREVIEW_SLOT)
    if rom[header] == base[header]:
        raise ValueError("%s could not be brought over from the %s ROM"
                         % (song_name(*choice), GAMES[choice[0]][0]))
    return rom, PREVIEW_SLOT


def random_choice(place, games, plan: dict, rng, banned=(), every_kind: bool = False):
    """A song for the place picked at random from the ones meant for it
    (as the generator would), not the one it has now, never one of the
    banned songs, and one that no other place has if there is such a
    song. None: there is no other."""
    songs = [c for c in candidates(place, games, every_kind) if c != plan.get(place) and c not in banned]
    if not songs:
        return None
    used = {c for p, c in plan.items() if p != place}
    return rng.choice([c for c in songs if c not in used] or songs)


def all_songs() -> list:
    """every song of every game that can be used somewhere: [(game, song)],
    by game and then by name"""
    out = []
    for game in GAMES:
        out += sorted(((game, song) for song in _usable(game)), key=lambda c: song_name(*c).lower())
    return out


# The blacklist: the songs "Randomize" never picks. Kept between sessions
# in a small file of the player's own, beside Archipelago's other settings.

def _settings_file() -> str:
    try:
        from Utils import user_path
        return user_path("wl3_adjuster.json")
    except ImportError:
        return os.path.join(os.path.expanduser("~"), "wl3_adjuster.json")


def load_blacklist() -> set:
    try:
        with open(_settings_file(), encoding="utf-8") as f:
            rows = json.load(f).get("blacklist", [])
        return {(str(game), int(song)) for game, song in rows if game in GAMES}
    except (OSError, ValueError, TypeError):
        return set()


def save_blacklist(banned) -> None:
    path = _settings_file()
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    data["blacklist"] = sorted([game, song] for game, song in banned)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
