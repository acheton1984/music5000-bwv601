# BWV 601 for Music 5000: https://github.com/acheton1984/music5000-bwv601
# Copyright (c) 2026 acheton1984. MIT licence: see LICENSE in the repository.
# Code written by Claude (AI) from the author's ideas, ears and direction.
"""BWV 601 for Music 5000, v2: drawable stops.
Writes BWV601 (BBC BASIC with the 6502 player inline), BACH (the portrait,
loaded straight into screen memory) and B601DAT (score, stops, tables) to a
bootable .ssd, plus a plain listing."""
import math
import os
import sys
import numpy as np
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]   # the repository folder
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'model'))
sys.path.insert(0, str(ROOT / 'portrait'))
sys.path.insert(0, str(HERE))
sys.argv = ['render_bwv601.py', 'bwv601.midi', 'full']
import render_bwv601 as R
import portrait
import organ_data as O

CTRL_HZ = 200

# ------------------------------------------------------------------ score
notes = R.load_notes(str(ROOT / 'score' / 'bwv601.midi'), tempo_scale=58 / 54)

def first_tick(t):
    b = max(0, math.ceil(t * CTRL_HZ) - 1)
    while b / CTRL_HZ < t:
        b += 1
    return b

PART = {'S': 0, 'A': 1, 'T': 2, 'P': 3}
score, prev_on = [], 0
for t0, t1, p, part in sorted(notes):
    on, off = first_tick(t0), first_tick(t1)
    key = p + (128 if part == 'P' else 0)
    dur = max(1, off - on)
    assert on - prev_on < 256 and dur < 16384
    score += [on - prev_on, key, dur & 255, (dur >> 8) | (PART[part] << 6)]
    prev_on = on
score += [0, 0xFF, 0, 0]

# ------------------------------------------------------------------ tables
rng = np.random.default_rng(601)
tuning = rng.uniform(-1.5, 1.5, 128)
flo, fmid, fhi = bytearray(256), bytearray(256), bytearray(256)
for k in range(256):
    n = k & 127
    s = n - 12 if k > 127 else n
    hz = 440.0 * 2 ** ((s - 69 + tuning[n] / 100) / 12)
    f = int(round(hz * (1 << 24) / 46875)) & 0xFFFFFE
    flo[k], fmid[k], fhi[k] = f & 255, (f >> 8) & 255, f >> 16

FULL_MAN, FULL_PED = 120, 122
lev = bytes(min(9, int(round(a * 9 / FULL_PED))) for a in range(128))
CELL = [0x20, 0x70, 0x7C, 0x7F]          # 0..3 bottom rows of a cell lit
vtop = bytes(CELL[max(0, min(3, h - 6))] for h in range(10))
vmid = bytes(CELL[max(0, min(3, h - 3))] for h in range(10))
vbot = bytes(CELL[max(0, min(3, h))] for h in range(10))
TREM_TICKS = 45
trem = bytes(int(round(3 * math.sin(2 * math.pi * i / TREM_TICKS))) & 255 for i in range(TREM_TICKS))
bits = bytes([1, 2, 4, 8, 16, 32, 64, 128])
pkeys = b'QWER'
pist_man = bytes(m for m, _ in O.PISTONS.values())
pist_ped = bytes(p for _, p in O.PISTONS.values())

# ------------------------------------------------------------------ screen
SCREEN = 0x7C00
M, W, G = 133, 135, 149
def at(row, col):
    return SCREEN + row * 40 + col
# stop fields: 4 control cells + 15 characters; (row, col)
man_fields = [(6, 1), (7, 1), (8, 1), (9, 1), (6, 21), (7, 21), (8, 21), (9, 21)]
ped_fields = [(11, 1), (12, 1), (11, 21), (12, 21)]
field_text = [s[0] for s in O.MANUAL] + [O.TREMULANT] + [s[0] for s in O.PEDAL] + [O.COUPLER]
# manual: 1-4 left column, 5-8 right; pedal: Q W left, E R right
fields = man_fields + ped_fields
saddr = [at(r, c) for r, c in fields]
STATUS_ROW = 21
def status(label, text):
    b = bytes([M]) + label.ljust(7).encode() + bytes([W]) + text.encode()
    return b.ljust(38)[:38]
