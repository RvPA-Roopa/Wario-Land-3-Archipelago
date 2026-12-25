"""Translate Pokemon Crystal's music into Wario Land 3's sound driver format.

Used at patch time (rom.py, apply_crystal_music) on the player's own
Pokemon Crystal ROM. Nothing of Crystal's is in the apworld: this file only
knows how its songs are written and where its song table is.

The two games use unrelated sound drivers, so every note is rewritten:

  Crystal                               WL3
  -------                               ---
  note = pitch + length, the octave     note = key number, and a wait
    and the speed set by commands
  length * speed "units"; a unit is     ticks; a tick is 74/tempo frames
    tempo/256 frames, the fraction        -> tempo 74: 1 tick = 1 frame, and
    carried to the next note                 every note gets the frames it
                                             has in Crystal (_Clock)
  envelope byte = the hardware's        attack/decay/sustain/release nibbles
    volume + fade                         + a velocity per note
  duty command                          timbre command (track | duty)
  call / loop / jump                    written out in full (calls and
                                          counted loops expanded); the song's
                                          endless loop becomes one jump
  wave channel: waveform number         the same waveform: rom.py copies
                                          Crystal's 10 into WL3's spare
                                          waveform slots ($1c-$25)
  drum channel: a drum = a list of      the same list, as noise notes: the
    (frames, envelope, noise setting)     same envelope, a key that gives the
                                          same noise rate; one subroutine a drum

Every sound comes from the Crystal ROM; none is made up here.
Not translated yet: vibrato, pitch slides, stereo, the small pitch offsets,
and rising envelopes (played at a steady volume).
No Archipelago imports: the module also runs by itself for testing.
"""
from __future__ import annotations

# Pokemon Crystal (USA, Europe): the first release and Rev 1. Their music
# is byte for byte the same, at the same addresses.
CRYSTAL_ROM_SHA1S = ("f4cd194bdee0d04ca4eac29e09b8e4e9d818c133",      # v1.0
                     "f2f52230b536214ef7c9924f483392993e226cfb")      # Rev 1 (v1.1)
MUSIC_TABLE = 0x3a * 0x4000 + 0x106e      # Music: (bank, address) per song
NUM_SONGS = 103
GOLDENROD_CITY = 0x3d

# --- WL3 driver numbers (src/audio/engine.asm) ---
WL3_TICK = 74                 # the tempo counter's step: tempo/74 ticks a frame
KEY_C0 = 0x24                 # lowest key: 65.4 Hz
WAITS = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24,
         28, 30, 32, 36, 40, 42, 44, 48, 52, 54, 56, 60, 64, 66, 68, 72, 76, 78, 80, 84, 88, 90, 92, 96]
WAIT_BYTE = {t: 0x80 + i for i, t in enumerate(WAITS) if t}      # ticks -> wait command
NOTE_BYTE = {t: 0xcf + i for i, t in enumerate(WAITS) if t}      # ticks -> note-of-that-length command
CMD_END, CMD_JUMP, CMD_CALL, CMD_RET = 0xb1, 0xb2, 0xb3, 0xb4
CMD_TEMPO, CMD_WAVE, CMD_VOLUME, CMD_VIBRATO_OFF, CMD_SUB = 0xbc, 0xbe, 0xbf, 0xc6, 0xcd
CMD_NOTE_HELD, CMD_NOTE_OFF = 0xce, 0xcf
SUB_TIMBRE, SUB_ATTACK, SUB_DECAY, SUB_SUSTAIN, SUB_RELEASE = 1, 2, 3, 4, 5
INSTRUMENT_PULSE1, INSTRUMENT_PULSE2 = 0x10, 0x1a     # plain square on track 1 / track 2
CHANNEL_VOLUME = 120          # with this, a note's velocity 2V+1 gives hardware volume V
INSTRUMENT_WAVE = 0x7a        # wave channel, steady volume; the waveform is then set by a timbre command
INSTRUMENT_NOISE = 0x2d       # noise channel, no length; the rest is then set by commands
WAVEFORM_FIRST = 0x1c         # WL3 waveform (= timbre) of Crystal's wave 0: the first spare slot
TIMBRE_NOISE = 0x40           # | 1 for the short (7-bit) noise

