"""Translate the music of Zelda: Link's Awakening DX into Wario Land 3's
sound driver format.

Used at patch time (rom.py, apply_ladx_music) on the player's own Link's
Awakening DX ROM. Nothing of the game is in the apworld: this file only knows
how its songs are written and where its tables are.

The game has two copies of one sound driver, in banks $1B and $1E, each with
its own songs. A song is a header (transpose, speed table, a list of phrases
per channel); a phrase is notes and commands. Two settings are shared by all
four channels (the transpose and the speed table) and any channel can change
them, so the song is not read a channel at a time: this file plays the song
the way the driver does, frame by frame, and writes down what each channel
does and when.

  Link's Awakening                      WL3
  ----------------                      ---
  note length: a number of frames       a wait in ticks; at tempo 74 a tick
    from the song's speed table           is a frame
  envelope byte (the hardware's own)    velocity + attack / decay nibbles
  "software envelope": part-way         a second note of the same key with
    through the note it is struck         that envelope
    again with another envelope
  duty                                  timbre command (track | duty)
  vibrato (after 24 frames, the pitch   vibrato with the same delay, about
    register moves up to 2 either way)    the same speed, depth worked out
                                          per note
  pitch dive ($97: the pitch register   a note a frame, each at the nearest
    drops 100 a frame; the drums of       key, with the volume the envelope
    the square channels)                  has by then
  wave channel: 16 bytes of waveform    the same waveform, copied by rom.py
                                          into a spare WL3 waveform slot
  wave volume shapes ($94 swell, $99    the note is cut into pieces, each at
    bounce, the fade before the end)      the volume the shape has then
  noise channel: a note = a row of      a noise note with the same envelope
    the game's noise table                and a key that gives the same rate
  the song's loop                       jump

Every sound comes from the player's ROM; none is made up here.
Not exact: the vibrato (WL3's is a plain triangle; the game's has two
different halves), a rising envelope (WL3 starts it at volume 0), the wave
channel (WL3 restarts the wave at each piece of a shaped note), and the
dive (a key a frame, where the game slides evenly).
Not translated: the one-step detune, and the songs' stereo movement.
No Archipelago imports: the module also runs by itself for testing.
"""
from __future__ import annotations

import math

try:
    from . import crystal_music as _w          # the WL3 driver numbers and helpers live there
except ImportError:                            # run by itself
    import crystal_music as _w

GAME_TITLE = b"ZELDA"                          # the ROM header's title starts with this
# bank -> (address of its song table, songs in it)
BANKS = {0x1b: (0x4077, 48), 0x1e: (0x407f, 64)}

