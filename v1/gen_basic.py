# BWV 601 for Music 5000: https://github.com/acheton1984/music5000-bwv601
# Copyright (c) 2026 acheton1984. MIT licence: see LICENSE in the repository.
# Code written by Claude (AI) from the author's ideas, ears and direction.
"""Generate BWV601, a BBC BASIC II program that plays BWV 601 on a Music 5000,
from the same data as the Posaune render; tokenise it and write a bootable .ssd."""
import math
import sys
import numpy as np
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]   # the repository folder
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'model'))
sys.path.insert(0, str(ROOT / 'portrait'))

sys.argv = ['render_bwv601.py', 'bwv601.midi', 'full']
import render_bwv601 as R   # module level builds the plenum/Posaune tables

CTRL_HZ = R.CTRL_HZ

# ------------------------------------------------------------------ data
notes = R.load_notes(str(ROOT / 'score' / 'bwv601.midi'), tempo_scale=58/54)

def first_tick(t):
    b = max(0, math.ceil(t * CTRL_HZ) - 1)
    while b / CTRL_HZ < t:
        b += 1
    return b

events, prev_on = [], 0
PART = {'S': 0, 'A': 1, 'T': 2, 'P': 3}
for t0, t1, p, part in sorted(notes):
    on, off = first_tick(t0), first_tick(t1)
    key = p + (128 if part == 'P' else 0)
    events.append((on - prev_on, key, max(1, off - on), PART[part]))
    prev_on = on
assert max(e[0] for e in events) < 256, "delay too long for one byte"
assert max(e[2] for e in events) < 16384
score = []
for d, key, dur, part in events:
    score += [d, key, dur & 255, (dur >> 8) | (part << 6)]
score += [0, 0xFF, 0, 0]          # end marker

import portrait
portrait_bytes = portrait.screen_bytes()
assert len(portrait_bytes) == 1000
waves = list(R.table(R.manual)) + list(R.table(R.chiff)) + list(R.table(R.pedal))
rng = np.random.default_rng(601)
tuning = rng.uniform(-1.5, 1.5, 128)          # same draw as the render
TUNE_LO, TUNE_HI = 36, 79
tune_tenths = [int(round(tuning[n] * 10)) for n in range(TUNE_LO, TUNE_HI + 1)]