# --- Crystal's sounds (the ROM is checked by its SHA-1, so these are fixed) ---
WAVES = 0x3a * 0x4000 + 0x0db2            # 10 waveforms, 16 bytes each
NUM_WAVES = 10
DRUMKITS = WAVES + 16 * NUM_WAVES         # 6 pointers to drum kits; a kit = 13 pointers to drums
NUM_DRUMKITS = 6
AUDIO_BANK = 0x3a

# the songs' names, after the labels of the pokecrystal disassembly (for the
# client's "now playing" message)
SONG_NAMES = {
    0x01: "Title Screen (Crystal)",
    0x02: "Route 1",
    0x03: "Route 6",
    0x04: "Route 15",
    0x05: "Magnet Train",
    0x06: "Battle! (Gym Leader ~ Kanto)",
    0x07: "Battle! (Trainer Battle ~ Kanto)",
    0x08: "Battle! (Wild Pokémon ~ Kanto)",
    0x09: "Pokémon Center",
    0x0a: "Trainer's Eyes Meet! (Suspicious Figure 1)",
    0x0b: "Trainer's Eyes Meet! (Girl 1)",
    0x0c: "Trainer's Eyes Meet! (Boy 2)",
    0x0d: "Pokémon Healed",
    0x0e: "Lavender Town",
    0x0f: "Viridian Forest",
    0x10: "Rock Tunnel",
    0x11: "Hurry Along 2",
    0x12: "Goldenrod Game Corner",
    0x13: "Bicycle",
    0x14: "Hall of Fame",
    0x15: "Saffron City",
    0x16: "Celadon City",
    0x17: "Victory! (Trainer Battle)",
    0x18: "Victory! (Wild Pokémon)",
    0x19: "Victory! (Gym Leader)",
    0x1a: "Mt. Moon Square",
    0x1b: "Pokémon Gym",
    0x1c: "Pallet Town",
    0x1d: "Pokégear Radio (Professor Oak's Pokémon Talk)",
    0x1e: "Professor Oak",
    0x1f: "Rival Appears! 1",
    0x20: "Rival Appears! 2",
    0x21: "Surf",
    0x22: "Evolution",
    0x23: "National Park",
    0x24: "Ending Theme",
    0x25: "Azalea Town",
    0x26: "Cherrygrove City",
    0x27: "Trainer's Eyes Meet! (Kimono Girl)",
    0x28: "Ruins of Alph (Grounds)",
    0x29: "Battle! (Wild Pokémon ~ Johto ~ Day)",
    0x2a: "Battle! (Trainer Battle ~ Johto)",
    0x2b: "Route 30",
    0x2c: "Ecruteak City",
    0x2d: "Violet City",
    0x2e: "Battle! (Gym Leader ~ Johto)",
    0x2f: "Battle! (Champion)",
    0x30: "Battle! (Rival)",
    0x31: "Battle! (Team Rocket)",
    0x32: "Pokémon Lab",
    0x33: "Slowpoke Well",
    0x34: "Route 29",
    0x35: "Route 34",
    0x36: "Ss Aqua",
    0x37: "Trainer's Eyes Meet! (Boy 1)",
    0x38: "Trainer's Eyes Meet! (Girl 2)",
    0x39: "Trainer's Eyes Meet! (Team Rocket)",
    0x3a: "Pokemaniac Encounter",
    0x3b: "Trainer's Eyes Meet! (Sage)",
    0x3c: "New Bark Town",
    0x3d: "Goldenrod City",
    0x3e: "Vermilion City",
    0x3f: "Pokégear Radio (Pokémon Channel)",
    0x40: "Pokégear Radio (Poké Flute)",
    0x41: "Tin Tower",
    0x42: "Sprout Tower",
    0x43: "Burnt Tower",
    0x44: "Olivine Lighthouse",
    0x45: "Route 42",
    0x46: "Pokémon League",
    0x47: "Route 38",
    0x48: "Team Rocket HQ",
    0x49: "Dragon's Den",
    0x4a: "Battle! (Wild Pokémon ~ Johto ~ Night)",
    0x4b: "Pokégear Radio (Unown)",
    0x4c: "Capture",
    0x4d: "Route 26",
    0x4e: "Hurry Along 1",
    0x4f: "Victory Road",
    0x50: "Pokégear Radio (Pokémon Lullaby)",
    0x51: "Pokégear Radio (Pokémon March)",
    0x52: "Opening Movie (Gold & Silver ~ Part 1)",
    0x53: "Opening Movie (Gold & Silver ~ Part 2)",
    0x54: "An Adventure Begins!",
    0x55: "Ruins of Alph",
    0x56: "Radio Tower Occupied!",
    0x57: "Ecruteak Dance Theatre",
    0x58: "The Bug-Catching Contest Begins!",
    0x59: "The Bug-Catching Contest",
    0x5a: "Radio Transmission",
    0x5b: "Printer",
    0x5c: "The End",
    0x5d: "Clair",
    0x5e: "Pokémon Mobile System GB",
    0x5f: "Mobile Connection",
    0x60: "Pokégear Radio (Buena's Password)",
    0x61: "Eusine",
    0x62: "Opening Movie (Crystal ~ Part 2)",
    0x63: "Battle Tower",
    0x64: "Battle! (Legendary Beasts)",
    0x65: "Battle Tower (Reception Desk)",
    0x66: "Pokémon Communication Center",
}