# the songs' names (the labels of the LADX disassembly, spelled out), by the
# number the game asks for them with
SONG_NAMES = {
    0x01: "Title", 0x02: "Trendy Game", 0x03: "Game Over", 0x04: "Mabe Village",
    0x05: "Overworld", 0x06: "Tal Tal Mountain Range", 0x07: "Shop", 0x08: "Raft Ride",
    0x09: "Mysterious Forest", 0x0a: "House", 0x0b: "Animal Village", 0x0c: "Great Fairy Fountain",
    0x0d: "Title Screen No Intro", 0x0e: "Bowwow Kidnapped", 0x0f: "Sword Get", 0x10: "Item Get",
    0x11: "Player Select", 0x12: "Wind Fish's Egg", 0x13: "Kanalet Castle", 0x14: "Level 1 - Tail Cave",
    0x15: "Level 2 - Bottle Grotto", 0x16: "Level 3 - Key Cavern", 0x17: "Angler's Tunnel", 0x18: "After Boss",
    0x19: "Boss Battle", 0x1a: "Intro", 0x1b: "Instrument Get", 0x1c: "Marin's House",
    0x1d: "Koholint Island", 0x1e: "Dream Shrine Sleep", 0x1f: "Southern Shrine",
    0x20: "Full Moon Cello", 0x21: "Underground", 0x22: "The Owl", 0x23: "Final Boss",
    0x24: "Dream Shrine Bed", 0x25: "Boss Defeated", 0x26: "Cave", 0x27: "Piece Of Power ~ Guardian Acorn",
    0x28: "Conch Horn", 0x29: "Sea Lily's Bell", 0x2a: "Surf Harp", 0x2b: "Wind Marimba",
    0x2c: "Coral Triangle", 0x2d: "Organ of Evening Calm", 0x2e: "Thunder Drum",
    0x2f: "Marin Sings", 0x30: "Manbo's Mambo",
    0x31: "Overworld Intro", 0x32: "Mr Write's House", 0x33: "Telephone Booth", 0x34: "Tarin and the Bees",
    0x35: "Mamu's Frog Song", 0x36: "Monkeys Build a Bridge", 0x37: "Christine's House",
    0x38: "Totaka's Song", 0x39: "Turtle Rock Entrance", 0x3a: "Fishing Under The Bridge",
    0x3b: "Item Get 2", 0x3c: "Player Select MOYSE (German)", 0x3d: "Ending", 0x3e: "BowWow Dognapped",
    0x3f: "Island Disappears", 0x40: "Richard's Villa",
    0x41: "Egg Ballad", 0x42: "Egg Ballad Bell", 0x43: "Egg Ballad Harp",
    0x44: "Egg Ballad Marimba", 0x45: "Egg Ballad Triangle", 0x46: "Egg Ballad Organ",
    0x47: "Egg Ballad All", 0x48: "House By The Bay", 0x49: "Powerup Active", 0x4a: "Link And Marin's Ballad Of The Wind Fish",
    0x4b: "Level 5 - Catfish's Maw", 0x4c: "Open Angler's Tunnel", 0x4d: "Marin's Beach",
    0x4e: "On The Beach With Marin", 0x4f: "Marin Unused", 0x50: "Mini Boss Battle", 0x51: "Kanalet Castle 2",
    0x52: "Tail Cave 2", 0x53: "Dream Shrine", 0x54: "Eagle Boss Transition",
    0x55: "Rooster Revival", 0x56: "L2 Sword", 0x57: "Henhouse", 0x58: "Level 6 - Face Shrine",
    0x59: "Wind Fish", 0x5a: "Level 8 - Turtle Rock", 0x5b: "Level 7 - Eagle's Tower", 0x5c: "Boss Intro",
    0x5d: "Final Boss Intro", 0x5e: "Boss' Warning", 0x5f: "Final Boss Defeat",
    0x60: "Player Select ZELDA", 0x61: "Color Dungeon",
}
# the songs that loop and have at least two channels: the ones a level can get
# (level_songs() works the list out from a ROM)
LEVEL_SONGS = [
    0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x11, 0x12,
    0x13, 0x14, 0x15, 0x16, 0x17, 0x18, 0x19, 0x1a, 0x1c, 0x1d, 0x1f, 0x22, 0x24, 0x25, 0x26,
    0x27, 0x29, 0x2b, 0x2d, 0x2e, 0x2f, 0x31, 0x32, 0x33, 0x37, 0x39, 0x3a, 0x3c, 0x3e, 0x3f, 0x40,
    0x48, 0x49, 0x4a, 0x4b, 0x4d, 0x4e, 0x50, 0x51, 0x52, 0x53, 0x54, 0x55, 0x56, 0x57, 0x58, 0x59,
    0x5a, 0x5b, 0x5c, 0x5e, 0x5f, 0x60, 0x61,
]

RELEASE_NONE = 0x0f             # WL3 release nibble (stored inverted): the note stops at once
VIBRATO_SPEED = 0x1a            # a turn of WL3's triangle in about 10 frames
VIBRATO_DELAY = 24
SEMITONE_DOWN_12 = 0xf4         # the wave channel sounds an octave below the squares
MAX_FRAMES = 60 * 60 * 12       # a song that has not looped by then is given up
DIVE_STEP = 100                 # $97: the pitch register drops this much a frame
CMD_PAN, CMD_PITCH_OFFSET, CMD_PITCH_OFFSET_MULT = 0xc0, 0xc1, 0xc2      # WL3 commands only these songs use
PAN_LEFT, PAN_RIGHT = 0x00, 0x60    # CMD_PAN's value ($40: both sides)
NOISE_HAT = 0xff                # the noise channel's note that is two noises in a row


def _offset(bank: int, addr: int) -> int:
    return bank * 0x4000 + (addr - 0x4000)


def _word(rom: bytes, at: int) -> int:
    return rom[at] | rom[at + 1] << 8