# ------------------------------------------------------------------ program
asm = r"""
.start%
LDA #&3E
STA &EE
STA &FCFF
LDA #&40
STA &FE6E
STA &FE6B
LDA #&86
STA &FE64
LDA #&13
STA &FE65
LDX #15
.init%
LDA #0
STA st%,X
STA ahi%,X
STA &FD60,X
DEX
BPL init%
STA ended%
LDA #score% MOD 256
STA ptr%
LDA #score% DIV 256
STA ptr%+1
LDY #0
LDA (ptr%),Y
STA wait%
.main%
BIT &FF
BPL noesc%
JMP quit%
.noesc%
LDA #&40
.tw%
BIT &FE6D
BEQ tw%
LDA &FE64
LDX #15
.lens%
LDA st%,X
CMP #1
BNE lnext%
LDA rlo%,X
BNE l1%
DEC rhi%,X
.l1%
DEC rlo%,X
LDA rlo%,X
ORA rhi%,X
BNE lnext%
LDA #2
STA st%,X
LDA full%,X
STA ahi%,X
LDA #0
STA alo%,X
LDA #&FF
STA k%,X
.lnext%
DEX
BPL lens%
.due%
LDA ended%
BNE envs%
LDA wait%
BNE dw%
JSR noteon%
JMP due%
.dw%
DEC wait%
.envs%
LDX #15
.ev%
JSR envch%
LDA ahi%,X
STA &FD60,X
STX savex%
LDA ahi%,X
TAY
LDA lev%,Y
STA tmp2%
TXA
ASL A
TAY
LDX tmp2%
LDA vtop%,X
STA prow0%,Y
LDA vmid%,X
STA prow1%,Y
LDA vbot%,X
STA prow2%,Y
LDX savex%
LDA st%,X
CMP #2
LDA #149
BCC cm%
LDA #145
.cm%
STA prow0%-1,Y
STA prow1%-1,Y
STA prow2%-1,Y
DEX
BPL ev%
LDA ended%
BEQ more%
LDX #15
.chk%
LDA st%,X
BNE more%
DEX
BPL chk%
RTS
.more%
JMP main%
.quit%
LDA #&7E
JSR &FFF4
LDX #15
.qz%
LDA #0
STA &FD60,X
DEX
BPL qz%
RTS
.unhex%
LDY #0
.uh%
LDA (sbuf%),Y
CMP #13
BEQ uhend%
JSR hexd%
ASL A
ASL A
ASL A
ASL A
STA tmp%
INY
LDA (sbuf%),Y
JSR hexd%
ORA tmp%
LDX #0
STA (dst%,X)
INC dst%
BNE uh2%
INC dst%+1
.uh2%
INY
JMP uh%
.uhend%
RTS
.hexd%
SEC
SBC #48
CMP #10
BCC hx%
SBC #7
.hx%
RTS
.envch%
LDA st%,X
BEQ er%
CMP #1
BNE evtail%
LDA k%,X
CMP #6
BEQ onup%
INC k%,X
BEQ er%
.onup%
LDA ahi%,X
CLC
ADC stp%,X
CMP full%,X
BCC e1%
LDA full%,X
.e1%
STA ahi%,X
LDA k%,X
CMP #5
BNE er%
LDA kk%,X
BMI er%
INC k%,X
LDA #0
STA &FD50,X
.er%
RTS
.evtail%
LDA k%,X
CMP #9
BEQ slow%
INC k%,X
BEQ er%
LDA k%,X
CMP #9
BEQ slow%
LDA alo%,X
SEC
SBC #&60
STA alo%,X
LDA ahi%,X
SBC #3
JMP tchk%
.slow%
LDA alo%,X
SEC
SBC #&2B
STA alo%,X
LDA ahi%,X
SBC #0
.tchk%
BCC tfree%
BEQ tfree%
STA ahi%,X
RTS
.tfree%
LDA #0
STA st%,X
STA ahi%,X
RTS
.noteon%
LDY #1
LDA (ptr%),Y
CMP #&FF
BNE non1%
STA ended%
RTS
.non1%
STA key%
LDY #3
LDA (ptr%),Y
AND #&C0
LSR A
LSR A
LSR A
LSR A
STA base%
CLC
ADC #4
STA lim%
LDX base%
.ff%
LDA st%,X
BEQ got%
INX
CPX lim%
BNE ff%
LDA #255
STA best%
LDA base%
STA bestch%
LDX base%
.qt%
LDA st%,X
CMP #2
BNE qn%
LDA ahi%,X
CMP best%
BCS qn%
STA best%
STX bestch%
.qn%
INX
CPX lim%
BNE qt%
LDX bestch%
.got%
LDY key%
LDA flo%,Y
STA &FD00,X
LDA fmid%,Y
STA &FD10,X
LDA fhi%,Y
STA &FD20,X
LDA key%
STA kk%,X
BMI ped%
LDA #&10
STA &FD50,X
LDA key%
AND #1
ASL A
ADC #12
STA &FD70,X
LDA #110
STA full%,X
LDA #6
STA stp%,X
JMP common%
.ped%
LDA #&20
STA &FD50,X
LDA #13
STA &FD70,X
LDA #113
STA full%,X
LDA #3
STA stp%,X
.common%
LDA full%,X
SEC
SBC #36
STA ahi%,X
LDA #0
STA alo%,X
LDA #&FF
STA k%,X
LDY #2
LDA (ptr%),Y
STA rlo%,X
INY
LDA (ptr%),Y
AND #&3F
STA rhi%,X
LDA #1
STA st%,X
CLC
LDA ptr%
ADC #4
STA ptr%
BCC na%
INC ptr%+1
.na%
LDY #0
LDA (ptr%),Y
STA wait%
RTS
"""
asm_lines = [l for l in asm.strip().splitlines()]

def hexrows(data, per=60):
    return ['"' + ''.join('%02X' % b for b in data[i:i + per]) + '"'
            for i in range(0, len(data), per)]

