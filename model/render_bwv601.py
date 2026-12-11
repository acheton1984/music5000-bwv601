# BWV 601 for Music 5000: https://github.com/acheton1984/music5000-bwv601
# Copyright (c) 2026 acheton1984. MIT licence: see LICENSE in the repository.
# Code written by Claude (AI) from the author's ideas, ears and direction.
"""Render BWV 601 through the Music 5000 model, driven the way a 6502
player on a 200 Hz timer interrupt would drive it: register writes only."""
import sys
import numpy as np
import mido
from scipy.io import wavfile
from m5000 import Music5000, linear_to_log_byte, to_audio, FS, NCH

CTRL_HZ = 200
BLOCK = int(round(FS / CTRL_HZ))          # 234 frames per control tick
UNITS_PER_DB = 16 / 6.0206                # one octave of log magnitude = 16 codes

# ---------------------------------------------------------------- wavetables
def table(harmonics):
    n = np.arange(128)
    x = sum(a * np.sin(2 * np.pi * h * n / 128) for h, a in harmonics.items())
    return linear_to_log_byte(x / np.abs(x).max())

def add(*dicts):
    out = {}
    for d in dicts:
        for h, a in d.items():
            out[h] = out.get(h, 0) + a
    return out

principal8 = {1: 1.0, 2: .45, 3: .30, 4: .18, 5: .12, 6: .08, 7: .05, 8: .04, 9: .025, 10: .02}
rohrflote4 = {2: .55, 4: .06, 6: .03}
manual = add(principal8, rohrflote4)
# the first few ms of a flue pipe: upper partials speak before the fundamental settles
chiff = {h: a * (0.5 if h == 1 else 2.5) for h, a in manual.items()}
chiff.update({12: .06, 14: .04})
subbass16 = {1: 1.0, 2: .06, 3: .16, 5: .04}
gedackt8 = {2: .45, 4: .02, 6: .07}
pedal = add(subbass16, gedackt8)

# plenum: Principal 8', Octave 4', Octave 2', Mixture III (1 1/3', 1', 2/3')
octave4 = {2: .55, 4: .25, 6: .12, 8: .07, 10: .04}
octave2 = {4: .38, 8: .15, 12: .06}
mixture = {6: .30, 8: .26, 12: .20, 16: .10, 18: .06, 24: .05}
plenum = add(principal8, octave4, octave2, mixture)
plenum_chiff = {h: a * (0.5 if h == 1 else 1.8) for h, a in plenum.items()}
# pedal: Subbass 16', Principal 8', Posaune 16' (a reed: a dense, slowly falling series)
principal8_ped = {2: .55, 4: .2, 6: .1, 8: .05}
posaune16 = {h: .55 * h ** -0.75 * (1.0 if h % 2 else 0.85) for h in range(1, 31)}
pedal_full = add(subbass16, principal8_ped, posaune16)
if len(sys.argv) > 2 and sys.argv[2] == 'full':
    manual, chiff, pedal = plenum, plenum_chiff, pedal_full
    SUFFIX = '_plenum'
else:
    SUFFIX = ''

WAVE_MANUAL, WAVE_CHIFF, WAVE_PEDAL = 0, 1, 2

# ---------------------------------------------------------------- the score
def load_notes(path, final_hold_beats=2.0, rit_beats=5.0, rit_to=0.72, tempo_scale=1.0):
    mf = mido.MidiFile(path)
    tpb = mf.ticks_per_beat
    tempo = next(m.tempo for m in mf.tracks[0] if m.type == 'set_tempo')
    notes = []
    for ti, tr in enumerate(mf.tracks[1:], start=1):
        tick, on = 0, {}
        for m in tr:
            tick += m.time
            if m.type == 'note_on' and m.velocity > 0:
                on[m.note] = tick
            elif m.type in ('note_off', 'note_on') and m.note in on:
                notes.append((on.pop(m.note) / tpb, tick / tpb, m.note, tr.name.rstrip(':')))
    end = max(n[1] for n in notes)
    # time warp: steady tempo, then a ritardando over the last few beats
    spb = tempo / 1e6 * tempo_scale
    def t(b):
        r0 = end - rit_beats
        if b <= r0:
            return b * spb
        x = min(b, end) - r0
        # local tempo falls linearly from 1 to rit_to: integrate 1/tempo
        k = (1 - rit_to) / rit_beats
        extra = -np.log(1 - k * x) / k
        return r0 * spb + extra * spb + max(0, b - end) * spb / rit_to
    out = []
    for b0, b1, p, v in notes:
        if b1 >= end - 1e-6:
            b1 = end + final_hold_beats
        out.append((t(b0), t(b1) - 0.012, p, v))   # a hair of articulation
    return sorted(out)