class Game:
    """What differs between the games that use this driver."""

    def __init__(self, banks, place, alt_speed=False, hat=0xff):
        self.banks = banks              # bank -> (address of its song table, songs in it)
        self.place = place              # song number -> (bank, index in the table, from 1)
        self.alt_speed = alt_speed      # the song header has a second speed table (skipped)
        self.hat = hat                  # the noise channel's note that is two noises in a row


def song_place(song: int):
    """The game's song number -> (bank, index in that bank's table, from 1)."""
    if 0x01 <= song <= 0x10:
        return 0x1b, song
    if 0x11 <= song <= 0x30:
        return 0x1e, song - 0x10
    if 0x31 <= song <= 0x40:
        return 0x1b, song - 0x20
    if 0x41 <= song <= 0x60:
        return 0x1e, song - 0x20
    if 0x61 <= song <= 0x6f:
        return 0x1b, song - 0x40
    raise ValueError("song $%02x does not exist" % song)


def _find(rom: bytes, bank: int, pattern) -> int:
    """The word that follows `pattern` (bytes; None = any) in the bank's code."""
    lo = bank * 0x4000
    data = rom[lo:lo + 0x4000]
    n = len(pattern)
    for i in range(len(data) - n - 2):
        if all(p is None or data[i + k] == p for k, p in enumerate(pattern)):
            return data[i + n] | data[i + n + 1] << 8
    raise ValueError("this ROM's sound driver is not the one expected (bank $%02x)" % bank)


_TABLES: dict = {}


LADX = Game(BANKS, song_place, hat=NOISE_HAT)


def tables(rom: bytes, bank: int):
    """-> (pitch table, noise table, struck-again envelopes) addresses in
    the bank, found by the driver's code that reads them."""
    key = (id(rom), bank)
    if key not in _TABLES:
        _TABLES.clear()
        pitch = _find(rom, bank, [0x26, 0xff, 0x09, 0x44, 0x4d, 0x21])        # ... ld hl, table
        noise = _find(rom, bank, [0x11, 0x46, None, 0x21])                    # ld de, $xx46 / ld hl, table
        struck = _find(rom, bank, [0x05, 0x48, 0x06, 0x00, 0x21])             # dec b / ld c,b / ld b,0 / ld hl
        _TABLES[key] = (pitch, noise, struck)
    return _TABLES[key]


def is_ladx(rom: bytes) -> bool:
    if len(rom) < 0x80000 or not bytes(rom[0x134:0x139]) == GAME_TITLE:
        return False
    try:
        for bank, (table, count) in BANKS.items():
            tables(rom, bank)
            for i in range(count):
                if not 0x4000 <= _word(rom, _offset(bank, table) + 2 * i) < 0x8000:
                    return False
    except ValueError:
        return False
    return True


MAX_SONG_BYTES = 0x4000             # a WL3 song lives in one bank


class _Chan:
    def __init__(self, number: int, listptr: int):
        self.n = number                 # 1-4
        self.listptr = listptr
        self.ptr = 0
        self.countdown = 1
        self.length = 0
        self.d6 = self.d7 = self.d8 = 0
        self.rest = 0
        self.loopptr = 0
        self.up = 0                     # frames since the note began
        self.loops = 0
        self.dive = 0
        self.events = []                # (frame, kind, ...)
        self.entered = {}               # list position -> (frame, events so far)
        self.loop = None                # (loop start frame, its event index, loop end frame)
        self.done = False