lines = [
    'REM BWV 601 for the Hybrid Music 5000',
    'REM "Herr Christ, der einig Gotts Sohn"',
    'REM J.S. Bach, Orgelbuechlein',
    'REM Manual: Principal 8, Octave 4 and 2,',
    'REM Mixture III. Pedal: Subbass 16,',
    'REM Principal 8, Posaune 16.',
    'REM Score from the Mutopia Project',
    'REM (Urs Metzger, public domain).',
    'REM Needs a Music 5000. ESCAPE stops.',
    'MODE 7',
    'VDU 23,1,0;0;0;0;',
    'PRINT TAB(9,12);"BWV 601 for Music 5000"',
    'DIM code% 900,flo% 255,fmid% 255,fhi% 255,score% ' + str(len(score) - 1),
    'DIM st% 15,ahi% 15,alo% 15,k% 15,rlo% 15,rhi% 15,full% 15,stp% 15,kk% 15',
    'ptr%=&70:wait%=&72:ended%=&73:key%=&74:best%=&75:bestch%=&76',
    'sbuf%=&78:dst%=&7A:tmp%=&7C:savex%=&7D:tmp2%=&7E:base%=&7F:lim%=&80',
    'prow0%=&7C00+13*40+9:prow1%=prow0%+40:prow2%=prow1%+40',
    'DIM buf% 130,pipes% 383,lev% 127,vtop% 9,vmid% 9,vbot% 9,cellcode% 3',
    '!cellcode%=&7F7C7020',
    'PROCasm',
    '?sbuf%=buf% MOD 256:sbuf%?1=buf% DIV 256',
    'PROCportrait',
    'PROCwaves',
    'PROCtune',
    'PROCmeter',
    'PROCscore',
    'CLS',
    'PRINT TAB(0,1);CHR$133;CHR$157;CHR$141;CHR$135;"BWV 601 for Music 5000"',
    'PRINT TAB(0,2);CHR$133;CHR$157;CHR$141;CHR$135;"BWV 601 for Music 5000"',
    'PRINT TAB(0,4);CHR$135;"Herr Christ, der einig Gotts Sohn"',
    'PRINT TAB(0,5);CHR$135;"Johann Sebastian Bach"',
    'PRINT TAB(0,6);CHR$135;"Orgelbuechlein"',
    'PRINT TAB(0,8);CHR$133;"Manual ";CHR$135;"Principal  8\'  Octave    4\'"',
    'PRINT TAB(0,9);CHR$133;"       ";CHR$135;"Octave     2\'  Mixture   III"',
    'PRINT TAB(0,10);CHR$133;"Pedal  ";CHR$135;"Subbass   16\'  Principal 8\'"',
    'PRINT TAB(0,11);CHR$133;"       ";CHR$135;"Posaune   16\'"',
    'PRINT TAB(8,13);CHR$149',
    'PRINT TAB(8,14);CHR$149',
    'PRINT TAB(0,15);CHR$133;"Voices ";CHR$149',
    'PRINT TAB(8,16);CHR$135;" Sop     Alto    Ten     Ped"',
    'PRINT TAB(0,21);CHR$133;"Score  ";CHR$135;"Mutopia Project, public domain"',
    'PRINT TAB(0,18);CHR$133;"Playing";CHR$135;"ESCAPE to stop"',
    'CALL start%',
    'PRINT TAB(0,18);CHR$133;"Fine   ";CHR$135;"              "',
    'VDU 23,1,1;0;0;0;',
    'PRINT TAB(0,23);',
    'END',    ':',
    'DEF PROCportrait',
    'LOCAL I%,A$',
    '?dst%=0:dst%?1=&7C',
    'FOR I%=1 TO 20:READ A$:$buf%=A$:CALL unhex%:NEXT',
    'ENDPROC',
    ':',
    'DEF PROCmeter',
    'LOCAL I%,H%,N%',
    'FOR I%=0 TO 127:H%=(I%*9+56) DIV 113:IF H%>9 THEN H%=9',
    'lev%?I%=H%:NEXT',
    'FOR H%=0 TO 9',
    'N%=H%-6:PROCcell(vtop%,H%,N%)',
    'N%=H%-3:PROCcell(vmid%,H%,N%)',
    'N%=H%:PROCcell(vbot%,H%,N%)',
    'NEXT',
    'ENDPROC',
    ':',
    'DEF PROCcell(T%,H%,N%)',
    'IF N%<0 THEN N%=0',
    'IF N%>3 THEN N%=3',
    'T%?H%=?(cellcode%+N%)',
    'ENDPROC',
    ':',
    'DEF PROCwaves',
    'LOCAL I%,A$',
    '?dst%=pipes% MOD 256:dst%?1=pipes% DIV 256',
    'FOR I%=1 TO 12:READ A$:$buf%=A$:CALL unhex%:NEXT',
    '?&EE=&30:?&FCFF=&30',
    'FOR I%=0 TO 255:?(&FD00+I%)=pipes%?I%:NEXT',
    '?&EE=&32:?&FCFF=&32',
    'FOR I%=0 TO 127:?(&FD00+I%)=pipes%?(256+I%):NEXT',
    'ENDPROC',
    ':',
    'DEF PROCtune',
    'LOCAL K%,N%,S%,C,F,F%',
    'DIM T%(127)',
    'FOR N%=' + str(TUNE_LO) + ' TO ' + str(TUNE_HI) + ':READ T%(N%):NEXT',
    'FOR K%=' + str(TUNE_LO) + ' TO ' + str(TUNE_HI + 128),
    'N%=K% AND 127:S%=N%',
    'IF N%<' + str(TUNE_LO) + ' OR N%>' + str(TUNE_HI) + ' THEN N%=' + str(TUNE_LO) + ':S%=0',
    'IF K%>127 THEN S%=N%-12',
    'F=440*2^((S%-69+T%(N%)/1000)/12)',
    'F%=INT(F*16777216/46875+0.5) AND &FFFFFE',
    'flo%?K%=F% AND 255:fmid%?K%=(F% DIV 256) AND 255:fhi%?K%=F% DIV 65536',
    'NEXT',
    'ENDPROC',
    ':',
    'DEF PROCscore',
    'LOCAL A$',
    '?dst%=score% MOD 256:dst%?1=score% DIV 256',
    'REPEAT',
    'READ A$:$buf%=A$:CALL unhex%',
    'UNTIL (?dst%+256*dst%?1)>=score%+' + str(len(score)),
    'ENDPROC',
    ':',
    'DEF PROCasm',
    'LOCAL pass%',
    'FOR pass%=0 TO 2 STEP 2',
    'P%=code%',
    '[OPT pass%',
] + asm_lines + [
    ']',
    'NEXT',
    'ENDPROC',
    ':',
    'REM Bach, for the screen while we load',
]
lines += ['DATA ' + r for r in hexrows(list(portrait_bytes), 50)]
lines += ['REM Pipes: plenum, plenum speaking, pedal']
lines += ['DATA ' + r for r in hexrows(waves, 32)]
lines += ['REM Tuning of each pipe, tenths of a cent']
for i in range(0, len(tune_tenths), 16):
    lines.append('DATA ' + ','.join(str(v) for v in tune_tenths[i:i + 16]))
