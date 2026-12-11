---
title: "BWV 601 for Music 5000: the write-up"
---

*22 November 2026, revised 8 December 2026 · acheton1984*

## What it is

BWV 601 for Music 5000 plays Bach's Advent chorale prelude *Herr Christ, der einig Gotts Sohn* on a Hybrid Music 5000, voiced as a small church organ and driven directly from 6502 code rather than through AMPLE. It runs on a 32K Model B with DFS and a Music 5000, boots with Shift-Break, and plays for about a minute and a half: 94 seconds of music, then the last chord dies away.

There are two versions:

| Version | What it adds | Files on the disc |
|---|---|---|
| v1 | A fixed full registration (principal chorus with mixture, 16′ Posaune in the pedal), cathedral-style decays, a live level meter and a teletext Bach while it loads | `!BOOT`, `BWV601` |
| v2 | Twelve drawknobs (ten stops, a tremulant and a coupler), each switched on and off from the keyboard, four pistons on the red keys, play-again at the end | `!BOOT`, `BWV601`, `BACH`, `B601DAT` |

The Music 5000 makes the sound, but the 6502 does the organ-building. Whenever you pull out or push in a stop, it revoices the organ on the fly from a handful of basic stop sounds, mixing fresh wavetables mid-piece. It also gives every note an artificial dying-away after release, so the music hangs in the air as if in a large church. And it does all this while keeping time to 5 ms, without interrupting the music.

The code was written by Claude (AI). It has been run in three emulators (beebium, B-Em and MAME) and should work on real hardware.

## The Music 5000 in brief

The Music 5000 is a small fixed-program DSP built from TTL, and everything here relies on how it actually behaves, as worked out from the 1984 schematic in beebium's `docs/music5000/hardware-model.md`.

- **16 channels at 46,875 Hz.** A 12 MHz clock, halved, runs eight steps per channel, sixteen channels per frame.
- **2 KB of write-only RAM.** It holds fourteen 128-byte wavetables and two banks of channel registers. The BBC writes through FRED/JIM: a page number to `&FCFF`, then bytes to `&FD00`-`&FDFF`. The registers live in page `&3E`.
- **Each channel** has a 24-bit phase accumulator, a wave number, an amplitude, a stereo position (seven positions, made by switching its output between left and right) and a modulation bit, which isn't used here.
- **Samples are logarithmic:** a sign bit and a 7-bit log magnitude, sixteen steps to 6 dB. Volume is an *addition* in the log domain, and the AM6070 DAC turns the result back into a current.
- **Volume changes only take effect when the waveform wraps.** Start every wavetable at a zero crossing and amplitude changes never click. The player depends on this.
- **A fourth-order analogue filter** follows the DAC, 3 dB down at about 2.1 kHz. It's severe, but it is a large part of the board's warm sound.

## Voicing an organ on 16 channels

The central trick is that a whole registration fits in one wavetable, so every note costs one channel however many stops are drawn.

- **Stops are harmonics.** A pipe organ is an additive synthesiser: an 8′ stop is a fundamental and its overtones, a 4′ starts an octave up, a Nazard 2⅔′ is the third harmonic, a Mixture is a cluster of high ones. Adding the drawn stops' harmonics together gives one 128-sample waveform for the whole manual, and another for the pedal.
- **The pedal is an octave down.** Pedal notes sound at 16′ pitch, so the Subbass is the fundamental, the pedal Principal 8′ its second harmonic, and the Posaune 16′ a dense, slowly falling reed series on top.
- **Small imperfections.** Each pipe has a fixed random detuning of up to ±1.5 cents. Notes sit left or right of centre by pitch, as on an organ's C and C♯ chests, with the pedal in the middle.
- **Cathedral decays.** The board has no reverb, so released notes carry on: the level drops about 10 dB in the first 40 ms, then fades at roughly 13 dB a second, a little faster towards the end, and is gone in under 3 seconds. Spare channels carry these tails, and the long fade does most of the work of suggesting a building.
- **What I took out.** v1 has a short, bright "chiff" at the start of each manual note. It suits soft flutes, not a full chorus, so v2 leaves it out. Two manual reeds, a Trompete and a Krummhorn, were also built and tried, and set aside: the little instrument is beefy enough without them.

## The player

The player is about 1.3 KB of 6502 running off the User VIA's timer 1, free-running at 200 ticks a second. It makes about 3,200 register writes a second. By a count of instruction cycles, each tick's work takes roughly a third of the CPU, most of it in stepping the envelopes and drawing the level meter.

Each 5 ms tick:

1. Reads the keyboard (v2) and acts on any stop, piston or SPACE.
2. Counts down the length of each sounding note and moves finished ones into their decay.
3. Starts any notes now due: three frequency writes, a wave number and a stereo position.
4. Steps every channel's envelope (a 30 ms attack, 60 ms in the pedal, or the two-stage decay) and writes its amplitude. Because volume is logarithmic, every envelope step is an addition or subtraction, never a multiply.
5. Updates the level meter.

The score is 708 notes at four bytes each: delay since the previous note, key (pedal flagged in the top bit), and a 14-bit length with the part in the top two bits. Tempo is 54 crotchets a minute with a ritardando over the last five beats, all baked into the tick counts.

