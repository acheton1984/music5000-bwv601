#!/usr/bin/env python3
# BWV 601 for Music 5000: https://github.com/acheton1984/music5000-bwv601
# Copyright (c) 2026 acheton1984. MIT licence: see LICENSE in the repository.
# Code written by Claude (AI) from the author's ideas, ears and direction.
"""Make score/bwv601.midi from the Mutopia Project's LilyPond file for BWV 601.

The music itself is NOT in this package. Get it from Mutopia (see the README):
    https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=770
download the "LilyPond file" (bwv601.ly), then run

    python3 score/make_midi.py path/to/bwv601.ly

What this does:
  1. If the file is for an older LilyPond than the pip "lilypond" package,
     runs convert-ly on a copy (Mutopia's file dates from 2006).
  2. Keeps Mutopia's music definitions (sopran, alt, tenor, pedal) and drops
     the file's own MIDI block, replacing it with one that writes four
     tracks named S, A, T and P at 58 crotchets a minute. gen_v2.py slows
     that to the real tempo of 54 and adds the ritardando.
  3. Runs LilyPond and leaves score/bwv601.midi next to this script.

Needs:  pip install lilypond
"""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import lilypond                      # the pip package: bundles lilypond + convert-ly

HERE = Path(__file__).resolve().parent

MIDI_SCORE = r'''
\score {
  \unfoldRepeats {
    <<
      \new Staff = "S" { \sopran }
      \new Staff = "A" { \alt }
      \new Staff = "T" { \tenor }
      \new Staff = "P" { \pedal }
    >>
  }
  \midi { \tempo 4 = 58 }
}
'''

def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    src = Path(sys.argv[1]).read_text(encoding='utf-8-sig')
    work = Path(tempfile.mkdtemp())
    ly = work / 'bwv601_midi.ly'
    ly.write_text(src, encoding='utf-8')
    # bring an old file up to date (convert-ly edits the file in place with -e)
    subprocess.run([str(lilypond.executable('convert-ly')), '-e', str(ly)], check=False)
    text = ly.read_text(encoding='utf-8')
    # Mutopia's file ends with two \score blocks: the printed one, then a MIDI one.
    # Keep everything before the last \score and put ours in its place.
    i = text.rfind(r'\score {')
    if i < 0 or not all(re.search(r'^%s\s*=' % n, text, re.M) for n in ('sopran', 'alt', 'tenor', 'pedal')):
        sys.exit("This doesn't look like Mutopia's BWV 601 file (no sopran/alt/tenor/pedal).")
    ly.write_text(text[:i] + MIDI_SCORE.lstrip(), encoding='utf-8')
    subprocess.run([str(lilypond.executable()), '-o', str(work / 'out'), str(ly)], check=True)
    shutil.copy(work / 'out.midi', HERE / 'bwv601.midi')
    print('wrote', HERE / 'bwv601.midi')

if __name__ == '__main__':
    main()
