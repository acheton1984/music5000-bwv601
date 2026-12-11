# BWV 601 for Music 5000: https://github.com/acheton1984/music5000-bwv601
# Copyright (c) 2026 acheton1984. MIT licence: see LICENSE in the repository.
# Code written by Claude (AI) from the author's ideas, ears and direction.
"""A behavioural model of the Hybrid Music 5000, written from
beebium's docs/music5000/hardware-model.md (derived from the 1984 schematic).

Modelled:
  * 16 channels, 46875 Hz frame rate (12 MHz / 2 / 8 slots / 16 channels)
  * 24-bit phase accumulators; wave index = phase bits 23..17 (128 samples)
  * 14 wave tables of 128 bytes, sign (bit 7, 1 = positive) + 7-bit log magnitude
  * amplitude: 8-bit add in the log domain, gate shut unless m + a >= 128
  * amplitude latched into the phase RAM only at a phase wrap
  * disable / phase-set bit (freq lo bit 0): phase := frequency, never wraps
  * AM6070: right side decode law 2^C(2S+33)-33, left side encode law (+2^C)
  * stereo chopper as 6-slot left/right weights (positions 0..15)
  * output: each frame's DAC current is a short pulse, so the stream is
    zero-stuffed (keeping the images) and passed through the 4th-order
    analogue filter derived from the component values, then resampled.
Not modelled (not needed here): the modulation bank, invert, the 20 us
channel stagger, register-bank wave tables 14/15, host-write latency.
"""
import numpy as np
from scipy import signal

FS = 46875.0
NCH = 16

# left slots out of 6 for control positions 0..15 (hardware-model.md section 6)
LEFT_SLOTS = np.array([0] * 8 + [6, 6, 6, 5, 4, 3, 2, 1])

# AM6070 laws, indexed by 7-bit magnitude code (chord = bits 6..4, step = bits 3..0)
_codes = np.arange(128)
_C, _S = _codes >> 4, _codes & 15
DECODE = (2.0 ** _C) * (2 * _S + 33) - 33          # right side, 0..8031
ENCODE = DECODE + 2.0 ** _C                         # left side, 1..8159


def linear_to_log_byte(x):
    """Convert linear samples in [-1, 1] to Music 5000 wave bytes.
    Chooses the magnitude code whose decode current is nearest."""
    x = np.asarray(x, dtype=float)
    target = np.abs(x) * DECODE[-1]
    code = np.abs(target[:, None] - DECODE[None, :]).argmin(axis=1)
    sign = (x >= 0).astype(int) << 7
    return (sign | code).astype(np.uint8)