**Four channels per part.** Soprano, alto, tenor and pedal each own four channels. A new note takes a free one in its group, or the quietest decaying tail. That keeps the parts apart and makes the Voices meter readable: sixteen bars in four labelled groups, each bar's height showing its channel's level, turning red while its note dies away.

## v2: drawknobs and live wavetable recalculation

In v2 the organ is playable, and the BBC Micro recalculates it live. Each stop has a key and the red keys are pistons. Every time a stop is drawn or retired (switched on or off), the 6502 rebuilds that division's wavetable from scratch while the music carries on: a 1980s 8-bit machine voicing its own organ in real time.

| Key | Stop | Key | Stop |
|---|---|---|---|
| 1 | Principal 8′ | 5 | Octave 2′ |
| 2 | Gedackt 8′ | 6 | Nazard 2⅔′ |
| 3 | Octave 4′ | 7 | Mixture III |
| 4 | Rohrflöte 4′ | 8 | Tremulant |

| Key | Stop | Key | Stop |
|---|---|---|---|
| Q | Subbass 16′ | E | Posaune 16′ |
| W | Principal 8′ (pedal) | R | Manual to Pedal |

f0 gives Flutes, f1 Chorus, f2 Full (the v1 sound) and f9 Off. SPACE starts the piece, and at the end it offers to play again, so each performance can have a different registration.

![The v2 screen, ready to play](img/BWV601v2_ready.png)

**How the live recalculation works.** Each stop is stored as a 128-byte linear waveform. Each manual stop also has a second copy laid out against the pedal's 16′ fundamental, so that through the coupler it sounds at its own pitch on pedal channels: 17 tables in all. When a stop changes, the 6502 adds the drawn stops into a 16-bit buffer, turns each sample into the board's log format through a 512-entry table, writes the new wavetable to the division's spare slot, and switches that division's channels over to it. The work is cut into short steps that run between timer ticks: clearing the buffer, adding one stop per step, converting, uploading and switching. Most take 1-2 ms; the conversion takes nearly 5 ms, so a tick can start a little late while a stop changes, but none is lost and the music never misses a beat. The swap happens at once, and there are no clicks.

**It behaves like an organ.** Drawing more stops makes it louder, as on the real thing: through the board's filter, a single flute stop is about 4-8 dB quieter than Full. With nothing drawn, a division is silent. The coupler mixes the manual's stops into the pedal's waveform, so pedal notes still cost one channel each.

**The tremulant** varies the manual channels' amplitude by ±3 log steps (about ±1.1 dB) at 4.4 Hz. It's on the generous side, more parish than Arnstadt.

## Bach on the screen

While it loads, a full-screen teletext Bach looks on with faint disapproval, in cyan.

![The loading screen](img/BWV601_loading_screen_bach.png)

He's an original bust drawn on the MODE 7 graphics grid: 78 by 72 blocks (2×3 per character cell) in contiguous cyan graphics, with "Please wait, setting up the organ..." across the empty top row and "Johann Sebastian Bach 1685-1750" beneath. The shapes are drawn and thresholded, and every facial line is then placed by hand. Getting him right took several rounds: a narrower face, a definite chin, lowered brows, and a short neckband in place of a long jabot that read as a goatee.

In v2 he is a 1,000-byte file loaded straight into screen memory at `&7C00`, so he appears almost instantly and stays for at least four seconds while the program assembles and loads its data.

## How it was tested

The detailed checks were done in beebium, built from source, with the disc booted and the Music 5000's own audio stream recorded. The discs have since also been run successfully in B-Em and MAME. The sound was compared against an independent Python model of the board.

- **The model** was written from beebium's hardware notes: phase accumulators, log samples, the log-domain amplitude add and its gate, amplitude latching at the wrap, the AM6070's decode and encode laws, stereo weights, and the analogue filter from its component values. Its filter matches the response figures in the notes to a tenth of a dB.
- **Agreement.** A beebium recording of an earlier v1 build, at 58 crotchets a minute, matched the model's render to within a dB across most of the spectrum (a spectrogram correlation of 0.93), and the piece ran 89.2 s against 89.0 s.
- **v2** was played through in beebium with keys pressed during the piece. The test confirmed that Flutes are quieter and darker than Full, that the Posaune adds weight, that the tremulant shows as a clear 4.4 Hz modulation only when drawn, and that stop changes cause no clicks.
- **Bugs found that way:** two branches out of range in the inline assembler, a constant called `DEFP%` that BASIC read as `DEF`, and a missing `CLS` token in my own tokeniser. Hearing the result also exposed the "chiff" vowel effect, which v2 leaves out, and a pedal line too soft to follow, since fixed.

It hasn't been tried on a real Music 5000 yet. Reports welcome.

## Credits

Score: the Mutopia Project's public-domain edition of BWV 601, typeset by Urs Metzger. Hardware analysis and the emulator: Rob Smallshire's beebium and its Music 5000 documentation. The Music 5000 itself: Chris Jordan and Hybrid Technology. Code and voicing: Claude, from my direction.
