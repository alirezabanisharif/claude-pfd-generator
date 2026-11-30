# -*- coding: utf-8 -*-
"""Example PFD: simple ethanol-water distillation, Column C-101.

A single binary-distillation column: no recycle, no reactor - a quick,
self-contained test of the tool. Feed is a dilute ethanol-water mixture
(e.g. a fermentation "beer"); the column concentrates it to an industrial-
strength (90 wt%) ethanol distillate, with a near-pure water bottoms.

    Feed       10.0 t/h, 20 wt% ethanol
    Distillate 90 wt% ethanol   (below the ethanol/water azeotrope, 95.6 wt%;
                                  reaching fuel-grade would need a further
                                  dehydration step, not shown)
    Bottoms    0.1 wt% ethanol  (stripped water)

Stream data are an illustrative mass-balanced basis, not a simulation result.

Run from this folder:  python3 build_ethanol_column_pfd.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
from pfd_lib import PFD, PROC, GAS, CW, STEAM, FEED_LIQ, RECYCLE, export  # noqa: E402

# =============================================================== basis & balance
F = 10000.0          # feed, kg/h
ZF = 0.20             # feed ethanol, wt frac
XD = 0.90             # distillate ethanol, wt frac
XB = 0.001            # bottoms ethanol, wt frac
RR = 2.5              # reflux ratio (mass)

D = (F * ZF - F * XB) / (XD - XB)
B = F - D
OVHD = (1 + RR) * D
REFLUX = RR * D

assert abs(F - (D + B)) < 1e-6
assert abs(F * ZF - (D * XD + B * XB)) < 1e-6          # ethanol balance closes

def comp(total, x):
    return {"eth": total * x, "h2o": total * (1 - x)}

STREAMS = {
    1: (comp(F, ZF), 25, 2.0, 0.00),
    2: (comp(F, ZF), 26, 3.0, 0.00),
    3: (comp(OVHD, XD), 80, 1.3, 1.00),
    4: (comp(OVHD, XD), 80, 1.2, 0.00),
    5: (comp(REFLUX, XD), 80, 1.5, 0.00),
    6: (comp(D, XD), 80, 1.2, 0.00),
    7: (comp(B, XB), 100, 1.6, 0.00),
    8: (comp(B, XB), 100, 1.8, 0.00),
}

def fmt(v):
    return f"{v:,.0f}".replace(",", " ") if v >= 0.5 else "–"

Q_COND = (OVHD * 0.90 * 840 + OVHD * 0.10 * 2260) / 3600          # approx, kW: eth+water latent
Q_REB = Q_COND * 1.08 / 1000                                       # MW
Q_COND = Q_COND / 1000                                             # MW

# =============================================================== drawing
W, H = 1450, 1360
d = PFD(W, H)
d.sheet_title("ETHANOL-WATER DISTILLATION, COLUMN C-101",
              "Single column  |  No recycle, no reaction  |  Illustrative test case")

# ---------------------------------------------------------------- equipment
# Symbols only: every line below is routed automatically around them.
p101 = d.pump(200, 480)
t101 = d.column(420, 260, 90, 440, kind="trays", trays=18)
e101 = d.hx(640, 150)
v101 = d.drum_h(760, 115, 140, 70, level=157)
p102 = d.pump(720, 300, facing="left")
e102 = d.kettle(600, 760, 150, 60)
p103 = d.pump(900, 860)

# battery-limit labels first, so the router keeps lines off them
d.end_label(48, 446, "Feed", sub="20 wt% ethanol, ex storage")
d.end_label(1414, 366, "Distillate", anchor="end", sub="90 wt% ethanol")
d.end_label(1414, 906, "Bottoms", anchor="end", sub="stripped water, to WWT")

# ---------------------------------------------------------------- process streams
s1 = d.route((40, 480), p101["suction"], color=FEED_LIQ)
s2 = d.route(p101["outlet"], (t101["left"], 470), color=FEED_LIQ)
s3 = d.route(t101["top"], e101["left"], color=GAS)
s4 = d.route(e101["right"], v101["left"])
s5a = d.route(v101["bottom"](0.3), p102["suction"], color=RECYCLE)
s5 = d.route(p102["outlet"], (t101["right"], 300), color=RECYCLE)
s6 = d.route(v101["bottom"](0.8), (1410, 400), color=FEED_LIQ)
s7 = d.route(t101["bottom"], e102["liquid_in"])
d.route(e102["vapour"], (t101["right"], 660), color=GAS)        # boil-up, unnumbered
s8a = d.route(e102["overflow"], p103["suction"])
s8 = d.route(p103["outlet"], (1410, 940))

# ---------------------------------------------------------------- utilities
d.route((e101["top"][0], 80), e101["top"], color=CW, main=False)
d.route(e101["bottom"], (e101["bottom"][0], 215), color=CW, main=False)
d.util_label(e101["top"][0] + 10, 84, "cw", CW, anchor="start")
d.util_label(e101["bottom"][0] + 10, 222, "cwr", CW, anchor="start")
kx, ky = e102["left"]
d.utility(f"M {kx-60},{ky-8} L {kx},{ky-8}", STEAM)
d.utility(f"M {kx},{ky+8} L {kx-60},{ky+8}", STEAM)
d.util_label(kx - 64, ky - 4, "lps", STEAM, anchor="end")
d.util_label(kx - 64, ky + 18, "cond", STEAM, anchor="end")

# ---------------------------------------------------------------- stream flags
for path, n, col in ((s1, 1, FEED_LIQ), (s2, 2, FEED_LIQ), (s3, 3, GAS), (s4, 4, PROC),
                     (s5, 5, RECYCLE), (s6, 6, FEED_LIQ), (s7, 7, PROC), (s8, 8, PROC)):
    d.flag_on(path, n, col)

# ---------------------------------------------------------------- labels

d.tag_auto(p101, "P-101", "Feed pump", prefer=("below", "above"))
d.tag_auto(t101, "C-101", "Distillation column", "18 trays", prefer=("left", "right"))
d.tag_auto(e101, "E-101", "Overhead condenser", f"{Q_COND:.2f} MW", prefer=("left", "above"))
d.tag_auto(v101, "V-101", "Reflux drum", prefer=("above", "right"))
d.tag_auto(p102, "P-102", "Reflux pump", prefer=("right", "below"))
d.tag_auto(e102, "E-102", "Reboiler", f"{Q_REB:.2f} MW", prefer=("below", "right"))
d.tag_auto(p103, "P-103", "Bottoms pump", prefer=("below", "right"))

# ---------------------------------------------------------------- stream table
cols = list(range(1, 9))

def row(f):
    return [f(n) for n in cols]

d.stream_table([
    ("Stream", [str(n) for n in cols]),
    ("Temperature (°C)", row(lambda n: f"{STREAMS[n][1]}")),
    ("Pressure (bar a)", row(lambda n: f"{STREAMS[n][2]:.1f}")),
    ("Vapour fraction", row(lambda n: f"{STREAMS[n][3]:.2f}")),
    ("Total flow (t/h)", row(lambda n: fmt(sum(STREAMS[n][0].values()) / 1000))),
    ("Ethanol (t/h)", row(lambda n: fmt(STREAMS[n][0]["eth"] / 1000))),
    ("Water (t/h)", row(lambda n: fmt(STREAMS[n][0]["h2o"] / 1000))),
], y=960, row_h=19, label_w=150, size=9.5)

# ---------------------------------------------------------------- footer
d.notes(40, 1130, "DESIGN BASIS & NOTES", [
    f"1. Feed {F/1000:.0f} t/h, {ZF*100:.0f} wt% ethanol; distillate {XD*100:.0f} wt% "
    f"ethanol; bottoms {XB*100:.1f} wt% ethanol; reflux ratio {RR:.1f}.",
    "2. Simple illustrative mass balance (specified splits); does not model the "
    "ethanol/water azeotrope (95.6 wt%) or column hydraulics. Not a simulation.",
    "3. Conceptual PFD: relief, isolation & drain valves, instrumentation and a "
    "spare pump set (A/B) are not shown.",
])
d.legend([("Process", PROC, "line"), ("Gas / vapour", GAS, "line"),
          ("Feed / product", FEED_LIQ, "line"), ("Steam", STEAM, "utility"),
          ("Cooling water", CW, "utility"), ("Stream no.", PROC, "flag")],
         x=40, y=H - 50, size=9.5)
d.title_block("ETHANOL-WATER DISTILLATION",
              subtitle="Column C-101",
              dwg_no="PFD-500-001", rev="A", date="2026-11-30")

name = "ethanol-column-pfd"
svg = d.save(os.path.join(HERE, name + ".svg"))
try:
    export(svg, ("png", "pdf"), paper="A3")
except Exception as exc:  # renderer optional
    print("render skipped:", exc)
print(svg)
print(f"D={D:.1f} kg/h  B={B:.1f} kg/h  Q_cond={Q_COND:.2f} MW  Q_reb={Q_REB:.2f} MW")
