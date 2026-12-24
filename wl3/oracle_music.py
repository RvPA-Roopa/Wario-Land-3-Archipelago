"""Translate the music of Zelda: Oracle of Ages / Oracle of Seasons into
Wario Land 3's sound driver format.

Used at patch time (rom.py, apply_oracle_music) on the player's own Oracle
ROM. Nothing of the games is in the apworld: this file only knows how their
songs are written and where their tables are. The two games share one sound
driver, so one translator reads both.

  Oracles                               WL3
  -------                               ---
  note = pitch + length in frames       note = key number, and a wait in
                                          ticks; at tempo 74 a tick is a frame
  vol + env (rise pace, fall pace):     velocity + attack / decay nibbles:
    the hardware's volume envelope        the same hardware envelope
  rest: a quick fade (pace 1) when      note off, with a release of pace 1
    the note has no fall of its own
  duty                                  timbre command (track | duty)
  vibrato (delay, depth): the pitch     vibrato speed $20 (the same 8-frame
    register moves 0 1 2 1 0 -1 -2 -1     triangle), the same delay, and a
    times the depth, a step a frame       depth worked out per note
  wave channel: waveform number         the same waveform, copied by rom.py
                                          into a spare WL3 waveform slot
  noise channel: a note = a row of      a noise note with the same envelope
    the game's noise table                and a key that gives the same rate
  goto (the song's loop)                jump

Every sound comes from the Oracle ROM; none is made up here.
Not exact: the vibrato depth (WL3 counts it in fractions of a semitone, the
Oracles in steps of the pitch register: it is right to within a step), the
first step of a rising envelope (WL3 starts it at volume 0, the Oracles at 1),
and the wave channel, which WL3 restarts on each note.
Not translated: the pitch slide (command $f8) and the fine detune ($fd); the
songs use them 6 times in all.
No Archipelago imports: the module also runs by itself for testing.
"""
from __future__ import annotations

try:
    from . import crystal_music as _w          # the WL3 driver numbers and helpers live there
except ImportError:                            # run by itself
    import crystal_music as _w

