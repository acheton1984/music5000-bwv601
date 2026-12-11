#!/usr/bin/env python3
# BWV 601 for Music 5000: https://github.com/acheton1984/music5000-bwv601
# Copyright (c) 2026 acheton1984. MIT licence: see LICENSE in the repository.
# Code written by Claude (AI) from the author's ideas, ears and direction.
"""Rebuild the v1 and v2 discs from source and check they match the finished
discs in discs/ byte for byte.   Run from anywhere:   python3 rebuild_and_check.py

Needs:  pip install -r requirements.txt
and score/bwv601.midi (see README, step 2: python3 score/make_midi.py <Mutopia .ly>).
Writes next to each generator: the rebuilt .ssd and the BASIC listing (git-ignored).
"""
import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def md5(p):
    return hashlib.md5(Path(p).read_bytes()).hexdigest()

if not (ROOT / "score" / "bwv601.midi").exists():
    sys.exit("score/bwv601.midi is missing: see README step 2 (python3 score/make_midi.py <the Mutopia .ly>)")

jobs = [
    ("v1", ROOT / "v1" / "gen_basic.py", ROOT / "v1" / "bwv601_m5000.ssd", ROOT / "discs" / "BWV601_v1.ssd"),
    ("v2", ROOT / "v2" / "gen_v2.py", ROOT / "v2" / "BWV601v2.ssd", ROOT / "discs" / "BWV601_v2.ssd"),
]
ok = True
for name, script, made, shipped in jobs:
    print(f"--- building {name}: {script.relative_to(ROOT)}")
    r = subprocess.run([sys.executable, "-I", str(script)], capture_output=True, text=True)
    if r.returncode:
        print(r.stdout, r.stderr)
        print(f"{name}: BUILD FAILED (is everything in requirements.txt installed?)")
        ok = False
        continue
    print(r.stdout.strip())
    same = md5(made) == md5(shipped)
    print(f"{name}: {made.relative_to(ROOT)} {'matches' if same else 'DIFFERS FROM'} {shipped.relative_to(ROOT)}")
    ok &= same
sys.exit(0 if ok else 1)
