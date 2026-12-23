"""Wiring picture for the GE WCXR1070T4WW timer replacement: 2 landscape pages (120 V side, low-voltage side),
wires numbered 1-36 to match docs/WIRING.md.

    python3 make_diagram.py ../wiring-picture.html
    google-chrome --headless --no-pdf-header-footer --print-to-pdf=../wiring-picture.pdf ../wiring-picture.html
"""
import os, sys, html
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from svgkit import Page, COL as R, relay_cube, term_block
E = html.escape

# ---- the one wire list: (num, colour, stripe, what, from -> to). Badges are checked against it.
WL = {
 1: ("orange", "black", "R13 orange/black", "wire nut, alone"),
 2: ("orange", None, "R3 orange", "wire nut, alone"),
 3: ("red", "black", "R2 red/black", "15 A fuse lead (wire nut)"),
 4: ("red", None, "Adapter +", "ESP32 7-30V"),
 5: ("black", None, "Adapter −", "wire nut"),
 6: ("black", None, "New black, thin", "that nut → ESP32 GND"),
 7: ("black", None, "New black, thin", "that nut → 30A DC−"),
 8: ("black", None, "15 A fuse, other lead", "30A COM"),
 9: ("red", None, "New red", "30A COM → RY1 COM"),
 10: ("blue", None, "New blue", "30A NO → blue join"),
 11: ("red", None, "New red, thin", "30A DC+ → ESP32 7-30V"),
 12: ("black", None, "New black, thin", "30A DC− → RY4 COM"),
 13: ("green", None, "New green, thin", "30A IN → RY4 NO"),
 14: ("blue", None, "3 dark blue (R16, R21, 3rd)", "blue join"),
 15: ("blue", None, "New blue", "join → CH1 NO"),
 16: ("blue", None, "New blue", "join → CH2 NC"),
 17: ("red", None, "R17 red", "CH1 COM"),
 18: ("yellow", None, "R18 yellow", "CH1 NC"),
 19: ("yellow", None, "R19 yellow", "CH2 NO"),
 20: ("yellow", None, "New yellow", "CH1 NC → CH2 NO"),
 21: ("violet", "white", "R20 violet/white", "CH2 COM"),
 22: ("red", None, "New red, thin", "blue JD-VCC → ESP32 5V"),
 23: ("black", None, "New black, thin", "blue GND → ESP32 GND"),
 24: ("orange", None, "New orange, thin", "blue VCC → ESP32 3V3"),
 25: ("green", None, "New green, thin", "blue IN1 → ESP32 GPIO17"),
 26: ("green", None, "New green, short", "blue IN1 → IN2"),
 27: ("gray", None, "R5 gray", "RY1 NO"),
 28: ("red", None, "New red", "RY1 COM → RY2 COM"),
 29: ("tan", None, "R15 tan", "RY2 NO"),
 30: ("red", None, "New red", "RY2 COM → RY3 COM"),
 31: ("black", None, "R9 black", "RY3 NO"),
 32: ("yellow", "black", "R1 yellow/black", "6-pin header GND (1st)"),
 33: ("brown", None, "R11 brown", "ESP32 GPIO13"),
 34: ("violet", None, "R23 violet", "ESP32 GPIO4"),
 35: ("green", None, "Lid switch lead, thin", "ESP32 GPIO27"),
 36: ("black", None, "Lid switch other lead", "6-pin header GND (2nd)"),
}
FRONT = [1, 2, 3, 8, 9, 10, 14, 15, 16, 17, 18, 19, 20, 21, 27, 28, 29, 30, 31]
BACK = [4, 5, 6, 7, 11, 12, 13, 22, 23, 24, 25, 26, 32, 33, 34, 35, 36]
assert sorted(FRONT + BACK) == list(range(1, 37))

drawn = []
_badge = Page.badge
def badge(s, x, y, n):
    drawn.append(n); _badge(s, x, y, n)
Page.badge = badge

W14, WT = 9, 5
def c(n): return R[WL[n][0]]
def st(n): return R[WL[n][1]] if WL[n][1] else None