def play(rom: bytes, song: int, game: Game = LADX):
    """Play the song as the driver does. -> (channels 1-4 as _Chan or None,
    ended): ended is the frame the song stopped at, None when it loops.
    Events: (frame, 'note', pitch table offset, d6, d7, d8, dive, wave flags)
            (frame, 'struck', envelope byte)      squares: struck again
            (frame, 'rest')
            (frame, 'noise', 5 bytes of the noise row) / (frame, 'hat')"""
    bank, index = game.place(song)
    table, count = game.banks[bank]
    if index > count:
        raise ValueError("song $%02x does not exist" % song)
    pitch_at, noise_at, struck_at = tables(rom, bank)

    def at(addr):
        if not 0x4000 <= addr < 0x8000:
            raise ValueError("the song reads outside its bank")
        return _offset(bank, addr)

    head = at(_word(rom, _offset(bank, table) + 2 * (index - 1)))
    transpose = rom[head]
    speed = _word(rom, head + 1)
    lists = head + (5 if game.alt_speed else 3)
    chans = []
    for n in range(1, 5):
        lp = _word(rom, lists + 2 * (n - 1))
        c = _Chan(n, lp)
        if lp >> 8:
            c.ptr = _word(rom, at(lp))
            c.entered[lp] = (0, 0)
        chans.append(c)
    onset = [0, 0, 0, 0]
    st99 = st94 = 0
    ended = None

    def struck(c, frame):
        if c.n > 2 or c.rest or not c.d7 or c.loops & 0x80 or c.up != onset[c.n - 1]:
            return
        low = c.d7 & 0x0f
        if low and not c.done:
            c.events.append((frame, 'struck', rom[at(struck_at + low - 1)]))

    for frame in range(MAX_FRAMES):
        for c in chans:
            if not c.listptr >> 8:
                continue
            c.countdown = (c.countdown - 1) & 0xff
            if c.countdown:
                if not c.rest and not c.loops & 0x80:
                    struck(c, frame)
                continue
            for _ in range(4000):
                b = rom[at(c.ptr)]
                if b == 0x00:
                    c.listptr += 2
                    while True:
                        nxt = _word(rom, at(c.listptr))
                        if nxt >> 8 == 0xff:
                            target = _word(rom, at(c.listptr + 2))
                            if target in c.entered and c.loop is None:
                                f0, e0 = c.entered[target]
                                c.loop = (f0, e0, frame)
                                c.done = True
                            c.listptr = target
                            continue
                        break
                    if nxt >> 8 == 0x00:
                        ended = frame
                        break
                    if not c.done:
                        c.entered.setdefault(c.listptr, (frame, len(c.events)))
                    c.ptr = nxt
                elif b == 0x9d:
                    c.d6, c.d7, c.d8 = rom[at(c.ptr + 1)], rom[at(c.ptr + 2)], rom[at(c.ptr + 3)]
                    c.ptr += 4
                elif b == 0x9e:
                    speed = _word(rom, at(c.ptr + 1))
                    c.ptr += 3
                elif b == 0x9f:
                    transpose = rom[at(c.ptr + 1)]
                    c.ptr += 2
                elif b == 0x9b:
                    c.loops |= rom[at(c.ptr + 1)]
                    c.ptr += 2
                    c.loopptr = c.ptr
                elif b == 0x9c:
                    c.loops = (c.loops - 1) & 0xff
                    c.ptr = c.loopptr if c.loops & 0x7f else c.ptr + 1
                elif b in (0x94, 0x95, 0x96, 0x97, 0x98, 0x99, 0x9a):
                    if b == 0x94:
                        st94 = 1
                    elif b == 0x99:
                        st99 = 1
                    elif b == 0x9a:
                        st99 = 0
                    elif b == 0x97:
                        c.dive = 1
                    elif b == 0x98:
                        c.dive = 0
                    c.ptr += 1
                else:
                    if b & 0xf0 == 0xa0:
                        c.length = rom[at(speed + (b & 0x0f))]
                        if c.d7 & 0xf0:
                            d = c.length
                            a = d >> 1
                            if not c.d7 & 0x80:
                                a2 = a >> 1
                                a = a2 if c.d7 & 0x40 else (a + a2) & 0xff
                            onset[c.n - 1] = a or 2
                        c.ptr += 1
                        b = rom[at(c.ptr)]
                    c.ptr += 1
                    if not c.done:
                        if c.n == 4:
                            if b == game.hat:
                                c.events.append((frame, 'hat'))
                            else:
                                row = bytes(rom[at(noise_at + b):at(noise_at + b) + 5])
                                c.events.append((frame, 'noise', row))
                        elif b == 0x01:
                            c.events.append((frame, 'rest'))
                        else:
                            signed = transpose - 256 if transpose & 0x80 else transpose
                            c.events.append((frame, 'note', b + signed, c.d6, c.d7, c.d8, c.dive,
                                             (st94, st99) if c.n == 3 else (0, 0)))
                    if c.n != 4:
                        c.rest = 1 if b == 0x01 else 0
                        c.up = 0
                    c.countdown = c.length
                    break
            else:
                raise ValueError("a channel never plays a note")
            if ended is not None:
                break
        if ended is not None:
            break
        for c in chans[:3]:
            c.up = (c.up + 1) & 0xff
        if all(c.done or not c.listptr >> 8 for c in chans):
            break
    else:
        raise ValueError("the song neither ends nor loops")
    return [c if c.entered else None for c in chans], ended


