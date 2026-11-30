# -*- coding: utf-8 -*-
"""Example PFD: natural-gas-to-methanol synthesis, Unit 400.

    Reforming    CH4 + H2O  -> CO  + 3H2      (steam reforming, primary route)
                 CH4 + 2H2O -> CO2 + 4H2      (reforming + shift, lumped)
    Synthesis    CO + 2H2 -> CH3OH             (Cu/ZnO/Al2O3, ~230-270 C)

Steam methane reforming makes an H2-rich once-through syngas; the synthesis
loop recycles unconverted gas with a small purge (recovered as reformer
fuel) to limit inert build-up. CO2 hydrogenation to methanol is neglected in
this simplified balance (see design notes). Crude methanol is let down and
refined in a single column. Stream data are an illustrative mass-balanced
basis computed from a stated design basis below, not a simulation result.

Run from this folder:  python3 build_methanol_pfd.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
from pfd_lib import (PFD, PROC, GAS, CW, STEAM, FEED_LIQ, FEED_GAS,  # noqa: E402
                     RECYCLE, RECYCLE_GAS, export)

# =============================================================== basis & balance
MW = {"ch4": 16.043, "h2o": 18.015, "h2": 2.016, "co": 28.010, "co2": 44.010,
      "meoh": 32.042}
KEYS = ("ch4", "co", "co2", "h2", "meoh", "h2o")

MEOH_T = 20000.0 / MW["meoh"]     # target: 20 t/h methanol product, kmol/h
X_R = 0.90                        # per-pass CH4 conversion in the reformer
F1 = 0.78                         # fraction of converted CH4 via the CO route (R1)
F2 = 1.0 - F1                     # fraction via the CO2 route (R2, lumped with shift)
SC = 3.0                          # steam : carbon molar ratio, reformer inlet
ETA_CO = 0.97                     # overall CO recovery to methanol (reactor + loop)
RECYCLE_RATIO = 9.0                # separator-vapour split, recycle : purge

def s(**kw):
    return {k: kw.get(k, 0.0) for k in KEYS}

# ---- reformer, per 1 kmol/h fresh CH4 ---------------------------------------
ch4_conv = X_R
mu_u = s(ch4=1.0 - ch4_conv, co=F1 * ch4_conv, co2=F2 * ch4_conv,
         h2=(3 * F1 + 4 * F2) * ch4_conv)
co_consumed_u = ETA_CO * mu_u["co"]
meoh_u = co_consumed_u                                  # 1 mol CO -> 1 mol CH3OH
purge_u = s(ch4=mu_u["ch4"], co=mu_u["co"] - co_consumed_u, co2=mu_u["co2"],
            h2=mu_u["h2"] - 2.0 * co_consumed_u)

K = MEOH_T / meoh_u                                      # scale-up to the target
F_NG = K * 1.0                                            # fresh natural gas, kmol/h
H2O_FEED = SC * F_NG                                      # process steam, kmol/h
MU = {k: K * v for k, v in mu_u.items()}                  # make-up gas (dry syngas)
PURGE = {k: K * v for k, v in purge_u.items()}
RECYCLE_G = {k: RECYCLE_RATIO * v for k, v in PURGE.items()}
RXIN = {k: MU[k] + RECYCLE_G[k] for k in KEYS}
CO_CONSUMED = ETA_CO * MU["co"]
H2_CONSUMED = 2.0 * CO_CONSUMED
MEOH = CO_CONSUMED
RXOUT = s(ch4=RXIN["ch4"], co=RXIN["co"] - CO_CONSUMED, co2=RXIN["co2"],
          h2=RXIN["h2"] - H2_CONSUMED, meoh=MEOH)
VAP = {k: PURGE[k] + RECYCLE_G[k] for k in KEYS}          # separator vapour

H2O_CONSUMED = (F1 + 2 * F2) * ch4_conv * K
H2O_EXCESS = H2O_FEED - H2O_CONSUMED                      # process condensate

# ---- purification: crude methanol assay & refining column split -----------
MEOH_MASS = MEOH * MW["meoh"]
CRUDE_H2O_WT = 0.03                                       # typical raw loop-product assay
CRUDE_MEOH_MASS = MEOH_MASS
CRUDE_H2O_MASS = CRUDE_MEOH_MASS * CRUDE_H2O_WT / (1 - CRUDE_H2O_WT)
CRUDE_MASS = CRUDE_MEOH_MASS + CRUDE_H2O_MASS
CRUDE = s(meoh=CRUDE_MEOH_MASS / MW["meoh"], h2o=CRUDE_H2O_MASS / MW["h2o"])

DIST_MEOH_WT, BTM_MEOH_WT = 0.999, 0.005
D = (CRUDE_MEOH_MASS - BTM_MEOH_WT * CRUDE_MASS) / (DIST_MEOH_WT - BTM_MEOH_WT)
B = CRUDE_MASS - D
DIST = s(meoh=DIST_MEOH_WT * D / MW["meoh"], h2o=(1 - DIST_MEOH_WT) * D / MW["h2o"])
BTMS = s(meoh=BTM_MEOH_WT * B / MW["meoh"], h2o=(1 - BTM_MEOH_WT) * B / MW["h2o"])
RR = 1.2                                                  # reflux ratio (mass)
OVHD = s(meoh=(1 + RR) * DIST["meoh"], h2o=(1 + RR) * DIST["h2o"])
REFLUX = s(meoh=RR * DIST["meoh"], h2o=RR * DIST["h2o"])


def kg(c):
    return {k: c[k] * MW[k] for k in c}


def total(c):
    return sum(kg(c).values())


def vf(c):
    gas = c["ch4"] + c["co"] + c["co2"] + c["h2"]
    return gas / sum(c.values()) if sum(c.values()) else 0.0


def close(a, b, tol=1.0):
    assert abs(a - b) < tol, (a, b)


# ---- balance checks (kg/h) --------------------------------------------------
close(F_NG * MW["ch4"] + H2O_FEED * MW["h2o"], total(MU) + H2O_EXCESS * MW["h2o"])  # reformer
close(total(MU) + total(RECYCLE_G), total(RXOUT))                                  # reactor
close(total(RXOUT) - MEOH * MW["meoh"], total(PURGE) + total(RECYCLE_G))            # separator
close(total(MU), total(PURGE) + CO_CONSUMED * MW["co"] + H2_CONSUMED * MW["h2"])     # loop boundary
close(total(CRUDE), total(DIST) + total(BTMS))                                     # column

# ---- illustrative duties, MW (sensible + latent heat, rough) ---------------
CP = {"ch4": 48.0, "co": 29.9, "co2": 44.0, "h2": 29.0, "h2o": 36.0, "meoh": 55.0}

def ncp(c):
    return sum(c[k] * CP[k] for k in c) / 3600.0           # kW/K

Q_REF = (ncp(s(ch4=F_NG, h2o=H2O_FEED)) * (880 - 500) +
         F_NG * X_R * 206000 / 3600) / 1000                 # reaction + sensible, MW
Q_SYN_COOL = (ncp(s(ch4=MU["ch4"], co=MU["co"], co2=MU["co2"], h2=MU["h2"],
                     h2o=H2O_EXCESS)) * (880 - 40)) / 1000
Q_FEHE = (ncp(RXIN) * (220 - 90)) / 1000
Q_RX_COOL = (CO_CONSUMED * 90600 / 3600) / 1000              # heat of reaction export (steam)
Q_TRIM = (ncp(RXOUT) * (130 - 40) + MEOH * 35200 / 3600) / 1000
Q_COND = (OVHD["meoh"] * 35200 + OVHD["h2o"] * 40700) / 3600 / 1000
Q_REB = Q_COND * 1.12

def fmt(v):
    return f"{v:,.0f}".replace(",", " ") if v >= 0.05 else "–"


# =============================================================== drawing
W, H = 2500, 1560
d = PFD(W, H)
d.sheet_title("METHANOL SYNTHESIS UNIT 400",
              "Steam reforming  |  Synthesis loop with recycle & purge  |  "
              "Crude methanol refining")

# ---------------------------------------------------------------- equipment
h401 = d.fired_heater(220, 200, 110, 220)
e401 = d.shell_tube(420, 240, 180, 46)
v401 = d.drum_h(660, 220, 130, 84, level=268)
k401 = d.compressor(900, 262, driver="M")
e402 = d.shell_tube(1060, 240, 200, 46)
r401 = d.reactor(1340, 90, 90, 170)
e403 = d.hx(1540, 420)
v402 = d.drum_h(1640, 380, 150, 90, level=428)
k402 = d.compressor(1150, 560, flow="left", driver="M")
p401 = d.pump(1820, 600)
t401 = d.column(2060, 240, 90, 480, kind="trays", trays=15)
e404 = d.hx(2200, 150)
v403 = d.drum_h(2270, 115, 120, 70, level=152)
p402 = d.pump(2280, 290, facing="left")
e405 = d.kettle(2210, 790, 150, 60)
p403 = d.pump(2390, 960)

# ---------------------------------------------------------------- battery-limit labels
d.end_label(48, 326, "Natural gas", sub="ex battery limit")
d.end_label(164, 140, "Process steam")
d.end_label(1730, 52, "Purge gas", sub="to reformer fuel header")
d.end_label(W - 44, 366, "Methanol product", anchor="end", sub="99.9 wt% to storage")
d.end_label(W - 44, 886, "Water", anchor="end", sub="to WWT")

# ---------------------------------------------------------------- process streams
J0, J1, J2 = (150, h401["inlet"][1]), (1000, e402["left"][1]), (1715, 340)
s1 = d.route((40, J0[1]), J0, color=FEED_GAS, arrow=False)
s2 = d.route((150, 150), J0, color=STEAM, main=False, arrow=False)
d.junction(*J0, color=FEED_GAS)
s3 = d.route(J0, h401["inlet"], color=FEED_GAS)
s4 = d.route(h401["outlet"], e401["left"], color=GAS)
s5 = d.route(e401["right"], v401["left"], color=GAS)
s6 = d.route(v401["top"](0.7), k401["inlet"], color=FEED_GAS)
s7 = d.leave(v401["bottom"](0.5), 130, "Process condensate", "to BFW recovery", main=False)
s8 = d.route(k401["outlet"], J1, color=FEED_GAS, arrow=False)
s9 = d.route(k402["outlet"], J1, color=RECYCLE_GAS, arrow=False)
d.junction(*J1, color=PROC)
s10 = d.route(J1, e402["left"])
s11 = d.route(e402["right"], r401["top"])
s12 = d.route(r401["bottom"], e402["shell_bottom"](0.85))
s13 = d.route(e402["shell_bottom"](0.15), e403["left"])
s14 = d.route(e403["right"], v402["left"])
d.route(v402["top"](0.5), J2, color=GAS, arrow=False)
d.junction(*J2, color=GAS)
s15 = d.route(J2, (1715, 60), color=GAS)
s16 = d.route(J2, k402["inlet"], color=RECYCLE_GAS)
s17 = d.route(v402["bottom"](0.5), p401["suction"], color=FEED_LIQ)
s18a = d.route(p401["outlet"], (1931, 520), color=FEED_LIQ, arrow=False)
d.valve(1940, 520, control=True)
s18 = d.route((1949, 520), (t401["left"], 520), color=FEED_LIQ)
s19 = d.route(t401["top"], e404["left"], color=GAS)
s20 = d.route(e404["right"], v403["left"])
d.route(v403["bottom"](0.3), p402["suction"], color=RECYCLE)
s21 = d.route(p402["outlet"], (t401["right"], 300), color=RECYCLE)
s22 = d.route(v403["bottom"](0.8), (W - 40, 400), color=FEED_LIQ)
s23 = d.route(t401["bottom"], e405["liquid_in"])
d.route(e405["vapour"], (t401["right"], 680), color=GAS)
d.route(e405["overflow"], p403["suction"], main=False)
s24 = d.route(p403["outlet"], (W - 40, 920), main=False)

# ---------------------------------------------------------------- utilities
for (x, y), dy, code, col in (
        (e401["shell_bottom"](0.5), 40, "bfw", STEAM), (e401["shell_top"](0.5), -40, "hp steam", STEAM),
        (e403["top"], -36, "cw", CW), (e403["bottom"], 36, "cwr", CW),
        (e404["top"], -36, "cw", CW), (e404["bottom"], 36, "cwr", CW)):
    if dy > 0:
        d.utility(f"M {x},{y+dy} L {x},{y}" if code in ("bfw", "cw") else f"M {x},{y} L {x},{y+dy}", col)
    else:
        d.utility(f"M {x},{y+dy} L {x},{y}" if code in ("bfw", "cw") else f"M {x},{y} L {x},{y+dy}", col)
    d.util_label(x + 8, y + dy + (12 if dy > 0 else -4), code, col, anchor="start")
rx = r401["box"][2]
d.utility(f"M {rx+40},200 L {rx},200", STEAM)
d.utility(f"M {rx},140 L {rx+40},140", STEAM)
d.util_label(rx + 44, 204, "bfw", STEAM, anchor="start")
d.util_label(rx + 44, 144, "mp steam", STEAM, anchor="start")
kx, ky = e405["channel"]       # short stubs: they stay between line 23 and the kettle
d.utility(f"M {kx-44},{ky-8} L {kx},{ky-8}", STEAM)
d.utility(f"M {kx},{ky+8} L {kx-44},{ky+8}", STEAM)
d.util_label(kx - 22, ky - 16, "lps", STEAM, anchor="middle")
d.util_label(kx - 22, ky + 30, "cond", STEAM, anchor="middle")

# ---------------------------------------------------------------- stream flags
FLAGS = [(s1, 1, FEED_GAS), (s2, 2, STEAM), (s3, 3, FEED_GAS), (s4, 4, GAS), (s5, 5, GAS),
         (s6, 6, FEED_GAS), (s7, 7, PROC), (s8, 8, FEED_GAS), (s9, 9, RECYCLE_GAS),
         (s10, 10, PROC), (s11, 11, PROC), (s12, 12, PROC), (s13, 13, PROC), (s14, 14, PROC),
         (s15, 15, GAS), (s16, 16, RECYCLE_GAS), (s17, 17, FEED_LIQ), (s18, 18, FEED_LIQ),
         (s19, 19, GAS), (s20, 20, PROC), (s21, 21, RECYCLE), (s22, 22, FEED_LIQ),
         (s23, 23, PROC), (s24, 24, PROC)]
for path, n, col in FLAGS:
    d.flag_on(path, n, col)

# ---------------------------------------------------------------- tags
d.tag_auto(h401, "H-401", "Steam reformer", f"{Q_REF:.0f} MW", prefer=("below", "above"))
d.tag_auto(e401, "E-401", "Syngas cooler (WHB)", f"{Q_SYN_COOL:.0f} MW", prefer=("below", "above"))
d.tag_auto(v401, "V-401", "Condensate KO drum", prefer=("above", "below"))
d.tag_auto(k401, "K-401", "Make-up gas compr.", prefer=("below", "above"))
d.tag_auto(e402, "E-402", "Feed/effluent exch.", f"{Q_FEHE:.0f} MW", prefer=("above", "below"))
d.tag_auto(r401, "R-401", "Methanol converter", "Packed, BFW-cooled", prefer=("left", "right"))
d.tag_auto(e403, "E-403", "Trim cooler", f"{Q_TRIM:.0f} MW", prefer=("left", "below"))
d.tag_auto(v402, "V-402", "HP separator", prefer=("below", "right"))
d.tag_auto(k402, "K-402", "Recycle gas compr.", prefer=("below", "left"))
d.tag_auto(p401, "P-401", "Crude methanol pump", prefer=("below", "left"))
d.tag_auto(t401, "T-401", "Methanol column", "15 trays", prefer=("left", "right"))
d.tag_auto(e404, "E-404", "Condenser", f"{Q_COND:.1f} MW", prefer=("left", "above"))
d.tag_auto(v403, "V-403", "Reflux drum", prefer=("above", "below"))
d.tag_auto(p402, "P-402", "Reflux pump", prefer=("right", "below"))
d.tag_auto(e405, "E-405", "Reboiler", f"{Q_REB:.1f} MW", prefer=("below", "right"))
d.tag_auto(p403, "P-403", "Bottoms pump", prefer=("below", "left"))

# ---------------------------------------------------------------- stream table
cols = list(range(1, 25))
T_C = {1: 25, 2: 350, 3: 500, 4: 880, 5: 40, 6: 40, 7: 40, 8: 110, 9: 95, 10: 90,
       11: 220, 12: 255, 13: 130, 14: 40, 15: 40, 16: 40, 17: 40, 18: 80, 19: 65,
       20: 45, 21: 45, 22: 45, 23: 103, 24: 100}
P_B = {1: 38.0, 2: 38.0, 3: 36.0, 4: 33.0, 5: 32.0, 6: 31.5, 7: 31.5, 8: 82.0, 9: 81.0,
       10: 80.0, 11: 79.0, 12: 76.0, 13: 75.0, 14: 74.0, 15: 73.0, 16: 73.0, 17: 73.0,
       18: 2.5, 19: 1.8, 20: 1.6, 21: 1.8, 22: 1.6, 23: 2.0, 24: 2.0}
STREAMC = {1: s(ch4=F_NG), 2: s(h2o=H2O_FEED), 3: s(ch4=F_NG, h2o=H2O_FEED),
           4: {**MU, "h2o": H2O_EXCESS}, 5: {**MU, "h2o": H2O_EXCESS}, 6: MU,
           7: s(h2o=H2O_EXCESS), 8: MU, 9: RECYCLE_G, 10: RXIN, 11: RXIN,
           12: RXOUT, 13: RXOUT, 14: RXOUT, 15: PURGE, 16: RECYCLE_G, 17: CRUDE,
           18: CRUDE, 19: OVHD, 20: OVHD, 21: REFLUX, 22: DIST, 23: BTMS, 24: BTMS}


def row(f):
    return [f(n) for n in cols]


d.stream_table([
    ("Stream", [str(n) for n in cols]),
    ("Temperature (°C)", row(lambda n: f"{T_C[n]}")),
    ("Pressure (bar a)", row(lambda n: f"{P_B[n]:.1f}")),
    ("Vapour fraction", row(lambda n: f"{vf(STREAMC[n]):.2f}")),
    ("Total flow (t/h)", row(lambda n: fmt(total(STREAMC[n]) / 1000))),
    ("CH₄ (t/h)", row(lambda n: fmt(STREAMC[n]["ch4"] * MW["ch4"] / 1000))),
    ("CO (t/h)", row(lambda n: fmt(STREAMC[n]["co"] * MW["co"] / 1000))),
    ("CO₂ (t/h)", row(lambda n: fmt(STREAMC[n]["co2"] * MW["co2"] / 1000))),
    ("H₂ (t/h)", row(lambda n: fmt(STREAMC[n]["h2"] * MW["h2"] / 1000))),
    ("MeOH (t/h)", row(lambda n: fmt(STREAMC[n]["meoh"] * MW["meoh"] / 1000))),
    ("H₂O (t/h)", row(lambda n: fmt(STREAMC[n]["h2o"] * MW["h2o"] / 1000))),
], y=1110, row_h=17, label_w=145, size=8.7)

# ---------------------------------------------------------------- footer
d.notes(40, 1330, "DESIGN BASIS & NOTES", [
    f"1. 20 t/h methanol product; natural gas feed {F_NG*MW['ch4']/1000:.1f} t/h; "
    f"steam:carbon {SC:.1f} mol/mol; 90 % per-pass CH₄ conversion.",
    "2. CO2 hydrogenation to methanol is neglected (simplified balance); CO2 passes the "
    "loop as an inert, as CH4 does. Crude methanol assay 97/3 wt% MeOH/H2O.",
    "3. Stream table is computed from the stated basis; mass balance closes around "
    "every unit (reformer, reactor, separator, loop, column). Illustrative, not a "
    "simulation.",
    "4. Conceptual PFD: relief, isolation & drain valves, instrumentation, spare "
    "pumps (A/B) and the reformer convection/stack train are not shown.",
])
d.legend([("Process", PROC, "line"), ("Gas / vapour", GAS, "line"),
          ("Feed / product", FEED_LIQ, "line"), ("Gas feed / product", FEED_GAS, "line"),
          ("Steam", STEAM, "utility"), ("Cooling water", CW, "utility"),
          ("Stream no.", PROC, "flag")],
         x=40, y=H - 50, size=9.5)
d.title_block("METHANOL SYNTHESIS UNIT 400",
              subtitle="Natural gas to methanol",
              dwg_no="PFD-400-001", rev="A", date="2026-11-30")

name = "methanol-unit-pfd"
svg = d.save(os.path.join(HERE, name + ".svg"))
try:
    export(svg, ("png", "pdf"), paper="A3")
except Exception as exc:  # renderer optional
    print("render skipped:", exc)
print(svg)
print(f"F_NG={F_NG:.1f} kmol/h  MeOH={MEOH_MASS/1000:.2f} t/h  "
      f"purge={total(PURGE)/1000:.2f} t/h  recycle={total(RECYCLE_G)/1000:.2f} t/h")