strs = (status('Ready', 'SPACE to start, ESCAPE quits') +
        status('Playing', 'ESCAPE to stop') +
        status('Fine', 'SPACE to play again'))
METER_ROW = 16

# ------------------------------------------------------------------ data file
T = O.tables(O.K)
stops = bytes(int(v) & 255 for row in T for v in row)
assert len(stops) == 17 * 128
blocks = [('flo', bytes(flo)), ('fmid', bytes(fmid)), ('fhi', bytes(fhi)),
          ('logtab', bytes(O.LOGTAB)), ('lev', lev), ('vtop', vtop), ('vmid', vmid),
          ('vbot', vbot), ('trem', trem), ('bits', bits), ('pkeys', pkeys),
          ('pman', pist_man), ('pped', pist_ped),
          ('sal', bytes(a & 255 for a in saddr)), ('sah', bytes(a >> 8 for a in saddr)),
          ('strs', strs), ('stops', stops), ('score', bytes(score))]
data, offsets = bytearray(), {}
for name, b in blocks:
    offsets[name] = len(data)
    data += b
DATA_LEN = len(data)

# ------------------------------------------------------------------ the player
asm = r"""
.start%
LDA #225
LDX #128
LDY #0
JSR &FFF4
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
LDA #13
STA &FD70,X
DEX
BPL init%
LDA #0
STA slotman%
STA dirty%
STA tremph%
LDA #2
STA slotped%
LDA #&FF
STA jobd%
LDA #defp%
JSR piston%
JSR rewind%
.main%
BIT &FF
BPL noesc%
JMP quit%
.noesc%
LDA #&40
BIT &FE6D
BNE tick%
JSR work%
JMP main%
.tick%
LDA &FE64
JSR keys%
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
LDA started%
BEQ envs%
LDA ended%
BNE envs%
LDA wait%
BNE dw%
JSR noteon%
JMP due%
.dw%
DEC wait%
.envs%
INC tremph%
LDA tremph%
CMP #45
BNE tp%
LDA #0
STA tremph%
.tp%
LDX #15
.ev%
JSR envch%
LDA ahi%,X
CPX #12
BCS evput%
BIT manmask%
BPL evput%
CMP #8
BCC evput%
LDY tremph%
CLC
ADC trem%,Y
.evput%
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
JSR rewind%
LDX #76
JSR status%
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
.rewind%
LDA #score% MOD 256
STA ptr%
LDA #score% DIV 256
STA ptr%+1
LDY #0
LDA (ptr%),Y
STA wait%
LDA #0
STA ended%
STA started%
LDX #0
.status%
LDY #0
.stl%
LDA strs%,X
STA srow%,Y
INX
INY
CPY #38
BNE stl%
RTS
.keys%
LDA #&81
LDX #0
LDY #0
JSR &FFF4
CPY #0
BNE kret%
TXA
CMP #32
BNE k1%
LDA started%
BNE kret%
LDA #1
STA started%
LDX #38
JMP status%
.k1%
CMP #&80
BCC k2%
CMP #&83
BCC kpist%
CMP #&89
BNE kret%
LDA #3
JMP piston%
.kpist%
AND #&7F
JMP piston%
.k2%
CMP #&31
BCC kret%
CMP #&39
BCS k3%
SEC
SBC #&31
TAY
LDA bits%,Y
EOR manmask%
STA manmask%
LDA dirty%
ORA #1
STA dirty%
LDA pedmask%
AND #8
BEQ ks%
LDA dirty%
ORA #2
STA dirty%
.ks%
JMP showstops%
.k3%
AND #&DF
LDY #3
.kq%
CMP pkeys%,Y
BEQ kp%
DEY
BPL kq%
.kret%
RTS
.kp%
LDA bits%,Y
EOR pedmask%
STA pedmask%
LDA dirty%
ORA #2
STA dirty%
JMP showstops%
.piston%
TAY
LDA pman%,Y
STA manmask%
LDA pped%,Y
STA pedmask%
LDA dirty%
ORA #3
STA dirty%
.showstops%
LDX #11
.ss%
LDA sal%,X
STA sp%
LDA sah%,X
STA sp%+1
TXA
AND #7
TAY
LDA bits%,Y
STA tmp%
LDA manmask%
CPX #8
BCC ss1%
LDA pedmask%
.ss1%
AND tmp%
BEQ ssoff%
LDY #0
LDA #133
STA (sp%),Y
INY
LDA #157
STA (sp%),Y
JMP ssn%
.ssoff%
LDY #0
LDA #135
STA (sp%),Y
INY
LDA #156
STA (sp%),Y
.ssn%
DEX
BPL ss%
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
BMI ped%
LDA slotman%
ASL A
ASL A
ASL A
ASL A
STA &FD50,X
LDA key%
AND #1
ASL A
ADC #12
STA &FD70,X
LDA #fullm%
STA full%,X
LDA #6
STA stp%,X
JMP common%
.ped%
LDA slotped%
ASL A
ASL A
ASL A
ASL A
STA &FD50,X
LDA #13
STA &FD70,X
LDA #fullp%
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
.work%
LDA jobd%
BPL wgo%
LDA dirty%
BEQ wret%
LSR A
BCC wped%
LDA dirty%
AND #&FE
STA dirty%
LDA #0
JMP wstart%
.wped%
LDA dirty%
AND #&FD
STA dirty%
LDA #1
.wstart%
STA jobd%
LDA #0
STA jphase%
STA jk%
STA nsrc%
LDA jobd%
BNE sped%
LDA manmask%
AND #&7F
STA tmp%
LDA #7
STA tmp2%
LDY #0
JMP addset%
.sped%
LDA pedmask%
AND #7
STA tmp%
LDA #3
STA tmp2%
LDY #14
JSR addset%
LDA pedmask%
AND #8
BEQ wret%
LDA manmask%
AND #&7F
STA tmp%
LDA #7
STA tmp2%
LDY #7
.addset%
LSR tmp%
BCC as2%
LDX nsrc%
LDA tl%,Y
STA srclo%,X
LDA th%,Y
STA srchi%,X
INC nsrc%
.as2%
INY
DEC tmp2%
BNE addset%
.wret%
RTS
.wgo%
LDA jphase%
BNE w1%
JMP wclear%
.w1%
CMP #1
BNE w2%
JMP wadd%
.w2%
CMP #2
BNE w3%
JMP wconv%
.w3%
CMP #3
BNE w4%
JMP wup%
.w4%
JMP wswitch%
.wclear%
LDY #127
LDA #0
.wc%
STA acclo%,Y
STA acchi%,Y
DEY
BPL wc%
INC jphase%
RTS
.wadd%
LDX jk%
CPX nsrc%
BCC wa0%
INC jphase%
RTS
.wa0%
LDA srclo%,X
STA wld%+1
LDA srchi%,X
STA wld%+2
LDY #127
.wa%
.wld%
LDA &FFFF,Y
BPL wpos%
CLC
ADC acclo%,Y
STA acclo%,Y
LDA acchi%,Y
ADC #&FF
STA acchi%,Y
JMP wn%
.wpos%
CLC
ADC acclo%,Y
STA acclo%,Y
LDA acchi%,Y
ADC #0
STA acchi%,Y
.wn%
DEY
BPL wa%
INC jk%
RTS
.wconv%
LDY #127
.wv%
LDA acchi%,Y
BPL wvp%
LDA #0
SEC
SBC acclo%,Y
STA tmp%
LDA #0
SBC acchi%,Y
STA tmp2%
LDA #0
STA sgn%
JMP wvm%
.wvp%
LDA acclo%,Y
STA tmp%
LDA acchi%,Y
STA tmp2%
LDA #&80
STA sgn%
.wvm%
LDA tmp2%
CMP #2
BCC wvok%
LDA #&FF
STA tmp%
LDA #1
STA tmp2%
.wvok%
CLC
LDA tmp%
ADC #logtab% MOD 256
STA tptr%
LDA tmp2%
ADC #logtab% DIV 256
STA tptr%+1
LDX #0
LDA (tptr%,X)
ORA sgn%
STA outb%,Y
DEY
BPL wv%
INC jphase%
RTS
.wup%
LDA jobd%
BEQ wum%
LDA slotped%
JMP wu1%
.wum%
LDA slotman%
.wu1%
EOR #1
STA newslot%
LSR A
ASL A
ORA #&30
STA &EE
STA &FCFF
LDA newslot%
AND #1
BEQ wu0%
LDA #&80
.wu0%
STA tptr%
LDA #&FD
STA tptr%+1
LDY #127
.wul%
LDA outb%,Y
STA (tptr%),Y
DEY
BPL wul%
LDA #&3E
STA &EE
STA &FCFF
INC jphase%
RTS
.wswitch%
LDA newslot%
LDY jobd%
BEQ wsm%
STA slotped%
ASL A
ASL A
ASL A
ASL A
LDX #12
.wsp%
STA &FD50,X
INX
CPX #16
BNE wsp%
JMP wsd%
.wsm%
STA slotman%
ASL A
ASL A
ASL A
ASL A
LDX #0
.wsl%
STA &FD50,X
INX
CPX #12
BNE wsl%
.wsd%
LDA #&FF
STA jobd%
RTS
"""
asm_lines = asm.strip().splitlines()

