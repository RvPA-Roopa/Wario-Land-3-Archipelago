"""Translate the music of Wario Land: Super Mario Land 3 into Wario Land 3's
sound driver format.

Used at patch time (rom.py, apply_wl1_music) on the player's own Wario Land
ROM. Nothing of the game is in the apworld: this file only knows how its
songs are written and where its tables are.

The game's sound driver is in bank $04. A song is a header (transpose, length
table, a list of phrases per channel); a phrase is notes and commands:

  $00           end of the phrase: on to the next one in the channel's list
                (list entry $0000 = the channel stops, $00F0 + address = jump)
  $F1 e s d     squares: envelope, sweep, duty (its low bits: the effect)
  $F1 lo hi v   wave channel: waveform address, volume (low bits: the effect)
  $F2 lo hi     another length table
  $F3 n         transpose: the song's own plus n
  $F4 n / $F5   repeat what is between them n times
  $F6 and up    the song stops
  $9F-$F0       a note length (a place in the length table); the note follows
  $01           rest          $03 / $05   the last note again, quieter
  other         a note: a place in the pitch table (the noise channel: in
                the noise table, four hardware bytes a row)

The transpose and the length table are shared by all four channels, so the
song is played the way the driver does, frame by frame, and what each channel
does is written down; ladx_music.py's writer turns that into WL3's format.

Not exact: the vibrato (WL3's is a plain triangle), the pitch slides and the
first square's sweep (a new note at each step, where the game's rings on).
A drum pattern that the game plays a few hundred times and then drops (the
other channels looping on) is made to loop like them.
Not translated: the faster version the game plays when time runs out.
No Archipelago imports: the module also runs by itself for testing.
"""
from __future__ import annotations

try:
    from . import crystal_music as _w
    from . import ladx_music as _l
except ImportError:                            # run by itself
    import crystal_music as _w
    import ladx_music as _l

GAME_TITLE = b"SUPERMARIOLAND3"                # the ROM header's title
BANK = 0x04
SONG_TABLE = 0x5ca6
NUM_SONGS = 48
PITCH_TABLE = 0x5921
PITCH_COUNT = 72
NOISE_TABLE = 0x587a
PAN_TABLE = 0x5d06                             # a byte a song: the hardware's left / right switches
VIBRATO_TABLES = 0x58ae                        # 16 bytes for each of effects 1-5; 9 and 10 use the sixth

# the songs' names, by the game's own music number: a fan track list's names (the game has no
# sound test), each matched to its song by sound against a recording of that list. Songs
# $07, $10, $20, $25 and $30 matched nothing in it.
SONG_NAMES = {
    0x01: "Title Screen", 0x02: "World Map", 0x03: "Lake Asparagus Course", 0x04: "Ripple Course",
    0x05: "Bonus Result", 0x06: "Invincible Wario", 0x08: "Lose a Life", 0x09: "Shaky Bridge Course",
    0x0a: "Chase Course", 0x0b: "Mast Course", 0x0c: "Bonus Menu", 0x0d: "Stage Clear",
    0x0e: "Cave Shaft Course", 0x0f: "Secret Room Found", 0x11: "Boss Battle", 0x12: "Boss Defeated",
    0x13: "Mt. Teapot", 0x14: "Sherbet Land", 0x15: "Rice Beach", 0x16: "Frantic Dash Course",
    0x17: "Bathing Pond Course", 0x18: "Hunting with Bombs", 0x19: "Summoning the Genie", 0x1a: "World Cleared",
    0x1b: "North Pole Course", 0x1c: "Treasure Found", 0x1d: "Syrup Castle", 0x1e: "Last Stage",
    0x1f: "Parsley Woods", 0x21: "Stove Canyon", 0x22: "Headquarters Course", 0x23: "S.S. Tea Cup",
    0x24: "Game Over", 0x26: "File Select", 0x27: "Rope Bridge Course", 0x28: "Last Fight", 0x29: "End Credits",
    0x2a: "Bonus Select", 0x2b: "Level Selected", 0x2c: "Switch Activated", 0x2d: "Mystery Theme",
    0x2e: "That's Not What I Call a Castle!", 0x2f: "Princess Toadstool Statue Found",
}
# the songs a level can get: they loop, have at least two channels, and the
# part that repeats is four seconds or more (level_songs() works the list
# out from a ROM)
LEVEL_SONGS = [
    0x01, 0x02, 0x03, 0x04, 0x05, 0x07, 0x09, 0x0a, 0x0b, 0x0c, 0x0e, 0x10, 0x11, 0x13, 0x14, 0x15,
    0x16, 0x17, 0x18, 0x1b, 0x1d, 0x1e, 0x1f, 0x21, 0x22, 0x23, 0x26, 0x27, 0x28, 0x2f,
]
MIN_LOOP_FRAMES = 240

