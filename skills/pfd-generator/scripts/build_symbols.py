# -*- coding: utf-8 -*-
"""Build the PFD icon database: one SVG per equipment symbol + symbols.json.

Categories follow the common P&ID/PFD symbol legends (vessels, heat
exchangers, pumps and compressors, filters, separation, dryers, mixers,
crushers, conveying, valves, piping specials). Shapes are generic engineering
symbols (ISO 10628-2 where it defines one), drawn here in the pfd_lib house
style: 1.5 px slate outline, light family tint, no shadows.

Every icon lives in a 100 x 100 box (viewBox "0 0 100 100") and declares its
connection ports in that box. pfd_lib.PFD.place_symbol() scales the icon onto
a sheet and returns the ports in sheet coordinates.

Run:  python3 build_symbols.py      -> ../symbols/<category>/<name>.svg,
                                       ../symbols/symbols.json,
                                       ../symbols/catalogue.svg/.png
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from pfd_lib import EQ, FILLS, LIQ, PROC, SW, INK, SUB  # noqa: E402

OUT = os.path.join(HERE, "..", "symbols")
FLAME = "#e8783c"


class Icon:
    def __init__(self, fill="vessel"):
        self.o = []
        self.fill = fill

    # -- primitives (house style) --------------------------------------
    def f(self):
        return "url(#gfill)"

    def path(self, d, fill=None, sw=SW, dash=None, cap="round"):
        fl = self.f() if fill is None else fill
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self.o.append(f'<path d="{d}" fill="{fl}" stroke="{EQ}" stroke-width="{sw}" '
                      f'stroke-linejoin="round" stroke-linecap="{cap}"{da}/>')

    def line(self, x1, y1, x2, y2, sw=1.1, dash=None, color=EQ):
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self.o.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" '
                      f'stroke-width="{sw}" stroke-linecap="round"{da}/>')

    def rect(self, x, y, w, h, fill=None, sw=SW, rx=0, dash=None):
        fl = self.f() if fill is None else fill
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self.o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" '
                      f'fill="{fl}" stroke="{EQ}" stroke-width="{sw}"{da}/>')

    def circle(self, cx, cy, r, fill=None, sw=SW):
        fl = self.f() if fill is None else fill
        self.o.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fl}" stroke="{EQ}" '
                      f'stroke-width="{sw}"/>')

    def ellipse(self, cx, cy, rx, ry, fill=None, sw=SW):
        fl = self.f() if fill is None else fill
        self.o.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{fl}" '
                      f'stroke="{EQ}" stroke-width="{sw}"/>')

    def text(self, x, y, t, size=11, weight="bold"):
        self.o.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                      f'fill="{INK}" text-anchor="middle" '
                      f'font-family="Inter, Helvetica, Arial, sans-serif">{t}</text>')

    def raw(self, s):
        self.o.append(s)

    # -- compound shapes --------------------------------------------------
    def vcyl(self, x, y, w, h, fill=None):
        """Upright vessel with 2:1 elliptical heads; returns head height."""
        hh = w / 4.0
        d = (f"M {x},{y+hh} A {w/2} {hh} 0 0 1 {x+w},{y+hh} L {x+w},{y+h-hh} "
             f"A {w/2} {hh} 0 0 1 {x},{y+h-hh} Z")
        self.path(d, fill=fill)
        for yy in (y + hh, y + h - hh):
            self.line(x, yy, x + w, yy, sw=0.6, color="#a0a6b0")
        return hh

    def hcyl(self, x, y, w, h, fill=None):
        hw = h / 4.0
        d = (f"M {x+hw},{y} L {x+w-hw},{y} A {hw} {h/2} 0 0 1 {x+w-hw},{y+h} "
             f"L {x+hw},{y+h} A {hw} {h/2} 0 0 1 {x+hw},{y} Z")
        self.path(d, fill=fill)
        return d

    def liquid_rect(self, x, y, w, h, clip_d):
        cid = "clip"
        self.raw(f'<clipPath id="{cid}"><path d="{clip_d}"/></clipPath>')
        self.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{LIQ}" '
                 f'fill-opacity="0.8" clip-path="url(#{cid})"/>')
        self.raw(f'<line x1="{x}" y1="{y}" x2="{x+w}" y2="{y}" stroke="{PROC}" '
                 f'stroke-width="0.9" stroke-dasharray="4,3" clip-path="url(#{cid})"/>')

    def xbox(self, x, y, w, h):
        self.rect(x, y, w, h, fill="none", sw=1)
        self.line(x, y, x + w, y + h, sw=1)
        self.line(x + w, y, x, y + h, sw=1)

    def bowtie(self, cx, cy, s=9, vertical=False, fill="#ffffff"):
        if not vertical:
            self.path(f"M {cx-s},{cy-s*0.75} L {cx-s},{cy+s*0.75} L {cx},{cy} Z", fill=fill)
            self.path(f"M {cx+s},{cy-s*0.75} L {cx+s},{cy+s*0.75} L {cx},{cy} Z", fill=fill)
        else:
            self.path(f"M {cx-s*0.75},{cy-s} L {cx+s*0.75},{cy-s} L {cx},{cy} Z", fill=fill)
            self.path(f"M {cx-s*0.75},{cy+s} L {cx+s*0.75},{cy+s} L {cx},{cy} Z", fill=fill)

    def zigzag(self, x0, x1, ym, a, n=6, sw=1.2):
        d = f"M {x0},{ym}"
        for i in range(1, n + 1):
            d += f" L {x0+(x1-x0)*i/n:.1f},{ym + (a if i % 2 else -a) if i < n else ym}"
        self.path(d, fill="none", sw=sw)

    def arrowhead(self, x, y, ang, s=6, color=EQ):
        a = math.radians(ang)
        p1 = (x - s * math.cos(a) + s * 0.5 * math.sin(a), y - s * math.sin(a) - s * 0.5 * math.cos(a))
        p2 = (x - s * math.cos(a) - s * 0.5 * math.sin(a), y - s * math.sin(a) + s * 0.5 * math.cos(a))
        self.raw(f'<path d="M {x},{y} L {p1[0]:.1f},{p1[1]:.1f} L {p2[0]:.1f},{p2[1]:.1f} Z" '
                 f'fill="{color}"/>')

    def actuator(self, cx, cy, top=14):
        self.line(cx, cy, cx, cy - top, sw=1.1)
        self.path(f"M {cx-8},{cy-top} A 8 7 0 0 1 {cx+8},{cy-top} Z", fill="#ffffff", sw=1.1)

    def svg(self):
        edge, hi = FILLS.get(self.fill, FILLS["vessel"])
        return ('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" '
                'viewBox="0 0 100 100"><defs>'
                f'<linearGradient id="gfill" x1="0" y1="0" x2="1" y2="0">'
                f'<stop offset="0" stop-color="{edge}"/><stop offset="0.4" stop-color="{hi}"/>'
                f'<stop offset="1" stop-color="{edge}"/></linearGradient></defs>'
                + "".join(self.o) + "</svg>")


REG = []


def sym(name, label, cat, tag, fill="vessel", std=None):
    def deco(fn):
        REG.append(dict(name=name, label=label, category=cat, tag=tag, fill=fill,
                        std=std, fn=fn))
        return fn
    return deco


# ======================================================================== VESSELS
@sym("vessel_vertical", "Vertical vessel", "vessels", "V-")
def _(g):
    g.vcyl(35, 8, 30, 84)
    return {"top": (50, 8), "bottom": (50, 92), "left": (35, 50), "right": (65, 50)}


@sym("vessel_vertical_liquid", "Vertical drum with liquid", "vessels", "V-")
def _(g):
    x, y, w, h = 35, 8, 30, 84
    hh = w / 4
    d = (f"M {x},{y+hh} A {w/2} {hh} 0 0 1 {x+w},{y+hh} L {x+w},{y+h-hh} "
         f"A {w/2} {hh} 0 0 1 {x},{y+h-hh} Z")
    g.path(d)
    g.liquid_rect(x, 60, w, 40, d)
    g.path(d, fill="none")
    return {"top": (50, 8), "bottom": (50, 92), "left": (35, 45), "right": (65, 45)}


@sym("knockout_drum", "Knock-out drum (demister)", "vessels", "V-")
def _(g):
    g.vcyl(35, 8, 30, 84)
    g.rect(37, 22, 26, 6, fill="#ffffff", sw=0.9)
    for i in range(6):
        g.line(39 + i * 4, 22, 41 + i * 4, 28, sw=0.6)
    return {"top": (50, 8), "bottom": (50, 92), "inlet": (35, 55), "right": (65, 55)}


@sym("drum_horizontal", "Horizontal drum", "vessels", "V-")
def _(g):
    d = g.hcyl(8, 34, 84, 32)
    g.liquid_rect(8, 52, 84, 20, d)
    g.path(d, fill="none")
    return {"top": (50, 34), "bottom": (50, 66), "left": (8, 50), "right": (92, 50)}


@sym("drum_horizontal_boot", "Horizontal drum with boot", "vessels", "V-")
def _(g):
    g.rect(58, 58, 12, 18, rx=3)
    g.hcyl(8, 30, 84, 32)
    return {"top": (50, 30), "bottom": (64, 76), "left": (8, 46), "right": (92, 46)}


@sym("column_trays", "Tray column", "vessels", "T-", fill="column")
def _(g):
    hh = g.vcyl(36, 4, 28, 92)
    for i in range(9):
        yy = 4 + hh + 6 + i * 8.4
        if i % 2:
            g.line(44, yy, 64, yy, sw=0.9)
        else:
            g.line(36, yy, 56, yy, sw=0.9)
    return {"top": (50, 4), "bottom": (50, 96), "left": (36, 50), "right": (64, 50)}


@sym("column_packed", "Packed column", "vessels", "T-", fill="column")
def _(g):
    g.vcyl(36, 4, 28, 92)
    g.xbox(37, 18, 26, 28)
    g.xbox(37, 54, 26, 28)
    return {"top": (50, 4), "bottom": (50, 96), "left": (36, 50), "right": (64, 50)}


@sym("column_fluidized_bed", "Fluidized-bed column", "vessels", "T-", fill="column")
def _(g):
    g.vcyl(36, 4, 28, 92)
    g.rect(37, 30, 26, 46, fill="none", sw=0.9, dash="3,2")
    for i in range(18):
        g.circle(40 + (i % 5) * 5 + (2 if (i // 5) % 2 else 0), 36 + (i // 5) * 11, 1.1,
                 fill=EQ, sw=0)
    return {"top": (50, 4), "bottom": (50, 96), "left": (36, 50), "right": (64, 50)}


@sym("column_baffle", "Baffle-tray column", "vessels", "T-", fill="column")
def _(g):
    g.vcyl(36, 4, 28, 92)
    for i in range(7):
        yy = 20 + i * 9.5
        g.line(37 if i % 2 == 0 else 45, yy, 55 if i % 2 == 0 else 63, yy, sw=1.1, dash="2,2")
    return {"top": (50, 4), "bottom": (50, 96), "left": (36, 50), "right": (64, 50)}


@sym("mixing_vessel", "Mixing vessel (agitated)", "vessels", "R-", fill="reactor")
def _(g):
    x, y, w, h = 26, 24, 48, 70
    g.vcyl(x, y, w, h)
    g.line(50, 10, 50, 76, sw=1.3)
    g.rect(43, 4, 14, 10, rx=2, fill="#ffffff", sw=1.1)
    g.text(50, 12.5, "M", size=8)
    g.path("M 38,76 Q 44,70 50,76 Q 56,82 62,76", fill="none", sw=1.3)
    return {"top": (60, 24), "bottom": (50, 94), "left": (26, 55), "right": (74, 55)}


@sym("jacketed_vessel", "Jacketed vessel", "vessels", "R-", fill="reactor")
def _(g):
    g.path("M 22,40 L 22,82 Q 22,96 50,96 Q 78,96 78,82 L 78,40", fill="none", sw=1.2)
    g.vcyl(28, 18, 44, 72)
    g.line(50, 6, 50, 72, sw=1.2)
    g.line(40, 72, 60, 72, sw=2.4)
    return {"top": (60, 18), "bottom": (50, 90), "jacket_in": (22, 80), "jacket_out": (78, 44)}


@sym("reactor_fixed_bed", "Fixed-bed reactor", "vessels", "R-", fill="reactor")
def _(g):
    g.vcyl(32, 6, 36, 88)
    g.rect(33, 22, 34, 56, fill="none", sw=0.9)
    for i in range(7):
        for j in range(4):
            g.circle(37 + j * 8.5 + (4 if i % 2 else 0) * (j < 3), 26 + i * 7.6, 1.1,
                     fill=EQ, sw=0)
    return {"top": (50, 6), "bottom": (50, 94), "left": (32, 50), "right": (68, 50)}


@sym("reactor_tubular", "Multitubular reactor", "vessels", "R-", fill="reactor")
def _(g):
    g.vcyl(32, 6, 36, 88)
    g.line(33, 22, 67, 22, sw=1.2)
    g.line(33, 78, 67, 78, sw=1.2)
    for xx in (39, 46, 54, 61):
        g.line(xx, 22, xx, 78, sw=0.9)
    return {"top": (50, 6), "bottom": (50, 94), "shell_in": (68, 70), "shell_out": (32, 30)}


@sym("reactor_fluidized", "Fluidized-bed reactor", "vessels", "R-", fill="reactor")
def _(g):
    g.path("M 30,40 L 30,26 Q 30,8 50,8 Q 70,8 70,26 L 70,40 L 60,52 L 60,84 Q 60,94 50,94 "
           "Q 40,94 40,84 L 40,52 Z")
    for i in range(10):
        g.circle(44 + (i % 3) * 6, 56 + (i // 3) * 8, 1.1, fill=EQ, sw=0)
    return {"top": (50, 8), "bottom": (50, 94), "left": (40, 70), "right": (60, 70)}


@sym("tank_cone_roof", "Cone-roof tank", "vessels", "TK-", fill="tank")
def _(g):
    d = "M 12,30 L 50,16 L 88,30 L 88,88 L 12,88 Z"
    g.path(d)
    g.liquid_rect(12, 55, 76, 40, d)
    g.path(d, fill="none")
    return {"top": (50, 16), "bottom": (50, 88), "left": (12, 80), "right": (88, 80)}


@sym("tank_dome_roof", "Dome-roof tank", "vessels", "TK-", fill="tank")
def _(g):
    d = "M 12,30 Q 50,10 88,30 L 88,88 L 12,88 Z"
    g.path(d)
    g.liquid_rect(12, 55, 76, 40, d)
    g.path(d, fill="none")
    return {"top": (50, 20), "bottom": (50, 88), "left": (12, 80), "right": (88, 80)}


@sym("tank_floating_roof", "Floating-roof tank", "vessels", "TK-", fill="tank")
def _(g):
    g.path("M 12,22 L 12,88 L 88,88 L 88,22", fill=None)
    g.path("M 14,46 L 86,46 L 86,52 L 14,52 Z", fill="#ffffff", sw=1.1)
    g.raw(f'<rect x="13" y="52" width="74" height="35" fill="{LIQ}" fill-opacity="0.8"/>')
    return {"top": (50, 22), "bottom": (50, 88), "left": (12, 80), "right": (88, 80)}


@sym("tank_open", "Open tank / pit", "vessels", "TK-", fill="tank")
def _(g):
    g.path("M 12,24 L 12,88 L 88,88 L 88,24", fill=None)
    g.raw(f'<rect x="13" y="48" width="74" height="39" fill="{LIQ}" fill-opacity="0.8"/>')
    return {"top": (50, 24), "bottom": (50, 88), "left": (12, 80), "right": (88, 80)}


@sym("sphere", "Pressure sphere", "vessels", "TK-", fill="tank")
def _(g):
    g.line(30, 70, 26, 94, sw=1.2)
    g.line(70, 70, 74, 94, sw=1.2)
    g.circle(50, 46, 34)
    g.line(16, 46, 84, 46, sw=0.6)
    return {"top": (50, 12), "bottom": (50, 80), "left": (16, 46), "right": (84, 46)}


@sym("hopper", "Bin / hopper / silo", "vessels", "SI-", fill="solid")
def _(g):
    g.path("M 22,8 L 78,8 L 78,58 L 56,90 L 44,90 L 22,58 Z")
    return {"top": (50, 8), "bottom": (50, 90), "left": (22, 30), "right": (78, 30)}


@sym("gas_bottle", "Gas cylinder", "vessels", "-", fill="tank")
def _(g):
    g.path("M 36,30 Q 36,18 50,18 Q 64,18 64,30 L 64,92 L 36,92 Z")
    g.rect(45, 8, 10, 10, sw=1.2)
    return {"top": (50, 8), "bottom": (50, 92)}


# ================================================================= HEAT TRANSFER
@sym("hx_generic", "Heat exchanger", "heat_transfer", "E-", fill="hx", std="ISO 10628-2")
def _(g):
    g.circle(50, 50, 30)
    g.zigzag(20, 80, 50, 14, n=4)
    return {"left": (20, 50), "right": (80, 50), "top": (50, 20), "bottom": (50, 80)}


@sym("heater", "Heater (utility arrow)", "heat_transfer", "E-", fill="hx")
def _(g):
    g.circle(50, 50, 30)
    g.zigzag(20, 80, 50, 14, n=4)
    g.line(24, 76, 74, 26, sw=1.3)
    g.arrowhead(78, 22, -45)
    return {"left": (20, 50), "right": (80, 50), "top": (50, 20), "bottom": (50, 80)}


@sym("cooler", "Cooler (utility arrow)", "heat_transfer", "E-", fill="hx")
def _(g):
    g.circle(50, 50, 30)
    g.zigzag(20, 80, 50, 14, n=4)
    g.line(74, 26, 26, 74, sw=1.3)
    g.arrowhead(22, 78, 135)
    return {"left": (20, 50), "right": (80, 50), "top": (50, 20), "bottom": (50, 80)}


@sym("condenser", "Condenser", "heat_transfer", "E-", fill="hx")
def _(g):
    g.circle(50, 50, 30)
    g.path("M 20,50 L 34,50 L 40,38 L 48,62 L 56,38 L 62,50 L 80,50", fill="none", sw=1.2)
    g.line(50, 6, 50, 20, sw=1.2)
    g.arrowhead(50, 20, 90)
    g.line(50, 80, 50, 94, sw=1.2)
    g.arrowhead(50, 94, 90)
    return {"left": (20, 50), "right": (80, 50), "cw_in": (50, 6), "cw_out": (50, 94)}


@sym("shell_tube_fixed", "Shell and tube (fixed tubesheet, BEM)", "heat_transfer", "E-",
     fill="hx", std="TEMA BEM")
def _(g):
    g.rect(22, 36, 56, 28)
    g.path("M 22,36 A 12 14 0 0 0 22,64 Z")
    g.path("M 78,36 A 12 14 0 0 1 78,64 Z")
    for yy in (43, 50, 57):
        g.line(22, yy, 78, yy, sw=0.7)
    return {"left": (10, 50), "right": (90, 50), "shell_in": (30, 36), "shell_out": (70, 64)}


@sym("shell_tube_u", "Shell and tube (U-tube, BEU)", "heat_transfer", "E-", fill="hx",
     std="TEMA BEU")
def _(g):
    g.path("M 22,36 L 76,36 A 14 14 0 0 1 76,64 L 22,64 Z")
    g.path("M 22,36 A 12 14 0 0 0 22,64 Z")
    g.path("M 22,44 L 70,44 A 6 6 0 0 1 70,56 L 22,56", fill="none", sw=0.9)
    return {"tube_in": (10, 44), "tube_out": (10, 56), "shell_in": (32, 36),
            "shell_out": (66, 64)}


@sym("kettle_reboiler", "Kettle reboiler", "heat_transfer", "E-", fill="hx", std="TEMA BKU")
def _(g):
    d = ("M 12,40 L 32,40 L 42,28 L 82,28 A 8 22 0 0 1 82,72 L 42,72 L 32,60 L 12,60 "
         "A 4 10 0 0 1 12,40 Z")
    g.path(d)
    g.liquid_rect(30, 44, 70, 40, d)
    g.path("M 14,46 L 68,46 A 4 4 0 0 1 68,54 L 14,54", fill="none", sw=0.9)
    g.path(d, fill="none")
    return {"tube_in": (8, 46), "tube_out": (8, 54), "vapour": (62, 28),
            "liquid_in": (50, 72), "overflow": (84, 72)}


@sym("plate_hx", "Plate heat exchanger", "heat_transfer", "E-", fill="hx")
def _(g):
    g.rect(32, 18, 36, 64)
    g.line(32, 18, 68, 82, sw=1)
    g.line(68, 18, 32, 82, sw=1)
    return {"a_in": (32, 26), "a_out": (68, 74), "b_in": (68, 26), "b_out": (32, 74)}


@sym("plate_frame_hx", "Plate-and-frame exchanger", "heat_transfer", "E-", fill="hx")
def _(g):
    g.rect(20, 22, 10, 56)
    g.rect(70, 22, 10, 56)
    for xx in range(33, 69, 5):
        g.line(xx, 26, xx, 74, sw=0.8)
    g.line(16, 82, 84, 82, sw=1.2)
    return {"a_in": (20, 30), "a_out": (80, 70), "b_in": (80, 30), "b_out": (20, 70)}


@sym("double_pipe_hx", "Double-pipe exchanger", "heat_transfer", "E-", fill="hx")
def _(g):
    g.rect(14, 34, 72, 12, rx=6)
    g.rect(14, 54, 72, 12, rx=6)
    g.line(10, 40, 90, 40, sw=0.8)
    g.line(10, 60, 90, 60, sw=0.8)
    g.path("M 86,40 A 10 10 0 0 1 86,60", fill="none", sw=1)
    return {"inner_in": (10, 40), "inner_out": (10, 60), "outer_in": (24, 34),
            "outer_out": (24, 66)}


@sym("spiral_hx", "Spiral heat exchanger", "heat_transfer", "E-", fill="hx")
def _(g):
    g.circle(50, 50, 32)
    d = "M 50,50"
    for i in range(1, 60):
        a = i * 0.32
        r = 2 + i * 0.42
        d += f" L {50 + r*math.cos(a):.1f},{50 + r*math.sin(a):.1f}"
    g.path(d, fill="none", sw=0.9)
    return {"a_in": (50, 18), "a_out": (50, 50), "b_in": (82, 50), "b_out": (18, 50)}


@sym("air_cooler", "Air-cooled exchanger", "heat_transfer", "E-", fill="hx")
def _(g):
    g.rect(10, 30, 80, 18)
    for xx in range(20, 90, 10):
        g.line(xx, 33, xx, 45, sw=0.6)
    g.line(50, 48, 50, 62, sw=1.1)
    g.ellipse(40, 62, 10, 3.5, fill="#ffffff", sw=1)
    g.ellipse(60, 62, 10, 3.5, fill="#ffffff", sw=1)
    return {"left": (10, 39), "right": (90, 39)}


@sym("finned_tube", "Finned-tube exchanger", "heat_transfer", "E-", fill="hx")
def _(g):
    g.rect(12, 38, 76, 24)
    g.line(12, 50, 88, 50, sw=1)
    for xx in range(18, 86, 5):
        g.line(xx, 43, xx, 57, sw=0.6)
    return {"left": (12, 50), "right": (88, 50)}


@sym("coil_hx", "Coil heat exchanger", "heat_transfer", "E-", fill="hx")
def _(g):
    g.rect(12, 36, 76, 28)
    g.zigzag(16, 84, 50, 8, n=12, sw=1)
    return {"left": (12, 50), "right": (88, 50)}


@sym("fired_heater", "Fired heater", "heat_transfer", "H-", fill="fired")
def _(g):
    g.path("M 18,44 L 38,28 L 38,6 L 62,6 L 62,28 L 82,44 L 82,94 L 18,94 Z")
    g.zigzag(28, 72, 54, 6, n=6, sw=1.1)
    g.raw(f'<path d="M 50,92 C 42,84 48,78 50,70 C 52,78 58,84 50,92 Z" fill="{FLAME}" '
          f'fill-opacity="0.85"/>')
    return {"left": (18, 54), "right": (82, 54), "stack": (50, 6), "fuel": (50, 94)}


@sym("electric_heater", "Electric heater", "heat_transfer", "E-", fill="fired")
def _(g):
    g.rect(20, 30, 60, 40)
    g.zigzag(26, 74, 50, 8, n=8, sw=1.1)
    g.text(50, 25, "E", size=10)
    return {"left": (20, 50), "right": (80, 50)}


@sym("boiler", "Boiler / steam generator", "heat_transfer", "B-", fill="fired")
def _(g):
    g.path("M 22,40 L 40,24 L 40,8 L 60,8 L 60,24 L 78,40 L 78,92 L 22,92 Z")
    g.circle(50, 30, 6, fill="#ffffff", sw=1)
    g.raw(f'<path d="M 50,88 C 42,80 48,74 50,66 C 52,74 58,80 50,88 Z" fill="{FLAME}" '
          f'fill-opacity="0.85"/>')
    return {"steam": (50, 8), "bfw": (22, 70), "fuel": (50, 92)}


@sym("cooling_tower", "Cooling tower (induced draft)", "heat_transfer", "CT-", fill="hx")
def _(g):
    g.path("M 22,24 L 78,24 L 88,76 L 12,76 Z")
    g.rect(10, 76, 80, 16)
    g.raw(f'<rect x="11" y="82" width="78" height="9" fill="{LIQ}" fill-opacity="0.8"/>')
    g.rect(38, 12, 24, 12, sw=1.2)
    g.ellipse(44, 18, 5, 2, fill="#ffffff", sw=0.8)
    g.ellipse(56, 18, 5, 2, fill="#ffffff", sw=0.8)
    return {"hot_in": (30, 24), "cold_out": (90, 86)}


# ======================================================= PUMPS, COMPRESSORS, FANS
@sym("pump_centrifugal", "Centrifugal pump", "rotating", "P-", fill="rot")
def _(g):
    g.raw('<path d="M 32,86 L 68,86 L 62,72 L 38,72 Z" fill="#9ba4b0"/>')
    g.rect(58, 18, 12, 22, sw=SW)
    g.circle(50, 52, 22)
    g.circle(50, 52, 6, fill="none", sw=1.1)
    return {"suction": (28, 52), "discharge": (64, 18)}


@sym("pump_iso", "Pump, ISO 10628-2", "rotating", "P-", fill="rot", std="ISO 10628-2 2322")
def _(g):
    g.circle(50, 50, 28)
    a = math.radians(78)
    for sg in (-1, 1):
        g.line(50 + 28 * math.cos(a), 50 + sg * 28 * math.sin(a), 78, 50, sw=SW)
    g.line(22, 50, 78, 50, sw=1.2)
    return {"suction": (22, 50), "discharge": (78, 50)}


@sym("pump_gear", "Gear pump", "rotating", "P-", fill="rot", std="ISO 10628-2 8091")
def _(g):
    g.circle(50, 50, 28)
    g.circle(50, 41, 9, fill="none", sw=1.1)
    g.circle(50, 59, 9, fill="none", sw=1.1)
    return {"suction": (22, 50), "discharge": (78, 50)}


@sym("pump_screw", "Screw pump", "rotating", "P-", fill="rot", std="ISO 10628-2 8092")
def _(g):
    g.rect(14, 38, 72, 24, rx=4)
    g.zigzag(18, 82, 50, 7, n=12, sw=1.1)
    return {"suction": (14, 50), "discharge": (86, 50)}


@sym("pump_progressive_cavity", "Progressive-cavity pump", "rotating", "P-", fill="rot")
def _(g):
    g.rect(12, 38, 76, 24, rx=4)
    g.path("M 18,50 C 26,40 34,40 42,50 C 50,60 58,60 66,50 C 74,40 82,40 84,46",
           fill="none", sw=1.2)
    return {"suction": (12, 50), "discharge": (88, 50)}


@sym("pump_diaphragm", "Diaphragm pump", "rotating", "P-", fill="rot",
     std="ISO 10628-2")
def _(g):
    g.circle(50, 50, 28)
    g.path("M 40,26 Q 54,50 40,74", fill="none", sw=1.3)
    return {"suction": (22, 50), "discharge": (78, 50)}


@sym("pump_reciprocating", "Reciprocating pump", "rotating", "P-", fill="rot",
     std="ISO 10628-2")
def _(g):
    g.circle(50, 50, 28)
    g.line(40, 50, 62, 50, sw=1.4)
    g.line(62, 38, 62, 62, sw=1.4)
    return {"suction": (22, 50), "discharge": (78, 50)}


@sym("pump_peristaltic", "Peristaltic pump", "rotating", "P-", fill="rot")
def _(g):
    g.circle(50, 50, 28)
    for a in (90, 210, 330):
        g.circle(50 + 15 * math.cos(math.radians(a)), 50 - 15 * math.sin(math.radians(a)),
                 6, fill="#ffffff", sw=1)
    return {"suction": (22, 50), "discharge": (78, 50)}


@sym("pump_submersible", "Submersible / sump pump", "rotating", "P-", fill="rot")
def _(g):
    g.rect(40, 8, 20, 22, rx=3)
    g.line(50, 30, 50, 60, sw=1.4)
    g.path("M 14,40 L 14,92 L 86,92 L 86,40", fill="none", sw=1.2)
    g.raw(f'<rect x="15" y="56" width="70" height="35" fill="{LIQ}" fill-opacity="0.8"/>')
    g.circle(50, 70, 10)
    return {"discharge": (60, 18)}


@sym("vacuum_pump_liquid_ring", "Liquid-ring vacuum pump", "rotating", "K-", fill="rot",
     std="ISO 10628-2")
def _(g):
    g.circle(50, 50, 28)
    g.circle(46, 50, 16, fill="none", sw=1.1)
    for k in range(8):
        a = math.radians(k * 45)
        g.line(46, 50, 46 + 16 * math.cos(a), 50 + 16 * math.sin(a), sw=0.8)
    return {"suction": (22, 50), "discharge": (78, 50)}


@sym("ejector", "Ejector / eductor", "rotating", "J-", fill="rot", std="ISO 10628-2")
def _(g):
    g.path("M 10,38 L 40,38 L 90,46 L 90,54 L 40,62 L 10,62 Z")
    g.line(40, 38, 40, 62, sw=1)
    return {"motive": (10, 50), "suction": (25, 62), "outlet": (90, 50)}


@sym("compressor", "Compressor", "rotating", "K-", fill="rot")
def _(g):
    g.path("M 20,18 L 80,34 L 80,66 L 20,82 Z")
    return {"inlet": (20, 50), "outlet": (80, 50)}


@sym("compressor_iso", "Compressor, ISO 10628-2", "rotating", "K-", fill="rot",
     std="ISO 10628-2 2302")
def _(g):
    g.circle(50, 50, 30)
    for sg in (-1, 1):
        a1, a2 = math.radians(125), math.radians(25)
        g.line(50 + 30 * math.cos(a1), 50 + sg * 30 * math.sin(a1),
               50 + 30 * math.cos(a2), 50 + sg * 30 * math.sin(a2), sw=SW)
    return {"inlet": (20, 50), "outlet": (80, 50)}


@sym("compressor_reciprocating", "Reciprocating compressor", "rotating", "K-", fill="rot")
def _(g):
    g.rect(24, 22, 52, 36)
    g.line(24, 40, 76, 40, sw=1)
    g.line(50, 58, 50, 80, sw=1.6)
    g.line(36, 80, 64, 80, sw=1.6)
    return {"inlet": (24, 31), "outlet": (76, 31)}


@sym("compressor_screw", "Screw compressor", "rotating", "K-", fill="rot")
def _(g):
    g.circle(50, 50, 28)
    g.zigzag(30, 70, 44, 5, n=8, sw=1)
    g.zigzag(30, 70, 56, 5, n=8, sw=1)
    return {"inlet": (22, 50), "outlet": (78, 50)}


@sym("fan", "Fan / blower", "rotating", "K-", fill="rot", std="ISO 10628-2 X8164")
def _(g):
    g.circle(50, 50, 30)
    for sg in (-1, 1):
        a1, a2 = math.radians(125), math.radians(25)
        g.line(50 + 30 * math.cos(a1), 50 + sg * 30 * math.sin(a1),
               50 + 30 * math.cos(a2), 50 + sg * 30 * math.sin(a2), sw=SW)
    L = 15
    for k in range(3):
        a = math.radians(90 + k * 120)
        tx, ty = 50 + L * math.cos(a), 50 - L * math.sin(a)
        nx, ny = -math.sin(a) * L * 0.42, -math.cos(a) * L * 0.42
        mx, my = (50 + tx) / 2, (50 + ty) / 2
        g.path(f"M 50,50 Q {mx+nx:.1f},{my+ny:.1f} {tx:.1f},{ty:.1f} "
               f"Q {mx-nx:.1f},{my-ny:.1f} 50,50 Z", fill="none", sw=1.1)
    return {"inlet": (20, 50), "outlet": (80, 50)}


@sym("blower_centrifugal", "Centrifugal blower (scroll)", "rotating", "K-", fill="rot")
def _(g):
    g.path("M 50,22 L 84,22 L 84,34 L 76,34 A 28 28 0 1 1 50,22 Z")
    g.circle(50, 50, 9, fill="none", sw=1.1)
    return {"inlet": (50, 50), "outlet": (84, 28)}


@sym("turbine", "Turbine / expander", "rotating", "X-", fill="rot")
def _(g):
    g.path("M 20,34 L 80,18 L 80,82 L 20,66 Z")
    return {"inlet": (20, 50), "outlet": (80, 50)}


@sym("motor", "Electric motor", "rotating", "M-", fill="rot")
def _(g):
    g.circle(50, 50, 22)
    g.text(50, 55, "M", size=16)
    return {"shaft": (50, 28)}


@sym("agitator", "Agitator (motor + impeller)", "mixing", "A-", fill="rot")
def _(g):
    g.rect(38, 6, 24, 16, rx=3)
    g.text(50, 18, "M", size=10)
    g.line(50, 22, 50, 82, sw=1.4)
    g.path("M 30,82 Q 40,74 50,82 Q 60,90 70,82", fill="none", sw=1.6)
    return {"mount": (50, 22)}


# ============================================================ SEPARATION, FILTERS
@sym("cyclone", "Cyclone", "separation", "CY-", fill="solid")
def _(g):
    g.path("M 28,10 L 72,10 L 72,42 L 56,92 L 44,92 L 28,42 Z")
    g.line(44, 4, 44, 26, sw=1.2)
    g.line(56, 4, 56, 26, sw=1.2)
    return {"inlet": (28, 18), "gas_out": (50, 4), "solids_out": (50, 92)}


@sym("hydrocyclone", "Hydrocyclone", "separation", "CY-", fill="solid")
def _(g):
    g.path("M 36,10 L 64,10 L 64,24 L 53,92 L 47,92 L 36,24 Z")
    return {"inlet": (36, 16), "overflow": (50, 10), "underflow": (50, 92)}


@sym("scrubber_packed", "Packed scrubber", "separation", "T-", fill="column")
def _(g):
    x, y, w, h = 34, 4, 32, 92
    hh = w / 4
    d = (f"M {x},{y+hh} A {w/2} {hh} 0 0 1 {x+w},{y+hh} L {x+w},{y+h-hh} "
         f"A {w/2} {hh} 0 0 1 {x},{y+h-hh} Z")
    g.path(d)
    g.liquid_rect(x, 78, w, 30, d)
    g.rect(36, 14, 28, 5, fill="#ffffff", sw=0.8)
    g.line(36, 24, 66, 24, sw=1.1)
    for xx in (41, 48, 55, 62):
        g.raw(f'<path d="M {xx-3},{29} L {xx+3},{29} L {xx},{24} Z" fill="{EQ}"/>')
    g.xbox(36, 34, 28, 30)
    g.path(d, fill="none")
    return {"gas_out": (50, 4), "liquid_in": (66, 24), "gas_in": (34, 70), "bottom": (50, 96)}


@sym("spray_tower", "Spray tower", "separation", "T-", fill="column")
def _(g):
    g.vcyl(34, 4, 32, 92)
    for yy in (26, 46):
        g.line(36, yy, 66, yy, sw=1.1)
        for xx in (41, 48, 55, 62):
            g.raw(f'<path d="M {xx-3},{yy+5} L {xx+3},{yy+5} L {xx},{yy} Z" fill="{EQ}"/>')
    return {"gas_out": (50, 4), "liquid_in": (66, 26), "gas_in": (34, 72), "bottom": (50, 96)}


@sym("venturi_scrubber", "Venturi scrubber", "separation", "S-", fill="column")
def _(g):
    g.path("M 30,8 L 70,8 L 70,22 L 56,40 L 56,52 L 70,70 L 70,92 L 30,92 L 30,70 "
           "L 44,52 L 44,40 L 30,22 Z")
    g.line(22, 30, 44, 42, sw=1.1)
    return {"gas_in": (50, 8), "liquid_in": (22, 30), "outlet": (50, 92)}


@sym("electrostatic_precipitator", "Electrostatic precipitator", "separation", "ESP-",
     fill="solid")
def _(g):
    g.rect(16, 22, 68, 50)
    for xx in (30, 44, 58, 72):
        g.line(xx, 26, xx, 68, sw=1, dash="3,2")
    g.path("M 30,72 L 40,88 L 60,88 L 70,72", fill=None)
    return {"inlet": (16, 47), "outlet": (84, 47), "dust": (50, 88)}


@sym("centrifuge", "Centrifuge (solid bowl)", "separation", "CF-", fill="solid")
def _(g):
    g.rect(22, 18, 56, 60)
    g.path("M 32,26 L 32,66 L 68,66 L 68,26", fill="none", sw=1.1)
    g.line(50, 66, 50, 90, sw=1.4)
    return {"feed": (50, 18), "liquid": (78, 40), "solids": (22, 70)}


@sym("decanter", "Decanter centrifuge", "separation", "CF-", fill="solid")
def _(g):
    g.path("M 12,38 L 72,38 L 88,46 L 88,54 L 72,62 L 12,62 Z")
    g.zigzag(16, 70, 50, 6, n=10, sw=1)
    return {"feed": (12, 50), "liquid": (30, 62), "solids": (88, 50)}


@sym("filter", "Filter", "separation", "F-", fill="solid", std="ISO 10628-2")
def _(g):
    g.rect(24, 24, 52, 52)
    g.line(24, 76, 76, 24, sw=1.1, dash="5,3")
    return {"inlet": (24, 50), "outlet": (76, 50), "top": (50, 24), "bottom": (50, 76)}


@sym("filter_bag", "Bag / gas filter", "separation", "F-", fill="solid")
def _(g):
    g.path("M 24,8 L 76,8 L 76,64 L 50,92 L 24,64 Z")
    g.line(24, 22, 76, 22, sw=0.9, dash="3,2")
    g.path("M 24,64 L 50,80 L 76,64", fill="none", sw=0.9, dash="3,2")
    return {"inlet": (24, 44), "outlet": (76, 14), "dust": (50, 92)}


@sym("filter_cartridge", "Cartridge filter", "separation", "F-", fill="solid")
def _(g):
    g.vcyl(30, 8, 40, 84)
    for xx in (40, 50, 60):
        g.rect(xx - 3, 26, 6, 46, fill="#ffffff", sw=0.9)
    return {"inlet": (30, 70), "outlet": (70, 30), "drain": (50, 92)}


@sym("filter_fixed_bed", "Fixed-bed filter / adsorber", "separation", "F-", fill="solid")
def _(g):
    g.vcyl(30, 6, 40, 88)
    g.xbox(31, 26, 38, 48)
    return {"top": (50, 6), "bottom": (50, 94)}


@sym("filter_rotary_drum", "Rotary drum filter", "separation", "F-", fill="solid")
def _(g):
    g.path("M 12,56 L 12,86 L 88,86 L 88,56", fill="none", sw=1.2)
    g.raw(f'<rect x="13" y="64" width="74" height="21" fill="{LIQ}" fill-opacity="0.8"/>')
    g.circle(50, 48, 28)
    g.path("M 50,14 A 34 34 0 0 1 82,40", fill="none", sw=1.1)
    g.arrowhead(82, 40, 70)
    return {"feed": (12, 70), "filtrate": (50, 48), "cake": (82, 30)}


@sym("filter_press", "Filter press", "separation", "F-", fill="solid")
def _(g):
    g.rect(12, 28, 10, 44)
    g.rect(78, 28, 10, 44)
    for xx in range(26, 76, 6):
        g.rect(xx, 32, 4, 36, sw=0.8)
    g.line(8, 76, 92, 76, sw=1.2)
    return {"feed": (12, 40), "filtrate": (88, 62)}


@sym("strainer", "Y-strainer", "separation", "-", fill="solid")
def _(g):
    g.line(10, 40, 90, 40, sw=1.4)
    g.path("M 40,40 L 62,70 L 70,64 L 48,40", fill=None, sw=1.2)
    g.line(44, 46, 62, 66, sw=0.8, dash="2,2")
    return {"inlet": (10, 40), "outlet": (90, 40)}


@sym("screen", "Screen / sieve", "separation", "SC-", fill="solid")
def _(g):
    g.path("M 14,30 L 86,70", fill="none", sw=1.6)
    g.path("M 14,30 L 86,70", fill="none", sw=1, dash="3,3")
    g.line(14, 30, 14, 80, sw=1.1)
    g.line(14, 80, 86, 80, sw=1.1)
    return {"feed": (14, 30), "oversize": (86, 70), "undersize": (50, 80)}


# ====================================================================== DRYERS
@sym("dryer", "Dryer (tray)", "solids", "D-", fill="fired")
def _(g):
    g.path("M 30,12 L 70,12 L 82,24 L 82,90 L 18,90 L 18,24 Z")
    for yy in (40, 54, 68):
        g.line(32, yy, 68, yy, sw=1.2)
    return {"inlet": (50, 12), "outlet": (50, 90), "air_in": (18, 70), "air_out": (82, 30)}


@sym("dryer_spray", "Spray dryer", "solids", "D-", fill="fired")
def _(g):
    g.path("M 22,10 L 78,10 L 78,56 L 56,88 L 44,88 L 22,56 Z")
    g.line(50, 4, 50, 20, sw=1.2)
    for a in (-30, -10, 10, 30):
        g.line(50, 20, 50 + 14 * math.sin(math.radians(a)), 34, sw=0.8, dash="2,2")
    return {"feed": (50, 4), "air_in": (22, 20), "air_out": (78, 40), "product": (50, 88)}


@sym("dryer_rotary", "Rotary dryer / kiln", "solids", "D-", fill="fired")
def _(g):
    g.path("M 10,36 L 86,48 L 86,66 L 10,54 Z")
    g.ellipse(32, 44, 3, 11, fill="none", sw=1)
    g.ellipse(64, 50, 3, 11, fill="none", sw=1)
    g.line(20, 82, 80, 82, sw=1.2)
    return {"feed": (10, 45), "product": (86, 57)}


@sym("dryer_fluid_bed", "Fluid-bed dryer", "solids", "D-", fill="fired")
def _(g):
    g.path("M 20,12 L 80,12 L 80,90 L 20,90 Z")
    g.line(20, 66, 80, 66, sw=1, dash="3,2")
    for i in range(12):
        g.circle(28 + (i % 6) * 9, 54 + (i // 6) * 7, 1.2, fill=EQ, sw=0)
    return {"feed": (20, 40), "product": (80, 60), "air_in": (50, 90), "air_out": (50, 12)}


@sym("dryer_belt", "Belt dryer", "solids", "D-", fill="fired")
def _(g):
    g.rect(10, 26, 80, 48)
    g.rect(18, 44, 64, 10, rx=5, fill="#ffffff", sw=1.1)
    g.circle(23, 49, 4, fill="none", sw=0.9)
    g.circle(77, 49, 4, fill="none", sw=0.9)
    return {"feed": (10, 40), "product": (90, 60)}


@sym("evaporator_thin_film", "Thin-film evaporator", "heat_transfer", "EV-", fill="hx")
def _(g):
    g.rect(36, 6, 28, 8, rx=2)
    g.path("M 30,14 L 70,14 L 70,70 L 56,90 L 44,90 L 30,70 Z")
    g.line(36, 18, 36, 70, sw=0.9)
    g.line(64, 18, 64, 70, sw=0.9)
    g.line(50, 6, 50, 78, sw=1.2)
    return {"feed": (30, 22), "vapour": (70, 22), "concentrate": (50, 90)}


# ====================================================================== MIXING
@sym("static_mixer", "In-line static mixer", "mixing", "M-", fill="vessel")
def _(g):
    g.rect(10, 38, 80, 24)
    g.zigzag(14, 86, 50, 8, n=10, sw=1)
    return {"inlet": (10, 50), "outlet": (90, 50)}


@sym("kneader", "Kneader / mixer", "mixing", "M-", fill="vessel")
def _(g):
    g.path("M 14,30 L 86,30 L 86,62 Q 86,84 64,84 L 36,84 Q 14,84 14,62 Z")
    g.circle(36, 60, 12, fill="none", sw=1.1)
    g.circle(64, 60, 12, fill="none", sw=1.1)
    return {"feed": (50, 30), "outlet": (50, 84)}


# ===================================================================== CRUSHERS
@sym("crusher", "Crusher", "solids", "CR-", fill="solid", std="ISO 10628-2")
def _(g):
    g.path("M 16,16 L 84,16 L 56,88 L 44,88 Z")
    g.line(42, 40, 58, 40, sw=1.3)
    g.line(50, 32, 50, 48, sw=1.3)
    return {"feed": (50, 16), "product": (50, 88)}


@sym("crusher_jaw", "Jaw crusher", "solids", "CR-", fill="solid")
def _(g):
    g.path("M 16,16 L 84,16 L 56,88 L 44,88 Z")
    g.line(36, 26, 50, 70, sw=1.3)
    g.line(64, 26, 50, 70, sw=1.3)
    return {"feed": (50, 16), "product": (50, 88)}


@sym("crusher_roller", "Roller crusher / mill", "solids", "CR-", fill="solid")
def _(g):
    g.circle(36, 50, 16)
    g.circle(64, 50, 16)
    g.arrowhead(50, 22, 90)
    g.line(50, 8, 50, 22, sw=1.2)
    return {"feed": (50, 8), "product": (50, 76)}


@sym("mill_ball", "Ball mill", "solids", "ML-", fill="solid")
def _(g):
    g.rect(14, 30, 72, 40, rx=10)
    for i in range(7):
        g.circle(26 + i * 8, 58 - (i % 2) * 6, 3, fill="#ffffff", sw=0.9)
    return {"feed": (14, 50), "product": (86, 50)}


# =================================================================== CONVEYING
@sym("conveyor_belt", "Belt conveyor", "solids", "CV-", fill="solid")
def _(g):
    g.path("M 18,42 L 82,42 A 8 8 0 0 1 82,58 L 18,58 A 8 8 0 0 1 18,42 Z", fill=None)
    g.circle(18, 50, 5, fill="#ffffff", sw=1)
    g.circle(82, 50, 5, fill="#ffffff", sw=1)
    return {"feed": (18, 42), "discharge": (90, 50)}


@sym("conveyor_screw", "Screw conveyor", "solids", "CV-", fill="solid")
def _(g):
    g.rect(10, 38, 80, 24)
    for xx in range(16, 88, 8):
        g.line(xx, 40, xx + 6, 60, sw=1)
    return {"feed": (16, 38), "discharge": (84, 62)}


@sym("bucket_elevator", "Bucket elevator", "solids", "BE-", fill="solid")
def _(g):
    g.rect(32, 6, 36, 88, rx=10)
    g.line(42, 16, 42, 84, sw=0.9)
    g.line(58, 16, 58, 84, sw=0.9)
    for yy in range(22, 84, 12):
        g.rect(58, yy, 6, 4, sw=0.8)
    return {"feed": (32, 80), "discharge": (68, 14)}


@sym("rotary_valve", "Rotary valve / airlock", "solids", "RV-", fill="solid")
def _(g):
    g.rect(28, 20, 44, 60)
    g.circle(50, 50, 16, fill="none", sw=1.1)
    for k in range(6):
        a = math.radians(k * 60)
        g.line(50, 50, 50 + 16 * math.cos(a), 50 + 16 * math.sin(a), sw=0.9)
    return {"inlet": (50, 20), "outlet": (50, 80)}


# ====================================================================== VALVES
def valve_body(g, kind):
    g.line(4, 50, 30, 50, sw=1.4, color=PROC)
    g.line(70, 50, 96, 50, sw=1.4, color=PROC)
    g.path("M 30,36 L 30,64 L 50,50 Z", fill="#ffffff")
    g.path("M 70,36 L 70,64 L 50,50 Z", fill="#ffffff")


VPORTS = {"inlet": (4, 50), "outlet": (96, 50)}


@sym("valve_gate", "Gate valve", "valves", "-", std="ISO 10628-2")
def _(g):
    valve_body(g, "gate")
    return VPORTS


@sym("valve_globe", "Globe valve", "valves", "-")
def _(g):
    valve_body(g, "globe")
    g.circle(50, 50, 4, fill=EQ, sw=0)
    return VPORTS


@sym("valve_ball", "Ball valve", "valves", "-")
def _(g):
    valve_body(g, "ball")
    g.circle(50, 50, 7, fill="#ffffff", sw=1.2)
    return VPORTS


@sym("valve_butterfly", "Butterfly valve", "valves", "-")
def _(g):
    g.line(4, 50, 96, 50, sw=1.4, color=PROC)
    g.line(32, 36, 32, 64, sw=1.4)
    g.line(68, 36, 68, 64, sw=1.4)
    g.line(38, 62, 62, 38, sw=1.4)
    g.circle(50, 50, 3, fill=EQ, sw=0)
    return VPORTS


@sym("valve_plug", "Plug valve", "valves", "-")
def _(g):
    valve_body(g, "plug")
    g.rect(45, 44, 10, 12, fill="#ffffff", sw=1.1)
    return VPORTS


@sym("valve_needle", "Needle valve", "valves", "-")
def _(g):
    valve_body(g, "needle")
    g.line(50, 50, 50, 26, sw=1.2)
    g.line(42, 26, 58, 26, sw=1.2)
    return VPORTS


@sym("valve_check", "Check valve", "valves", "-", std="ISO 10628-2")
def _(g):
    g.line(4, 50, 30, 50, sw=1.4, color=PROC)
    g.line(70, 50, 96, 50, sw=1.4, color=PROC)
    g.path("M 30,36 L 30,64 L 70,50 Z", fill="#ffffff")
    g.line(70, 36, 70, 64, sw=1.4)
    return VPORTS


@sym("valve_diaphragm", "Diaphragm valve", "valves", "-")
def _(g):
    valve_body(g, "diaphragm")
    g.path("M 38,36 Q 50,22 62,36", fill="none", sw=1.2)
    return VPORTS


@sym("valve_pinch", "Pinch valve", "valves", "-")
def _(g):
    g.line(4, 50, 96, 50, sw=1.4, color=PROC)
    g.path("M 30,38 Q 50,50 70,38 L 70,62 Q 50,50 30,62 Z", fill="#ffffff")
    return VPORTS


@sym("valve_angle", "Angle valve", "valves", "-")
def _(g):
    g.line(4, 56, 34, 56, sw=1.4, color=PROC)
    g.line(56, 78, 56, 96, sw=1.4, color=PROC)
    g.path("M 34,42 L 34,70 L 56,56 Z", fill="#ffffff")
    g.path("M 42,78 L 70,78 L 56,56 Z", fill="#ffffff")
    return {"inlet": (4, 56), "outlet": (56, 96)}


@sym("valve_three_way", "Three-way valve", "valves", "-")
def _(g):
    valve_body(g, "3way")
    g.line(50, 72, 50, 96, sw=1.4, color=PROC)
    g.path("M 36,72 L 64,72 L 50,50 Z", fill="#ffffff")
    return {"inlet": (4, 50), "outlet_a": (96, 50), "outlet_b": (50, 96)}


@sym("valve_control", "Control valve (diaphragm actuator)", "valves", "-",
     std="ISA-5.1")
def _(g):
    valve_body(g, "control")
    g.line(50, 50, 50, 26, sw=1.2)
    g.path("M 36,26 A 14 12 0 0 1 64,26 Z", fill="#ffffff", sw=1.2)
    return {"inlet": (4, 50), "outlet": (96, 50), "actuator": (50, 14)}


@sym("valve_motor", "Motor-operated valve", "valves", "-")
def _(g):
    valve_body(g, "mov")
    g.line(50, 50, 50, 32, sw=1.2)
    g.rect(38, 12, 24, 20, fill="#ffffff", sw=1.2)
    g.text(50, 26.5, "M", size=11)
    return {"inlet": (4, 50), "outlet": (96, 50), "actuator": (50, 12)}


@sym("valve_solenoid", "Solenoid valve", "valves", "-")
def _(g):
    valve_body(g, "sol")
    g.line(50, 50, 50, 32, sw=1.2)
    g.rect(40, 14, 20, 18, fill="#ffffff", sw=1.2)
    g.text(50, 27, "S", size=11)
    return {"inlet": (4, 50), "outlet": (96, 50), "actuator": (50, 14)}


@sym("valve_relief", "Pressure relief / safety valve", "valves", "PSV-", std="ISO 10628-2")
def _(g):
    g.line(50, 96, 50, 72, sw=1.4, color=PROC)
    g.line(72, 50, 96, 50, sw=1.4, color=PROC)
    g.path("M 36,72 L 64,72 L 50,50 Z", fill="#ffffff")
    g.path("M 72,36 L 72,64 L 50,50 Z", fill="#ffffff")
    g.path("M 50,50 L 50,40 L 44,36 L 56,30 L 44,24 L 56,18 L 50,14", fill="none", sw=1.1)
    return {"inlet": (50, 96), "outlet": (96, 50)}


@sym("rupture_disk", "Rupture disk", "valves", "PSE-")
def _(g):
    g.line(50, 96, 50, 56, sw=1.4, color=PROC)
    g.line(50, 44, 50, 6, sw=1.4, color=PROC)
    g.line(34, 56, 66, 56, sw=1.4)
    g.line(34, 44, 66, 44, sw=1.4)
    g.path("M 36,56 Q 50,42 64,56", fill="none", sw=1.2)
    return {"inlet": (50, 96), "outlet": (50, 6)}


@sym("regulator_back_pressure", "Back-pressure regulator", "valves", "PCV-")
def _(g):
    valve_body(g, "bpr")
    g.line(50, 50, 50, 28, sw=1.2)
    g.path("M 36,28 A 14 12 0 0 1 64,28 Z", fill="#ffffff", sw=1.2)
    g.path("M 4,50 L 4,20 L 40,20", fill="none", sw=0.9, dash="3,2")
    return {"inlet": (4, 50), "outlet": (96, 50)}


# ============================================================== PIPING SPECIALS
@sym("reducer", "Reducer", "piping", "-")
def _(g):
    g.line(4, 50, 36, 50, sw=2.4, color=PROC)
    g.line(64, 50, 96, 50, sw=1.4, color=PROC)
    g.path("M 36,38 L 64,44 L 64,56 L 36,62 Z", fill="#ffffff")
    return {"large": (4, 50), "small": (96, 50)}


@sym("orifice", "Restriction orifice", "piping", "RO-")
def _(g):
    g.line(4, 50, 96, 50, sw=1.4, color=PROC)
    g.line(46, 34, 46, 46, sw=1.6)
    g.line(54, 34, 54, 46, sw=1.6)
    g.line(46, 54, 46, 66, sw=1.6)
    g.line(54, 54, 54, 66, sw=1.6)
    return {"inlet": (4, 50), "outlet": (96, 50)}


@sym("steam_trap", "Steam trap", "piping", "ST-")
def _(g):
    g.line(4, 50, 34, 50, sw=1.4, color=PROC)
    g.line(66, 50, 96, 50, sw=1.4, color=PROC)
    g.rect(34, 34, 32, 32, fill="#ffffff")
    g.line(34, 66, 66, 34, sw=1.2)
    return {"inlet": (4, 50), "outlet": (96, 50)}


@sym("flame_arrester", "Flame arrester", "piping", "FA-")
def _(g):
    g.line(4, 50, 34, 50, sw=1.4, color=PROC)
    g.line(66, 50, 96, 50, sw=1.4, color=PROC)
    g.rect(34, 34, 32, 32, fill="#ffffff")
    for xx in (40, 46, 52, 58):
        g.line(xx, 34, xx + 6, 66, sw=0.8)
    return {"inlet": (4, 50), "outlet": (96, 50)}


@sym("silencer", "Silencer", "piping", "SL-")
def _(g):
    g.line(4, 50, 24, 50, sw=1.4, color=PROC)
    g.line(76, 50, 96, 50, sw=1.4, color=PROC)
    g.ellipse(50, 50, 26, 12)
    g.line(30, 50, 70, 50, sw=0.8, dash="3,2")
    return {"inlet": (4, 50), "outlet": (96, 50)}


@sym("sight_glass", "Sight glass", "piping", "SG-")
def _(g):
    g.line(4, 50, 30, 50, sw=1.4, color=PROC)
    g.line(70, 50, 96, 50, sw=1.4, color=PROC)
    g.circle(50, 50, 18, fill="#ffffff")
    g.circle(50, 50, 10, fill=LIQ, sw=0.8)
    return {"inlet": (4, 50), "outlet": (96, 50)}


@sym("spectacle_blind", "Spectacle blind", "piping", "-")
def _(g):
    g.line(4, 50, 96, 50, sw=1.4, color=PROC)
    g.circle(50, 50, 8, fill=EQ, sw=1)
    g.circle(50, 26, 8, fill="#ffffff", sw=1)
    g.line(50, 34, 50, 42, sw=1)
    return {"inlet": (4, 50), "outlet": (96, 50)}


@sym("vent_stack", "Vent / stack", "piping", "STK-")
def _(g):
    g.path("M 40,96 L 40,20 L 60,20 L 60,96", fill=None)
    g.path("M 34,20 L 66,20 L 60,8 L 40,8 Z", fill="#ffffff", sw=1.1)
    return {"inlet": (50, 96)}


@sym("flare", "Flare stack", "piping", "FL-", fill="fired")
def _(g):
    g.path("M 44,96 L 44,28 L 56,28 L 56,96", fill=None)
    g.raw(f'<path d="M 50,26 C 40,16 46,8 50,2 C 54,8 60,16 50,26 Z" fill="{FLAME}" '
          f'fill-opacity="0.85"/>')
    return {"inlet": (50, 96)}


# ==================================================================== BUILD
CAT_TITLES = {
    "vessels": "Vessels, columns, reactors, tanks",
    "heat_transfer": "Heat transfer",
    "rotating": "Pumps, compressors, fans, drivers",
    "separation": "Separation and filtration",
    "solids": "Solids handling, dryers, crushers, conveying",
    "mixing": "Mixing",
    "valves": "Valves",
    "piping": "Piping specials",
}


def build():
    os.makedirs(OUT, exist_ok=True)
    index = []
    for s in REG:
        g = Icon(fill=s["fill"])
        ports = s["fn"](g)
        cdir = os.path.join(OUT, s["category"])
        os.makedirs(cdir, exist_ok=True)
        fn = os.path.join(cdir, s["name"] + ".svg")
        with open(fn, "w", encoding="utf-8") as f:
            f.write(g.svg())
        index.append({"name": s["name"], "label": s["label"], "category": s["category"],
                      "tag_prefix": s["tag"], "standard": s["std"],
                      "file": f"{s['category']}/{s['name']}.svg",
                      "ports": {k: [round(v[0], 1), round(v[1], 1)] for k, v in ports.items()}})
    with open(os.path.join(OUT, "symbols.json"), "w", encoding="utf-8") as f:
        json.dump({"version": 1, "box": [100, 100], "count": len(index),
                   "symbols": index}, f, indent=1, ensure_ascii=False)
    return index


def catalogue(index):
    """Contact sheet of all icons, grouped by category."""
    cols, cw, ch = 12, 130, 150
    rows = []
    for cat in CAT_TITLES:
        items = [s for s in index if s["category"] == cat]
        rows.append(("title", cat))
        for i in range(0, len(items), cols):
            rows.append(("icons", items[i:i + cols]))
    W = 40 + cols * cw + 40
    H = 110 + sum(40 if r[0] == "title" else ch for r in rows) + 30
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
         f'viewBox="0 0 {W} {H}" font-family="Inter, Helvetica, Arial, sans-serif">',
         f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
         f'<text x="40" y="58" font-size="22" font-weight="bold" fill="{INK}">'
         f'PFD ICON LIBRARY</text>',
         f'<text x="40" y="80" font-size="12" fill="{SUB}">{len(index)} symbols  |  '
         f'symbols/symbols.json  |  place with PFD.place_symbol(name, ...)</text>']
    y = 110
    for kind, val in rows:
        if kind == "title":
            o.append(f'<text x="40" y="{y+22}" font-size="12" font-weight="bold" '
                     f'fill="{INK}" letter-spacing="0.8">{CAT_TITLES[val].upper()}</text>')
            o.append(f'<line x1="40" y1="{y+30}" x2="{W-40}" y2="{y+30}" stroke="#e2e8f0"/>')
            y += 40
            continue
        for i, s in enumerate(val):
            x = 40 + i * cw
            with open(os.path.join(OUT, s["file"]), encoding="utf-8") as f:
                body = f.read()
            inner = body[body.index(">") + 1: body.rindex("</svg>")]
            uid = s["name"]
            inner = inner.replace('id="gfill"', f'id="g_{uid}"').replace(
                "url(#gfill)", f"url(#g_{uid})").replace('id="clip"', f'id="c_{uid}"').replace(
                "url(#clip)", f"url(#c_{uid})")
            o.append(f'<g transform="translate({x+15},{y+5})">{inner}</g>')
            label = s["label"] if len(s["label"]) <= 22 else s["label"][:21] + "…"
            o.append(f'<text x="{x+65}" y="{y+120}" font-size="10" font-weight="600" '
                     f'fill="{INK}" text-anchor="middle">{label}</text>')
            o.append(f'<text x="{x+65}" y="{y+134}" font-size="8.5" fill="{SUB}" '
                     f'text-anchor="middle">{s["name"]}</text>')
        y += ch
    o.append("</svg>")
    path = os.path.join(OUT, "catalogue.svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(o))
    from pfd_lib import render
    render(path, path.replace(".svg", ".png"), width=W * 2)
    return path


if __name__ == "__main__":
    idx = build()
    catalogue(idx)
    from collections import Counter
    print(len(idx), "symbols", dict(Counter(s["category"] for s in idx)))