def _key_of(register: int) -> float:
    """Pitch register of a square channel -> WL3 key (not rounded)."""
    hz = 131072 / (2048 - register)
    return _w.KEY_C0 + 12 * math.log2(hz / 65.406)


def _volume_at(env: int, frames: int) -> int:
    """The hardware volume `frames` after a note with this envelope began."""
    vol, pace = env >> 4, env & 7
    if not pace:
        return vol
    steps = int(frames * 64 / 59.73 / pace)
    return min(15, vol + steps) if env & 8 else max(0, vol - steps)


class _Writer:
    """Writes one WL3 channel."""

    def __init__(self, number: int, pan=None):
        self.n = number
        self.pan = pan                  # PAN_LEFT / PAN_RIGHT, or None: both sides
        self.out = bytearray()
        self.state = {}
        self.loop_at = None

    def _set(self, name, value, data):
        if self.state.get(name) != value:
            self.out += bytes(data)
            self.state[name] = value

    def _sub(self, name, which, value):
        self._set(name, value, [_w.CMD_SUB, which, value])

    def setup(self):
        """The settings that never change; written at the start and again at the loop."""
        self.state = {}
        self.out += bytes([_w.CMD_VOLUME, _w.CHANNEL_VOLUME])
        if self.pan is not None:
            self.out += bytes([CMD_PAN, self.pan])
        if self.n == 3:
            self.out += bytes([_w.CMD_WAVE, _w.INSTRUMENT_WAVE, 0xbd, SEMITONE_DOWN_12])
        elif self.n == 4:
            self.out += bytes([_w.CMD_WAVE, _w.INSTRUMENT_NOISE, _w.CMD_VIBRATO_OFF, 1])
            self._sub('attack', _w.SUB_ATTACK, 0x0f)
            self._sub('release', _w.SUB_RELEASE, RELEASE_NONE)
            return
        else:
            self.out += bytes([_w.CMD_WAVE, _w.INSTRUMENT_PULSE1 if self.n == 1 else _w.INSTRUMENT_PULSE2])
        self._sub('release', _w.SUB_RELEASE, RELEASE_NONE)
        self.out += bytes([0xc3, VIBRATO_SPEED, _w.CMD_VIBRATO_OFF, 0])
        self.state['speed'] = VIBRATO_SPEED

    def vibrato(self, amplitude: int, delay: int = VIBRATO_DELAY, speed: int = VIBRATO_SPEED):
        if amplitude:
            self._set('speed', speed, [0xc3, speed])
            self._set('delay', delay, [0xc4, delay])
        self._set('amplitude', amplitude, [0xc5, amplitude])

    def fine(self, steps: int):
        """Above the key by `steps` 64ths of a semitone (0-63)."""
        self._set('fine by', 1, [CMD_PITCH_OFFSET_MULT, 1])
        self._set('fine', steps, [CMD_PITCH_OFFSET, 0x40 + steps])

    def envelope(self, env: int):
        """The hardware envelope byte's pace -> attack / decay / sustain."""
        pace = env & 7
        rise = pace if env & 8 else 0
        fall = 0 if env & 8 else pace
        self._sub('attack', _w.SUB_ATTACK, (~(rise << 1)) & 0x0f)
        self._sub('decay', _w.SUB_DECAY, (~(fall << 1)) & 0x0f)
        self._sub('sustain', _w.SUB_SUSTAIN, 0x0f if fall == 0 else 0x00)

    def timbre(self, value: int):
        self._sub('timbre', _w.SUB_TIMBRE, value)

    def play(self, key: int, velocity: int, ticks: int):
        if ticks <= 0:
            return
        if ticks in _w.NOTE_BYTE:
            self.out += bytes([_w.NOTE_BYTE[ticks], key, velocity])
            self.out += _w._waits(ticks)
        else:
            self.out += bytes([_w.CMD_NOTE_HELD, key, velocity])
            self.out += _w._waits(ticks)
            self.out += bytes([_w.CMD_NOTE_OFF, key])

    def wait(self, ticks: int):
        if ticks > 0:
            self.out += _w._waits(ticks)


