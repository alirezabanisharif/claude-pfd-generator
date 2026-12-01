# -*- coding: utf-8 -*-
"""Example PFD: TEG gas dehydration unit, Unit 200.

Wet gas (5 MMSCMD, 70 bar, water-saturated) is dried in a trayed contactor
with lean triethylene glycol (TEG). Rich glycol cools the still-column reflux
coil, flashes off dissolved gas, is filtered, preheated against lean glycol
and regenerated in a still column on a fired reboiler.

Stream data: an illustrative mass-balanced basis computed below (water
content of saturated gas and TEG circulation from standard rules of thumb),
not a simulation result.

Run from this folder:  python3 build_teg_dehydration_pfd.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
from pfd_lib import PFD, PROC, GAS, SUB, FEED_LIQ, FEED_GAS, RECYCLE, export  # noqa: E402

# =============================================================== basis & balance
SM3_H = 5.0e6 / 24              # 5 MMSCMD -> Sm3/h (15 C, 1.013 bar)
VM = 23.645                     # m3/kmol at standard conditions
MW_GAS = 18.5                   # lean natural gas
GAS_KG = SM3_H / VM * MW_GAS    # dry hydrocarbon gas, kg/h
W_SAT = 0.62e-3                 # kg water / Sm3, saturated at 70 bar, 30 C
W_SPEC = 65e-6                  # kg water / Sm3 in dry gas (dew point about -10 C)
FREE_W = 150.0                  # free water caught by the inlet scrubber, kg/h
L_PER_KG = 25.0                 # TEG circulation, litre per kg water removed
RHO_TEG = 1.12                  # kg/L
LEAN_WT = 0.990                 # lean TEG purity, wt
DISS = 8.0                      # hydrocarbon dissolved in rich TEG, kg/h

w_in = SM3_H * W_SAT
w_out = SM3_H * W_SPEC
w_rem = w_in - w_out
lean = L_PER_KG * w_rem * RHO_TEG                 # lean solution, kg/h
teg, w_lean = lean * LEAN_WT, lean * (1 - LEAN_WT)

def c(g=0.0, w=0.0, t=0.0):
    return {"gas": g, "water": w, "teg": t}

feed = c(GAS_KG, w_in + FREE_W)
free_liq = c(0, FREE_W)
to_contactor = c(GAS_KG, w_in)
dry = c(GAS_KG - DISS, w_out)
rich = c(DISS, w_lean + w_rem, teg)
flash_gas = c(DISS)
rich_f = c(0, w_lean + w_rem, teg)
ovhd = c(0, w_rem)
lean_s = c(0, w_lean, teg)

S = {   # no: (composition, T C, P bar a, vapour)
    1: (feed, 30, 70.0, 1), 2: (free_liq, 30, 70.0, 0), 3: (to_contactor, 30, 70.0, 1),
    4: (dry, 35, 69.5, 1), 5: (rich, 38, 70.0, 0), 6: (rich, 60, 5.0, 0),
    7: (flash_gas, 60, 5.0, 1), 8: (rich_f, 60, 5.0, 0), 9: (rich_f, 58, 4.0, 0),
    10: (rich_f, 150, 3.0, 0), 11: (ovhd, 100, 1.1, 1), 12: (lean_s, 204, 1.2, 0),
    13: (lean_s, 200, 1.2, 0), 14: (lean_s, 95, 1.1, 0), 15: (lean_s, 96, 72.0, 0),
    16: (lean_s, 45, 71.0, 0),
}
tot = {n: sum(v[0].values()) for n, v in S.items()}

def close(a, b, tol=0.01):
    assert abs(a - b) < tol, (a, b)

close(tot[1], tot[2] + tot[3])               # inlet scrubber
close(tot[3] + tot[16], tot[4] + tot[5])     # contactor
close(tot[6], tot[7] + tot[8])               # flash drum
close(tot[10], tot[11] + tot[12])            # still column + reboiler
close(tot[1] + 0, tot[2] + tot[4] + tot[7] + tot[11])   # overall (TEG loop closed)

Q_REB = 2000 * (L_PER_KG * w_rem / 3.785) * 1.055 / 3.6e6   # 2000 Btu/gal TEG rule, MW
Q_COOL = lean * 2.6 * (96 - 45) / 3.6e6
Q_LR = tot[9] * 2.6 * (150 - 58) / 3.6e6

def fmt(v):
    return f"{v:,.0f}".replace(",", " ") if v >= 0.5 else "–"

# =============================================================== drawing
MIRROR_REB = False
W, H = 1800, 1400
d = PFD(W, H)
d.sheet_title("TEG GAS DEHYDRATION UNIT 200",
              "Trayed glycol contactor  |  Flash, filtration and heat recovery  |  "
              "Still column on fired reboiler")

# ---------------------------------------------------------------- equipment
# The glycol loop is a ring run clockwise: rich glycol leaves the contactor
# bottom and travels along the bottom of the sheet, through the reflux coil
# (straight across the still top), flash drum, filters and lean/rich
# exchanger into the still; lean glycol returns along the top to the
# contactor's top tray. Still column stands on a direct-fired reboiler.
v201 = d.vessel_v(150, 440, 80, 220, level=605, demister=True)
t201 = d.column(400, 250, 100, 480, kind="trays", trays=8)
e201 = d.air_cooler(580, 140, 110)
t202 = d.column(1080, 300, 80, 260, kind="packed", beds=1)
h201 = d.kettle(1008, 610, 180, 70, mirror=MIRROR_REB)
v203 = d.drum_h(1040, 800, 150, 80, level=840)
v202 = d.drum_h(1442, 300, 150, 80, level=345)
f201 = d.filter(1490, 450, 54, 54)
f202 = d.filter(1490, 560, 54, 54)
e202 = d.shell_tube(1280, 690, 210, 46)
p201 = d.pump(1610, 860)

# ---------------------------------------------------------------- battery-limit labels
d.end_label(48, 476, "Wet gas", sub="5 MMSCMD, 70 bar")

# ---------------------------------------------------------------- process streams
s1 = d.route((40, 510), (v201["left"], 510), color=FEED_GAS)
s2 = d.leave(v201["bottom"], 100, "Free liquids", "to closed drain", main=False)
s3 = d.route(v201["top"], (t201["left"], 680), color=GAS)
s4 = d.leave(t201["top"], 110, "Dry gas", "to sales, 65 mg/Sm\u00b3 water", color=FEED_GAS)
s5 = d.route(t201["bottom"], (700, 820), color=PROC, arrow=False)
d.valve(709, 820, control=True)
s6 = d.route((718, 820), (t202["left"], 340), color=PROC, start="right",
             start_run=70)                                               # into reflux coil
d.add('<line x1="1080" y1="340" x2="1160" y2="340" stroke="#404d60" '
      'stroke-width="1.2" stroke-dasharray="3,3"/>')                         # coil across the top
d.route((t202["right"], 340), v202["left"], color=PROC)                    # out of reflux coil
s8 = d.route(v202["bottom"](0.5), f201["top"])
d.route(f201["bottom"], f202["top"])
s9 = d.route(f202["bottom"], e202["right"])
s10 = d.route(e202["left"], (t202["right"], 480))
s11 = d.leave(t202["top"], 100, "Water vapour", "to atmosphere / incinerator",
              color=GAS, main=False)
d.route(t202["bottom"], h201["vapour"], arrow=False)                     # still sits on reboiler
s12 = d.route(h201["overflow"], v203["top"](0.7), color=RECYCLE)
s13 = d.route(v203["right"], e202["shell_bottom"](0.15), color=RECYCLE)
s14 = d.route(e202["shell_bottom"](0.85), p201["suction"], color=RECYCLE)
s15 = d.route(p201["outlet"], e201["right"], color=RECYCLE)
s16 = d.route(e201["left"], (t201["right"], 300), color=RECYCLE)

# fuel system of the fire-tube reboiler: flash gas (stream 7) is burnt first,
# make-up fuel gas from the site header covers the rest. Flue gas leaves
# through the stack on the burner end. Utilities are thin dashed slate lines
# with their code (colour follows the fluid, never the duty it delivers).
fx, fy = h201["channel"]
sg = 1 if MIRROR_REB else -1                 # side the burner faces
J = (fx + sg * 50, fy)
stk = d.stack(fx - sg * 22, fy - 125, fy - 21)
d.leave(stk["top"], 60, "Flue gas", "to atmosphere", color=SUB, main=False, dash="6,4")
d.stream(f"M {J[0]},{fy+70} L {J[0]},{fy}", color=SUB, main=False, dash="6,4",
         arrow=False)                                    # make-up fuel gas from below
d.util_label(J[0], fy + 84, "fg", SUB, anchor="middle")
# flash gas to the burner through continuation connector "A" (a direct line
# would have to cross the glycol ring)
fa = d.connector(J[0] - 0, fy - 70, "A", direction="down", color=GAS)
d.stream(f"M {fa['tip'][0]},{fa['tip'][1]} L {J[0]},{fy}", color=GAS, main=False, arrow=False)
vx, vy = v202["top"](0.75)
s7 = [(vx, vy), (vx, vy - 60)]
d.stream(f"M {vx},{vy} L {vx},{vy-60}", color=GAS, main=False, arrow=False)
d.connector(vx, vy - 60, "A", direction="up", color=GAS)
d.txt(vx - 16, vy - 82, "flash gas to burner", size=9, fill=GAS, anchor="end")
d.txt(J[0] - 16, fy - 82, "flash gas", size=9, fill=GAS, anchor="end")
d.junction(*J, color=SUB)
d.stream(f"M {J[0]},{fy} L {fx},{fy}", color=SUB, main=False, dash="6,4")

# ---------------------------------------------------------------- stream flags
paths = [s1, s2, s3, s4, s5, s6, s7, s8, s9, s10, s11, s12, s13, s14, s15, s16]
cols = {1: FEED_GAS, 3: GAS, 4: FEED_GAS, 7: GAS, 11: GAS,
        12: RECYCLE, 13: RECYCLE, 14: RECYCLE, 15: RECYCLE, 16: RECYCLE}
for n, path in enumerate(paths, start=1):
    d.flag_on(path, n, cols.get(n, PROC))

# ---------------------------------------------------------------- tags
d.tag_auto(v201, "V-201", "Inlet scrubber", prefer=("below", "above"))
d.tag_auto(t201, "T-201", "Glycol contactor", "8 trays", prefer=("left", "right"))
d.tag_auto(e201, "E-201", "Lean glycol cooler", f"{Q_COOL:.2f} MW", prefer=("above", "below"))
d.tag_auto(v202, "V-202", "Rich glycol flash drum", prefer=("below", "left"))
d.tag_auto(f201, "F-201", "Cartridge filter", prefer=("below", "above"))
d.tag_auto(f202, "F-202", "Carbon filter", prefer=("below", "above"))
d.tag_auto(e202, "E-202", "Lean/rich exchanger", f"{Q_LR:.2f} MW", prefer=("above", "below"))
d.tag_auto(t202, "T-202", "Still column", "with reflux coil", prefer=("left", "right"))
d.tag_auto(h201, "H-201", "Glycol reboiler, fired", f"{Q_REB:.2f} MW", prefer=("left", "below"))
d.tag_auto(v203, "V-203", "Surge drum", prefer=("below", "right"))
d.tag_auto(p201, "P-201", "Glycol pump", prefer=("below", "left"))

# ---------------------------------------------------------------- stream table
nos = list(range(1, 17))
d.stream_table([
    ("Stream", [str(n) for n in nos]),
    ("Temperature (°C)", [str(S[n][1]) for n in nos]),
    ("Pressure (bar a)", [f"{S[n][2]:.1f}" for n in nos]),
    ("Vapour fraction", [f"{S[n][3]:.2f}" for n in nos]),
    ("Total flow (kg/h)", [fmt(tot[n]) for n in nos]),
    ("Gas (kg/h)", [fmt(S[n][0]["gas"]) for n in nos]),
    ("Water (kg/h)", [fmt(S[n][0]["water"]) for n in nos]),
    ("TEG (kg/h)", [fmt(S[n][0]["teg"]) for n in nos]),
], y=990, row_h=17, label_w=140, size=8.8)

# ---------------------------------------------------------------- footer
d.notes(40, 1160, "DESIGN BASIS & NOTES", [
    f"1. Wet gas 5 MMSCMD (MW 18.5) at 70 bar, 30 °C, water-saturated ({W_SAT*1000:.2f} g/Sm³); "
    f"dry gas {W_SPEC*1e6:.0f} mg/Sm³. Water removed {w_rem:.0f} kg/h.",
    f"2. Lean TEG {LEAN_WT*100:.1f} wt%, {L_PER_KG:.0f} L per kg water removed "
    f"({lean:,.0f} kg/h). Reboiler duty from the 2000 Btu/gal TEG rule of thumb.",
    "3. Illustrative mass balance (closes around every unit); TEG losses and stripping gas "
    "neglected. Not a simulation.",
    "4. Conceptual PFD: relief, isolation and drain valves, instrumentation and spare pump "
    "(A/B) are not shown.",
])
d.legend([("Process", PROC, "line"), ("Gas / vapour", GAS, "line"),
          ("Gas feed / product", FEED_GAS, "line"), ("Fuel gas (fg)", SUB, "dashed"),
          ("Stream no.", PROC, "flag")], x=40, y=H - 50, size=9.5)
d.title_block("TEG GAS DEHYDRATION UNIT 200", subtitle="Glycol contactor and regeneration",
              dwg_no="PFD-200-001", rev="A", date="2026-11-30")

svg = d.save(os.path.join(HERE, "teg-dehydration-pfd.svg"))
try:
    export(svg, ("png", "pdf"), paper="A3")
except Exception as exc:  # renderer optional
    print("render skipped:", exc)
print(svg)
print(f"water in {w_in:.0f} / removed {w_rem:.0f} kg/h, lean TEG {lean:.0f} kg/h, "
      f"reboiler {Q_REB:.2f} MW")