class Music5000:
    def __init__(self):
        self.wave = np.zeros((14, 128), dtype=np.uint8)
        self.freq = np.zeros(NCH, dtype=np.int64)      # 24-bit incl. bit 0
        self.wavesel = np.zeros(NCH, dtype=np.int64)
        self.amp_reg = np.zeros(NCH, dtype=np.int64)   # register value
        self.amp_lat = np.zeros(NCH, dtype=np.int64)   # latched in phase RAM
        self.ctrl = np.full(NCH, 13, dtype=np.int64)   # position nibble
        self.phase = np.zeros(NCH, dtype=np.int64)

    # --- host-side register writes (what a 6502 driver would do) -------
    def set_freq(self, ch, hz):
        f = int(round(hz * (1 << 24) / FS)) & 0xFFFFFE  # keep bit 0 (disable) clear
        self.freq[ch] = f

    def set_amp(self, ch, a):
        self.amp_reg[ch] = int(np.clip(a, 0, 127))

    def set_wave(self, ch, n):
        self.wavesel[ch] = n

    def set_pos(self, ch, p):
        self.ctrl[ch] = p

    # --- run the DSP for n frames ----------------------------------------
    def run(self, n):
        t = np.arange(1, n + 1, dtype=np.int64)
        left = np.zeros(n)
        right = np.zeros(n)
        for ch in range(NCH):
            f = self.freq[ch]
            if f & 1:  # phase-set: phase := frequency every frame, no wraps
                ph = np.full(n, f & 0xFFFFFF, dtype=np.int64)
                wrapped = np.zeros(n, dtype=bool)
            else:
                acc = self.phase[ch] + f * t
                ph = acc & 0xFFFFFF
                prev = np.concatenate(([self.phase[ch]], acc[:-1]))
                wrapped = (acc >> 24) != (prev >> 24)
            # amplitude store: rewritten with the register value at each wrap
            if wrapped.any():
                amp = np.where(np.cumsum(wrapped) > 0, self.amp_reg[ch], self.amp_lat[ch])
                self.amp_lat[ch] = self.amp_reg[ch]
            else:
                amp = np.full(n, self.amp_lat[ch])
            self.phase[ch] = ph[-1]

            idx = (ph >> 17) & 127
            byte = self.wave[self.wavesel[ch], idx].astype(np.int64)
            sign = np.where(byte & 0x80, 1.0, -1.0)
            mag = (byte & 0x7F) + amp
            gate = mag >= 128
            code = np.clip(mag - 128, 0, 127)
            r = np.where(gate, DECODE[code], 0.0) * sign
            l = np.where(gate, ENCODE[code], 0.0) * sign
            ls = LEFT_SLOTS[self.ctrl[ch] & 15]
            left += l * ls / 6.0
            right += r * (6 - ls) / 6.0
        return left, right


# --- the analogue output stage ------------------------------------------------
def output_filter_poles(cap_stage=3.3e-9, cap_iv=22e-9):
    """Poles of the page-3 network. Stage 1: 15K || C real pole.
    Stage 2: unity-R unity-C Sallen-Key, K = 1.5 (Q = 1/(3-K)).
    I-to-V node: 937.5 ohm with 22 nF."""
    w1 = 1 / (15e3 * cap_stage)
    w0, q = w1, 1 / (3 - 1.5)
    wiv = 1 / (937.5 * cap_iv)
    return w0, q, w1, wiv


def analogue_filter_sos(fs, cap_stage=3.3e-9):
    w0, q, w1, wiv = output_filter_poles(cap_stage)
    # continuous-time transfer function, unity DC gain
    num = [w0 ** 2 * w1 * wiv]
    den = np.polymul(np.polymul([1, w0 / q, w0 ** 2], [1, w1]), [1, wiv])
    b, a = signal.bilinear(num, den, fs)
    return signal.tf2sos(b, a)


def to_audio(left, right, cap_stage=3.3e-9, up=8, out_fs=48000):
    """Zero-stuff the frame stream (the DAC current is a narrow pulse per
    frame, so its images are not sinc-attenuated), filter with the analogue
    network, then resample to out_fs."""
    from math import gcd
    hi_fs = FS * up
    sos = analogue_filter_sos(hi_fs, cap_stage)
    out = []
    for x in (left, right):
        z = np.zeros(len(x) * up)
        z[::up] = x * up
        y = signal.sosfilt(sos, z)
        g = gcd(int(hi_fs), out_fs)
        out.append(signal.resample_poly(y, out_fs // g, int(hi_fs) // g))
    return np.stack(out, axis=1)


if __name__ == "__main__":
    # check the filter against the figures in the appendix
    w0, q, w1, wiv = output_filter_poles()
    print("f0 %.0f Hz  Q %.3f  f1 %.0f Hz  fiv %.0f Hz" %
          (w0 / 2 / np.pi, q, w1 / 2 / np.pi, wiv / 2 / np.pi))
    num = [w0 ** 2 * w1 * wiv]
    den = np.polymul(np.polymul([1, w0 / q, w0 ** 2], [1, w1]), [1, wiv])
    for f in (1000, 2000, 3215, 5000, 10000, 20000, 23437.5):
        _, h = signal.freqs(num, den, [2 * np.pi * f])
        print("%7.0f Hz  %6.1f dB" % (f, 20 * np.log10(abs(h[0]))))
