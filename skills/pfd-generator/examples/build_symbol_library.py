# -*- coding: utf-8 -*-
"""Symbol catalogue: every pfd_lib symbol, grouped by category like the common
P&ID/PFD symbol legends. Run: python3 build_symbol_library.py"""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
from pfd_lib import PFD, render  # noqa: E402

W, H = 1700, 1060
d = PFD(W, H, text_scale=1.0)   # catalogue grid: labels sized to the cells
d.sheet_title("PFD SYMBOL CATALOGUE", "pfd_lib symbols by category  |  house style")


def row(y, title):
    d.txt(40, y, title.upper(), size=11, weight="bold", ls=0.8)
    d.add(f'<line x1="40" y1="{y+8}" x2="{W-40}" y2="{y+8}" stroke="#e2e8f0" stroke-width="1"/>')


def lab(x, y, t, sub=None):
    d.txt(x, y, t, size=10, weight="600", anchor="middle")
    if sub:
        d.txt(x, y + 13, sub, size=8.5, fill="#586477", anchor="middle")


# ---- 1 vessels & columns
row(110, "Vessels and columns")
d.column(60, 140, 50, 170, kind="trays", trays=8);            lab(85, 335, "Tray column", "column()")
d.column(160, 140, 50, 170, kind="packed", beds=2);           lab(185, 335, "Packed column", "kind='packed'")
d.vessel_v(260, 160, 50, 150, level=260);                      lab(285, 335, "Vertical drum", "vessel_v()")
d.vessel_v(360, 160, 50, 150, level=275, demister=True);       lab(385, 335, "Knock-out drum", "demister=True")
d.drum_h(450, 220, 120, 52, level=250);                        lab(510, 335, "Horizontal drum", "drum_h()")
d.reactor(610, 160, 56, 150, kind="packed");                   lab(638, 335, "Fixed-bed reactor", "reactor()")
d.reactor(710, 180, 60, 130, kind="cstr", agitated=True);      lab(740, 335, "Stirred reactor", "kind='cstr'")
d.scrubber(810, 140, 56, 170, level=270, bed=(0.28, 0.62), spray=0.18, demister=0.08)
lab(838, 335, "Scrubber", "scrubber()")
d.tank(910, 210, 80, 100, level=260);                          lab(950, 335, "Cone-roof tank", "tank()")
d.tank(1020, 210, 80, 100, level=260, roof="dome");            lab(1060, 335, "Dome-roof tank", "roof='dome'")
d.tank(1130, 210, 80, 100, level=260, roof="open");            lab(1170, 335, "Open tank", "roof='open'")
d.hopper(1250, 200, 60, 110);                                  lab(1280, 335, "Hopper / bin", "hopper()")
d.cyclone(1350, 200, 50, 110);                                 lab(1375, 335, "Cyclone", "cyclone()")

# ---- 2 heat transfer
row(390, "Heat transfer")
d.hx(85, 470);                                                 lab(85, 535, "Exchanger", "hx()")
d.heater(185, 470);                                            lab(185, 535, "Heater / cooler", "heater()")
d.shell_tube(250, 448, 160, 44);                               lab(330, 535, "Shell and tube", "shell_tube()")
d.kettle(450, 440, 150, 60);                                   lab(525, 535, "Kettle reboiler", "kettle()")
d.plate_hx(665, 470);                                          lab(665, 535, "Plate exchanger", "plate_hx()")
d.air_cooler(720, 450, 120);                                   lab(780, 535, "Air cooler", "air_cooler()")
d.fired_heater(890, 410, 80, 110);                             lab(930, 535, "Fired heater", "fired_heater()")

# ---- 3 rotating equipment
row(590, "Pumps, compressors, fans")
d.pump(85, 660);                                               lab(85, 715, "Pump", "pump()")
d.pump(185, 660, style="iso");                                 lab(185, 715, "Pump, ISO", "style='iso'")
d.compressor(300, 660);                                        lab(300, 715, "Compressor", "compressor()")
d.compressor(410, 650, driver="M");                            lab(410, 745, "With motor", "driver='M'")
d.fan(520, 660);                                               lab(520, 715, "Fan / blower", "fan()")
d.fan(630, 650, driver="M");                                   lab(630, 745, "Fan + motor", "driver='M'")
d.turbine(740, 660);                                           lab(740, 715, "Turbine", "turbine()")
d.ejector(810, 648);                                           lab(845, 715, "Ejector", "ejector()")

# ---- 4 solids, separation, mixing, valves
row(790, "Solids, separation, mixing, valves")
d.filter(55, 830);                                             lab(85, 910, "Filter", "filter()")
d.centrifuge(185, 860);                                        lab(185, 910, "Centrifuge", "centrifuge()")
d.crusher(285, 860);                                           lab(285, 910, "Crusher", "crusher()")
d.dryer(355, 825);                                             lab(385, 910, "Dryer", "dryer()")
d.static_mixer(450, 850);                                      lab(485, 910, "Static mixer", "static_mixer()")
d.valve(585, 862);                                             lab(585, 910, "Valve", "valve()")
d.valve(665, 862, control=True);                               lab(665, 910, "Control valve", "control=True")

d.notes(40, 960, "NOTE", ["Shapes follow ISO 10628-2 and the category layout of common "
                          "P&ID/PFD symbol legends, drawn in the pfd_lib house style."])
o = os.path.join(HERE, "symbol-library")
d.save(o + ".svg")
render(o + ".svg", o + ".png")