# sha1 -> (name, address of the song table in bank $39)
GAMES = {
    "880374fb978b18af4aa529e2e32f7ffb4d7dd2f4": ("Oracle of Ages (USA, Australia)", 0x5748),
    "ba1268290fb2b1b70505d2d7b5825fc8a4816a4b": ("Oracle of Seasons (USA, Australia)", 0x57cf),
}
# the songs' names, after the labels of the oracles-disasm disassembly (for the
# client's "now playing" message)
SONG_NAMES = {
    "ages": {
        0x01: "Title Screen",
        0x02: "Main Menu",
        0x03: "Overworld",
        0x04: "Overworld (Past)",
        0x05: "Tokay Island",
        0x06: "Essence",
        0x07: "Queen Ambi's Palace",
        0x08: "Nayru's Song",
        0x09: "Game Over",
        0x0a: "Lynna City (Present)",
        0x0b: "Lynna Village (Past)",
        0x0c: "Zora Village",
        0x0d: "Essence Room",
        0x0e: "House",
        0x0f: "Fairy Fountain",
        0x10: "Get Essence",
        0x11: "Select File",
        0x12: "Maku Road",
        0x13: "Level 1 - Spirit's Grave",
        0x14: "Level 2 - Wing Dungeon",
        0x15: "Level 3 - Moonlit Grotto",
        0x16: "Level 4 - Skull Dungeon",
        0x17: "Level 5 - Crown Dungeon",
        0x18: "Level 6 - Mermaid Cave",
        0x19: "Level 7 - Jabu Jabu's Belly",
        0x1a: "Level 8 - Ancient Tomb",
        0x1b: "Veran's Theme",
        0x1c: "Castle of Despair",
        0x1d: "Room of Rites",
        0x1e: "Maku Tree's Theme",
        0x1f: "Sad Theme",
        0x20: "Outside Ancient Tomb",
        0x21: "Darkness Spreads",
        0x22: "Under the Sea",
        0x23: "Skull Pirates",
        0x24: "Symmetry City (Present)",
        0x25: "Symmetry City (Past)",
        0x26: "Tokay's Island Home",
        0x27: "Goron Dance (Alternate)",
        0x28: "Black Tower",
        0x29: "Epilogue",
        0x2a: "Credits",
        0x2b: "Maple's Theme",
        0x2c: "Rush for Maple's Items",
        0x2d: "Mini-Boss",
        0x2e: "Boss",
        0x2f: "Ladx Sideview",
        0x30: "Fairy's Forest",
        0x31: "Crazy Dance",
        0x32: "Final Battle Against Veran",
        0x33: "Battle with Twinrova",
        0x34: "Final Battle with Ganon",
        0x35: "Ralph's Theme",
        0x36: "Caves",
        0x37: "37",
        0x38: "Zelda Awakens",
        0x39: "Great Moblin's Theme",
        0x3a: "3a",
        0x3b: "3b",
        0x3c: "Syrup",
        0x3d: "3d",
        0x3e: "Gorons",
        0x3f: "Intro 1",
        0x40: "Intro 2",
        0x41: "41",
        0x42: "42",
        0x43: "43",
        0x44: "44",
        0x45: "45",
        0x46: "Top of the Tower",
        0x47: "47",
        0x48: "48",
        0x49: "49",
        0x4a: "Credits & Staff Roll",
        0x4b: "4b",
    },
    "seasons": {
        0x01: "Main Menu",
        0x02: "Title Screen (No Intro)",
        0x03: "The Overworld Theme",
        0x04: "Empty Subrosian Ruins, The Temple of Seasons",
        0x05: "Tarm Ruins & The Lost Woods",
        0x06: "Essence",
        0x07: "Trouble on the Raft!",
        0x08: "Din's Dance",
        0x09: "Game Over",
        0x0a: "Horon Village",
        0x0b: "Hidden (Stolen) Treasure",
        0x0c: "Sunken City",
        0x0d: "Secrets of the Oracles",
        0x0e: "Inside the Houses",
        0x0f: "Fairy Fountain & Impa's Odd Arrival",
        0x10: "Get Essence",
        0x11: "File Select",
        0x12: "Heros Cave",
        0x13: "Level 1, Gnarled Root Dungeon (Aquamentus)",
        0x14: "Level 2, Snake's Remains (Dodongo)",
        0x15: "Level 3, Poison Moth's Lair (Mothula)",
        0x16: "Level 4, Dancing Dragon Dungeon (Gohma)",
        0x17: "Level 5, Unicorn's Cave (Digdogger)",
        0x18: "Level 6, Ancient Ruins (Manhandla)",
        0x19: "Level 7, Explorer's Crypt (Gleeok)",
        0x1a: "Level 8, Sword & Shield Maze (Medusa Head)",
        0x1b: "The Tower's Top Floor",
        0x1c: "Final Confrontation",
        0x1d: "Final Quest ~ The Room of Rites",
        0x1e: "Knowledge of the Maku Trees",
        0x1f: "Sadness",
        0x20: "Secret Maze on the Sea of No Return",
        0x21: "Evil Spreads Across the Land",
        0x22: "That Popular Subrosian Dance!",
        0x23: "Pirate's Gigue",
        0x24: "24",
        0x25: "The Pirate's Game",
        0x26: "Subrosian Living, Home and Market",
        0x27: "A Date with Rosa",
        0x28: "Welcome To Subrosia!",
        0x29: "Ending Theme 2 ~ Princess Zelda Rescued!",
        0x2a: "Ending Theme 1 ~ Din & Nayru Rescued!",
        0x2b: "Here Comes Maple!",
        0x2c: "Maple's Mad Dash!",
        0x2d: "Miniboss Battle!",
        0x2e: "Boss Battle!",
        0x2f: "Ladx Sideview",
        0x30: "30",
        0x31: "Just Another Mad Dash!",
        0x32: "Final Battles! ~ Vs. Veran 3 & The Dark Dragon",
        0x33: "Secret Battle 1 - Vs. Twinrova!",
        0x34: "Secret Battle 2 - Vs. Ganon!",
        0x35: "Samasa Desert",
        0x36: "Caves",
        0x37: "37",
        0x38: "Oracle's Finale 1",
        0x39: "Oracle's Finale 2",
        0x3a: "3a",
        0x3b: "3b",
        0x3c: "Syrup",
        0x3d: "The Windmill Theme",
        0x3e: "Rolling Ridge & Goron Mountain",
        0x3f: "Intro 1",
        0x40: "Intro 2",
        0x41: "41",
        0x42: "42",
        0x43: "43",
        0x44: "44",
        0x45: "45",
        0x46: "Ominous Message at Northern Peak & The Black Tower",
        0x47: "47",
        0x48: "48",
        0x49: "49",
        0x4a: "Credits & Staff Roll",
        0x4b: "4b",
    },
}
# the songs that loop and have at least two channels: the ones a level can get
LEVEL_SONGS = {
    "ages": [
        0x01, 0x02, 0x03, 0x04, 0x05, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x0f, 0x11, 0x12,
        0x13, 0x14, 0x15, 0x16, 0x17, 0x18, 0x19, 0x1a, 0x1b, 0x1c, 0x1d, 0x1e, 0x1f, 0x20, 0x21, 0x22,
        0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x29, 0x2a, 0x2b, 0x2c, 0x2d, 0x2e, 0x30, 0x31, 0x32, 0x33,
        0x34, 0x35, 0x36, 0x38, 0x39, 0x3c, 0x3e, 0x46, 0x4a,
    ],
    "seasons": [
        0x01, 0x02, 0x03, 0x04, 0x05, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x0f, 0x11, 0x12,
        0x13, 0x14, 0x15, 0x16, 0x17, 0x18, 0x19, 0x1a, 0x1b, 0x1c, 0x1d, 0x1e, 0x1f, 0x20, 0x21, 0x22,
        0x23, 0x25, 0x26, 0x27, 0x28, 0x29, 0x2a, 0x2b, 0x2c, 0x2d, 0x2e, 0x31, 0x32, 0x33, 0x34, 0x35,
        0x36, 0x38, 0x39, 0x3c, 0x3d, 0x3e, 0x46, 0x4a,
    ],
}
AUDIO_BANK = 0x39               # the driver and its tables; a song's data is in bank $39 + its first byte
FREQUENCIES = 0x4a22            # 87 words: the pitch register of each note
NUM_FREQUENCIES = 87
NOISE_TABLE = 0x4d38            # (note, envelope low nibble, noise setting) rows, $ff ends
WAVE_TABLE = 0x4d60             # pointers to the waveforms (16 bytes each)
NUM_WAVEFORMS = 0x2e
MUSIC_CHANNELS = (0, 1, 4, 6)   # square 1, square 2, wave, noise (the others are for sound effects)