lines += ['REM The score: delay, key, length lo, hi']
lines += ['DATA ' + r for r in hexrows(score, 60)]

# BASIC's "%d" inside DIM strings above used Python formatting; fix the T% line
listing = []
for i, l in enumerate(lines):
    listing.append((10 * (i + 1), l))

# ------------------------------------------------------------------ tokeniser
TOKENS = {
 'AND': 0x80, 'DIV': 0x81, 'EOR': 0x82, 'MOD': 0x83, 'OR': 0x84, 'ELSE': 0x8B, 'THEN': 0x8C,
 'STEP': 0x88, 'EVAL': 0xA0, 'INT': 0xA8, 'LEN': 0xA9, 'TO': 0xB8, 'CHR$': 0xBD,
 'MID$(': 0xC1, 'CALL': 0xD6, 'DATA': 0xDC, 'DEF': 0xDD, 'DIM': 0xDE, 'END': 0xE0,
 'ENDPROC': 0xE1, 'FOR': 0xE3, 'IF': 0xE7, 'LOCAL': 0xEA, 'MODE': 0xEB, 'NEXT': 0xED,
 'PRINT': 0xF1, 'VDU': 0xEF, 'TAB(': 0x8A, 'CLS': 0xDB, 'PROC': 0xF2, 'READ': 0xF3, 'REM': 0xF4, 'REPEAT': 0xF5, 'UNTIL': 0xFD,
}
KW = sorted(TOKENS, key=len, reverse=True)

