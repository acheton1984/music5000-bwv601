# How it works

Two parts: first, a light overview of how a BBC Micro drives a Music 5000 (this is what the 6502 player does); then a short account of how each script in the package works. For the player's code line by line, see `../listing/BWV601v2-annotated.txt`.

The hardware facts come from Rob Smallshire's analysis of the 1984 schematic (`docs/music5000/hardware-model.md` in the beebium repository, see the README's References), which is also what the Python model was written from. Nothing here has yet been checked on a real board.

---

## Part 1. Driving the Music 5000

### What the board is

A fixed-program DSP built from TTL logic, not a CPU. It runs by itself: you give it **wavetables** and per-channel settings, and it keeps 16 channels playing until you change them. AMPLE is the usual way of driving it from the BBC; this project skips AMPLE and writes the registers directly from 6502.

- **16 channels** at a frame rate of **46,875 Hz** (12 MHz clock, halved, 8 steps per channel, 16 channels per frame).
- **2K of write-only RAM** on the board. You can never read it back, so the player keeps its own copy of anything it needs.
- A **DAC and a steep analogue filter** at the output: a 4th-order low-pass, 3 dB down at about 2.1 kHz. It is a big part of the board's warm sound and it removes most harmonics of high notes.

### How the BBC reaches it: FRED and JIM

The board sits in the 1 MHz bus page "JIM", paged by a register in "FRED":

| Address | What |
| --- | --- |
| `&FCFF` | **Page register.** The board answers when its upper nibble is 3; the low nibble picks which 256-byte page of its RAM appears in JIM. |
| `&FD00`-`&FDFF` | **JIM window:** the selected page of board RAM. *Write only.* |

The three pages that matter:

| Page | Holds |
| --- | --- |
| `&3E` | **Channel registers** (this one is left selected while the music plays) |
| `&30` | Wave RAM: wave slots 0 and 1 (128 bytes each, at `&FD00` and `&FD80`) |
| `&32` | Wave RAM: wave slots 2 and 3 |

(Waves 0-13 exist in all; v2 uses four, two for the manual and two for the pedal, so a division can be rebuilt in the spare one.)

### Rules for talking to it

1. **Never read `&FCFF`.** A read loads the page register from the floating bus and deselects the board. Keep a copy in RAM (the player uses `&EE`).
2. **Space your writes.** A JIM write lands in about 2.4 µs. Two writes closer than that lose the first, and changing page before a pending write lands sends it to the wrong page. The player always leaves at least 6 µs.
3. **BREAK** zeroes the normal register bank, but not the page register, wave RAM or stored amplitudes.

### The channel registers (page `&3E`, indexed by channel 0-15)

| Address | Register |
| --- | --- |
| `&FD00 + ch` | Frequency, low byte (**bit 0 must be 0**: set, it puts the channel in phase-set mode and the phase never advances) |
| `&FD10 + ch` | Frequency, middle byte |
| `&FD20 + ch` | Frequency, high byte |
| `&FD50 + ch` | Wave number, in the top nibble |
| `&FD60 + ch` | Amplitude (**bit 7 must be 0**) |
| `&FD70 + ch` | Stereo position (low nibble; 0-7 are full right and 8-10 full left, then 11-15 move from 5/6 left through centre at 13 to 1/6 left; the player uses 12, 13 and 14) |