RELEASE_PACE_1 = 0x0d           # WL3 release nibble (stored inverted) for a fade of pace 1
VIBRATO_SPEED = 0x20            # a full turn of WL3's triangle in 8 frames
SEMITONE_DOWN_12 = 0xf4         # the wave channel's notes reach an octave below WL3's lowest key


def _offset(bank: int, addr: int) -> int:
    return bank * 0x4000 + (addr - 0x4000)


def _word(rom: bytes, at: int) -> int:
    return rom[at] | rom[at + 1] << 8


def song_channels(rom: bytes, sound_pointers: int, song: int):
    """-> (bank of the song's data, [(channel, address), ...]); music channels only."""
    e = _offset(AUDIO_BANK, sound_pointers) + 3 * song
    bank = AUDIO_BANK + rom[e]
    p = _offset(AUDIO_BANK, _word(rom, e + 1))
    out = []
    while rom[p] != 0xff and len(out) < 8:
        out.append((rom[p] & 0x0f, _word(rom, p + 1)))
        p += 3
    if not out or any(c not in MUSIC_CHANNELS for c, _ in out):
        raise ValueError("sound %d is not music" % song)
    return bank, out


def flatten(rom: bytes, bank: int, addr: int, channel: int):
    """Read one channel to its end. -> (events, loop_index or None).
    Events: ('note', note byte, frames, state) / ('rest', frames, state) /
    ('wait', frames): a wait keeps whatever sounds. state is a dict of the
    channel's settings when the event starts."""
    events = []
    index_at = {}
    p = _offset(bank, addr)
    st = dict(vol=8, rise=0, fall=0, duty=0, vibrato=0)
    for _ in range(100000):
        if not 0 <= p < len(rom) - 2:
            raise ValueError("channel runs out of the ROM")
        index_at.setdefault(p, len(events))
        b = rom[p]
        if b == 0xfe:                                   # goto
            target = _offset(bank, _word(rom, p + 1))
            if target in index_at:
                return events, index_at[target]
            p = target
        elif b >= 0xf0:
            if b == 0xf0:
                if channel != 7:
                    raise ValueError("command $f0 (free pitch) is not translated")
                p += 2
            elif b == 0xf6:
                st = dict(st, duty=rom[p + 1])
                p += 2
            elif b == 0xf9:
                st = dict(st, vibrato=rom[p + 1])
                p += 2
            elif b in (0xf8, 0xfd):                     # pitch slide, detune: not translated
                p += 2
            elif b in (0xf1, 0xf2, 0xf3):
                p += 1
            else:                                       # $ff and its doubles: the channel ends
                return events, None
        elif b >= 0xe0:
            st = dict(st, rise=b & 7, fall=rom[p + 1] & 7)
            p += 2
        elif b >= 0xd0:
            if channel != 4:
                st = dict(st, vol=b & 0x0f)
            p += 1
        else:
            frames = rom[p + 1] or 256
            if b == 0x61 and channel < 6:
                events.append(('wait', frames))
            elif b == 0x60 and channel < 6:
                events.append(('rest', frames, st))
            else:
                events.append(('note', b, frames, st))
            p += 2
    raise ValueError("channel does not end")


