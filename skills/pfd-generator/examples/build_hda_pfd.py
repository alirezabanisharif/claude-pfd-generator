# -*- coding: utf-8 -*-
"""Example PFD: toluene hydrodealkylation (HDA) to benzene, Unit 300.

    C7H8 + H2 -> C6H6 + CH4        (adiabatic packed-bed reactor)

Feed/effluent heat integration, fired heater, flash separation, recycle-gas
compressor with purge to fuel gas, benzene column with total condenser and
reboiler, unconverted toluene recycled to the feed.

The stream table is COMPUTED below from a stated basis, so the mass balance
closes by construction (ideal split: H2/CH4 leave the flash as vapour,
aromatics as liquid). Values are illustrative, not a simulation.

Run from this folder:  python3 build_hda_pfd.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
from pfd_lib import (PFD, PROC, GAS, CW, STEAM, FEED_LIQ, FEED_GAS, RECYCLE,  # noqa: E402
                     RECYCLE_GAS, render, export)

# =============================================================== basis & balance
MW = {"tol": 92.141, "bz": 78.114, "h2": 2.016, "ch4": 16.043}   # C7H8 + H2 = C6H6 + CH4 closes
BZ = 10000.0 / MW["bz"]          # benzene product, kmol/h (10 t/h)
X = 0.75                         # per-pass toluene conversion
RATIO = 5.0                      # H2 / toluene at reactor inlet (molar)
YH_FRESH, YH_REC = 0.95, 0.60    # H2 mole fraction: make-up gas / recycle gas

tol_fresh = BZ                                   # 100 % selectivity
tol_rx_in = BZ / X
tol_rec = tol_rx_in - BZ
# purge P and fresh gas F from H2 and CH4 balances around the loop
P = (BZ + (1 - YH_FRESH) * BZ / YH_FRESH) / ((1 - YH_REC) - (1 - YH_FRESH) * YH_REC / YH_FRESH)
F = (BZ + YH_REC * P) / YH_FRESH
h2_rx_in = RATIO * tol_rx_in
R = (h2_rx_in - YH_FRESH * F) / YH_REC           # recycle gas after purge

def s(tol=0.0, bz=0.0, h2=0.0, ch4=0.0):
    return {"tol": tol, "bz": bz, "h2": h2, "ch4": ch4}

gas_rec = s(h2=YH_REC * R, ch4=(1 - YH_REC) * R)
gas_fresh = s(h2=YH_FRESH * F, ch4=(1 - YH_FRESH) * F)
purge = s(h2=YH_REC * P, ch4=(1 - YH_REC) * P)
rx_in = s(tol=tol_rx_in, h2=gas_rec["h2"] + gas_fresh["h2"],
          ch4=gas_rec["ch4"] + gas_fresh["ch4"])
rx_out = s(tol=tol_rec, bz=BZ, h2=rx_in["h2"] - BZ, ch4=rx_in["ch4"] + BZ)
vap = s(h2=rx_out["h2"], ch4=rx_out["ch4"])
liq = s(tol=tol_rec, bz=BZ)
RR = 1.5                                          # reflux ratio (mass)
reflux = s(bz=RR * BZ)
ovhd = s(bz=(1 + RR) * BZ)

# stream no. -> (composition kmol/h, T degC, P bar a, vapour fraction)
STREAMS = {
    1: (s(tol=tol_fresh), 25, 2.0, 0.0),
    2: (s(tol=tol_rec), 140, 4.0, 0.0),
    3: (s(tol=tol_rx_in), 54, 2.0, 0.0),
    4: (s(tol=tol_rx_in), 55, 30.0, 0.0),
    5: (gas_fresh, 25, 30.0, 1.0),
    6: (gas_rec, 60, 30.0, 1.0),
    7: (rx_in, 57, 29.5, None),
    8: (rx_in, 500, 28.5, 1.0),
    9: (rx_in, 600, 27.5, 1.0),
    10: (rx_out, 655, 26.5, 1.0),
    11: (rx_out, 205, 26.0, 1.0),
    12: (rx_out, 38, 25.5, None),
    13: (vap, 38, 25.5, 1.0),
    14: (purge, 38, 25.5, 1.0),
    15: (gas_rec, 38, 25.5, 1.0),
    16: (liq, 38, 25.5, 0.0),
    17: (ovhd, 103, 2.0, 1.0),
    18: (reflux, 45, 3.0, 0.0),
    19: (s(bz=BZ), 45, 3.0, 0.0),
    20: (s(tol=tol_rec), 140, 2.2, 0.0),
}

def kg(c):
    return {k: c[k] * MW[k] for k in c}

def total(c):
    return sum(kg(c).values())

def vf(c, v):
    if v is not None:
        return v
    g = c["h2"] + c["ch4"]
    return g / (g + c["tol"] + c["bz"])

# ---- balance checks (total mass, kg/h) around every node
def close(a, b, tol=0.05):
    assert abs(a - b) < tol, (a, b)

T = {n: total(c) for n, (c, *_r) in STREAMS.items()}
close(T[1] + T[2], T[3])                          # toluene mixer
close(T[4] + T[5] + T[6], T[7])                   # reactor-feed mixer
close(T[9], T[10])                                # reactor (mass conserved)
close(T[12], T[13] + T[16])                       # flash
close(T[13], T[14] + T[15])                       # purge split
close(T[16], T[19] + T[20])                       # column
close(T[17], T[18] + T[19])                       # reflux split
close(T[1] + T[5], T[14] + T[19])                 # overall

# ---- rough duties (illustrative), kJ/kmol/K
CP = {"tol": 190.0, "bz": 160.0, "h2": 29.5, "ch4": 52.0}
def ncp(c):
    return sum(c[k] * CP[k] for k in c) / 3600.0  # kW/K
Q_HEAT = ncp(rx_in) * 100 / 1000                  # H-301: 500 -> 600 C, MW
Q_FEHE = (ncp(rx_in) * (500 - 57) + tol_rx_in * 33000 / 3600) / 1000
Q_COOL = (ncp(rx_out) * (205 - 38) + (BZ * 30800 + tol_rec * 33000) / 3600) / 1000
Q_COND = ovhd["bz"] * 30800 / 3600 / 1000
Q_REB = Q_COND * 1.1

def fmt(v):
    return f"{v:,.0f}".replace(",", " ") if v >= 0.5 else "–"

# =============================================================== drawing
W, H = 1900, 1350
d = PFD(W, H)
d.sheet_title("TOLUENE HYDRODEALKYLATION UNIT 300",
              "Toluene to benzene  |  Feed/effluent heat integration  |  "
              "Recycle gas with purge  |  Toluene recycle")

# ---------------------------------------------------------------- equipment
p301 = d.pump(230, 700, facing="right")
e301 = d.shell_tube(400, 448, 220, 44)
h301 = d.fired_heater(690, 360, 100, 150)
r301 = d.reactor(840, 330, 80, 230, kind="packed")
k301 = d.compressor(1000, 250, flow="left", driver=None)
e302 = d.hx(1004, 640)
v302 = d.vessel_v(1080, 560, 70, 170, level=680)
t301 = d.column(1260, 250, 80, 530, kind="trays", trays=14)
e304 = d.hx(1464, 200)
v303 = d.drum_h(1560, 250, 140, 70, level=295)
p303 = d.pump(1545, 430, facing="left")
e305 = d.hx(1420, 700)
p302 = d.pump(1200, 830, facing="left")

# ---------------------------------------------------------------- process streams
sx, sy = p301["suction"]
d.stream(f"M 40,700 L 140,700", color=FEED_LIQ, arrow=False)                                  # 1
d.stream(f"M 140,700 L {sx},{sy}")                                             # 3
d.junction(140, 700)
dx, dy = p301["discharge"]
d.stream(f"M {p301['outlet'][0]},{dy} L {dx},{dy} L {dx},470 L 330,470", arrow=False)                     # 4
d.stream(f"M 40,250 L 330,250", color=FEED_GAS, arrow=False)                        # 5
d.junction(330, 250, color=GAS)
d.stream(f"M {k301['outlet'][0]},250 L 330,250", color=RECYCLE_GAS, arrow=False)       # 6
d.stream("M 330,250 L 330,470", color=GAS, arrow=False)
d.junction(330, 470)
lx, ly = e301["left"]
d.stream(f"M 330,470 L {lx},{ly}")                                             # 7
rx, ry = e301["right"]
d.stream(f"M {rx},{ry} L {h301['left']},470")                                  # 8
d.stream(f"M {h301['right']},440 L 815,440 L 815,300 L {r301['top'][0]},300 "
         f"L {r301['top'][0]},{r301['top'][1]}")                               # 9
bx, by = r301["bottom"]
inx, iny = e301["shell_bottom"](0.85)
d.stream(f"M {bx},{by} L {bx},600 L {inx},600 L {inx},{iny}")                  # 10
ox, oy = e301["shell_bottom"](0.15)
d.stream(f"M {ox},{oy} L {ox},640 L {e302['left'][0]},640")                    # 11
d.stream(f"M {e302['right'][0]},640 L {v302['left']},640")                     # 12
vx, vy = v302["top"]
d.stream(f"M {vx},{vy} L {vx},250", color=GAS, arrow=False)                    # 13
d.stream(f"M {vx},250 L {vx},130 L {W-44},130", color=FEED_GAS)                # 14
d.junction(vx, 250, color=GAS)
d.stream(f"M {vx},250 L {k301['inlet'][0]},250", color=RECYCLE_GAS)                    # 15
d.valve(1250, 130)
lbx, lby = v302["bottom"]
d.stream(f"M {lbx},{lby} L {lbx},770 L 1220,770 L 1220,520 L {t301['left']},520")  # 16
d.valve(1170, 770)
tx, ty = t301["top"]
d.stream(f"M {tx},{ty} L {tx},200 L {e304['left'][0]},200", color=GAS)         # 17
dix, diy = v303["top"](0.3)
d.stream(f"M {e304['right'][0]},200 L {dix},200 L {dix},{diy}")
dox, doy = v303["bottom"](0.8)
d.stream(f"M {dox},{doy} L {dox},430 L {p303['suction'][0]},430")
rdx, rdy = p303["discharge"]
d.stream(f"M {p303['outlet'][0]},{rdy} L {rdx},{rdy} L {rdx},300 L {t301['right']},300", color=RECYCLE)                   # 18
d.stream(f"M {rdx},370 L 1495,370 L 1495,480 L {W-44},480", color=FEED_LIQ)                    # 19
d.junction(rdx, 370)
d.stream(f"M {t301['right']},700 L {e305['left'][0]},700", color=RECYCLE)
d.stream(f"M {e305['top'][0]},{e305['top'][1]} L {e305['top'][0]},640 "
         f"L {t301['right']},640", color=RECYCLE_GAS)
cbx, cby = t301["bottom"]
d.stream(f"M {cbx},{cby} L {cbx},830 L {p302['suction'][0]},830", color=RECYCLE)              # 20
bdx, bdy = p302["discharge"]
d.stream(f"M {p302['outlet'][0]},{bdy} L {bdx},{bdy} L {bdx},795 L 140,795 L 140,700", color=RECYCLE, arrow=False)        # 2

# ---------------------------------------------------------------- utilities
d.utility(f"M {e302['top'][0]},588 L {e302['top'][0]},{e302['top'][1]}", CW)
d.utility(f"M {e302['bottom'][0]},{e302['bottom'][1]} L {e302['bottom'][0]},692", CW)
d.util_label(e302["top"][0] + 14, 596, "cw", CW, anchor="start")
d.util_label(e302["bottom"][0] + 14, 690, "cwr", CW, anchor="start")
d.utility(f"M {e304['top'][0]},150 L {e304['top'][0]},{e304['top'][1]}", CW)
d.utility(f"M {e304['bottom'][0]},{e304['bottom'][1]} L {e304['bottom'][0]},248", CW)
d.util_label(e304["top"][0] + 14, 160, "cw", CW, anchor="start")
d.util_label(e304["bottom"][0] + 14, 246, "cwr", CW, anchor="start")
d.utility(f"M 1520,700 L {e305['right'][0]},700", STEAM)
d.util_label(1528, 704, "mps", STEAM, anchor="start")
d.utility(f"M {e305['bottom'][0]},{e305['bottom'][1]} L {e305['bottom'][0]},760", STEAM)
d.util_label(e305["bottom"][0], 775, "cond", STEAM)
d.utility("M 740,548 L 740,510", GAS)
d.util_label(740, 562, "fuel gas", GAS)

# ---------------------------------------------------------------- stream flags
FLAGC = {1: FEED_LIQ, 19: FEED_LIQ, 5: FEED_GAS, 14: FEED_GAS, 13: GAS, 17: GAS,
         6: RECYCLE_GAS, 15: RECYCLE_GAS, 2: RECYCLE, 18: RECYCLE, 20: RECYCLE}
for x, y, n in [(80, 700, 1), (700, 795, 2), (177, 700, 3), (dx, 580, 4),
                (180, 250, 5), (650, 250, 6), (365, 470, 7), (655, 470, 8),
                (815, 370, 9), (725, 600, 10), (700, 640, 11), (1054, 640, 12),
                (vx, 420, 13), (1500, 130, 14), (1071, 250, 15), (1220, 650, 16),
                (1370, 200, 17), (1450, 300, 18), (1660, 480, 19), (1260, 830, 20)]:
    d.flag(x, y, n, color=FLAGC.get(n, PROC))

# ---------------------------------------------------------------- battery-limit labels
d.end_label(48, 672, "Fresh toluene", sub=None)
d.end_label(48, 222, "Hydrogen", color=FEED_GAS, sub=None)
d.end_label(W - 44, 104, "Purge", anchor="end", color=FEED_GAS, sub="to fuel gas")
d.end_label(W - 44, 452, "Benzene", anchor="end", sub="product to storage")

# ---------------------------------------------------------------- equipment labels
d.tag(230, 745, "P-301", "Feed pump", f"{23} kW")
d.tag(510, 405, "E-301", "Feed/effluent exch.", f"{Q_FEHE:.1f} MW")
d.tag(684, 530, "H-301", "Fired heater", f"{Q_HEAT:.1f} MW", anchor="end")
d.tag(935, 420, "R-301", "Reactor", "Adiabatic, 655 °C", anchor="start")
d.tag(1000, 290, "K-301", "Recycle compressor", "150 kW")
d.tag(985, 680, "E-302", "Product cooler", f"{Q_COOL:.1f} MW", anchor="end")
d.tag(1072, 525, "V-302", "Flash drum", None, anchor="end")
d.tag(1350, 420, "T-301", "Benzene column", "20 trays", anchor="start")
d.tag(1440, 165, "E-304", "Condenser", f"{Q_COND:.1f} MW", anchor="end")
d.tag(1630, 270, "V-303", "Reflux drum", None)
d.txt(1571, 466, "P-303", size=10, weight="bold", anchor="start")
d.tag(1450, 740, "E-305", "Reboiler", f"{Q_REB:.1f} MW", anchor="start")
d.tag(1200, 870, "P-302", "Recycle pump", "2 kW")

# ---------------------------------------------------------------- stream table
cols = list(range(1, 21))
row = lambda f: [f(n) for n in cols]
d.stream_table([
    ("Stream", [str(n) for n in cols]),
    ("Temperature (°C)", row(lambda n: f"{STREAMS[n][1]}")),
    ("Pressure (bar a)", row(lambda n: f"{STREAMS[n][2]:.1f}")),
    ("Vapour fraction", row(lambda n: f"{vf(STREAMS[n][0], STREAMS[n][3]):.2f}")),
    ("Total flow (kg/h)", row(lambda n: fmt(total(STREAMS[n][0])))),
    ("Toluene (kg/h)", row(lambda n: fmt(kg(STREAMS[n][0])["tol"]))),
    ("Benzene (kg/h)", row(lambda n: fmt(kg(STREAMS[n][0])["bz"]))),
    ("Hydrogen (kg/h)", row(lambda n: fmt(kg(STREAMS[n][0])["h2"]))),
    ("Methane (kg/h)", row(lambda n: fmt(kg(STREAMS[n][0])["ch4"]))),
], y=905, row_h=17, label_w=150, size=9)

# ---------------------------------------------------------------- footer
d.notes(40, 1090, "DESIGN BASIS & NOTES", [
    "1. 10 t/h benzene; 75 % per-pass toluene conversion; H₂/toluene = 5 at reactor "
    "inlet; recycle gas 60 mol% H₂; reflux ratio 1.5.",
    "2. Stream table computed from the basis with an ideal flash split; mass balance "
    "closes around every unit. Illustrative, not a simulation.",
    "3. Conceptual PFD: stabiliser, control loops, relief and isolation valves "
    "are not shown.",
])
d.legend([("Process", PROC, "line"), ("Gas / vapour", GAS, "line"),
          ("Feed / product", FEED_LIQ, "line"), ("Gas feed / product", FEED_GAS, "line"),
          ("Steam", STEAM, "utility"), ("Cooling water", CW, "utility"),
          ("Stream no.", PROC, "flag")],
         x=40, y=H - 50, size=9.5)
d.title_block("TOLUENE HDA UNIT 300",
              subtitle="Toluene to benzene",
              dwg_no="PFD-300-001", rev="A", date="2026-11-29")

svg = d.save(os.path.join(HERE, "hda-unit-pfd.svg"))
try:
    export(svg, ("png", "pdf"), paper="A3")
except Exception as exc:  # renderer optional
    print("render skipped:", exc)
print(svg)
print(f"F={F:.1f} P={P:.1f} R={R:.1f} kmol/h | duties MW: FEHE {Q_FEHE:.1f} "
      f"heater {Q_HEAT:.1f} cooler {Q_COOL:.1f} cond {Q_COND:.1f}")