MAX_FRAMES = 60 * 60 * 12
SLIDES = {6: 1, 7: 4, 8: -3}                   # effect -> what the pitch register moves a frame
VIBRATO_TURN = 17                              # frames for one turn of the game's vibrato counter


def _at(addr: int) -> int:
    if not 0x4000 <= addr < 0x8000:
        raise ValueError("the song reads outside its bank")
    return BANK * 0x4000 + addr - 0x4000


def _word(rom: bytes, addr: int) -> int:
    return rom[_at(addr)] | rom[_at(addr + 1)] << 8


def is_wl1(rom: bytes) -> bool:
    if len(rom) < 0x80000 or bytes(rom[0x134:0x143]) != GAME_TITLE:
        return False
    # the driver's code that reads the song table: ld a,[$a61c] / ld hl,table / call
    code = bytes([0xfa, 0x1c, 0xa6, 0x21, SONG_TABLE & 0xff, SONG_TABLE >> 8, 0xcd])
    if code not in rom[BANK * 0x4000:(BANK + 1) * 0x4000]:
        return False
    return all(0x4000 <= _word(rom, SONG_TABLE + 2 * i) < 0x8000 for i in range(NUM_SONGS))


class _Chan:
    def __init__(self, number: int, listptr: int):
        self.n = number
        self.on = bool(listptr)
        self.listptr = listptr
        self.ptr = 0
        self.countdown = 1
        self.length = 0
        self.env = 0                    # squares: envelope byte; wave: volume byte
        self.duty = 0
        self.effect = 0
        self.sweep = 0                  # the first square's sweep byte
        self.wave = None
        self.reg = None                 # the pitch register of the last note
        self.repeat = 0
        self.repeatptr = 0
        self.events = []                # (frame, sound description or None)
        self.loops = False              # its list ends in a jump
        self.loop = None                # (loop start frame, its event index, loop end frame)
        self.used = False

    def state(self):
        return (self.on, self.listptr, self.ptr, self.countdown, self.length, self.env, self.duty,
                self.effect, self.sweep, self.wave, self.reg, self.repeat, self.repeatptr)