def noise_table(rom: bytes):
    """-> {note byte: (envelope low nibble, noise setting)}"""
    out = {}
    p = _offset(AUDIO_BANK, NOISE_TABLE)
    while rom[p] != 0xff and len(out) < 64:
        out[rom[p]] = (rom[p + 1], rom[p + 2])
        p += 3
    return out


def waveform(rom: bytes, number: int) -> bytes:
    if number >= NUM_WAVEFORMS:
        raise ValueError("waveform %d does not exist" % number)
    p = _offset(AUDIO_BANK, _word(rom, _offset(AUDIO_BANK, WAVE_TABLE) + 2 * number))
    return bytes(rom[p:p + 16])


def _frequency(rom: bytes, index: int) -> int:
    return _word(rom, _offset(AUDIO_BANK, FREQUENCIES) + 2 * index)


def _vibrato(rom: bytes, index: int, setting: int):
    """Oracle vibrato byte at a note (index into the pitch table) ->
    (WL3 delay in ticks, WL3 amplitude). The Oracles move the pitch register
    by up to 2 * depth; WL3 moves the pitch by up to 4 * amplitude / 256 of
    the way to the next semitone, which is `step` register units away."""
    depth = setting & 0x0f
    if not depth:
        return 0, 0
    step = 1
    if index + 1 < NUM_FREQUENCIES:
        step = max(1, _frequency(rom, index + 1) - _frequency(rom, index))
    return (setting >> 4) * 2, max(1, min(255, round(128 * depth / step)))


class _Writer:
    """Writes one WL3 channel."""

    def __init__(self, channel: int):
        self.channel = channel
        self.out = bytearray()
        self.state = {}              # what the WL3 channel is set to now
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
        if self.channel == 4:
            self.out += bytes([_w.CMD_WAVE, _w.INSTRUMENT_WAVE, 0xbd, SEMITONE_DOWN_12])
            self._sub('release', _w.SUB_RELEASE, 0x0f)
        elif self.channel == 6:
            self.out += bytes([_w.CMD_WAVE, _w.INSTRUMENT_NOISE, _w.CMD_VIBRATO_OFF, 1])
            self._sub('attack', _w.SUB_ATTACK, 0x0f)
            self._sub('release', _w.SUB_RELEASE, 0x0f)
            return
        else:
            self.out += bytes([_w.CMD_WAVE, _w.INSTRUMENT_PULSE1 if self.channel == 0
                               else _w.INSTRUMENT_PULSE2])
            self._sub('release', _w.SUB_RELEASE, RELEASE_PACE_1)
        self.out += bytes([0xc3, VIBRATO_SPEED, _w.CMD_VIBRATO_OFF, 0])

    def vibrato(self, delay: int, amplitude: int):
        if amplitude:
            self._set('delay', delay, [0xc4, delay])
        self._set('amplitude', amplitude, [0xc5, amplitude])

    def envelope(self, rise: int, fall: int):
        """rise / fall: the hardware envelope's pace, 0 = none."""
        self._sub('attack', _w.SUB_ATTACK, (~(rise << 1)) & 0x0f)
        self._sub('decay', _w.SUB_DECAY, (~(fall << 1)) & 0x0f)
        self._sub('sustain', _w.SUB_SUSTAIN, 0x0f if fall == 0 else 0x00)

    def timbre(self, value: int):
        self._sub('timbre', _w.SUB_TIMBRE, value)

    def play(self, key: int, velocity: int, ticks: int):
        if ticks in _w.NOTE_BYTE:
            self.out += bytes([_w.NOTE_BYTE[ticks], key, velocity])
            self.out += _w._waits(ticks)
        else:
            self.out += bytes([_w.CMD_NOTE_HELD, key, velocity])
            self.out += _w._waits(ticks)
            self.out += bytes([_w.CMD_NOTE_OFF, key])

    def wait(self, ticks: int):
        self.out += _w._waits(ticks)