# ---------------------------------------------------------------- the player
class Voice:
    def __init__(self):
        self.state = 'free'   # 'on', 'tail', 'free'
        self.amp = 0.0
        self.age = 0

def render(notes, seed=601):
    rng = np.random.default_rng(seed)
    tuning = rng.uniform(-1.5, 1.5, 128)       # fixed per pipe, in cents
    m = Music5000()
    m.wave[WAVE_MANUAL] = table(manual)
    m.wave[WAVE_CHIFF] = table(chiff)
    m.wave[WAVE_PEDAL] = table(pedal)

    voices = [Voice() for _ in range(NCH)]
    total = notes[-1][1] + 7.0
    nblocks = int(total * CTRL_HZ) + 1
    L, R = [], []
    ev_on = sorted(notes, key=lambda n: n[0])
    ev_off = sorted(notes, key=lambda n: n[1])
    i_on = i_off = 0
    peak_busy = 0
    stolen = 0
    for blk in range(nblocks):
        now = blk / CTRL_HZ
        # note offs: into the release tail
        while i_off < len(ev_off) and ev_off[i_off][1] <= now:
            n = ev_off[i_off]; i_off += 1
            for ch, v in enumerate(voices):
                if v.state == 'on' and v.note == n:
                    v.state, v.t_off = 'tail', now
        # note ons
        while i_on < len(ev_on) and ev_on[i_on][0] <= now:
            n = ev_on[i_on]; i_on += 1
            t0, t1, p, part = n
            free = [c for c, v in enumerate(voices) if v.state == 'free']
            if free:
                ch = free[0]
            else:
                tails = [c for c, v in enumerate(voices) if v.state == 'tail']
                ch = min(tails, key=lambda c: voices[c].amp)
                stolen += 1
            v = voices[ch]
            v.state, v.note, v.t_on = 'on', n, now
            is_ped = part == 'P'
            v.is_ped = is_ped
            sounding = p - 12 if is_ped else p          # Subbass 16' sounds an octave down
            hz = 440.0 * 2 ** ((sounding - 69 + tuning[p] / 100) / 12)
            m.set_freq(ch, hz)
            m.set_wave(ch, WAVE_PEDAL if is_ped else (WAVE_CHIFF if True else WAVE_MANUAL))
            # pipes on C and C# chests stand on opposite sides of the case
            m.set_pos(ch, 13 if is_ped else (12 if p % 2 == 0 else 14))
            v.full = 113 if is_ped else 110
            v.amp = v.full - 36
        # envelopes (software, in log units)
        for ch, v in enumerate(voices):
            if v.state == 'on':
                dt = now - v.t_on
                attack = 0.06 if v.is_ped else 0.03
                v.amp = v.full - 36 * max(0.0, 1 - dt / attack)
                if not v.is_ped and dt >= 0.022:
                    m.set_wave(ch, WAVE_MANUAL)
            elif v.state == 'tail':
                dt = now - v.t_off
                # the pipe stops quickly; the building carries on
                drop = 27 * min(1.0, dt / 0.04)
                decay = 34.0 * max(0.0, dt - 0.04)      # ~12.8 dB/s: ~60 dB in 4.7 s
                v.amp = v.full - drop - decay
                if v.amp < 1:
                    v.state, v.amp = 'free', 0
            m.set_amp(ch, int(round(v.amp)) if v.state != 'free' else 0)
        peak_busy = max(peak_busy, sum(v.state != 'free' for v in voices))
        l, r = m.run(BLOCK)
        L.append(l); R.append(r)
    print("channels in use at peak: %d of %d; tails stolen: %d" % (peak_busy, NCH, stolen))
    return np.concatenate(L), np.concatenate(R)

if __name__ == "__main__":
    notes = load_notes(sys.argv[1])
    print("%d notes, %.1f s" % (len(notes), notes[-1][1]))
    left, right = render(notes)
    np.save('frames.npy', np.stack([left, right]))
    for name, cap in (('original_filter', 3.3e-9), ('clone_filter', 1e-9)):
        y = to_audio(left, right, cap_stage=cap)
        y = y / np.abs(y).max() * 10 ** (-1 / 20)
        wavfile.write('bwv601_m5000%s_%s.wav' % (SUFFIX, name), 48000, (y * 32767).astype(np.int16))
        print(name, 'written')
