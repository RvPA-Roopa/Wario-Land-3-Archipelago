"""Find the player's ROMs of the other games (the music options and the
Adjuster copy their songs from them), with no extra setup where the
player already has the game set up for Archipelago.

For a game, in this order:
  1. the file set for it in host.yaml under wl3_options (wl2_rom_file ...);
  2. any Game Boy ROM another world's settings in host.yaml point to
     (ladx_options: rom_file and the like, whatever the world is called);
  3. any Game Boy ROM lying in the Archipelago folder.
A file is told by what is in it, never by its name, so a ROM is found
under whatever name the other world wants it to have.
"""
import glob
import hashlib
import os

# game -> its host.yaml setting under wl3_options
SETTINGS = {
    "wl2": "wl2_rom_file",
    "crystal": "crystal_rom_file",
    "ages": "oracle_ages_rom_file",
    "seasons": "oracle_seasons_rom_file",
    "ladx": "ladx_rom_file",
    "sml2": "sml2_rom_file",
    "wl1": "wl1_rom_file",
}
_ENDINGS = (".gb", ".gbc", ".sgb")
_LARGEST = 8 << 20

_told: dict = {}        # (path, time, size) -> the games the file is a ROM of
_found: dict = {}       # game -> path


def games_of(data: bytes) -> set:
    """the games (keys of SETTINGS) these bytes are a usable ROM of"""
    from . import crystal_music, ladx_music, oracle_music, sml2_music, wl1_music
    from .rom import WL2_ROM_SHA1
    out = set()
    sha1 = hashlib.sha1(data).hexdigest()
    if sha1 == WL2_ROM_SHA1:
        out.add("wl2")
    if sha1 in crystal_music.CRYSTAL_ROM_SHA1S:
        out.add("crystal")
    name = oracle_music.GAMES.get(sha1, ("",))[0].lower()
    for game in ("ages", "seasons"):
        if game in name:
            out.add(game)
    for game, check in (("ladx", ladx_music.is_ladx), ("sml2", sml2_music.is_sml2),
                        ("wl1", wl1_music.is_wl1)):
        try:
            if check(data):
                out.add(game)
        except (IndexError, ValueError):
            pass
    return out


def _games_of_file(path: str) -> set:
    try:
        stat = os.stat(path)
        key = (os.path.normcase(os.path.abspath(path)), stat.st_mtime, stat.st_size)
        if key not in _told:
            _told[key] = set()
            if 0x8000 <= stat.st_size <= _LARGEST:
                with open(path, "rb") as f:
                    _told[key] = games_of(f.read())
        return _told[key]
    except OSError:
        return set()


def _folders() -> list:
    """the Archipelago folders a ROM named in host.yaml is looked for in"""
    out = []
    try:
        from Utils import local_path, user_path
        out = [user_path(), local_path()]
    except Exception:
        pass
    seen, unique = set(), []
    for folder in out:
        key = os.path.normcase(os.path.abspath(folder))
        if key not in seen:
            seen.add(key)
            unique.append(folder)
    return unique


def _resolve(name: str) -> str:
    """a path from host.yaml -> the file it means, '' if there is none"""
    name = os.path.expanduser(str(name or ""))
    if not name:
        return ""
    if os.path.isabs(name):
        return name if os.path.isfile(name) else ""
    for folder in _folders():
        path = os.path.join(folder, name)
        if os.path.isfile(path):
            return path
    return ""


def _own_setting(game: str) -> str:
    try:
        from settings import get_settings
        opts = get_settings().wl3_options
        key = SETTINGS[game]
        return str((opts.get(key, "") if isinstance(opts, dict) else getattr(opts, key, "")) or "")
    except Exception:
        return ""


def _host_yaml_roms() -> list:
    """every Game Boy ROM any world's settings in host.yaml name"""
    try:
        from settings import get_settings
        from Utils import parse_yaml
        settings = get_settings()
        path = getattr(settings, "filename", None)
        if not path or not os.path.isfile(str(path)):
            from Utils import user_path
            path = user_path("host.yaml")
        with open(str(path), encoding="utf-8-sig") as f:
            tree = parse_yaml(f.read())
    except Exception:
        return []
    out = []

    def walk(node):
        if isinstance(node, dict):
            for value in node.values():
                walk(value)
        elif isinstance(node, (list, tuple)):
            for value in node:
                walk(value)
        elif isinstance(node, str) and node.lower().endswith(_ENDINGS):
            path = _resolve(node)
            if path and path not in out:
                out.append(path)

    walk(tree)
    return out


def _folder_roms() -> list:
    out = []
    for folder in _folders():
        for ending in _ENDINGS:
            out += sorted(glob.glob(os.path.join(glob.escape(folder), "*" + ending)))
    return out


def find(game: str) -> str:
    """-> the path of the player's ROM of the game, '' if there is none"""
    path = _found.get(game)
    if path and game in _games_of_file(path):
        return path
    own = _resolve(_own_setting(game))
    if own and game in _games_of_file(own):
        _found[game] = own
        return own
    for search in (_host_yaml_roms, _folder_roms):
        for path in search():
            if game in _games_of_file(path):
                _found[game] = path
                return path
    _found.pop(game, None)
    return ""


def read(game: str):
    """-> the bytes of the player's ROM of the game, None if there is none"""
    path = find(game)
    if not path:
        return None
    with open(path, "rb") as f:
        return f.read()


def set_but_wrong(game: str) -> str:
    """-> the file wl3_options names for the game if it is not that game
    (for a warning), else ''"""
    own = _own_setting(game)
    path = _resolve(own)
    if own and (not path or game not in _games_of_file(path)):
        return own
    return ""


def forget() -> None:
    _told.clear()
    _found.clear()