def _offset(bank: int, addr: int) -> int:
    return bank * 0x4000 + (addr - 0x4000)


def song_channels(rom: bytes, song: int):
    """-> (bank, [(channel 0-3, address), ...])"""
    e = MUSIC_TABLE + 3 * song
    bank, addr = rom[e], rom[e + 1] | rom[e + 2] << 8
    p = _offset(bank, addr)
    count = (rom[p] >> 6) + 1
    out = []
    for _ in range(count):
        out.append((rom[p] & 0x0f, rom[p + 1] | rom[p + 2] << 8))
        p += 3
    return bank, out


# arguments of Crystal's commands ($d8 and $e3 depend on the channel)
_ARGS = {0xd9: 1, 0xda: 2, 0xdb: 1, 0xdc: 1, 0xdd: 1, 0xde: 1, 0xdf: 0, 0xe0: 2, 0xe1: 2, 0xe2: 1,
         0xe4: 1, 0xe5: 1, 0xe6: 2, 0xe7: 1, 0xe8: 1, 0xe9: 2, 0xea: 2, 0xeb: 2, 0xec: 0, 0xed: 0,
         0xee: 2, 0xef: 1, 0xf0: 1, 0xfa: 1, 0xfb: 3}


def flatten(rom: bytes, bank: int, addr: int, channel: int):
    """Play one Crystal channel on paper. -> (events, loop_index or None).
    Events: ('note', key or None for a rest, units, state) and ('tempo', value);
    state = (duty, envelope byte) as they were when the note started.
    On the drum channel (3) the key is (drum kit, drum 1-12) instead.
    loop_index: the event the channel jumps back to for ever."""
    events = []
    first_event_at = {}          # address (outside calls) -> index of the next event
    p = _offset(bank, addr)
    octave, speed, env, duty = 4, 12, 0xf0, 2
    tr_octave = tr_key = 0
    ret_to = None
    looping = False
    loop_count = 0
    kit = None                   # drum channel: the kit, while the drums are on
    for _ in range(200000):
        if ret_to is None:
            first_event_at.setdefault(p, len(events))
        b = rom[p]
        if b < 0xd0:                                     # note or rest
            pitch, length = b >> 4, (b & 0x0f) + 1
            key = None
            if channel == 3:
                if pitch and kit is not None:
                    key = (kit, pitch)
            elif pitch:
                key = KEY_C0 + 12 * (octave - 1 - tr_octave) + (pitch - 1) + tr_key
                if channel == 2:
                    key -= 12     # same command sounds an octave lower on the wave channel
            events.append(('note', key, length * speed, (duty, env)))
            p += 1
        elif b < 0xd8:
            octave = 8 - (b & 7)
            p += 1
        elif b == 0xd8:                                  # note_type: speed (+ envelope)
            speed = rom[p + 1]
            if channel == 3:
                p += 2
            else:
                env = rom[p + 2]
                p += 3
        elif b == 0xd9:
            tr_octave, tr_key = rom[p + 1] >> 4, rom[p + 1] & 0x0f
            p += 2
        elif b == 0xda:
            events.append(('tempo', rom[p + 1] << 8 | rom[p + 2]))
            p += 3
        elif b == 0xdb:
            duty = rom[p + 1] & 3
            p += 2
        elif b == 0xdc:
            env = rom[p + 1]
            p += 2
        elif b == 0xde:
            duty = rom[p + 1] >> 6
            p += 2
        elif b == 0xe3:                                  # toggle_noise: on (with a kit) / off
            if kit is None:
                kit = rom[p + 1]
                p += 2
            else:
                kit = None
                p += 1
        elif b in _ARGS:
            p += 1 + _ARGS[b]
        elif b == 0xfc:                                  # jump
            target = _offset(bank, rom[p + 1] | rom[p + 2] << 8)
            if ret_to is None and target in first_event_at:
                return events, first_event_at[target]
            p = target
        elif b == 0xfd:                                  # loop count, address (0 = for ever)
            count = rom[p + 1]
            target = _offset(bank, rom[p + 2] | rom[p + 3] << 8)
            if count == 0:
                if ret_to is None and target in first_event_at:
                    return events, first_event_at[target]
                p = target
            else:
                if not looping:
                    looping = True
                    loop_count = count - 1
                if loop_count:
                    loop_count -= 1
                    p = target
                else:
                    looping = False
                    p += 4
        elif b == 0xfe:                                  # call (one level)
            ret_to = p + 3
            p = _offset(bank, rom[p + 1] | rom[p + 2] << 8)
        elif b == 0xff:                                  # return, or the end of the channel
            if ret_to is None:
                return events, None
            p, ret_to = ret_to, None
        else:
            raise ValueError("unknown Crystal music command $%02x" % b)
    raise ValueError("Crystal channel did not end")


