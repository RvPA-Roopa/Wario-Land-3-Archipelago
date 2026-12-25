"""Hear a song without an emulator: the Adjuster's Play button.

The patched game's own sound driver is run from a ROM image by a small
Game Boy processor written here (only the processor and the memory the
driver touches; no screen, no timers, no interrupts), one call of
HandleSound per frame, as the game does it. Every value the driver writes
to the sound registers goes to a simple model of the four sound channels,
which makes the samples. Nothing is recorded and nothing is shipped: the
notes come from the ROM image the caller built from the player's own ROMs.

Plain Python only (the Archipelago install has no numpy and no emulator).

    wav = render(rom, 0x27)             # a WAV file's bytes
    play(wav) ... stop()
"""
import os
import struct
import sys
import tempfile

from .rom import HANDLE_SOUND_ADDR, INIT_AUDIO_ADDR, MUSIC_ID_HRAM

FRAMES_PER_SECOND = 59.7275
_Z, _N, _H, _C = 0x80, 0x40, 0x20, 0x10
_STOP = 0xFEA0                       # a return address nothing else uses


# ------------------------------------------------------------ the channels

_DUTY = ((0, 0, 0, 0, 0, 0, 0, 1), (1, 0, 0, 0, 0, 0, 0, 1),
         (1, 0, 0, 0, 0, 1, 1, 1), (0, 1, 1, 1, 1, 1, 1, 0))
# what a sound register reads back as: the bits that cannot be read are 1
_READ_MASK = bytes([0x80, 0x3F, 0x00, 0xFF, 0xBF, 0xFF, 0x3F, 0x00, 0xFF, 0xBF,
                    0x7F, 0xFF, 0x9F, 0xFF, 0xBF, 0xFF, 0xFF, 0x00, 0x00, 0xBF,
                    0x00, 0x00, 0x70]) + bytes([0xFF] * 9) + bytes(16)


def _noise_bits(width: int) -> list:
    """the noise channel's shift register, one full round of it: +1 / -1"""
    out, reg = [], 0x7FFF
    for _ in range(32767 if width == 15 else 127):
        bit = (reg ^ (reg >> 1)) & 1
        reg = (reg >> 1) | (bit << 14)
        if width == 7:
            reg = (reg & ~0x40) | (bit << 6)
        out.append(-1.0 if reg & 1 else 1.0)
    return out


_NOISE = {}


class _Channel:
    def __init__(self, kind: int):
        self.kind = kind                 # 0, 1 pulse; 2 wave; 3 noise
        self.on = False
        self.dac = False
        self.vol = 0
        self.start_vol = 0
        self.env_up = False
        self.env_period = 0
        self.env_timer = 0
        self.length = 0
        self.use_length = False
        self.freq = 0
        self.duty = 0
        self.phase = 0.0
        self.level = 0                   # wave: volume code 0-3
        self.poly = 0                    # noise: NR43
        self.pan = 1.0
        # sweep (the first pulse channel only)
        self.sweep = 0
        self.sweep_timer = 0
        self.sweep_on = False
        self.shadow = 0


