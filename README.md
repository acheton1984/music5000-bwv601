# BWV 601 for Music 5000

Bach's Advent chorale prelude *Herr Christ, der einig Gotts Sohn*, played on a Hybrid Music 5000 by a BBC Micro and voiced as a small church organ. There's no AMPLE here: a 6502 program drives the Music 5000's registers directly. The board makes the sound, but the 6502 builds the organ: every stop is a recipe of harmonics summed into a single wavetable, so each note costs one channel however many stops are drawn, and in v2 the BBC re-voices the organ live while the music carries on, as you pull stops in and out. It also gives each note a long, church-like dying-away, since the board has no reverb of its own.

The code was written by Claude (AI). It has been run in three emulators (beebium, B-Em and MAME) and should work on real hardware, though it hasn't yet been tried on a real Music 5000. Reports welcome.

## The discs

Both are in [`discs/`](discs/). You need a 32K Model B, B+ or Master 128 (that is, a machine with a 1 MHz bus) with DFS and a Hybrid Music 5000: put the disc in drive 0 and press Shift-Break.

| Disc | What it is |
| --- | --- |
| `BWV601_v1.ssd` | The first version: one fixed full registration (principal chorus with mixture, 16' Posaune in the pedal), a live level meter, and a teletext Bach while it loads. Plays by itself. 40-track image. |
| `BWV601_v2.ssd` | The playable version: twelve drawknobs, four pistons and play-again. Loads, then waits for SPACE. 80-track image. |

## Playing v2

SPACE starts the piece, and at the end it offers to play again, so each performance can have a different registration. You can change stops while it plays. ESCAPE quits.

| Key | Stop | Key | Stop |
| --- | --- | --- | --- |
| 1 | Principal 8' | 5 | Octave 2' |
| 2 | Gedackt 8' | 6 | Nazard 2⅔' |
| 3 | Octave 4' | 7 | Mixture III |
| 4 | Rohrflöte 4' | 8 | Tremulant |
| Q | Subbass 16' (pedal) | E | Posaune 16' (pedal) |
| W | Principal 8' (pedal) | R | Manual to Pedal coupler |

The function keys are pistons: **f0** Flutes, **f1** Chorus, **f2** Full (the v1 sound), **f9** Off.

![The v2 console](docs/img/BWV601v2_ready.png)

## What's in the box

| Folder or file | What it is |
| --- | --- |
| [`discs/`](discs/) | The finished discs |
| [`docs/BUILD.md`](docs/BUILD.md) | **How to rebuild the discs from source**, which tools make which part, and how to change things |
| [`docs/HOW-IT-WORKS.md`](docs/HOW-IT-WORKS.md) | How a BBC Micro drives the Music 5000, how the organ is voiced, and how each script works |
| [`docs/write-up.md`](docs/write-up.md) (and `.pdf`) | The write-up: what it is, how it sounds, how it was tested |
| [`listing/BWV601v2-annotated.txt`](listing/BWV601v2-annotated.txt) | The v2 BASIC program and 6502 player with comments |
| `v1/`, `v2/`, `portrait/`, `model/`, `score/` | The Python generators that build the discs, the teletext Bach, a model of the Music 5000, and the score tool |
| `rebuild_and_check.py` | Rebuilds both discs and checks them against `discs/` |

The music itself is not in this repository: the score comes from the Mutopia Project, and you download it yourself. To rebuild everything, see [`docs/BUILD.md`](docs/BUILD.md).

## Credits and references

- **Score:** the Mutopia Project's public-domain edition of Bach's *Herr Christ, der einig Gotts Sohn*, BWV 601 (Orgelbüchlein), typeset by Urs Metzger. <https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=770>
- **Hardware analysis and emulator:** Rob Smallshire's [beebium](https://github.com/rob-smallshire/beebium), in particular its Music 5000 analysis in `docs/music5000/hardware-model.md`, which is what the Python model here was written from and where the register map, log sample format, amplitude latching, DAC laws, stereo weights, filter and write timing come from. Rob has kindly said he is happy for his explanations to be used this way.
- **The Music 5000:** Chris Jordan and Hybrid Technology.
- **Code and voicing:** Claude (AI), from the author's ideas, ears and direction.

Licensed under the MIT licence: see [`LICENSE`](LICENSE). The licence covers the code, documentation and discs in this repository, not the Mutopia score, which you download separately.