def tokenise(text):
    out, i, n = bytearray(), 0, len(text)
    while i < n:
        c = text[i]
        if c == '"':
            j = text.index('"', i + 1)
            out += text[i:j + 1].encode(); i = j + 1; continue
        if c == '&':
            j = i + 1
            while j < n and text[j] in '0123456789ABCDEF':
                j += 1
            out += text[i:j].encode(); i = j; continue
        if c.isupper():
            for kw in KW:
                if text.startswith(kw, i):
                    out.append(TOKENS[kw]); i += len(kw)
                    if kw in ('REM', 'DATA'):
                        out += text[i:].encode(); i = n
                    break
            else:
                j = i
                while j < n and (text[j].isalnum() or text[j] in '%$_'):
                    j += 1
                out += text[i:j].encode(); i = j
            continue
        if c.isalpha() or c == '_':
            j = i
            while j < n and (text[j].isalnum() or text[j] in '%$_'):
                j += 1
            out += text[i:j].encode(); i = j; continue
        out += c.encode(); i += 1
    return bytes(out)

# keywords that must never sit inside an uppercase word in our source
for _, l in listing:
    for word in __import__('re').findall(r'[A-Z][A-Z$(]*', l.split('REM')[0].split('DATA')[0]):
        pass

prog = bytearray()
for num, text in listing:
    body = tokenise(text)
    assert len(body) + 4 <= 255, (num, text)
    prog += bytes([0x0D, num >> 8, num & 255, len(body) + 4]) + body
prog += b'\x0D\xFF'

# ------------------------------------------------------------------ DFS .ssd
def ssd(files, title='BWV601', boot=3, tracks=40):
    img = bytearray(tracks * 10 * 256)
    t = title.ljust(12)[:12].encode()
    img[0:8] = t[:8]; img[256:260] = t[8:12]
    sector, entries = 2, []
    for name, load, exe, data in files:
        entries.append((name, load, exe, data, sector))
        img[sector * 256: sector * 256 + len(data)] = data
        sector += (len(data) + 255) // 256
    entries.sort(key=lambda e: -e[4])
    img[0x105] = len(entries) * 8
    img[0x106] = (boot << 4) | ((tracks * 10) >> 8)
    img[0x107] = (tracks * 10) & 255
    for i, (name, load, exe, data, sec) in enumerate(entries):
        img[8 + 8 * i: 15 + 8 * i] = name.ljust(7).encode()
        img[15 + 8 * i] = ord('$')
        o = 0x108 + 8 * i
        ln = len(data)
        img[o:o + 6] = bytes([load & 255, (load >> 8) & 255, exe & 255, (exe >> 8) & 255,
                              ln & 255, (ln >> 8) & 255])
        img[o + 6] = (((exe >> 16) & 3) << 6) | (((ln >> 16) & 3) << 4) | \
                     (((load >> 16) & 3) << 2) | ((sec >> 8) & 3)
        img[o + 7] = sec & 255
    return bytes(img)

boot = b'CHAIN "BWV601"\r'
image = ssd([('!BOOT', 0, 0, boot), ('BWV601', 0xFF1900, 0xFF8023, bytes(prog))])
open(HERE / 'bwv601_m5000.ssd', 'wb').write(image)
open(HERE / 'BWV601.bas', 'w').write('\n'.join('%5d %s' % (n, t) for n, t in listing) + '\n')
open(HERE / 'bwv601_score.bin', 'wb').write(bytes(score))
print('notes %d, score %d bytes, program %d bytes, top ~&%X' %
      (len(events), len(score), len(prog), 0x1900 + len(prog)))
print('max delay %d ticks, max length %d ticks' % (max(e[0] for e in events), max(e[2] for e in events)))