(There is also a modulation bank for ring-modulating channels; this project doesn't use it.)

### How a channel makes a note

Each channel has a **24-bit phase accumulator**. Every frame the 24-bit frequency value is added to it. The top 7 bits of the phase (bits 23-17) pick a sample from the selected 128-sample wavetable, with no interpolation. So:

- **Pitch:** `frequency = round(Hz × 2²⁴ / 46875)`, with bit 0 cleared. Example: A 440 is `&02672A`, written as low `&2A`, middle `&67`, high `&02`.
- **A wavetable is one cycle of the waveform in 128 steps.** The player plays that cycle round and round at the pitch you ask for, which is how a whole organ stop sounds like a pipe: put the harmonics in the table.

### Samples and volume are logarithmic

Each wave byte is a **sign bit** (bit 7, set = positive) and a **7-bit log magnitude**. The amplitude register is added to the magnitude in the log domain:

```
output code = magnitude + amplitude - 128     (silent if that is below 0)
```

So **volume is an addition, never a multiplication**, and 16 steps is 6 dB. A channel with amplitude 0 is silent; an amplitude of about 120 plays the table at nearly full level. The player's envelopes are therefore plain adds and subtracts. A DAC (the AM6070) turns the code back into a current.

**Amplitude changes only take effect when the channel's waveform wraps.** If every wavetable starts at a zero crossing, a change never clicks. The tables in this project are built that way (sums of sines that start at zero).

### Playing a note: what noteon% actually writes

1. Choose a free channel.
2. Frequency: three writes, `&FD00+ch`, `&FD10+ch`, `&FD20+ch`.
3. Wave number: `&FD50+ch` (the slot number in the top nibble).
4. Stereo position: `&FD70+ch`.
5. Amplitude: `&FD60+ch`, which then goes up in steps (the attack) every tick.

To end a note, step the amplitude down the other way (the decay) and, at zero, call the channel free.

To change a wavetable: write a *spare* wave slot with the new 128 bytes (select its wave RAM page first, then put the page register back to `&3E`), then rewrite the wave number of each channel using it. That is how v2 revoices the organ while playing.

### What the player does about time

The Music 5000 has no clock the host needs to follow; the 6502 just keeps its writes tidy. The player polls User VIA timer 1 (free-running, latch 4998, so every 5 ms) and does a tick's work: read keys, start and end notes, step 16 envelopes, write 16 amplitudes. That comes to roughly 3,200 register writes a second. The rest of the time it works through the wavetable rebuild job in small slices, which never overlap a tick because the timer is polled and not interrupt-driven.

---

## Part 2. How each tool works

### `score/make_midi.py`: Mutopia's file to MIDI

Reads the LilyPond file you downloaded, runs `convert-ly` on a copy to bring it up to the installed LilyPond (the Mutopia file is from 2006), keeps everything up to the last `\score` (the music: `sopran`, `alt`, `tenor`, `pedal`), and puts its own `\score` in place of the final one. That one maps each voice to a named staff (`S`, `A`, `T`, `P`), unfolds repeats, and writes MIDI at 58 crotchets a minute. LilyPond's MIDI output then has a tempo track followed by four named tracks, which is what the generators expect.

### `model/render_bwv601.py` and `load_notes()`: the MIDI as a time-ordered note list

`load_notes()` reads the MIDI with `mido`: the first track's tempo, then each named track's note-on and note-off times, in beats. It then applies the **time warp**: a steady tempo (scaled by `tempo_scale`, 58/54 for the real 54 crotchets a minute), then a ritardando over the last five beats (local tempo falling linearly to 0.72 of normal) and a held last chord, and converts to seconds. It returns `(start, end, key, part)` tuples. Both generators call it.

Run as a script it is also a **Python imitation of the 6502 player**: it steps through the piece in 5 ms blocks, allocates channels in a simplified way (it doesn't group them by part), applies envelopes in log units, drives the model (below), and writes WAVs. It's how the organ sounds were designed before a single line of 6502 existed, and its recipes are the v1-era ones.

### `model/m5000.py`: the Music 5000 in software

A behavioural model written from beebium's hardware notes. `Music5000.run(n)` simulates `n` frames:

- for each of 16 channels, add the frequency to a 24-bit phase, take bits 23-17 as the table index;
- latch the amplitude only when the phase wraps, as the hardware does;
- add magnitude and amplitude in the log domain and shut the gate below zero;
- convert through the AM6070's decode law (right) and encode law (left), and weight left and right by the stereo position.

`to_audio()` then makes the result audible: zero-stuff the frame stream 8×, run it through the analogue filter rebuilt from its component values (a 3,215 Hz pole pair with Q 0.667, plus real poles at 3,215 Hz and 7,717 Hz), and resample to 48 kHz. It also provides `linear_to_log_byte` and the decode laws the generators use for table conversion. It does **not** model BASIC, the assembler or the keyboard, which is why testing in an emulator matters.

### `v2/organ_data.py`: the stops

Each stop is a Python dict `{harmonic: strength}` plus a relative loudness. `wave()` sums sines at those harmonics over 128 points and normalises. For each manual stop it makes two tables: the stop itself, and a copy with every harmonic doubled (laid out against the pedal's 16' base, for the coupler); for each pedal stop, one. That is 17 tables, scaled by a constant `K` chosen so all the stops drawn at once sum to at most 600 (the log table clamps at 511). It also builds the 512-entry **log table** (each linear magnitude mapped to the 7-bit code with the nearest AM6070 decode current) and defines the pistons as bit masks.

### Voicing: how the pipes were made

"Voicing" here means choosing the numbers in `v2/organ_data.py`. The recipes are hand-chosen and tuned by ear in the manner of real pipe spectra; they were **not measured from real pipes**.

**The recipe.** Each stop is a set of harmonics with a strength each, and a loudness. Harmonic 1 is the pitch of an 8' stop; a 4' stop starts at harmonic 2, a 2' at 4, a Nazard 2⅔' is harmonic 3. The pedal table plays an octave down, so there harmonic 1 is the 16' pitch. `wave()` sums sines at those harmonics over 128 points and normalises the peak; the loudness weight then scales it.

| Stop | Recipe (harmonic: strength) | Meant to sound like |
| --- | --- | --- |
| Principal 8' | 1: 1, then a smooth roll-off (.45, .30, .18 ... .02 at the 10th) | the bright, singing core of an organ |
| Gedackt 8' | 1: 1, 3rd .12, 5th .03, even harmonics almost absent | a stopped flute, hollow and mild |
| Octave 4' | the Principal shape, an octave up | |
| Rohrfloete 4' | strong 2nd, with a distinct 6th (the 12th above) | a chimney flute's slightly nasal edge |
| Octave 2' | harmonics 4, 8, 12, 16 | |
| Nazard 2 2/3' | harmonic 3, with a little 6 and 9 | the colour stop |
| Mixture III | harmonics 6, 8, 12 (1 1/3', 1', 2/3') plus 16, 18, 24 | the glitter on top of the chorus |
| Subbass 16' | almost a pure sine (1: 1, 3rd .16) | the weight |
| Pedal Principal 8' | harmonics 2, 4, 6, 8 | what makes the pedal line audible |
| Posaune 16' | every harmonic 1-30, falling as h^-0.75, evens at 0.85 | a reed's dense, buzzy spectrum |

**Loudness.** Relative weights run from 1.0 (Principal, Subbass, Posaune) down to 0.36 (Nazard). One global scale `K` is then chosen so that all stops drawn at once stay inside the log table (peak sum of 600 or less, clamped at 511). So drawing more stops makes the organ louder, as on a real one, and a single soft flute comes out roughly 10-12 dB below the full chorus. The stops are mixed in the linear domain and converted to the board's log format afterwards, as the real sound would add.

**The coupler.** Each manual stop has a second copy with every harmonic doubled and scaled to 0.8. Mixed into the pedal table, it makes manual stops sound at their own pitch on pedal channels.

**Small imperfections.** Each key has a fixed random detune of up to +-1.5 cents (seed 601, so builds repeat). Notes alternate between slightly left and slightly right of centre (positions 12 and 14), standing in for an organ's C and C# chests; the pedal is centred. The tremulant is a +-3 log-step (about +-1.1 dB) wobble at 4.4 Hz on the manual only.

**What changed by ear.** v1 had a short bright "chiff" at the start of each note; through the filter it sounded like a vowel change ("ng-ah"), so it was dropped. A manual Trompete and Krummhorn were built and set aside. The pedal was too soft to follow until the 8' Principal was added.

**Limits.** The output filter is about 3 dB down at 2.1 kHz, so most high harmonics of upper notes don't come out; the Mixture and the Principal's upper harmonics tell mainly on low and middle notes. The Subbass alone is nearly inaudible on small speakers.

### `portrait/portrait.py`: the teletext Bach

A MODE 7 graphics cell is a 2×3 block of "sixels". The picture is 78 × 72 sixels (39 cells wide, 24 rows). The script: draws filled shapes (ellipses and polygons) at 8× resolution and thresholds them down; then draws the face detail line by line with Bresenham lines and single dots, in a fixed order so later shapes sit in front; then turns each 2×3 block into its teletext character (`&20` plus the weight of each lit sixel). Each row starts with the graphics-colour code (`&96` for cyan); row 0 is empty of picture, so it carries the "Please wait" message as magenta text instead; and a white caption row is added. The result is exactly 1,000 bytes of screen, which is why the disc just `*LOAD`s it to `&7C00`.

### `v2/gen_v2.py`: the builder

In order:

1. **Score to bytes.** `load_notes()` gives seconds; each note's start and end become 5 ms tick numbers. Each note becomes a 4-byte record (delay since the previous start, key with +128 for pedal, length low, length high with the part in the top two bits), and the list ends `0,&FF,0,0`.
2. **Frequency tables.** For every key (and every pedal key, an octave down) it computes the 24-bit frequency with a fixed random detune of up to ±1.5 cents (random seed 601, so builds are repeatable), split into low, middle and high tables.
3. **The other data.** Stop tables and log table from `organ_data.py`, meter graphics and heights, the tremulant sine table, status-line text, and the screen address of each drawknob, all concatenated into `B601DAT`. The offsets are recorded and written into the BASIC program as `name%=data%+offset`.

   The layout of `B601DAT` (byte offsets from the start of the file):

   | Offset | Contents |
   | --- | --- |
   | 0, 256, 512 | Frequency low, middle and high byte for each key (key = MIDI note, +128 for pedal, which sounds an octave down) |
   | 768 | The log table: 512 entries |
   | 1280 | Meter heights (amplitude to 0-9) |
   | 1408-1437 | Meter graphics characters |
   | 1438 | Tremulant table |
   | 1483-1502 | Key and piston masks |
   | 1503-1526 | Screen address of each drawknob |
   | 1527 | Three status lines (Ready, Playing, Fine) |
   | 1641 | The 17 stop tables, 128 signed bytes each |
   | 3817 | The score, ending `0,&FF,0,0` |

4. **The program.** The BASIC lines are built as Python strings, numbered in tens, with the 6502 player as text between `[OPT pass%` and `]`.
5. **The tokeniser.** BBC BASIC II stores a program as lines of `&0D`, line number high, line number low, line length, then the body, ending `&0D &FF`. In the body, keywords become single-byte tokens. `tokenise()` walks each line: strings and `&` hex numbers are copied as they are, `REM` and `DATA` copy the rest of the line, and uppercase runs that begin with a known keyword (the `TOKENS` table, longest first) become the token. Everything else is copied as text. It knows only the keywords the program uses.
6. **The disc writer.** `ssd()` builds a DFS image: sectors 0-1 are the catalogue, files are laid down from sector 2; each catalogue entry holds the name, directory `$`, 18-bit load, execution and length addresses and the start sector, sorted by descending start sector as DFS expects. The title, boot option 3 (`*EXEC !BOOT`) and sector count go in the header. The files are `!BOOT` (`CHAIN "BWV601"`), `BWV601` (load `&1900`, exec `&8023`), `BACH` (`&7C00`) and `B601DAT`.
7. It also writes the plain-text listing, `v2/BWV601v2.bas.txt`.

### `v1/gen_basic.py`: the first version

The same ideas in one file with no data files. The score and the portrait go into the BASIC program as lines of hex `DATA`; at start a small machine-code routine (`.unhex%`) turns each hex string into bytes, and BASIC procedures lay out the wavetables, upload them to the board with direct writes, and compute the frequency table. Much of this is therefore worked out on the BBC at load time, whereas v2 precomputes it on the PC and loads it from a data file.

### Testing

The discs have been run in beebium, B-Em and MAME. The detailed testing was in beebium: booting the discs with the Music 5000 enabled, pressing keys during the piece and listening to (and recording) the board's output, which was also compared with the Python model's rendering of the same piece. The scripts used for that are not part of this package; they depend on beebium's own tooling. The model can't catch mistakes in the BASIC, the assembler or the keyboard handling, so any change to the player needs trying out on an emulator or a real machine.