def play(rom: bytes, song: int):
    """Play the song as the driver does. -> (channels 1-4 as _Chan or None,
    ended): ended is the frame the song stopped at, None when it loops.
    An event is (frame, what): what is None for a rest, or a dict
      squares  reg, env, duty, effect
      wave     reg, level, wave, effect
      noise    row (the four hardware bytes)"""
    if not 1 <= song <= NUM_SONGS:
        raise ValueError("song $%02x does not exist" % song)
    head = _word(rom, SONG_TABLE + 2 * (song - 1))
    base_transpose = transpose = rom[_at(head)] & 0xfe
    detuned = rom[_at(head)] & 1        # the second square plays a step or two sharp
    lengths = _word(rom, head + 1)
    chans = []
    for n in range(1, 5):
        c = _Chan(n, _word(rom, head + 3 + 2 * (n - 1)))
        if c.on:
            c.ptr = _word(rom, c.listptr)
            at = c.listptr
            while _word(rom, at) not in (0x0000, 0x00f0):
                at += 2
            c.loops = _word(rom, at) == 0x00f0
        chans.append(c)
    ended = None
    seen = {}                           # the looping channels' state -> the frame it was first in
    span = None                         # the frames the song repeats: [first, end)

    def note(c, frame, b):
        if b == 0x01:
            what = None
        elif c.n == 4:
            row = bytes(rom[_at(NOISE_TABLE + b):_at(NOISE_TABLE + b) + 4])
            what = dict(row=row)
        else:
            if b in (0x03, 0x05):
                reg, env = c.reg, 0x76 if b == 0x03 else 0x46
            else:
                offset = (b + transpose) & 0xff
                if offset & 1 or offset >= 2 * PITCH_COUNT:
                    reg = None
                else:
                    reg = _word(rom, PITCH_TABLE + offset) & 0x7ff
                env = c.env
            off = 0
            if reg is not None and c.n == 2 and detuned:
                off = 1 if reg >= 0x700 else 2
                reg += off
            c.reg = reg
            if reg is None:
                what = None
            elif c.n == 3:
                what = dict(reg=reg, level=env & 0x60, wave=c.wave, effect=c.effect)
            else:
                what = dict(reg=reg, env=env, duty=c.duty, effect=c.effect)
                if c.n == 1 and c.sweep & 0x70 and c.sweep & 7:
                    what['sweep'] = c.sweep
                if c.n == 2 and detuned:
                    what['off'] = off
        c.events.append((frame, what))
        c.used = c.used or what is not None

    for frame in range(MAX_FRAMES):
        jumped = False
        if span and frame >= span[1] + 256:            # far enough for every channel's last note
            break
        for c in chans:
            if not c.on:
                continue
            if c.countdown != 1:
                c.countdown = (c.countdown - 1) & 0xff
                continue
            for _ in range(4000):
                b = rom[_at(c.ptr)]
                if b == 0x00:
                    c.listptr += 2
                    nxt = _word(rom, c.listptr)
                    if nxt == 0x0000:
                        c.on = False
                        c.events.append((frame, None))
                        break
                    if nxt == 0x00f0:
                        c.listptr = _word(rom, c.listptr + 2)
                        nxt = _word(rom, c.listptr)
                        jumped = True
                    c.ptr = nxt
                elif b == 0xf1:
                    if c.n == 3:
                        wave = _word(rom, c.ptr + 1)
                        c.wave = bytes(rom[_at(wave):_at(wave) + 16])
                        c.env = rom[_at(c.ptr + 3)]
                        c.effect = c.env & 0x9f
                    else:
                        c.env = rom[_at(c.ptr + 1)]
                        if c.n == 1:
                            c.sweep = rom[_at(c.ptr + 2)]
                        c.duty = rom[_at(c.ptr + 3)] >> 6
                        c.effect = rom[_at(c.ptr + 3)] & 0x3f
                    c.ptr += 4
                elif b == 0xf2:
                    lengths = _word(rom, c.ptr + 1)
                    c.ptr += 3
                elif b == 0xf3:
                    transpose = (base_transpose + rom[_at(c.ptr + 1)]) & 0xff
                    c.ptr += 2
                elif b == 0xf4:
                    c.repeat = rom[_at(c.ptr + 1)]
                    c.ptr += 2
                    c.repeatptr = c.ptr
                elif b == 0xf5:
                    c.repeat = (c.repeat - 1) & 0xff
                    c.ptr = c.repeatptr if c.repeat else c.ptr + 1
                elif b >= 0xf6:
                    ended = frame
                    break
                else:
                    if b >= 0x9f:
                        c.length = rom[_at(lengths + (b & 0x5f))]
                        c.ptr += 1
                        b = rom[_at(c.ptr)]
                    c.ptr += 1
                    note(c, frame, b)
                    c.countdown = c.length
                    break
            else:
                raise ValueError("a channel never plays a note")
            if ended is not None:
                break
        if ended is not None:
            break
        if not any(c.on for c in chans):
            ended = frame
            break
        if jumped and span is None:
            # the song repeats from where the looping channels, the transpose
            # and the length table are all as they were once before
            now = (transpose, lengths) + tuple(c.state() for c in chans if c.loops)
            if now in seen:
                span = (seen[now] + 1, frame + 1)
            else:
                seen[now] = frame
    else:
        raise ValueError("the song neither ends nor loops")
    if ended is not None:
        span = None
    if span:
        # the repeat may begin earlier than where it was noticed: as far back
        # as every looping channel does the same a span later
        period = span[1] - span[0]
        at = [dict(c.events) for c in chans if c.loops]
        first = span[0]
        missing = object()
        while first > 0 and all(d.get(first - 1, missing) == d.get(first - 1 + period, missing) for d in at):
            first -= 1
        span = (first, first + period)
    for c in chans:
        if span and c.loops:
            # the channel's own loop: from its first note in the span, the span's length long
            first = next((i for i, ev in enumerate(c.events) if ev[0] >= span[0]), None)
            if first is None or c.events[first][0] >= span[1]:
                del c.events[first if first is not None else len(c.events):]
                c.events.append((span[0], None))
                continue
            start = c.events[first][0]
            end = start + span[1] - span[0]
            del c.events[next((i for i, ev in enumerate(c.events) if ev[0] >= end), len(c.events)):]
            c.loop = (start, first, end)
        elif span:
            del c.events[next((i for i, ev in enumerate(c.events) if ev[0] >= span[1]), len(c.events)):]
    return [c if c.listptr else None for c in chans], ended