def _waits(ticks: int) -> bytes:
    out = bytearray()
    while ticks > 0:
        step = max(t for t in WAIT_BYTE if t <= ticks)
        out.append(WAIT_BYTE[step])
        ticks -= step
    return bytes(out)


class _Clock:
    """The frame a place in the song (in units) falls on, as Crystal counts:
    a note lasts (units * tempo + the fraction left by the note before) / 256
    frames, rounded down; a tempo command drops the fraction.
    tempos: [(unit, Crystal tempo)], sorted; the tempo is $100 until the first."""

    def __init__(self, tempos):
        self.parts = []                            # (first unit, its frame, tempo)
        unit, frame, tempo = 0, 0, 0x100
        for t, v in tempos:
            frame += (t - unit) * tempo >> 8
            unit, tempo = t, v
            self.parts.append((unit, frame, tempo))
        if not self.parts or self.parts[0][0] > 0:
            self.parts.insert(0, (0, 0, 0x100))

    def frame(self, unit: int) -> int:
        for first, frame, tempo in reversed(self.parts):
            if first <= unit:
                return frame + ((unit - first) * tempo >> 8)
        return 0


def drum_steps(rom: bytes, kit: int, drum: int):
    """A Crystal drum -> [(frames, envelope byte, noise setting), ...]."""
    if kit >= NUM_DRUMKITS:
        raise ValueError("drum kit %d does not exist" % kit)
    k = _offset(AUDIO_BANK, rom[DRUMKITS + 2 * kit] | rom[DRUMKITS + 2 * kit + 1] << 8)
    p = _offset(AUDIO_BANK, rom[k + 2 * drum] | rom[k + 2 * drum + 1] << 8)
    steps = []
    while rom[p] != 0xff:
        steps.append(((rom[p] & 0x0f) + 1, rom[p + 1], rom[p + 2]))
        p += 3
        if len(steps) > 64:
            raise ValueError("drum %d of kit %d does not end" % (drum, kit))
    return steps