ZP = dict(ptr=0x70, wait=0x72, ended=0x73, key=0x74, best=0x75, bestch=0x76, tmp=0x77,
          savex=0x78, tmp2=0x79, base=0x7A, lim=0x7B, started=0x7C, sp=0x7D, tptr=0x7F,
          jobd=0x81, jphase=0x82, jk=0x83, manmask=0x84, pedmask=0x85, dirty=0x86,
          tremph=0x87, slotman=0x88, slotped=0x89, sgn=0x8A, nsrc=0x8B, newslot=0x8C)

def hexs(v):
    return '&%X' % v

M_, W_, G_ = 'CHR$133', 'CHR$135', 'CHR$149'
lines = [
    'REM BWV 601 for the Hybrid Music 5000, v2',
    'REM "Herr Christ, der einig Gotts Sohn"',
    'REM J.S. Bach, Orgelbuechlein. Score from',
    'REM the Mutopia Project (public domain).',
    'REM Keys 1-8 and Q W E R draw the stops,',
    'REM f0 f1 f2 f9 are pistons, SPACE plays.',
    'MODE 7',
    'VDU 23,1,0;0;0;0;',
    'OSCLI("LOAD BACH")',
    'T%=TIME',
    'DIM code% 2000,data% ' + str(DATA_LEN),
    'DIM st% 15,ahi% 15,alo% 15,k% 15,rlo% 15,rhi% 15,full% 15,stp% 15',
    'DIM srclo% 9,srchi% 9,acclo% 127,acchi% 127,outb% 127,tl% 16,th% 16',
    'OSCLI("LOAD B601DAT "+STR$~data%)',
]
lines.append(':'.join('%s%%=data%%+%d' % (n, o) for n, o in list(offsets.items())[:9]))
lines.append(':'.join('%s%%=data%%+%d' % (n, o) for n, o in list(offsets.items())[9:]))
lines.append(':'.join('%s%%=%s' % (n, hexs(v)) for n, v in list(ZP.items())[:13]))
lines.append(':'.join('%s%%=%s' % (n, hexs(v)) for n, v in list(ZP.items())[13:]))
lines += [
    'prow0%%=%s:prow1%%=prow0%%+40:prow2%%=prow1%%+40' % hexs(at(METER_ROW, 9)),
    'srow%%=%s:defp%%=%d:fullm%%=%d:fullp%%=%d' % (hexs(at(STATUS_ROW, 0)), O.DEFAULT_PISTON, FULL_MAN, FULL_PED),
    'FOR I%=0 TO 16:A%=stops%+I%*128:tl%?I%=A% MOD 256:th%?I%=A% DIV 256:NEXT',
    'PROCasm',
    'REPEAT UNTIL TIME>T%+400',
    'CLS',
    'PRINT TAB(0,1);CHR$133;CHR$157;CHR$141;CHR$135;"BWV 601 for Music 5000"',
    'PRINT TAB(0,2);CHR$133;CHR$157;CHR$141;CHR$135;"BWV 601 for Music 5000"',
    'PRINT TAB(0,3);%s;"Herr Christ, der einig Gotts Sohn"' % W_,
    'PRINT TAB(0,5);%s;"Manual"' % M_,
    'PRINT TAB(0,10);%s;"Pedal"' % M_,
]
for (r, c), text in zip(fields, field_text):
    lines.append('PRINT TAB(%d,%d);%s;CHR$156;%s;"%s";CHR$156' % (c, r, W_, W_, text))