WAVE_VELOCITY = {0x20: 31, 0x40: 21, 0x60: 13, 0x00: 0}      # the wave channel's volume setting


def _wave_levels(d8: int, flags, frames: int):
    """The wave channel's volume through a note of `frames` frames, as
    [(first frame, level)]: level is the volume setting ($20 full, $40 half,
    $60 quarter, $00 silent)."""
    changes = {0: d8 & 0x60}
    st94, st99 = flags
    if d8 & 0x80 and frames > 6:
        changes[frames - 6] = 0x40                    # the fade before the end
    if st99:
        for f, level in ((3, 0x40), (5, 0x60), (7, 0x00), (10, 0x60), (13, 0x00)):
            if f < frames:
                changes[f] = level
    elif st94:
        for f, level in ((3, 0x60), (5, 0x40), (6, 0x20)):
            if f < frames:
                changes[f] = level
    out = []
    for f in sorted(changes):
        if not out or out[-1][1] != changes[f]:
            out.append((f, changes[f]))
    return out


def _pieces(rom: bytes, bank: int, chan: _Chan, end_frame: int):
    """The channel's events as pieces of sound: [(frame, frames, sound)],
    sound = None (silence) or a dict. One list per event, so the loop point
    (an event index) stays a place between lists."""
    pitch_at = tables(rom, bank)[0]
    out = []
    events = chan.events
    cur = None                                         # the square note sounding, for 'struck'
    for i, ev in enumerate(events):
        frame = ev[0]
        nxt = events[i + 1][0] if i + 1 < len(events) else end_frame
        frames = nxt - frame
        kind = ev[1]
        pieces = []
        if kind == 'rest':
            cur = None
            pieces.append((frame, frames, None))
        elif kind == 'struck':
            if cur is None:
                pieces.append((frame, frames, None))
            else:
                cur = dict(cur, env=ev[2], dive=0)
                pieces.append((frame, frames, cur if ev[2] >> 4 or ev[2] & 8 else None))
        elif kind == 'note':
            _, _, offset, d6, d7, d8, dive, flags = ev
            if not 2 <= offset <= 0x90 or offset & 1:
                cur = None
                pieces.append((frame, frames, None))   # no such pitch
            else:
                register = _word(rom, _offset(bank, pitch_at + offset))
                index = offset // 2 - 1
                step = max(1, _word(rom, _offset(bank, pitch_at + offset + 2)) - register) if offset < 0x90 else 1
                vib = max(1, min(255, round(128 / step))) if d8 & 0x0f == 1 else 0
                if chan.n == 3:
                    wave = bytes(rom[_offset(bank, d6 | d7 << 8):_offset(bank, d6 | d7 << 8) + 16])
                    levels = _wave_levels(d8, flags, frames)
                    for k, (f, level) in enumerate(levels):
                        f2 = levels[k + 1][0] if k + 1 < len(levels) else frames
                        sound = dict(key=_w.KEY_C0 + index, wave=wave, velocity=WAVE_VELOCITY[level],
                                     vib=vib) if level else None
                        pieces.append((frame + f, f2 - f, sound))
                    cur = None
                elif dive:
                    cur = None
                    reg, f = register, 0
                    while f < frames:
                        vol = _volume_at(d6, f)
                        if reg < 0 or not vol:
                            break
                        key = int(round(_key_of(reg)))
                        if key < _w.KEY_C0:
                            break
                        pieces.append((frame + f, 1, dict(key=key, env=vol << 4, duty=d8 >> 6, vib=0)))
                        reg -= DIVE_STEP
                        f += 1
                    if f < frames:
                        pieces.append((frame + f, frames - f, None))
                else:
                    cur = dict(key=_w.KEY_C0 + index, env=d6, duty=d8 >> 6, vib=vib)
                    pieces.append((frame, frames, cur if d6 >> 4 or d6 & 8 else None))
        elif kind == 'hat':
            # two noises in a row: 2 frames at volume 8, then a fall from 4
            first = min(2, frames)
            pieces.append((frame, first, dict(noise=0x07, env=0x80, length=None)))
            if frames > first:
                pieces.append((frame + first, frames - first, dict(noise=0x02, env=0x42, length=None)))
        elif kind == 'noise':
            env, _, length, setting, control = ev[2]
            if not env >> 4 and not env & 8:
                pieces.append((frame, frames, None))
            else:
                timed = (64 - (length & 0x3f)) * 59.73 / 256 if control & 0x40 else None
                pieces.append((frame, frames, dict(noise=setting, env=env, length=timed)))
        out.append(pieces)
    return out