def _vibrato(rom: bytes, effect: int, reg: int):
    """-> (pitch register the note is centred on, WL3 vibrato amplitude, speed)
    for the effects that move the pitch up and down by a table (the smallest
    ones, a step either way, are left out)."""
    if not 1 <= effect <= 5:
        return reg, 0, 0
    at = _at(VIBRATO_TABLES + 16 * (effect - 1))
    table = rom[at:at + 17]                    # the counter goes one past the table's end
    low, high = min(table), max(table)
    if high - low < 3:
        return reg, 0, 0
    turns = max(1, sum(1 for i in range(1, 17) if table[i] > table[i - 1] and (i == 1 or table[i - 1] <= table[i - 2])))
    centre = min(0x7ff, reg + (low + high) // 2)
    step = max(1.0, (2048 - centre) * (1 - 2 ** (-1 / 12)))       # the register's step for a semitone here
    amplitude = max(1, min(255, round(64 * (high - low) / 2 / step)))
    speed = max(1, min(255, round(_l.VIBRATO_SPEED * 10 * turns / VIBRATO_TURN)))
    return centre, amplitude, speed


def _repeat(chan: _Chan):
    """A channel that plays one short pattern a few hundred times and then
    stops, in a song whose other channels loop (a drum pattern): -> (events
    in the pattern, its frames), or None. Such a channel is made to loop."""
    events = chan.events
    for k in range(1, min(65, len(events) // 8)):
        period = events[k][0] - events[0][0]
        if period and all(events[i + k][1] == events[i][1] and events[i + k][0] - events[i][0] == period
                          for i in range(len(events) - k - 4)):         # but for its last notes
            return k, period
    return None


def _key(reg: int) -> int:
    return int(round(_l._key_of(reg)))


def _pieces(rom: bytes, chan: _Chan, end_frame: int):
    out = []
    events = chan.events
    for i, (frame, what) in enumerate(events):
        nxt = events[i + 1][0] if i + 1 < len(events) else end_frame
        frames = nxt - frame
        pieces = []
        if what is None:
            pieces.append((frame, frames, None))
        elif 'row' in what:
            length, env, setting, control = what['row']
            if not env >> 4 and not env & 8:
                pieces.append((frame, frames, None))
            else:
                timed = (64 - (length & 0x3f)) * 59.73 / 256 if control & 0x40 else None
                pieces.append((frame, frames, dict(noise=setting, env=env, length=timed)))
        else:
            reg, effect = what['reg'], what['effect']
            if 'sweep' in what:
                # the hardware's sweep: every `pace` 128ths of a second the
                # register moves by itself >> shift. A piece for each step.
                pace, down, shift = what['sweep'] >> 4 & 7, what['sweep'] & 8, what['sweep'] & 7
                runs = []                                   # [first frame, key]
                for f in range(frames):
                    r = reg
                    for _ in range(int(f * 128 / 59.73 / pace)):
                        r = r - (r >> shift) if down else r + (r >> shift)
                    if r > 0x7ff:
                        runs.append([f, None])
                        break
                    if not runs or runs[-1][1] != r:
                        runs.append([f, r])
                for k, (f, r) in enumerate(runs):
                    f2 = runs[k + 1][0] if k + 1 < len(runs) else frames
                    vol = _l._volume_at(what['env'], f)
                    sound = None
                    if r is not None and vol:
                        sound = dict(key=_key(r), reg=r, env=what['env'] if f == 0 else vol << 4,
                                     duty=what['duty'], vib=0)
                    pieces.append((frame + f, f2 - f, sound))
            elif effect in SLIDES:
                f = 0
                while f < frames and 0 <= reg < 0x800:
                    if chan.n == 3:
                        sound = dict(key=_key(reg), reg=reg, wave=what['wave'],
                                     velocity=_l.WAVE_VELOCITY[what['level']], vib=0)
                        if not what['level'] or what['wave'] is None:
                            break
                    else:
                        vol = _l._volume_at(what['env'], f)
                        if not vol:
                            break
                        sound = dict(key=_key(reg), reg=reg, env=vol << 4, duty=what['duty'], vib=0)
                    pieces.append((frame + f, 1, sound))
                    reg += SLIDES[effect]
                    f += 1
                if f < frames:
                    pieces.append((frame + f, frames - f, None))
            else:
                centre, amplitude, speed = _vibrato(rom, effect, reg)
                extra = dict(vib=amplitude, vib_delay=0, vib_speed=speed) if amplitude else dict(vib=0)
                extra['reg'] = centre
                if chan.n == 3:
                    if what['level'] and what['wave'] is not None:
                        sound = dict(key=_key(centre), wave=what['wave'],
                                     velocity=_l.WAVE_VELOCITY[what['level']], **extra)
                    else:
                        sound = None
                else:
                    env = what['env']
                    # the second square, sharp: without the fine tuning, the key of the true note
                    key = _key(centre - what.get('off', 0))
                    sound = dict(key=key, env=env, duty=what['duty'], **extra) if env >> 4 or env & 8 else None
                pieces.append((frame, frames, sound))
        out.append(pieces)
    return out


def convert_song(rom: bytes, song: int, base_addr: int, alloc_wave, pitch_table=None):
    """-> (bytes to put at base_addr, header offset, channel count, loops) in
    WL3's song format. alloc_wave(16 bytes) -> the WL3 timbre of a waveform
    slot holding them, or None when there is no slot left. pitch_table:
    ladx_music.wl3_pitch_table(the WL3 ROM), to tune each note to the exact
    pitch the game plays (without it: the nearest WL3 key)."""
    chans, ended = play(rom, song)
    tracks = []
    for chan in chans:
        if chan is None or not chan.used:
            continue
        if chan.loop is not None:
            loop_frame, loop_event, end_frame = chan.loop
        else:
            loop_frame = loop_event = None
            end_frame = ended if ended is not None else chan.events[-1][0]
            pattern = _repeat(chan) if ended is None else None
            if pattern:
                del chan.events[pattern[0]:]
                loop_frame, loop_event, end_frame = chan.events[0][0], 0, chan.events[0][0] + pattern[1]
        tracks.append((chan.n, _pieces(rom, chan, end_frame), loop_frame, loop_event, end_frame))
    # the song's stereo setting: a channel on one side only (the wave channel
    # is put on both sides by every note it plays)
    sides = rom[_at(PAN_TABLE + song - 1)]
    pans = {}
    for n in (1, 2, 4):
        left, right = sides >> (3 + n) & 1, sides >> (n - 1) & 1
        if left != right:
            pans[n] = _l.PAN_LEFT if left else _l.PAN_RIGHT
    return _l.write_song(tracks, song, base_addr, alloc_wave, pans, pitch_table)


def level_songs(rom: bytes):
    """The songs a level can get: they translate, loop (four seconds or more
    of it), and have two channels or more."""
    out = []
    for song in range(1, NUM_SONGS + 1):
        try:
            _, _, channels, loops = convert_song(rom, song, 0x4000, lambda wave: 0x1c)
            chans, _ = play(rom, song)
        except ValueError:
            continue
        spans = [c.loop[2] - c.loop[0] for c in chans if c is not None and c.loop]
        if loops and channels >= 2 and spans and max(spans) >= MIN_LOOP_FRAMES:
            out.append(song)
    return out


if __name__ == "__main__":
    import collections
    import sys
    data = open(sys.argv[1], "rb").read()
    print("Wario Land:", is_wl1(data))
    for number in range(1, NUM_SONGS + 1):
        try:
            chans_, ended_ = play(data, number)
            blob_, _, n_, loops_ = convert_song(data, number, 0x4000, lambda wave: 0x1c)
            effects = collections.Counter(w['effect'] for c in chans_ if c for _, w in c.events if w and 'effect' in w)
            info = ", ".join("ch%d %s" % (c.n, "loop %d-%d" % (c.loop[0], c.loop[2]) if c.loop else "no loop")
                             for c in chans_ if c is not None)
            print("%02x %5d bytes, %d channels, %s  [%s] effects %s"
                  % (number, len(blob_), n_, "loops" if loops_ else "ends at %s" % ended_, info, dict(effects)))
        except ValueError as e:
            print("%02x NOT TRANSLATED: %s" % (number, e))
    print("level songs:", ", ".join("0x%02x" % s for s in level_songs(data)))