pist = ';'.join('%s;"%s";%s;"%s "' % (M_, k.split()[0], W_, k.split()[1]) for k in O.PISTONS)
lines += [
    'PRINT TAB(0,14);' + pist,
    'PRINT TAB(8,%d);%s' % (METER_ROW, G_),
    'PRINT TAB(8,%d);%s' % (METER_ROW + 1, G_),
    'PRINT TAB(0,%d);%s;"Voices ";%s' % (METER_ROW + 2, M_, G_),
    'PRINT TAB(8,%d);%s;"  Sop     Alto    Ten     Ped"' % (METER_ROW + 3, W_),
    'PRINT TAB(0,23);%s;"Score  ";%s;"Mutopia Project, public domain"' % (M_, W_),
    'CALL start%',
    'OSCLI("FX225,1")',
    'VDU 23,1,1;0;0;0;',
    'PRINT TAB(0,24);',
    'END',
    ':',
    'DEF PROCasm',
    'LOCAL pass%',
    'FOR pass%=0 TO 2 STEP 2',
    'P%=code%',
    '[OPT pass%',
] + asm_lines + [']', 'NEXT', 'ENDPROC']

listing = [(10 * (i + 1), l) for i, l in enumerate(lines)]

# ------------------------------------------------------------------ tokeniser
TOKENS = {
 'AND': 0x80, 'DIV': 0x81, 'EOR': 0x82, 'MOD': 0x83, 'OR': 0x84, 'ELSE': 0x8B, 'THEN': 0x8C,
 'STEP': 0x88, 'TAB(': 0x8A, 'TIME': 0x91, 'EVAL': 0xA0, 'INT': 0xA8, 'LEN': 0xA9, 'TO': 0xB8,
 'CHR$': 0xBD, 'STR$': 0xC3, 'MID$(': 0xC1, 'CALL': 0xD6, 'CLS': 0xDB, 'DATA': 0xDC, 'DEF': 0xDD,
 'DIM': 0xDE, 'END': 0xE0, 'ENDPROC': 0xE1, 'FOR': 0xE3, 'IF': 0xE7, 'LOCAL': 0xEA,
 'MODE': 0xEB, 'NEXT': 0xED, 'VDU': 0xEF, 'PRINT': 0xF1, 'PROC': 0xF2, 'READ': 0xF3,
 'REM': 0xF4, 'REPEAT': 0xF5, 'UNTIL': 0xFD, 'OSCLI': 0xFF,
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

prog = bytearray()
for num, text in listing:
    body = tokenise(text)
    assert len(body) + 4 <= 255, (num, text)
    prog += bytes([0x0D, num >> 8, num & 255, len(body) + 4]) + body
prog += b'\x0D\xFF'

# ------------------------------------------------------------------ DFS .ssd
def ssd(files, title='BWV601 V2', boot=3, tracks=80):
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

bach = portrait.screen_bytes()
image = ssd([('!BOOT', 0, 0, b'CHAIN "BWV601"\r'),
             ('BWV601', 0xFF1900, 0xFF8023, bytes(prog)),
             ('BACH', 0xFF7C00, 0, bach),
             ('B601DAT', 0xFF3000, 0, bytes(data))])
open(HERE / 'BWV601v2.ssd', 'wb').write(image)
open(HERE / 'BWV601v2.bas.txt', 'w').write('\n'.join('%5d %s' % (n, t) for n, t in listing) + '\n')
print('program %d bytes (TOP ~&%X), data %d bytes' % (len(prog), 0x1900 + len(prog), DATA_LEN))