def convert_song(rom: bytes, song: int, base_addr: int, alloc_wave, game: Game = LADX):
    """-> (bytes to put at base_addr, header offset, channel count, loops) in
    WL3's song format. alloc_wave(16 bytes) -> the WL3 timbre of a waveform
    slot holding them, or None when there is no slot left."""
    bank, _ = game.place(song)
    chans, ended = play(rom, song, game)
    tracks = []
    for chan in chans:
        if chan is None or not any(ev[1] in ('note', 'noise', 'hat') for ev in chan.events):
            continue
        if chan.loop is not None:
            loop_frame, loop_event, end_frame = chan.loop
        else:
            loop_frame = loop_event = None
            end_frame = ended if ended is not None else chan.events[-1][0]
        tracks.append((chan.n, _pieces(rom, bank, chan, end_frame), loop_frame, loop_event, end_frame))
    return write_song(tracks, song, base_addr, alloc_wave)


WL3_PITCH_START = bytes([0x2c, 0x00, 0x70, 0x9d, 0x00, 0x6a, 0x07, 0x01, 0x64])
WL3_PITCH_KEYS = 0x78


def wl3_pitch_table(wl3_rom: bytes):
    """WL3's own pitch table, found in a WL3 ROM: for each key from KEY_C0,
    (pitch register, what a whole semitone above adds). None if not found."""
    at = bytes(wl3_rom).find(WL3_PITCH_START)
    if at < 0:
        return None
    return [(wl3_rom[at + 3 * i] | wl3_rom[at + 3 * i + 1] << 8, wl3_rom[at + 3 * i + 2])
            for i in range(WL3_PITCH_KEYS)]


