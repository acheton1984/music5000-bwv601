# Building BWV 601 from source

This rebuilds the two discs (`discs/BWV601_v1.ssd` and `discs/BWV601_v2.ssd`) byte for byte. For what each piece does, see [HOW-IT-WORKS.md](HOW-IT-WORKS.md); for the 6502 player with comments, see the [annotated listing](../listing/BWV601v2-annotated.txt).

## What you need

- **Python 3** and four libraries: `pip install -r requirements.txt` (numpy, scipy, mido, Pillow). On Windows use `py` for `python3`.
- **LilyPond**, only to turn the score into MIDI: `pip install lilypond`.
- Any BBC emulator or machine with a Hybrid Music 5000, to play the result. No emulator is needed to build.

No BBC-side tools and no assembler are needed. The generators contain their own BBC BASIC II tokeniser and DFS disc writer, and the 6502 is assembled on the BBC by BASIC's inline assembler when the disc loads.

## Which tool makes which part

| Part | Made by | Tool |
| --- | --- | --- |
| The notes (`score/bwv601.midi`) | `score/make_midi.py`, from Mutopia's LilyPond file | LilyPond |
| The note data on the disc (inside `B601DAT`) | `v2/gen_v2.py` reads the MIDI | Python and mido |
| The organ stops (inside `B601DAT`) | `v2/organ_data.py` | Python and numpy |
| The teletext Bach (`BACH` on the disc) | `portrait/portrait.py` | Python, numpy and Pillow |
| The BASIC program and 6502 player (`BWV601` on the disc) | written as text inside `v2/gen_v2.py`, tokenised by it; the 6502 is assembled on the Beeb at load time | Python (BBC BASIC II on the Beeb) |
| The disc image | `v2/gen_v2.py` has its own DFS writer | Python |
| v1 | `v1/gen_basic.py` | Python |
| Audio renders (optional) | `model/render_bwv601.py`, through the Music 5000 model in `model/m5000.py` | Python, numpy and scipy |

## Rebuilding

**1. Get the score.** It is the Mutopia Project's public-domain edition by Urs Metzger (Mutopia-2006/05/23-770): <https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=770>. Download the **LilyPond file** (`bwv601.ly`). The file is for your own use and is not part of this repository: keep it somewhere outside the repository, or in `score/`, where `.gitignore` stops it being committed.

**2. Make the MIDI.**

```
python3 score/make_midi.py path/to/bwv601.ly
```

This brings the old file up to date with `convert-ly`, keeps Mutopia's music, swaps in a MIDI block that writes four tracks (S, A, T, P) at 58 crotchets a minute, and writes `score/bwv601.midi`.

**3. Build the discs.**

```
python3 v2/gen_v2.py        # v2/BWV601v2.ssd  (+ v2/BWV601v2.bas.txt, the BASIC listing)
python3 v1/gen_basic.py     # v1/bwv601_m5000.ssd  (+ v1/BWV601.bas)
```

The scripts find each other by their position in this folder, so they run from anywhere.

**4. Check them.** `python3 rebuild_and_check.py` builds both discs and compares them with the finished ones in `discs/`. With the same MIDI they come out byte for byte the same:

| Disc | MD5 |
| --- | --- |
| v1 `v1/bwv601_m5000.ssd` (100K, 40-track) | `f95d07beea3f56a067a479d5bb0e74f4` |
| v2 `v2/BWV601v2.ssd` (200K, 80-track) | `90cdeaaa55c245ee9eb1fe5f34c35969` |

If they differ, the MIDI is the likely culprit (a different LilyPond version or Mutopia revision). The generators print note and byte counts as they go: 708 notes, a 2,836-byte score, and for v2 a 10,862-byte program and a 6,653-byte data file.

## How it fits together

```
 Mutopia bwv601.ly --make_midi.py--> bwv601.midi
                                         |
 organ_data.py (stops) -----------+      |
 portrait.py (Bach) --------+     |      |
                            v     v      v
                       gen_v2.py  -->  BWV601v2.ssd:  !BOOT  BWV601  BACH  B601DAT
```

On the Beeb, `BWV601` (BBC BASIC II) loads `BACH` into screen memory, loads `B601DAT`, assembles about 1.3K of 6502 and calls it. The player polls User VIA timer 1 (200 ticks a second) and, every 5 ms, reads the keys, starts and ends notes, steps 16 channel envelopes and writes the Music 5000's registers (about 3,200 writes a second, roughly a third of the CPU by cycle count). There are four channels per part (soprano, alto, tenor, pedal).

When you change a stop, v2 rebuilds the division's wavetable in small slices between ticks: it sums the drawn stops from 17 pre-computed linear tables (7 manual, 7 manual-as-coupled, 3 pedal), converts to the board's logarithmic format, writes the result into a spare wave slot, then switches the channels over.

## Changing things

- **A stop's sound:** edit the harmonic recipes in `v2/organ_data.py` and rebuild. `python3 v2/organ_data.py` prints the scaling it chose so that all stops together fit.
- **Tempo:** `tempo_scale=58/54` in `gen_v2.py` and `gen_basic.py` (the MIDI is at 58). The ritardando and held last chord are arguments of `load_notes()`.
- **The 6502 player:** it is the text between `asm = r"""` and `"""` in `gen_v2.py`. Edit it there, because the listings are regenerated each time. Mistakes made on this project, so you needn't repeat them:
  - BASIC tokenises keywords inside names (`DEFP%` became `DEF` + `P%`): name every variable and label in lowercase with a `%`.
  - The home-made tokeniser only knows the keywords in its `TOKENS` table; a new one is left as text and the Beeb says "Mistake". Add it first.
  - Inline-assembler branches reach 127 bytes; beyond that, branch over a `JMP`.
  - Assembler comments end at a colon, so the generators leave them out.
  - A `PRINT` on row 24 without a trailing `;` scrolls MODE 7 and moves every fixed screen address.
  - Never read `&FCFF` (it loads the page register from the floating bus and deselects the board). Leave at least 6 µs between Music 5000 writes.
  - Always test a change on an emulator or a real machine: the Python model can't catch BASIC, assembler or keyboard mistakes.