def noise_key(setting: int) -> int:
    """The WL3 key whose noise runs at the same rate as Crystal's noise
    setting (the byte it writes to the hardware: shift, width, divider).
    WL3's driver reaches dividers 4-7 at any shift and 0-3 at shift 0 only;
    every other setting has an equal among those (divider 1 at shift s runs
    at the rate of divider 4 at shift s-2, and so on)."""
    shift, div = setting >> 4, setting & 7
    if shift and div < 4:
        period = (1 if div == 0 else 2 * div) << shift       # in half-steps of the base clock
        for d in (3, 2, 1, 0):                               # shift 0
            if (1 if d == 0 else 2 * d) == period:
                shift, div = 0, d
                break
        else:
            for d in (4, 6):
                s2 = (period // (2 * d)).bit_length() - 1
                if s2 >= 0 and (2 * d) << s2 == period:
                    shift, div = s2, d
                    break
            else:
                raise ValueError("noise setting $%02x has no WL3 key" % setting)
    a = (0xc0 | shift << 2 | (div - 4)) if div >= 4 else (0xbc | div)
    key = (0x0c - a) & 0xff
    if not KEY_C0 <= key < 0x80:
        raise ValueError("noise setting $%02x has no WL3 key" % setting)
    return key


class _Channel:
    """Writes one WL3 channel, with the places of its jump targets."""

    def __init__(self, channel: int):
        self.channel = channel
        self.out = bytearray()
        self.state = None            # what the WL3 channel is set to now
        self.loop_at = None          # offset in self.out of the loop point
        self.jump_at = None          # offset of the jump's address bytes

    def _sub(self, which: int, value: int):
        self.out += bytes([CMD_SUB, which, value])

    def set_state(self, duty: int, env: int):
        """Make the WL3 channel sound like Crystal's (duty, envelope byte)."""
        if self.channel == 2:                           # wave: the low nibble picks the waveform
            want = ('wave', env & 0x0f)
            if want != self.state:
                if (env & 0x0f) >= NUM_WAVES:
                    raise ValueError("wave %d does not exist" % (env & 0x0f))
                if self.state is None:
                    self.out += bytes([CMD_WAVE, INSTRUMENT_WAVE])
                    self.out += bytes([CMD_VIBRATO_OFF, 1])
                self._sub(SUB_TIMBRE, WAVEFORM_FIRST + (env & 0x0f))     # Crystal's own waveform
                self.state = want
            return
        fade = env & 0x0f
        pace = fade if 1 <= fade <= 7 else 0            # 0 and the rising ones: steady
        want = (duty, pace)
        if self.state is None:
            self.out += bytes([CMD_WAVE, INSTRUMENT_PULSE1 if self.channel == 0 else INSTRUMENT_PULSE2])
            self.out += bytes([CMD_VIBRATO_OFF, 1])
            self._sub(SUB_ATTACK, 0x0f)                 # the nibbles are stored inverted: $f = none
            self._sub(SUB_RELEASE, 0x0f)
            self.state = (None, None)
        if want[0] != self.state[0]:
            self._sub(SUB_TIMBRE, (0 if self.channel == 0 else 8) | duty)
        if want[1] != self.state[1]:
            self._sub(SUB_DECAY, (~(pace << 1)) & 0x0f)
            self._sub(SUB_SUSTAIN, 0x0f if pace == 0 else 0x00)
        self.state = want

    def velocity(self, env: int) -> int:
        if self.channel == 2:                           # 1 = full, 2 = half, 3 = quarter, 0 = silent
            return {0: 0, 1: 31, 2: 21, 3: 13}[(env >> 4) & 3]
        volume = env >> 4
        return 2 * volume + 1 if volume else 0

    def note(self, key, ticks: int, duty: int, env: int):
        if ticks <= 0:
            return
        velocity = self.velocity(env) if key is not None else 0
        if not velocity:
            self.out += _waits(ticks)                   # a rest
            return
        self.set_state(duty, env)
        key = max(KEY_C0, min(KEY_C0 + 0x5b, key))
        while key < KEY_C0:
            key += 12
        if ticks in NOTE_BYTE:
            self.out += bytes([NOTE_BYTE[ticks], key, velocity])
            self.out += _waits(ticks)
        else:                                           # any other length: hold, wait, let go
            self.out += bytes([CMD_NOTE_HELD, key, velocity])
            self.out += _waits(ticks)
            self.out += bytes([CMD_NOTE_OFF, key])


def _drum_sub(steps, room: int):
    """One hit of a drum as a WL3 subroutine. -> (bytes, frames it takes).
    room: frames until the next hit, which cuts the drum off as it does in
    Crystal. (A WL3 tick is a frame here: the song's tempo is 74.)"""
    placed = {}                                    # frame -> step (a later step on the same frame wins)
    frame = 0
    for frames, env, setting in steps:
        if frame < room:
            placed[frame] = (env, setting)
        frame += frames
    out = bytearray()
    at = 0
    sounding = None
    for tick in sorted(placed):
        env, setting = placed[tick]
        out += _waits(tick - at)
        at = tick
        if sounding is not None:
            out += bytes([CMD_NOTE_OFF, sounding])
            sounding = None
        volume, fade = env >> 4, env & 0x0f
        if not volume:
            continue
        pace = fade if 1 <= fade <= 7 else 0       # 0 and 8: steady
        key = noise_key(setting)
        out += bytes([CMD_SUB, SUB_TIMBRE, TIMBRE_NOISE | (setting >> 3 & 1),
                      CMD_SUB, SUB_DECAY, (~(pace << 1)) & 0x0f,
                      CMD_SUB, SUB_SUSTAIN, 0x0f if pace == 0 else 0x00,
                      CMD_NOTE_HELD, key, 2 * volume + 1])
        sounding = key                             # the last step rings on, as in Crystal
    out.append(CMD_RET)
    return bytes(out), at


def _drum_channel(crystal_rom: bytes, events, loop_index, clock):
    """-> (channel bytes without the end, loop offset or None, subroutines,
    [(offset of a call's address, subroutine number)])."""
    out = bytearray([CMD_VOLUME, CHANNEL_VOLUME, CMD_WAVE, INSTRUMENT_NOISE, CMD_VIBRATO_OFF, 1,
                     CMD_SUB, SUB_ATTACK, 0x0f, CMD_SUB, SUB_RELEASE, 0x0f])
    # the hits, and the frames they start at ("tick" below: a tick is a frame)
    hits, unit, loop_tick = [], 0, None
    for i, ev in enumerate(events):
        if i == loop_index:
            loop_tick = clock.frame(unit)
        if ev[0] != 'note':
            continue
        if ev[1] is not None:
            steps = drum_steps(crystal_rom, *ev[1])
            if steps:
                hits.append((clock.frame(unit), tuple(steps)))
        unit += ev[2]
    end = clock.frame(unit)
    subs, sub_index, calls = [], {}, []
    loop_at = None
    at = 0

    def wait_to(t):
        nonlocal at, loop_at
        if loop_tick is not None and loop_at is None and at <= loop_tick <= t:
            out.extend(_waits(loop_tick - at))
            at = loop_tick
            loop_at = len(out)
        out.extend(_waits(t - at))
        at = t

    for n, (t, steps) in enumerate(hits):
        wait_to(t)
        room = (hits[n + 1][0] if n + 1 < len(hits) else end) - t
        if loop_tick is not None and t < loop_tick:
            room = min(room, loop_tick - t)        # a subroutine cannot hold the loop point
        key = (steps, min(room, 4096))
        if key not in sub_index:
            data, took = _drum_sub(steps, room)
            # the same drum with less room may be the same bytes
            for k, (d, _) in enumerate(subs):
                if d == data:
                    sub_index[key] = k
                    break
            else:
                sub_index[key] = len(subs)
                subs.append((data, took))
        k = sub_index[key]
        out.append(CMD_CALL)
        calls.append((len(out), k))
        out.extend(b"\0\0")
        at += subs[k][1]
    wait_to(end)
    return out, loop_at, [d for d, _ in subs], calls


def convert_song(crystal_rom: bytes, song: int, base_addr: int):
    """-> (bytes to put at base_addr, header offset, channel count, loops) in
    WL3's song format: the channels' data and the drum subroutines, then the
    header (so the song's address is base_addr + header offset)."""
    bank, chans = song_channels(crystal_rom, song)
    chans = [(c, a) for c, a in chans if c in (0, 1, 2, 3)]
    if not any(c != 3 for c, _ in chans):
        raise ValueError("song %d has no melodic channel" % song)
    flat = [(c, flatten(crystal_rom, bank, a, c)) for c, a in chans]
    tempos = []                                   # (tick, Crystal tempo): one clock for all channels
    for _, (events, _) in flat:
        tick = 0
        for ev in events:
            if ev[0] == 'tempo':
                tempos.append((tick, ev[1]))
            else:
                tick += ev[2]
    tempos.sort()
    clock = _Clock(tempos)
    blob = bytearray()
    starts = []
    loops = False
    first = True
    for channel, (events, loop_index) in flat:
        if loop_index is not None and loop_index >= len(events):
            loop_index = None
        if channel == 3:
            out, loop_at, subs, calls = _drum_channel(crystal_rom, events, loop_index, clock)
            if not calls:
                continue                          # a drum channel that never plays
            w = _Channel(channel)
            w.out, w.loop_at = out, loop_at
        else:
            subs, calls = [], []
            w = _Channel(channel)
            w.out += bytes([CMD_VOLUME, CHANNEL_VOLUME])
            if first:
                w.out += bytes([CMD_TEMPO, WL3_TICK])     # a tick = a frame
            unit = 0
            for i, ev in enumerate(events):
                if i == loop_index:
                    w.loop_at = len(w.out)
                    w.state = None        # the jump arrives with whatever the song's end left
                    w.out += bytes([CMD_VOLUME, CHANNEL_VOLUME])
                if ev[0] != 'tempo':              # the tempo is in the clock
                    _, key, units, (duty, env) = ev
                    w.note(key, clock.frame(unit + units) - clock.frame(unit), duty, env)
                    unit += units
        start = base_addr + len(blob)
        if loop_index is not None:
            if w.loop_at is None:
                w.loop_at = len(w.out)
            target = start + w.loop_at
            w.out += bytes([CMD_JUMP, target & 0xff, target >> 8])
            loops = True
        else:
            w.out.append(CMD_END)
        sub_at, at = [], start + len(w.out)
        for data in subs:
            sub_at.append(at)
            at += len(data)
        for where, k in calls:
            w.out[where], w.out[where + 1] = sub_at[k] & 0xff, sub_at[k] >> 8
        starts.append(start)
        blob += w.out
        for data in subs:
            blob += data
        first = False
    header_at = len(blob)
    blob += bytes([len(starts), 2 if loops else 0])
    for s_ in starts:
        blob += bytes([s_ & 0xff, s_ >> 8])
    return bytes(blob), header_at, len(starts), loops
