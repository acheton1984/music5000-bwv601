# BWV 601 for Music 5000: https://github.com/acheton1984/music5000-bwv601
# Copyright (c) 2026 acheton1984. MIT licence: see LICENSE in the repository.
# Code written by Claude (AI) from the author's ideas, ears and direction.
"""v2 data: stop waveforms (linear, signed 8-bit), the log table the 6502
uses to turn a mixed waveform into Music 5000 bytes, and everything else
the player loads from disc."""
import math
import sys
import numpy as np

from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'model'))
from m5000 import DECODE

N = 128

def wave(harmonics):
    n = np.arange(N)
    x = sum(a * np.sin(2 * np.pi * h * n / N) for h, a in harmonics.items())
    return x / np.abs(x).max()

def doubled(harmonics):
    """The same stop heard from a pedal key: the pedal table's base is 16'."""
    return {2 * h: a for h, a in harmonics.items()}

# --- the stops: (name on screen, harmonic recipe, relative loudness)
MANUAL = [
    ("1 Principal  8'", {1: 1, 2: .45, 3: .30, 4: .18, 5: .12, 6: .08, 7: .05, 8: .04, 9: .025, 10: .02}, 1.00),
    ("2 Gedackt    8'", {1: 1, 2: .04, 3: .12, 5: .03}, 0.70),
    ("3 Octave     4'", {2: 1, 4: .45, 6: .30, 8: .18, 10: .12, 12: .08}, 0.62),
    ("4 Rohrflote  4'", {2: 1, 4: .12, 6: .25, 10: .05}, 0.52),
    ("5 Octave     2'", {4: 1, 8: .40, 12: .25, 16: .12}, 0.45),
    ("6 Nazard 2 2/3'", {3: 1, 6: .15, 9: .08}, 0.36),
    ("7 Mixture   III", {6: 1, 8: .9, 12: .7, 16: .3, 18: .2, 24: .15}, 0.55),
]
TREMULANT = "8 Tremulant    "
PEDAL = [
    ("Q Subbass   16'", {1: 1, 2: .06, 3: .16, 5: .04}, 1.00),
    ("W Principal  8'", {2: 1, 4: .35, 6: .18, 8: .09}, 0.60),
    ("E Posaune   16'", {h: h ** -0.75 * (1.0 if h % 2 else 0.85) for h in range(1, 31)}, 1.00),
]
COUPLER = "R Man to Ped   "
COUPLER_LEVEL = 0.8

def tables(K):
    out = []
    for _, h, w in MANUAL:
        out.append(np.round(wave(h) * w * K))
    for _, h, w in MANUAL:
        out.append(np.round(wave(doubled(h)) * w * K * COUPLER_LEVEL))
    for _, h, w in PEDAL:
        out.append(np.round(wave(h) * w * K))
    return np.array(out, dtype=int)

# choose the scale so that every stop drawn at once stays inside the log table
K = 127
while True:
    T = tables(K)
    man_all = np.abs(T[0:7].sum(0)).max()
    ped_all = np.abs(T[7:17].sum(0)).max()
    if max(man_all, ped_all) <= 600 and np.abs(T).max() <= 127:
        break
    K -= 1
LOGMAX = 511

# magnitude 0..1023 -> 7-bit log code with the nearest AM6070 decode current
target = np.arange(LOGMAX + 1) * DECODE[-1] / LOGMAX
LOGTAB = np.abs(target[:, None] - DECODE[None, :]).argmin(axis=1).astype(np.uint8)

PISTONS = {  # f-key: (manual mask, pedal mask); manual bit 7 is the tremulant
    'f0 Flutes': (0b0001010, 0b011),
    'f1 Chorus': (0b0010101, 0b011),
    'f2 Full': (0b1010101, 0b111),
    'f9 Off': (0, 0),
}
DEFAULT_PISTON = 2

if __name__ == '__main__':
    print('K =', K, ' all-manual peak', man_all, ' pedal+coupler peak', ped_all)
    for name, h, w in MANUAL + PEDAL:
        print(name)
    for i, (name, _, _) in enumerate(MANUAL):
        print(name, 'alone: peak code', LOGTAB[np.abs(T[i]).max()])
    full = T[[0, 2, 4, 6]].sum(0)
    print('Full manual peak', np.abs(full).max(), 'code', LOGTAB[min(511, np.abs(full).max())])