class Apu:
    def __init__(self, rate: int):
        self.rate = rate
        self.reg = bytearray(0x30)       # $ff10-$ff3f as last written
        self.ch = [_Channel(i) for i in range(4)]
        self.power = True
        self.master = 1.0
        self.out = []
        self.seq_step = 0
        self.seq_left = rate / 512.0     # samples until the next sequencer step
        self.heard = False               # a channel has sounded
        self.quiet = 0                   # samples since one last did

    # -- registers
    def read(self, addr: int) -> int:
        i = addr - 0xFF10
        if i == 0x16:
            v = 0x70 | (0x80 if self.power else 0)
            for n, c in enumerate(self.ch):
                if c.on:
                    v |= 1 << n
            return v
        return self.reg[i] | _READ_MASK[i]

    def write(self, addr: int, v: int) -> None:
        i = addr - 0xFF10
        if i >= 0x20:                    # the wave channel's waveform
            self.reg[i] = v
            return
        if i == 0x16:
            self.power = bool(v & 0x80)
            if not self.power:
                for n in range(0x16):
                    self.reg[n] = 0
                for c in self.ch:
                    c.on = c.dac = False
            return
        if not self.power:
            return
        self.reg[i] = v
        if i == 0x14:                    # NR50
            self.master = (((v >> 4) & 7) + (v & 7) + 2) / 16.0
            return
        if i == 0x15:                    # NR51
            for n, c in enumerate(self.ch):
                c.pan = (((v >> n) & 1) + ((v >> (n + 4)) & 1)) / 2.0
            return
        if i >= 0x14:
            return
        c = self.ch[i // 5]
        part = i % 5
        if part == 0:
            if c.kind == 0:
                c.sweep = v
            elif c.kind == 2:
                c.dac = bool(v & 0x80)
                if not c.dac:
                    c.on = False
        elif part == 1:
            if c.kind == 2:
                c.length = 256 - v
            else:
                c.duty = v >> 6
                c.length = 64 - (v & 0x3F)
        elif part == 2:
            if c.kind == 2:
                c.level = (v >> 5) & 3
            else:
                c.start_vol = v >> 4
                c.env_up = bool(v & 8)
                c.env_period = v & 7
                c.dac = bool(v & 0xF8)
                if not c.dac:
                    c.on = False
        elif part == 3:
            if c.kind == 3:
                c.poly = v
            else:
                c.freq = (c.freq & 0x700) | v
        else:
            if c.kind != 3:
                c.freq = (c.freq & 0xFF) | ((v & 7) << 8)
            c.use_length = bool(v & 0x40)
            if v & 0x80:
                self._trigger(c)

    def _trigger(self, c: _Channel) -> None:
        c.on = c.dac
        if c.length <= 0:
            c.length = 256 if c.kind == 2 else 64
        c.vol = c.start_vol
        c.env_timer = c.env_period or 8
        if c.kind >= 2:
            c.phase = 0.0
        if c.kind == 0:
            c.shadow = c.freq
            period, shift = (c.sweep >> 4) & 7, c.sweep & 7
            c.sweep_timer = period or 8
            c.sweep_on = bool(period or shift)
            if shift and self._swept(c) > 2047:
                c.on = False

    @staticmethod
    def _swept(c: _Channel) -> int:
        step = c.shadow >> (c.sweep & 7)
        return c.shadow - step if c.sweep & 8 else c.shadow + step

    # -- time
    def _sequencer(self) -> None:
        step = self.seq_step
        self.seq_step = (step + 1) & 7
        if not step & 1:                               # 256 a second: lengths
            for c in self.ch:
                if c.use_length and c.length > 0:
                    c.length -= 1
                    if c.length == 0:
                        c.on = False
        if step in (2, 6):                             # 128 a second: sweep
            c = self.ch[0]
            c.sweep_timer -= 1
            if c.sweep_timer <= 0:
                period = (c.sweep >> 4) & 7
                c.sweep_timer = period or 8
                if c.sweep_on and period:
                    new = self._swept(c)
                    if new > 2047:
                        c.on = False
                    elif c.sweep & 7:
                        c.shadow = c.freq = new
                        if self._swept(c) > 2047:
                            c.on = False
        if step == 7:                                  # 64 a second: envelopes
            for c in self.ch:
                if c.kind == 2 or not c.env_period:
                    continue
                c.env_timer -= 1
                if c.env_timer <= 0:
                    c.env_timer = c.env_period
                    if c.env_up and c.vol < 15:
                        c.vol += 1
                    elif not c.env_up and c.vol > 0:
                        c.vol -= 1

    def render(self, count: int) -> None:
        """add count samples of what the channels are doing now"""
        while count > 0:
            n = min(count, max(1, int(self.seq_left + 0.999)))
            self._chunk(n)
            count -= n
            self.seq_left -= n
            if self.seq_left <= 0:
                self.seq_left += self.rate / 512.0
                self._sequencer()

    def _chunk(self, n: int) -> None:
        buf = [0.0] * n
        rate = self.rate
        sounding = False
        for c in self.ch:
            if not c.on or not c.pan:
                continue
            kind = c.kind
            if kind < 2:
                if not c.vol or c.freq >= 2047:
                    continue
                amp = c.vol * c.pan * self.master
                step = 131072.0 / (2048 - c.freq) * 8 / rate
                if step >= 4:                          # above what the samples can carry
                    continue
                pat = [amp if bit else -amp for bit in _DUTY[c.duty]]
                ph = c.phase
                for i in range(n):
                    buf[i] += pat[int(ph) & 7]
                    ph += step
                c.phase = ph % 8
            elif kind == 2:
                if not c.level:
                    continue
                shift = c.level - 1
                wave = self.reg[0x20:0x30]
                gain = c.pan * self.master
                pat = []
                for byte in wave:
                    pat.append((((byte >> 4) >> shift) * 2 - (15 >> shift)) * gain)
                    pat.append((((byte & 15) >> shift) * 2 - (15 >> shift)) * gain)
                step = 65536.0 / (2048 - c.freq) * 32 / rate
                ph = c.phase
                for i in range(n):
                    buf[i] += pat[int(ph) & 31]
                    ph += step
                c.phase = ph % 32
            else:
                if not c.vol:
                    continue
                shift, div = c.poly >> 4, c.poly & 7
                if shift >= 14:
                    continue
                width = 7 if c.poly & 8 else 15
                bits = _NOISE.get(width)
                if bits is None:
                    bits = _NOISE[width] = _noise_bits(width)
                size = len(bits)
                amp = c.vol * c.pan * self.master
                step = 524288.0 / (div or 0.5) / (1 << (shift + 1)) / rate
                ph = c.phase
                for i in range(n):
                    buf[i] += bits[int(ph) % size] * amp
                    ph += step
                c.phase = ph % size
            sounding = True
        if sounding:
            self.heard = True
            self.quiet = 0
        else:
            self.quiet += n
        self.out.extend(buf)


# ----------------------------------------------------------- the processor

class Machine:
    """The Game Boy's processor and the memory a sound driver needs."""

    def __init__(self, rom: bytes, rate: int):
        self.rom = bytes(rom)
        self.banks = max(2, len(self.rom) // 0x4000)
        self.bank_at = 0x4000            # where the switched bank starts in the ROM, less $4000
        self.wram = bytearray(0x8000)
        self.wram_at = 0x1000 - 0xD000   # the same for the switched work RAM
        self.sram = bytearray(0x2000)
        self.high = bytearray(0x100)     # $ff00-$ffff
        self.high[0x70] = 0xF9
        self.r = [0] * 8                 # B C D E H L - A
        self.f = 0
        self.sp = 0xCFFF
        self.apu = Apu(rate)
        self._bank(1)

    def _bank(self, bank: int) -> None:
        bank %= self.banks
        self.bank_at = bank * 0x4000 - 0x4000

    def rd(self, a: int) -> int:
        if a < 0x4000:
            return self.rom[a]
        if a < 0x8000:
            return self.rom[self.bank_at + a]
        if a >= 0xFF00:
            if 0xFF10 <= a < 0xFF40:
                return self.apu.read(a)
            return self.high[a - 0xFF00]
        if a >= 0xE000:
            return 0xFF
        if a >= 0xD000:
            return self.wram[self.wram_at + a]
        if a >= 0xC000:
            return self.wram[a - 0xC000]
        if a >= 0xA000:
            return self.sram[a - 0xA000]
        return 0xFF

    def wr(self, a: int, v: int) -> None:
        if a >= 0xFF00:
            if 0xFF10 <= a < 0xFF40:
                self.apu.write(a, v)
            elif a == 0xFF70:
                bank = (v & 7) or 1
                self.wram_at = bank * 0x1000 - 0xD000
                self.high[0x70] = 0xF8 | (v & 7)
            else:
                self.high[a - 0xFF00] = v
        elif a >= 0xE000:
            pass
        elif a >= 0xD000:
            self.wram[self.wram_at + a] = v
        elif a >= 0xC000:
            self.wram[a - 0xC000] = v
        elif a >= 0xA000:
            self.sram[a - 0xA000] = v
        elif 0x2000 <= a < 0x3000:
            self._bank(v)

    def call(self, addr: int, limit: int = 400000) -> int:
        """run the routine at addr until it returns -> instructions run"""
        r, rd, wr = self.r, self.rd, self.wr
        f, sp, pc = self.f, self.sp, addr
        sp = (sp - 2) & 0xFFFF
        wr(sp, _STOP & 0xFF)
        wr(sp + 1, _STOP >> 8)
        count = 0
        while pc != _STOP:
            count += 1
            if count > limit:
                raise RuntimeError("the sound driver did not return")
            op = rd(pc)
            pc = (pc + 1) & 0xFFFF
            x = op >> 6
            z = op & 7
            y = (op >> 3) & 7
            if x == 1:                                 # ld r, r
                if op == 0x76:
                    raise RuntimeError("halt")
                v = rd((r[4] << 8) | r[5]) if z == 6 else r[z]
                if y == 6:
                    wr((r[4] << 8) | r[5], v)
                else:
                    r[y] = v
            elif x == 2 or (x == 3 and z == 6):        # arithmetic on a
                if x == 3:
                    v = rd(pc)
                    pc = (pc + 1) & 0xFFFF
                else:
                    v = rd((r[4] << 8) | r[5]) if z == 6 else r[z]
                a = r[7]
                if y == 0 or y == 1:
                    c = (f >> 4) & 1 if y else 0
                    res = a + v + c
                    f = (_H if (a & 15) + (v & 15) + c > 15 else 0) | (_C if res > 255 else 0)
                    res &= 255
                    if not res:
                        f |= _Z
                    r[7] = res
                elif y == 2 or y == 3 or y == 7:
                    c = (f >> 4) & 1 if y == 3 else 0
                    res = a - v - c
                    f = _N | (_H if (a & 15) - (v & 15) - c < 0 else 0) | (_C if res < 0 else 0)
                    res &= 255
                    if not res:
                        f |= _Z
                    if y != 7:
                        r[7] = res
                elif y == 4:
                    a &= v
                    r[7] = a
                    f = _H if a else _H | _Z
                else:
                    a = a ^ v if y == 5 else a | v
                    r[7] = a
                    f = 0 if a else _Z
            elif x == 0:
                if z == 0:
                    if y == 0:
                        pass
                    elif y == 1:                       # ld (nn), sp
                        at = rd(pc) | (rd(pc + 1) << 8)
                        pc = (pc + 2) & 0xFFFF
                        wr(at, sp & 255)
                        wr((at + 1) & 0xFFFF, sp >> 8)
                    elif y == 2:                       # stop
                        pc = (pc + 1) & 0xFFFF
                    else:                              # jr
                        d = rd(pc)
                        pc = (pc + 1) & 0xFFFF
                        if y == 3:
                            go = True
                        elif y == 4:
                            go = not f & _Z
                        elif y == 5:
                            go = f & _Z
                        elif y == 6:
                            go = not f & _C
                        else:
                            go = f & _C
                        if go:
                            pc = (pc + (d - 256 if d > 127 else d)) & 0xFFFF
                elif z == 1:
                    p = y >> 1
                    if y & 1:                          # add hl, rr
                        hl = (r[4] << 8) | r[5]
                        v = sp if p == 3 else (r[p * 2] << 8) | r[p * 2 + 1]
                        res = hl + v
                        f = (f & _Z) | (_H if (hl & 0xFFF) + (v & 0xFFF) > 0xFFF else 0) | \
                            (_C if res > 0xFFFF else 0)
                        r[4], r[5] = (res >> 8) & 255, res & 255
                    else:                              # ld rr, nn
                        lo, hi = rd(pc), rd(pc + 1)
                        pc = (pc + 2) & 0xFFFF
                        if p == 3:
                            sp = (hi << 8) | lo
                        else:
                            r[p * 2], r[p * 2 + 1] = hi, lo
                elif z == 2:
                    if y < 4:
                        at = (r[0] << 8) | r[1] if y < 2 else (r[2] << 8) | r[3]
                    else:
                        at = (r[4] << 8) | r[5]
                        nxt = (at + 1) & 0xFFFF if y < 6 else (at - 1) & 0xFFFF
                        r[4], r[5] = nxt >> 8, nxt & 255
                    if y & 1:
                        r[7] = rd(at)
                    else:
                        wr(at, r[7])
                elif z == 3:                           # inc / dec rr
                    p = y >> 1
                    d = -1 if y & 1 else 1
                    if p == 3:
                        sp = (sp + d) & 0xFFFF
                    else:
                        v = (((r[p * 2] << 8) | r[p * 2 + 1]) + d) & 0xFFFF
                        r[p * 2], r[p * 2 + 1] = v >> 8, v & 255
                elif z == 4 or z == 5:                 # inc / dec r
                    v = rd((r[4] << 8) | r[5]) if y == 6 else r[y]
                    if z == 4:
                        v = (v + 1) & 255
                        f = (f & _C) | (0 if v else _Z) | (0 if v & 15 else _H)
                    else:
                        v = (v - 1) & 255
                        f = (f & _C) | _N | (0 if v else _Z) | (_H if v & 15 == 15 else 0)
                    if y == 6:
                        wr((r[4] << 8) | r[5], v)
                    else:
                        r[y] = v
                elif z == 6:                           # ld r, n
                    v = rd(pc)
                    pc = (pc + 1) & 0xFFFF
                    if y == 6:
                        wr((r[4] << 8) | r[5], v)
                    else:
                        r[y] = v
                else:
                    a = r[7]
                    if y == 0:
                        c = a >> 7
                        a = ((a << 1) | c) & 255
                        f = _C if c else 0
                    elif y == 1:
                        c = a & 1
                        a = (a >> 1) | (c << 7)
                        f = _C if c else 0
                    elif y == 2:
                        c = a >> 7
                        a = ((a << 1) | ((f >> 4) & 1)) & 255
                        f = _C if c else 0
                    elif y == 3:
                        c = a & 1
                        a = (a >> 1) | ((f << 3) & 0x80)
                        f = _C if c else 0
                    elif y == 4:                       # daa
                        if f & _N:
                            if f & _C:
                                a = (a - 0x60) & 255
                            if f & _H:
                                a = (a - 6) & 255
                        else:
                            if f & _C or a > 0x99:
                                a = (a + 0x60) & 255
                                f |= _C
                            if f & _H or (a & 15) > 9:
                                a = (a + 6) & 255
                        f = (f & (_N | _C)) | (0 if a else _Z)
                    elif y == 5:
                        a ^= 255
                        f |= _N | _H
                    elif y == 6:
                        f = (f & _Z) | _C
                    else:
                        f = (f & _Z) | ((f ^ _C) & _C)
                    r[7] = a
            else:
                if z == 0:
                    if y < 4:                          # ret cc
                        flag = _Z if y < 2 else _C
                        if bool(f & flag) == bool(y & 1):
                            pc = rd(sp) | (rd((sp + 1) & 0xFFFF) << 8)
                            sp = (sp + 2) & 0xFFFF
                    elif y == 4:
                        wr(0xFF00 | rd(pc), r[7])
                        pc = (pc + 1) & 0xFFFF
                    elif y == 6:
                        r[7] = rd(0xFF00 | rd(pc))
                        pc = (pc + 1) & 0xFFFF
                    else:                              # add sp, d / ld hl, sp+d
                        n = rd(pc)
                        pc = (pc + 1) & 0xFFFF
                        f = (_H if (sp & 15) + (n & 15) > 15 else 0) | \
                            (_C if (sp & 255) + n > 255 else 0)
                        res = (sp + (n - 256 if n > 127 else n)) & 0xFFFF
                        if y == 5:
                            sp = res
                        else:
                            r[4], r[5] = res >> 8, res & 255
                elif z == 1:
                    if not y & 1:                      # pop
                        lo, hi = rd(sp), rd((sp + 1) & 0xFFFF)
                        sp = (sp + 2) & 0xFFFF
                        p = y >> 1
                        if p == 3:
                            r[7], f = hi, lo & 0xF0
                        else:
                            r[p * 2], r[p * 2 + 1] = hi, lo
                    elif y < 4:                        # ret / reti
                        pc = rd(sp) | (rd((sp + 1) & 0xFFFF) << 8)
                        sp = (sp + 2) & 0xFFFF
                    elif y == 5:
                        pc = (r[4] << 8) | r[5]
                    else:
                        sp = (r[4] << 8) | r[5]
                elif z == 2:
                    if y < 4:                          # jp cc
                        at = rd(pc) | (rd(pc + 1) << 8)
                        pc = (pc + 2) & 0xFFFF
                        flag = _Z if y < 2 else _C
                        if bool(f & flag) == bool(y & 1):
                            pc = at
                    elif y == 4:
                        wr(0xFF00 | r[1], r[7])
                    elif y == 6:
                        r[7] = rd(0xFF00 | r[1])
                    else:
                        at = rd(pc) | (rd(pc + 1) << 8)
                        pc = (pc + 2) & 0xFFFF
                        if y == 5:
                            wr(at, r[7])
                        else:
                            r[7] = rd(at)
                elif z == 3:
                    if y == 0:
                        pc = rd(pc) | (rd(pc + 1) << 8)
                    elif y == 1:                       # the $cb instructions
                        op = rd(pc)
                        pc = (pc + 1) & 0xFFFF
                        z = op & 7
                        y = (op >> 3) & 7
                        x = op >> 6
                        v = rd((r[4] << 8) | r[5]) if z == 6 else r[z]
                        if x == 1:
                            f = (f & _C) | _H | (0 if v & (1 << y) else _Z)
                            continue
                        if x == 2:
                            v &= ~(1 << y)
                        elif x == 3:
                            v |= 1 << y
                        else:
                            if y == 0:
                                c = v >> 7
                                v = ((v << 1) | c) & 255
                            elif y == 1:
                                c = v & 1
                                v = (v >> 1) | (c << 7)
                            elif y == 2:
                                c = v >> 7
                                v = ((v << 1) | ((f >> 4) & 1)) & 255
                            elif y == 3:
                                c = v & 1
                                v = (v >> 1) | ((f << 3) & 0x80)
                            elif y == 4:
                                c = v >> 7
                                v = (v << 1) & 255
                            elif y == 5:
                                c = v & 1
                                v = (v >> 1) | (v & 0x80)
                            elif y == 6:
                                c = 0
                                v = ((v << 4) | (v >> 4)) & 255
                            else:
                                c = v & 1
                                v >>= 1
                            f = (_C if c else 0) | (0 if v else _Z)
                        if z == 6:
                            wr((r[4] << 8) | r[5], v)
                        else:
                            r[z] = v
                    elif y < 6:
                        raise RuntimeError("no instruction $%02x" % op)
                    # di / ei: there are no interrupts here
                elif z == 4 or (z == 5 and y == 1):    # call cc / call
                    at = rd(pc) | (rd(pc + 1) << 8)
                    pc = (pc + 2) & 0xFFFF
                    if z == 4:
                        if y > 3:
                            raise RuntimeError("no instruction $%02x" % op)
                        flag = _Z if y < 2 else _C
                        if bool(f & flag) != bool(y & 1):
                            continue
                    sp = (sp - 2) & 0xFFFF
                    wr(sp, pc & 255)
                    wr(sp + 1, pc >> 8)
                    pc = at
                elif z == 5:
                    if y & 1:
                        raise RuntimeError("no instruction $%02x" % op)
                    p = y >> 1                         # push
                    hi, lo = (r[7], f) if p == 3 else (r[p * 2], r[p * 2 + 1])
                    sp = (sp - 2) & 0xFFFF
                    wr(sp, lo)
                    wr(sp + 1, hi)
                else:                                  # rst
                    sp = (sp - 2) & 0xFFFF
                    wr(sp, pc & 255)
                    wr(sp + 1, pc >> 8)
                    pc = y * 8
        self.f, self.sp = f, sp
        return count


# ------------------------------------------------------------- the preview

def render(rom: bytes, music_id: int, seconds: float = 20.0, rate: int = 22050,
           stop=None) -> bytes:
    """Play the patched ROM's song music_id (its sound id) for up to this many
    seconds -> a WAV file's bytes (16 bit, one channel). A song that plays
    once ends where it ends; one that goes round is faded out. stop: a
    function that says True to give up (-> b"")."""
    gb = Machine(rom, rate)
    gb.call(INIT_AUDIO_ADDR)
    gb.wr(MUSIC_ID_HRAM, music_id >> 8)
    gb.wr(MUSIC_ID_HRAM + 1, music_id & 0xFF)
    apu = gb.apu
    per_frame = rate / FRAMES_PER_SECOND
    owed = 0.0
    ended = False
    for frame in range(int(seconds * FRAMES_PER_SECOND)):
        if stop is not None and not frame % 30 and stop():
            return b""
        gb.call(HANDLE_SOUND_ADDR)
        owed += per_frame
        apu.render(int(owed))
        owed -= int(owed)
        if apu.quiet > rate * 2.5:
            ended = True
            break
    out = apu.out
    if ended:
        del out[max(0, len(out) - apu.quiet + rate // 5):]
    else:
        fade = min(len(out), rate)
        start = len(out) - fade
        for i in range(fade):
            out[start + i] *= 1.0 - i / fade
    peak = max((abs(v) for v in out), default=0.0)
    scale = 26000.0 / max(peak, 20.0)
    data = struct.pack("<%dh" % len(out), *[int(v * scale) for v in out])
    return (b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " +
            struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16) +
            b"data" + struct.pack("<I", len(data)) + data)


# ------------------------------------------------------------ the speakers

_wav_path = ""
_player = None


def play(wav: bytes) -> None:
    """Start playing a WAV file's bytes, in place of whatever plays now."""
    global _wav_path, _player
    stop()
    if not _wav_path:
        _wav_path = os.path.join(tempfile.gettempdir(), "wl3_adjuster_preview_%d.wav" % os.getpid())
    with open(_wav_path, "wb") as f:
        f.write(wav)
    if sys.platform == "win32":
        import ctypes
        # SND_ASYNC | SND_NODEFAULT | SND_FILENAME
        ctypes.windll.winmm.PlaySoundW(_wav_path, None, 0x00020003)
        return
    import shutil
    import subprocess
    for tool in (("afplay",) if sys.platform == "darwin" else ("paplay", "aplay", "play")):
        if shutil.which(tool):
            _player = subprocess.Popen([tool, _wav_path], stdout=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL)
            return
    raise RuntimeError("no program found to play sound with")


def stop() -> None:
    """Stop what play() started."""
    global _player
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.winmm.PlaySoundW(None, None, 0)
    elif _player is not None:
        _player.terminate()
        _player = None


def forget() -> None:
    """Stop, and remove the file play() wrote."""
    stop()
    if _wav_path and os.path.exists(_wav_path):
        try:
            os.remove(_wav_path)
        except OSError:
            pass
