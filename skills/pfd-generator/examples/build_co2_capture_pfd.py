# -*- coding: utf-8 -*-
"""Example PFD: 30 wt% MEA post-combustion CO2 capture unit (Unit 100).

Run from this folder:  python3 build_co2_capture_pfd.py
Stream values are an illustrative, mass-balanced basis, not a simulation.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
from pfd_lib import (PFD, PROC, STEAM, CW, GAS, DIN2403, FEED_LIQ, FEED_GAS,  # noqa: E402
                     RECYCLE, RECYCLE_GAS, readable, render, export)

# House style: battery-limit feeds/products deep, internal streams lighter
# house style: battery-limit feeds/products strong, circulating loops light
C = {"amine": PROC, "gas": FEED_GAS, "feedgas": FEED_GAS, "ovgas": GAS,
     "overhead": PROC, "water": PROC, "lean": RECYCLE, "makeup": FEED_LIQ,
     "reflux": RECYCLE, "vapour": RECYCLE_GAS, "steam": STEAM, "cond": STEAM, "cw": CW}

d = PFD(1600, 1150)

# ---------------------------------------------------------------- sheet title
d.sheet_title("CO\u2082 CAPTURE UNIT 100",
              "MEA absorption  |  Lean/rich heat integration  |  Steam-stripped regeneration")

# ---------------------------------------------------------------- equipment
blower = d.fan(170, 600, driver="M")
absr = d.column(300, 180, 84, 470, kind="packed", beds=2)
e102 = d.hx(490, 400)
p101 = d.pump(520, 700, facing="right")
e101 = d.shell_tube(640, 497, 170, 46)
p102 = d.pump(900, 700, facing="left")
strp = d.column(1000, 230, 84, 420, kind="trays", trays=12)
e103 = d.hx(1170, 180)
drum = d.drum_h(1250, 290, 140, 82, level=338)
p103 = d.pump(1240, 440, facing="left")
e104 = d.hx(1190, 610)

# ---------------------------------------------------------------- process streams
# 1  flue gas -> blower -> absorber
d.stream(f"M 40,600 L {blower['inlet'][0]},600", color=C["feedgas"])
d.stream(f"M {blower['outlet'][0]},600 L {absr['left']},600", color=C["feedgas"])
# 2  treated gas
ax, ay = absr["top"]
d.stream(f"M {ax},{ay} L {ax},128", color=C["gas"])
# 4  rich amine absorber -> P-101
bx, by = absr["bottom"]
sx, sy = p101["suction"]
d.stream(f"M {bx},{by} L {bx},700 L {sx},{sy}", color=C["amine"])
# 5  P-101 -> E-101 tube side
dx, dy = p101["discharge"]
lx, ly = e101["left"]
d.stream(f"M {p101['outlet'][0]},{dy} L {dx},{dy} L {dx},{ly} L {lx},{ly}", color=C["amine"])
# 6  E-101 -> stripper feed
rx, ry = e101["right"]
d.stream(f"M {rx},{ry} L 950,{ry} L 950,360 L {strp['left']},360", color=C["amine"])
# 11 stripper bottoms -> P-102
sbx, sby = strp["bottom"]
s2x, s2y = p102["suction"]
d.stream(f"M {sbx},{sby} L {sbx},700 L {s2x},{s2y}", color=C["lean"])
# 12 P-102 -> E-101 shell in
d2x, d2y = p102["discharge"]
inx, iny = e101["shell_bottom"](0.85)
d.stream(f"M {p102['outlet'][0]},{d2y} L {d2x},{d2y} L {d2x},600 L {inx},600 L {inx},{iny}", color=C["lean"])
# 13 E-101 shell out -> mixer
ox, oy = e101["shell_top"](0.15)
d.stream(f"M {ox},{oy} L {ox},400 L 600,400", arrow=False, color=C["lean"])
# 14 make-up water
d.stream("M 600,300 L 600,396", main=False, color=C["makeup"])
d.junction(600, 400, color=C["lean"])
# 15 mixer -> E-102
d.stream(f"M 600,400 L {e102['right'][0]},400", color=C["lean"])
# 3  E-102 -> absorber top
d.stream(f"M {e102['left'][0]},400 L 430,400 L 430,250 L {absr['right']},250", color=C["lean"])
# 7  stripper overhead -> E-103
tx, ty = strp["top"]
d.stream(f"M {tx},{ty} L {tx},180 L {e103['left'][0]},180", color=C["ovgas"])
# 8  E-103 -> V-101
inx2, iny2 = drum["top"](0.28)
d.stream(f"M {e103['right'][0]},180 L {inx2},180 L {inx2},{iny2}", color=C["overhead"])
# 10 CO2 product
vx, vy = drum["top"](0.85)
d.stream(f"M {vx},{vy} L {vx},250 L 1556,250", color=C["gas"])
# reflux: V-101 -> P-103 -> stripper (9)
bx3, by3 = drum["bottom"](0.5)
s3x, s3y = p103["suction"]
d.stream(f"M {bx3},{by3} L {bx3},440 L {s3x},{s3y}", color=C["reflux"])
d3x, d3y = p103["discharge"]
d.stream(f"M {p103['outlet'][0]},{d3y} L {d3x},{d3y} L {d3x},300 L {strp['right']},300", color=C["reflux"])
# reboiler circulation
d.stream(f"M {strp['right']},610 L {e104['left'][0]},610", color=C["lean"])
d.stream(f"M {e104['top'][0]},{e104['top'][1]} L {e104['top'][0]},540 "
         f"L {strp['right']},540", color=C["vapour"])

# ---------------------------------------------------------------- utilities
d.utility(f"M {e102['top'][0]},335 L {e102['top'][0]},{e102['top'][1]}", C["cw"])
d.utility(f"M {e102['bottom'][0]},{e102['bottom'][1]} L {e102['bottom'][0]},466", C["cw"])
d.util_label(e102["top"][0], 328, "cw", C["cw"])
d.util_label(e102["bottom"][0], 480, "cwr", C["cw"])

d.utility(f"M {e103['top'][0]},118 L {e103['top'][0]},{e103['top'][1]}", C["cw"])
d.utility(f"M {e103['bottom'][0]},{e103['bottom'][1]} L {e103['bottom'][0]},232", C["cw"])
d.util_label(e103["top"][0] + 20, 128, "cw", C["cw"])
d.util_label(e103["bottom"][0] - 4, 246, "cwr", C["cw"])

d.utility(f"M 1310,610 L {e104['right'][0]},610", C["steam"])
d.util_label(1322, 614, "lps", C["steam"], anchor="start")
d.utility(f"M {e104['bottom'][0]},{e104['bottom'][1]} L {e104['bottom'][0]},676", C["cond"])
d.util_label(e104["bottom"][0], 690, "cond", C["cond"])

# ---------------------------------------------------------------- stream flags
for x, y, n in [(90, 600, 1) if False else (250, 600, 1), (ax, 152, 2),
                (430, 320, 3), (420, 700, 4), (dx, 600, 5), (880, 520, 6),
                (1096, 180, 7), (inx2, 236, 8), (1150, 300, 9), (1460, 250, 10),
                (975, 700, 11), (d2x, 640, 12), (ox, 452, 13), (600, 340, 14),
                (545, 400, 15)]:
    role = {1: "feedgas", 2: "gas", 10: "gas", 7: "ovgas", 8: "overhead", 9: "reflux",
            14: "makeup", 3: "lean", 11: "lean", 12: "lean", 13: "lean",
            15: "lean"}.get(n, "amine")
    d.flag(x, y, n, color=C[role])

# ---------------------------------------------------------------- labels
d.end_label(48, 568, "Flue gas", sub="from FGD")
d.end_label(ax + 16, 136, "Treated gas", color=readable(C["gas"]), sub="to stack")
d.end_label(1556, 218, "CO₂ product", anchor="end", color=readable(C["gas"]),
            sub="to compression")
d.end_label(612, 290, "Make-up water", sub=None)

d.tag(196, 650, "K-101", "Flue gas blower", "0.3 MW", anchor="start")
d.tag(290, 400, "T-101", "CO\u2082 absorber", "Packed, 2 beds", anchor="end")
d.tag(514, 447, "E-102", "Lean amine cooler", "9.7 MW", anchor="start")
d.tag(548, 712, "P-101", "Rich amine pump", "47 kW", anchor="start")
d.tag(705, 572, "E-101", "Lean/rich exchanger", "25 MW")
d.tag(858, 712, "P-102", "Lean amine pump", "45 kW", anchor="end")
d.tag(1100, 470, "T-102", "Stripper", "12 trays", anchor="start")
d.tag(1198, 212, "E-103", "Condenser", "7.0 MW", anchor="start")
d.tag(1320, 310, "V-101", "Reflux drum", None, anchor="middle")
d.tag(1240, 486, "P-103", "Reflux pump", "2 kW")
d.tag(1228, 644, "E-104", "Reboiler", "16.2 MW", anchor="start")

# ---------------------------------------------------------------- stream table
streams = [str(i) for i in range(1, 16)]
d.stream_table([
    ("Stream", streams),
    ("Temperature (°C)", ["45", "40", "40", "48", "48", "105", "98", "40", "40",
                               "40", "120", "120", "63", "25", "63"]),
    ("Pressure (bar a)", ["1.10", "1.01", "1.20", "1.10", "4.00", "3.50", "1.90", "1.80",
                          "3.00", "1.80", "2.00", "5.00", "4.50", "4.50", "4.50"]),
    ("Vapour fraction", ["1.00", "1.00", "0.00", "0.00", "0.00", "0.00", "1.00", "0.41",
                         "0.00", "1.00", "0.00", "0.00", "0.00", "0.00", "0.00"]),
    ("Total flow (t/h)", ["100.0", "83.8", "400.0", "416.2", "416.2", "416.2", "26.2",
                          "26.2", "9.8", "16.4", "399.8", "399.8", "399.8", "0.2",
                          "400.0"]),
    ("CO₂ flow (t/h)", ["18.0", "1.8", "20.0", "36.2", "36.2", "36.2", "16.2",
                             "16.2", "0.0", "16.2", "20.0", "20.0", "20.0", "0.0",
                             "20.0"]),
], y=770)

# ---------------------------------------------------------------- footer
d.notes(40, 912, "DESIGN BASIS & NOTES", [
    "1. 30 wt% aqueous MEA; 90 % CO₂ capture; regeneration energy 3.6 GJ/t CO₂.",
    "2. Stream data are an illustrative mass-balanced basis, not a simulation result.",
    "3. Conceptual PFD: omits relief, isolation & drain valves, instrumentation,",
    "    spare pumps (A/B), reclaimer, filtration and water wash section.",
])
d.legend([("Process", PROC, "line"), ("Gas / vapour", GAS, "line"),
          ("Gas feed / product", FEED_GAS, "line"), ("Steam", STEAM, "utility"),
          ("Cooling water", CW, "utility"), ("Stream number", PROC, "flag")],
         x=40, y=1100)
d.title_block("CO₂ CAPTURE UNIT 100",
              subtitle="MEA absorption and regeneration",
              dwg_no="PFD-100-001", rev="A", date="2026-11-29")

name = "co2-capture-unit-pfd"
svg = d.save(os.path.join(HERE, name + ".svg"))
try:
    export(svg, ("png", "pdf"), paper="A3")
except Exception as exc:  # renderer optional
    print("render skipped:", exc)
print(svg)