def _exact(table, register: int):
    """-> (WL3 key, fine steps) that make WL3 write this pitch register, or
    None. WL3 writes key's register + ceil(add * steps / 64)."""
    for i in range(len(table) - 1, -1, -1):
        base, add = table[i]
        if base > register:
            continue
        if base == register:
            return _w.KEY_C0 + i, 0
        # low keys are more than 64 registers apart: there, the nearest step
        return _w.KEY_C0 + i, min(63, (register - base) * 64 // add) if add else 0
    return None


def write_song(tracks, song: int, base_addr: int, alloc_wave, pans=None, pitch_table=None):
    """The channels as pieces of sound -> a WL3 song (what convert_song gives).
    tracks: [(channel 1-4, one list of pieces per event, loop start frame,
    the event the loop starts at, end frame)]; the loop values are None for a
    channel that ends. A piece is (frame, frames, sound); sound is None
    (silence) or a dict:
      squares  key, env (hardware envelope byte), duty, vib
      wave     key, wave (16 bytes), velocity, vib
      noise    noise (hardware setting), env, length (frames, or None)
    and, with vib, optionally vib_delay and vib_speed; squares and wave
    also reg, the exact pitch register wanted: with pitch_table (see
    wl3_pitch_table) the note is tuned to it, where a WL3 key alone would be
    a register step or two off. pans: {channel: PAN_LEFT / PAN_RIGHT}."""
    blob = bytearray()
    starts = []
    loops = False
    for number, piece_lists, loop_frame, loop_event, end_frame in tracks:
        w = _Writer(number, (pans or {}).get(number))
        w.setup()
        if not starts:
            w.out += bytes([_w.CMD_TEMPO, _w.WL3_TICK])
        now = 0                                        # the frame the WL3 channel has reached
        for i, pieces in enumerate(piece_lists):
            if i == loop_event:
                w.wait(loop_frame - now)
                now = max(now, loop_frame)
                w.loop_at = len(w.out)
                w.setup()
            for frame, frames, sound in pieces:
                frames = min(frames, end_frame - frame)
                if frames <= 0:
                    continue
                w.wait(frame - now)
                now = frame
                if sound is None:
                    continue
                if 'noise' in sound:
                    env = sound['env']
                    try:
                        key = _w.noise_key(sound['noise'])
                    except ValueError:
                        continue
                    ticks = frames
                    if sound['length'] is not None:
                        ticks = min(frames, max(1, int(round(sound['length']))))
                    if env & 8:                        # a rise: the volume it has half-way
                        vol = _volume_at(env, ticks / 2) or 1
                        env = vol << 4
                    w.timbre(_w.TIMBRE_NOISE | (sound['noise'] >> 3 & 1))
                    w._sub('decay', _w.SUB_DECAY, (~((env & 7) << 1)) & 0x0f)
                    w._sub('sustain', _w.SUB_SUSTAIN, 0x0f if env & 7 == 0 else 0x00)
                    w.play(key, 2 * (env >> 4) + 1, ticks)
                    now += ticks
                elif 'wave' in sound:
                    timbre = alloc_wave(sound['wave'])
                    if timbre is None:
                        raise ValueError("no waveform slot left")
                    key, fine = sound['key'], None
                    if pitch_table and 'reg' in sound:
                        key, fine = _exact(pitch_table, sound['reg']) or (key, 0)
                    if not _w.KEY_C0 <= key < 0x80:
                        continue
                    w.timbre(timbre)
                    if fine is not None:
                        w.fine(fine)
                    w.vibrato(sound['vib'], sound.get('vib_delay', VIBRATO_DELAY),
                              sound.get('vib_speed', VIBRATO_SPEED))
                    w.play(key, sound['velocity'], frames)
                    now += frames
                else:
                    key, fine = sound['key'], None
                    if pitch_table and 'reg' in sound:
                        key, fine = _exact(pitch_table, sound['reg']) or (key, 0)
                    if not _w.KEY_C0 <= key < 0x80:
                        continue
                    env = sound['env']
                    w.timbre((0 if number == 1 else 8) | (sound['duty'] & 3))
                    w.envelope(env)
                    if fine is not None:
                        w.fine(fine)
                    w.vibrato(sound['vib'], sound.get('vib_delay', VIBRATO_DELAY),
                              sound.get('vib_speed', VIBRATO_SPEED))
                    w.play(key, 31 if env & 8 and env & 7 else 2 * (env >> 4) + 1, frames)
                    now += frames
        w.wait(end_frame - now)
        start = base_addr + len(blob)
        if loop_event is not None:
            if w.loop_at is None:
                w.loop_at = len(w.out)
            target = start + w.loop_at
            w.out += bytes([_w.CMD_JUMP, target & 0xff, target >> 8])
            loops = True
        else:
            w.out.append(_w.CMD_END)
        starts.append(start)
        blob += w.out
    if not starts:
        raise ValueError("song $%02x has no notes" % song)
    header_at = len(blob)
    if header_at + 2 + 2 * len(starts) > MAX_SONG_BYTES:
        raise ValueError("song $%02x is too long for one bank" % song)
    blob += bytes([len(starts), 2 if loops else 0])
    for s in starts:
        blob += bytes([s & 0xff, s >> 8])
    return bytes(blob), header_at, len(starts), loops


def level_songs(rom: bytes, songs=None, game: Game = LADX):
    """The songs a level can get: they translate, loop, and have two channels or more."""
    out = []
    for song in sorted(SONG_NAMES if songs is None else songs):
        try:
            _, _, channels, loops = convert_song(rom, song, 0x4000, lambda wave: 0x1c, game)
        except ValueError:
            continue
        if loops and channels >= 2:
            out.append(song)
    return out


if __name__ == "__main__":
    import sys
    data = open(sys.argv[1], "rb").read()
    print("Link's Awakening:", is_ladx(data))
    for number in sorted(SONG_NAMES):
        try:
            chans_, ended_ = play(data, number)
            blob_, _, n_, loops_ = convert_song(data, number, 0x4000, lambda wave: 0x1c)
            info = ", ".join("ch%d %s" % (c.n, "loop %d-%d" % (c.loop[0], c.loop[2]) if c.loop else "no loop")
                             for c in chans_ if c is not None)
            print("%02x %-26s %5d bytes, %d channels, %s  [%s]"
                  % (number, SONG_NAMES[number], len(blob_), n_, "loops" if loops_ else "ends at %s" % ended_, info))
        except ValueError as e:
            print("%02x %-26s NOT TRANSLATED: %s" % (number, SONG_NAMES[number], e))