def nut(p, x, y):
    p.a(f'<path d="M{x-13},{y-15} L{x+13},{y-15} L{x+8},{y+15} L{x-8},{y+15} Z" fill="#f4d03f" stroke="#7d6608" stroke-width="2"/>')


def dupont(p, x, y, horiz=True):
    """female jumper housing that pushes onto a header pin"""
    if horiz:
        p.rect(x - 9, y - 5, 18, 10, fill="#111", st="#000", sw=1, rx=1)
    else:
        p.rect(x - 5, y - 9, 10, 18, fill="#111", st="#000", sw=1, rx=1)


def legend(p, nums, x0, y0, cols, colw, rowh=25, fs=15):
    per = -(-len(nums) // cols)
    for i, n in enumerate(nums):
        x, y = x0 + (i // per) * colw, y0 + (i % per) * rowh
        p.a(f'<rect x="{x}" y="{y-13}" width="16" height="16" fill="#fff" stroke="#000" stroke-width="1.5"/>')
        if n == "J":   # not a wire: the 30 A board's trigger jumper
            p.a(f'<circle cx="{x+34}" cy="{y-5}" r="11" fill="#ffd400" stroke="#000" stroke-width="2"/>'
                f'<text x="{x+34}" y="{y}" font-size="13" font-weight="bold" text-anchor="middle">J</text>')
            p.rect(x + 52, y - 13, 30, 16, fill="#1565c0", st="#000", sw=1.2, rx=3)
            p.text(x + 67, y - 1, "L", 12, "middle", "bold", "#ffd400")
            p.text(x + 90, y, "30A board jumper → on L (if it has H/L)", fs, w="bold")
            continue
        p.a(f'<circle cx="{x+34}" cy="{y-5}" r="11" fill="#fff" stroke="#000" stroke-width="2"/>'
            f'<text x="{x+34}" y="{y}" font-size="13" font-weight="bold" text-anchor="middle">{n}</text>')
        col, s2 = c(n), st(n)
        p.a(f'<rect x="{x+52}" y="{y-13}" width="30" height="16" rx="3" fill="{col}" stroke="#000" stroke-width="1.2"/>')
        if s2:
            p.a(f'<rect x="{x+62}" y="{y-13}" width="8" height="16" fill="{s2}"/>')
        p.text(x + 90, y, f"{WL[n][2]}  →  {WL[n][3]}", fs, w="bold")


def header(p, title, sub, colr):
    p.text(30, 38, title, 27, w="bold", c=colr)
    p.text(30, 62, sub, 15)


# ======================================================================= FRONT: 120 V
def front():
    p = Page()
    header(p, "SIDE 1 · 120 V wires (thick).  Washer UNPLUGGED.",
           "Timer wires are already cut. Temperature knob on WARM. Do the numbers in order and tick each in the list. Go by the name printed at each screw.", "#c0392b")

    # 30 A board (big screws top→bottom NC, NO, COM)
    p.rect(330, 100, 240, 200, fill="#1c1c1c", st="#000", sw=3, rx=10)
    relay_cube(p, 420, 135, 130, 90, col="#2d6cc0", txt="SLA-12VDC")
    p.text(460, 122, "30 A RELAY BOARD", 15, "middle", "bold", "#fff")
    term_block(p, 330, [140, 195, 250], ["NC", "NO", "COM"])
    p.text(345, 165, "", 1)
    p.text(460, 255, "jumper on L", 14, "middle", "bold", "#ffd400")
    p.text(460, 285, "IN · DC− · DC+: side 2", 13, "middle", c="#bbb")

    # ESP32 board (relays on left edge)
    bx, by, bw, bh = 330, 400, 240, 680
    p.rect(bx, by, bw, bh, fill="#1e6e3a", st="#0e3a1e", sw=3, rx=10)
    p.text(bx + 140, by + 28, "ESP32 BOARD", 18, "middle", "bold", "#fff")
    p.text(bx + 140, by + 48, "(its own 4 relays)", 13, "middle", c="#dfd")
    rows = [(460, 505, 550), (620, 665, 710), (780, 825, 870), (940, 985, 1030)]
    for i, ys in enumerate(rows):
        relay_cube(p, bx + 110, ys[0] - 10, 100, 100, txt=f"RY{i+1}")
        term_block(p, bx, list(ys), ["NO", "COM", "NC"])
    p.text(bx + 160, 1062, "RY4: thin wires, side 2", 13, "middle", c="#dfd")

    # fuse + R2
    p.tag(118, 244, "R2 red/blk", R["red"], stripe=R["black"], w=108)
    p.wire([(118, 244), (150, 244)], c(3), W14, stripe="#111")
    nut(p, 160, 244)
    p.badge(64, 212, 3)
    p.rect(175, 228, 95, 32, fill="#111", st="#000", rx=14)
    p.text(222, 250, "15 A FUSE", 13, "middle", "bold", "#fff")
    p.wire([(270, 244), (330, 244)], c(8), W14, 8, at=(300, 220))
    # 30A COM -> RY1 COM, chain
    p.wire([(330, 256), (300, 256), (300, 499), (330, 499)], c(9), W14, 9, at=(300, 400))
    p.wire([(330, 511), (312, 511), (312, 659), (330, 659)], c(28), W14, 28, at=(312, 560))
    p.wire([(330, 671), (312, 671), (312, 819), (330, 819)], c(30), W14, 30, at=(312, 720))
    # valves / pump from the left
    for n, y, lab, w in ((27, 460, "R5 gray", 90), (29, 620, "R15 tan", 90), (31, 780, "R9 black", 95)):
        p.tag(230, y, lab, c(n), w=w)
        p.wire([(230, y), (330, y)], c(n), W14, n, at=(262, y - 26))

    # blue join (6 screws tied)
    jx = 780
    p.rect(jx - 22, 150, 44, 310, fill="#2e8b57", st="#145a32", sw=2, rx=5)
    p.a(f'<line x1="{jx+14}" y1="170" x2="{jx+14}" y2="440" stroke="#c9a227" stroke-width="4"/>')
    J = [180, 230, 280, 330, 380, 430]
    for y in J:
        p.screw(jx, y)
    p.text(jx, 140, "BLUE JOIN", 15, "middle", "bold")
    p.text(jx, 480, "(terminal block,", 12, "middle", c="#333")
    p.text(jx, 495, "all screws tied)", 12, "middle", c="#333")
    # 10: 30A NO -> join bottom screw, under the 30A board
    p.wire([(330, 195), (285, 195), (285, 350), (700, 350), (700, 430), (jx, 430)], c(10), W14, 10, at=(470, 350))
    # 14: three dark blue
    for y, lab in ((280, "R16 dk blue"), (330, "R21 dk blue"), (380, "3rd dk blue")):
        p.tag(jx - 30, y, lab, R["blue"], w=118)
        p.wire([(jx - 30, y), (jx, y)], R["blue"], W14)
    p.badge(620, 330, 14)
    p.text(jx, 512, "3rd = R24 or R12", 12, "middle", "bold", c="#333")

    # blue 4-relay board, CH1/CH2 screws on left edge
    qx, qy, qw, qh = 1080, 120, 250, 560
    p.rect(qx, qy, qw, qh, fill="#1f5fbf", st="#0b2a5b", sw=3, rx=10)
    p.text(qx + 135, qy + 26, "BLUE 4-RELAY BOARD", 16, "middle", "bold", "#fff")
    C1, C2 = (180, 225, 270), (420, 465, 510)
    relay_cube(p, qx + 90, 175, 130, 100, col="#174a94", txt="CH1")
    relay_cube(p, qx + 90, 415, 130, 100, col="#174a94", txt="CH2")
    term_block(p, qx, list(C1), ["NO", "COM", "NC"])
    term_block(p, qx, list(C2), ["NO", "COM", "NC"])
    p.text(qx + 135, 600, "CH3, CH4: empty", 14, "middle", c="#dde")
    p.text(qx + 135, 625, "pins: side 2", 14, "middle", c="#dde")
    # 15, 16 from the join top screws
    p.wire([(jx, 180), (qx, 180)], c(15), W14, 15, at=(840, 180))
    p.wire([(jx, 230), (870, 230), (870, 510), (qx, 510)], c(16), W14, 16, at=(870, 380))
    # harness wires to CH1/CH2
    for n, y, w in ((17, 225, 92), (18, 264, 108), (19, 426, 108), (21, 465, 120)):
        lab = {17: "R17 red", 18: "R18 yellow", 19: "R19 yellow", 21: "R20 vio/wht"}[n]
        p.tag(qx - 45, y, lab, c(n), stripe=st(n), w=w)
        p.wire([(qx - 45, y), (qx, y)], c(n), W14)
        p.badge(qx - 45 - w - 20, y, n)
    p.wire([(qx - 4, 276), (1056, 276), (1056, 414), (qx - 4, 414)], c(20), W14, 20, at=(1056, 345))

    # caps
    p.text(40, 890, "CAP ALONE:", 17, w="bold", c="#c0392b")
    for n, y, lab in ((1, 935, "R13 orange/blk"), (2, 990, "R3 orange")):
        p.tag(40 + 150, y, lab, c(n), stripe=st(n), anchor="end", w=150)
        p.wire([(190, y), (225, y)], c(n), W14, stripe=st(n))
        nut(p, 238, y)
        p.badge(272, y, n)
    p.text(40, 1030, "R13 can be live", 14, w="bold", c="#c0392b")
    p.text(40, 1060, "Lid switch: its own 120 V", 14, w="bold", c="#c0392b")
    p.text(40, 1078, "wires off and capped too", 14, w="bold", c="#c0392b")
    p.text(40, 1096, "(then side 2, wires 35-36).", 14, w="bold", c="#c0392b")

    # list
    p.rect(620, 720, 860, 390, fill="#fffbe6", st="#7d6608", sw=2, rx=10)
    p.text(640, 748, "Side 1 wires (tick each one)", 18, w="bold")
    legend(p, FRONT + ["J"], 640, 782, 2, 430, rowh=32, fs=14)
    return p


# ======================================================================= BACK: low voltage
def back():
    p = Page()
    header(p, "SIDE 2 · low-voltage wires (thin).  Washer and adapter UNPLUGGED.",
           "Black end = push-on jumper onto a header pin. Unplug the USB-serial adapter before plugging in the 12 V adapter.", "#2e6db4")

    # ESP32 board
    bx, by, bw, bh = 560, 190, 340, 690
    p.rect(bx, by, bw, bh, fill="#1e6e3a", st="#0e3a1e", sw=3, rx=10)
    p.text(bx + 140, 560, "ESP32 BOARD", 20, "middle", "bold", "#fff")
    p.text(bx + 140, 582, "(same board as side 1)", 13, "middle", c="#dfd")
    # power block on top edge: 7-30V GND 5V, and L N empty
    p.rect(610, 172, 180, 36, fill="#2e8b57", st="#145a32", sw=2, rx=4)
    PX = {"7-30V": 640, "GND": 700, "5V": 760}
    for k, x in PX.items():
        p.screw(x, 190)
        p.text(x, 232, k, 15, "middle", "bold", "#fff")
    p.rect(810, 172, 80, 36, fill="#2e8b57", st="#145a32", sw=2, rx=4)
    p.screw(830, 190); p.screw(870, 190)
    p.text(830, 232, "L", 15, "middle", "bold", "#fff"); p.text(870, 232, "N", 15, "middle", "bold", "#fff")
    p.text(850, 252, "EMPTY", 13, "middle", "bold", "#ffb3b3")
    # RY4 on left edge
    relay_cube(p, bx + 60, 650, 100, 110, txt="RY4")
    term_block(p, bx, [660, 705, 750], ["NO", "COM", "NC"])
    p.text(bx + 110, 785, "NC empty", 13, "middle", c="#dfd")
    # GPIO header pins on right edge
    p.rect(bx + bw - 14, 300, 28, 400, fill="#111", st="#000", rx=2)
    G = {"GPIO17": 330, "3V3": 390, "GPIO13": 470, "GPIO4": 530, "GPIO27": 620}
    for k, y in G.items():
        p.pin(bx + bw, y)
        p.text(bx + bw - 22, y + 6, k, 15, "end", "bold", "#fff")
    p.text(bx + bw - 22, 290, "pin header", 13, "end", c="#dfd")
    # 6-pin programming header on bottom edge: 5V TX RX GND GND IO0
    p.rect(620, 866, 240, 28, fill="#111", st="#000", rx=2)
    HX = {}
    for i, k in enumerate(("5V", "TX", "RX", "GND", "GND", "IO0")):
        x = 640 + i * 40
        HX.setdefault(k, []).append(x)
        p.pin(x, 880)
        p.text(x, 858, k, 13, "middle", "bold", "#fff")
    p.text(740, 840, "6-pin header", 13, "middle", c="#dfd")

    # 12 V adapter
    p.rect(40, 95, 150, 95, fill="#222", st="#000", rx=8)
    p.text(115, 135, "12 V", 20, "middle", "bold", "#fff")
    p.text(115, 158, "ADAPTER (≥1 A)", 13, "middle", c="#ccc")
    p.text(40, 215, "Cut off the round tip; with a meter,", 14, w="bold", c="#c0392b")
    p.text(40, 233, "the wire that reads +12 V is +.", 14, w="bold", c="#c0392b")
    p.wire([(190, 120), (628, 120), (628, 184)], c(4), WT, 4, at=(450, 120))
    p.wire([(190, 165), (300, 165), (300, 285)], c(5), WT, 5, at=(250, 165))
    nut(p, 300, 300)
    p.wire([(308, 300), (700, 300), (700, 196)], c(6), WT, 6, at=(470, 300))
    # 30 A board small screws (right edge)
    p.rect(60, 440, 230, 210, fill="#1c1c1c", st="#000", sw=3, rx=10)
    p.text(165, 470, "30 A RELAY BOARD", 15, "middle", "bold", "#fff")
    p.text(165, 492, "(same board as side 1)", 12, "middle", c="#bbb")
    relay_cube(p, 80, 510, 110, 70, col="#2d6cc0", txt="SLA-12VDC")
    p.rect(105, 600, 80, 22, fill="#333", st="#000", rx=2)
    p.rect(145, 597, 40, 28, fill="#1565c0", st="#fff", rx=2)
    p.text(118, 642, "H", 12, "middle", "bold", "#fff"); p.text(165, 642, "L", 12, "middle", "bold", "#ffd400")
    p.text(145, 592, "jumper on L", 12, "middle", "bold", "#ffd400")
    term_block(p, 290, [520, 565, 610], ["IN", "DC−", "DC+"], side="right")
    p.wire([(292, 300), (230, 300), (230, 559), (290, 559)], c(7), WT, 7, at=(230, 420))
    p.wire([(290, 571), (400, 571), (400, 705), (bx, 705)], c(12), WT, 12, at=(400, 640))
    p.wire([(290, 520), (440, 520), (440, 660), (bx, 660)], c(13), WT, 13, at=(470, 520))
    p.wire([(290, 610), (360, 610), (360, 108), (652, 108), (652, 184)], c(11), WT, 11, at=(360, 400))

    # blue board pins (left edge): GND IN1 IN2 IN3 IN4 VCC, and JD-VCC
    qx, qy, qw, qh = 1150, 120, 300, 470
    p.rect(qx, qy, qw, qh, fill="#1f5fbf", st="#0b2a5b", sw=3, rx=10)
    p.text(qx + 160, qy + 28, "BLUE 4-RELAY BOARD", 16, "middle", "bold", "#fff")
    p.text(qx + 160, qy + 48, "(same board as side 1)", 12, "middle", c="#dde")
    p.rect(qx - 14, 180, 28, 260, fill="#111", st="#000", rx=2)
    BP = {}
    for i, k in enumerate(("GND", "IN1", "IN2", "IN3", "IN4", "VCC")):
        y = 200 + i * 44
        BP[k] = y
        p.pin(qx, y)
        p.text(qx + 22, y + 6, k, 15, w="bold", c="#fff")
    p.rect(qx - 14, 480, 28, 60, fill="#111", st="#000", rx=2)
    p.pin(qx, 495); p.pin(qx, 525)
    p.text(qx + 22, 501, "JD-VCC", 15, w="bold", c="#fff")
    p.text(qx + 22, 531, "VCC", 15, w="normal", c="#dde")
    p.text(qx + 120, 516, "jumper OFF", 15, w="bold", c="#ffd400")
    # 22 JD-VCC -> 5V screw ; 23 GND -> ESP32 GND ; 24 VCC -> 3V3 ; 25 IN1 -> GPIO17 ; 26 IN1 -> IN2
    p.wire([(qx, 495), (1010, 495), (1010, 150), (760, 150), (760, 184)], c(22), WT, 22, at=(1010, 300))
    p.wire([(qx, 200), (1040, 200), (1040, 135), (712, 135), (712, 184)], c(23), WT, 23, at=(950, 135))
    p.wire([(qx, BP["VCC"]), (980, 420), (980, 390), (bx + bw, 390)], c(24), WT, 24, at=(940, 390))
    p.wire([(qx - 4, BP["IN1"]), (950, 244), (950, 330), (bx + bw, 330)], c(25), WT, 25, at=(950, 285))
    p.wire([(qx, BP["IN1"] + 6), (1120, BP["IN1"] + 6), (1120, BP["IN2"]), (qx, BP["IN2"])], c(26), WT, 26, at=(1100, 266))
    for y in (495, 200, BP["VCC"], BP["IN1"], BP["IN2"]):
        dupont(p, qx - 12, y)
    for y in (330, 390):
        dupont(p, bx + bw + 12, y)

    # level switch wires (harness) R11, R23 from the right; R1 from below
    for n, y, ty, vx, lab, w in ((33, 470, 820, 960, "R11 brown", 105), (34, 530, 870, 930, "R23 violet", 110)):
        p.tag(1300, ty, lab, c(n), w=w)
        p.wire([(1300 - w, ty), (vx, ty), (vx, y), (bx + bw, y)], c(n), WT, n, at=(1100, ty))
        dupont(p, bx + bw + 12, y)
    p.tag(560, 980, "R1 yellow/blk", c(32), stripe=st(32), anchor="start", w=140)
    p.wire([(700, 980), (760, 980), (760, 886)], c(32), WT, 32, at=(730, 940), stripe="#111")
    dupont(p, 760, 898, horiz=False)
    # the washer's own lid switch, off 120 V, as a dry contact (shut lid = closed = GPIO27 to GND)
    p.rect(1040, 650, 160, 36, fill="#e8f4fb", st="#5d6d7e", sw=2, rx=18)
    p.text(1120, 674, "LID SWITCH", 15, "middle", "bold")
    p.rect(1040, 700, 160, 40, fill="#c0392b", st="#000", rx=3)
    p.text(1120, 716, "washer's own; 120 V", 12, "middle", "bold", "#fff")
    p.text(1120, 732, "wires off + capped", 12, "middle", "bold", "#fff")
    p.text(1120, 760, "lid shut = GPIO27 to GND", 12, "middle", "bold", "#333")
    p.wire([(1040, 668), (1000, 668), (1000, 620), (bx + bw, 620)], c(35), WT, 35, at=(1020, 620))
    dupont(p, bx + bw + 12, 620)
    p.wire([(1200, 668), (1260, 668), (1260, 1040), (800, 1040), (800, 886)], c(36), WT, 36, at=(1260, 960))
    dupont(p, 800, 898, horiz=False)

    # list
    p.rect(30, 700, 500, 410, fill="#fffbe6", st="#7d6608", sw=2, rx=10)
    p.text(48, 728, "Side 2 wires (tick each one)", 18, w="bold")
    legend(p, BACK, 48, 760, 1, 480, rowh=20.5, fs=13)
    return p


pages = [front(), back()]
assert sorted(drawn) == list(range(1, 37)), sorted(drawn)
css = ("@page{size:letter landscape;margin:0.2in}*{-webkit-print-color-adjust:exact;print-color-adjust:exact}"
       "body{margin:0}.pg{width:10.6in;height:8.05in;page-break-after:always;break-after:page}.pg:last-child{page-break-after:auto}")
open(sys.argv[1], 'w').write('<!DOCTYPE html><html><head><meta charset="utf-8"><title>Washer timer replacement: wiring picture</title><style>'
                             + css + '</style></head><body>' + "".join('<div class="pg">' + p.svg() + '</div>' for p in pages) + '</body></html>')
print("wires:", len(set(drawn)))