def _spans(events, loop_index, channel: int):
    """Join each note with the events that let it ring on. -> (spans, loop
    span index or None); a span is ('note', note byte, frames, state) or
    ('rest', frames). A note rings through waits; on the square channels also
    through a rest when it has a fall of its own (the rest then does nothing);
    on the noise channel until the next drum. It never rings across the loop
    point."""
    spans = []
    loop_span = None
    for i, ev in enumerate(events):
        if i == loop_index:
            loop_span = len(spans)
        fresh = i == loop_index or not spans
        last = spans[-1] if spans else None
        if ev[0] == 'note':
            spans.append(['note', ev[1], ev[2], ev[3]])
            continue
        frames = ev[1]
        rings = (ev[0] == 'wait'
                 or (channel in (0, 1) and last is not None and last[0] == 'note' and last[3]['fall'])
                 or channel == 6)
        if not fresh and last[0] == 'note' and rings:
            last[2] += frames
        elif not fresh and last[0] == 'rest':
            last[1] += frames
        else:
            spans.append(['rest', frames])
    if loop_index is not None and loop_span is None:
        loop_span = len(spans)
    return spans, loop_span


def convert_song(rom: bytes, sound_pointers: int, song: int, base_addr: int, alloc_wave):
    """-> (bytes to put at base_addr, header offset, channel count, loops) in
    WL3's song format. alloc_wave(16 bytes) -> the WL3 timbre of a waveform
    slot holding them, or None when there is no slot left."""
    bank, chans = song_channels(rom, sound_pointers, song)
    noises = noise_table(rom)
    blob = bytearray()
    starts = []
    loops = False
    for channel, addr in chans:
        events, loop_index = flatten(rom, bank, addr, channel)
        if channel == 6:                      # a row of the noise table, or it is a rest
            events = [ev if ev[0] != 'note' or ev[1] in noises else ('wait', ev[2]) for ev in events]
        if not any(ev[0] == 'note' for ev in events):
            continue                          # a channel that never plays
        spans, loop_span = _spans(events, loop_index, channel)
        w = _Writer(channel)
        w.setup()
        if not starts:
            w.out += bytes([_w.CMD_TEMPO, _w.WL3_TICK])
        for i, span in enumerate(spans):
            if i == loop_span:
                w.loop_at = len(w.out)
                w.setup()
            if span[0] == 'rest':
                w.wait(span[1])
                continue
            _, note, frames, st = span
            if channel == 6:
                low, setting = noises[note]
                if not st['vol']:
                    w.wait(frames)
                    continue
                w.timbre(_w.TIMBRE_NOISE | (setting >> 3 & 1))
                w._sub('decay', _w.SUB_DECAY, (~((low & 7) << 1)) & 0x0f)
                w._sub('sustain', _w.SUB_SUSTAIN, 0x0f if low & 7 == 0 else 0x00)
                w.play(_w.noise_key(setting), 2 * st['vol'] + 1, frames)
            elif channel == 4:
                if note >= NUM_FREQUENCIES:
                    raise ValueError("wave note $%02x has no pitch" % note)
                timbre = alloc_wave(waveform(rom, st['duty']))
                if timbre is None:
                    raise ValueError("no waveform slot left")
                w.timbre(timbre)
                w.vibrato(*_vibrato(rom, note, st['vibrato']))
                w.play(_w.KEY_C0 + note, 31, frames)       # with the -12 set in setup()
            else:
                index = note - 12
                if not 0 <= index < NUM_FREQUENCIES or not st['vol']:
                    w.wait(frames)                         # no such pitch, or silent
                    continue
                w.timbre((0 if channel == 0 else 8) | (st['duty'] & 3))
                w.envelope(st['rise'], st['fall'])
                w.vibrato(*_vibrato(rom, index, st['vibrato']))
                w.play(_w.KEY_C0 + index, 2 * st['vol'] + 1, frames)
        start = base_addr + len(blob)
        if loop_span is not None:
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
        raise ValueError("song %d has no notes" % song)
    header_at = len(blob)
    blob += bytes([len(starts), 2 if loops else 0])
    for s in starts:
        blob += bytes([s & 0xff, s >> 8])
    return bytes(blob), header_at, len(starts), loops
