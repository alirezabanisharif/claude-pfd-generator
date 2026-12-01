# -*- coding: utf-8 -*-
"""
pfd_lib - publication-quality Process Flow Diagram (PFD) primitives.

Follows the conventions of textbook and EPC-contractor PFDs
(Turton et al., "Analysis, Synthesis and Design of Chemical Processes";
ISO 10628 / ISO 10628-2 symbol shapes):

  * equipment summary strip across the top (tag, name, key duty)
  * numbered stream flags (diamonds) on every process stream
  * stream table under the drawing (T, P, vapour fraction, flows)
  * process streams heavy and dark; utilities thinner and colour-coded
  * flow left -> right, feeds enter on the left, products leave on the right
  * shaded equipment (cylindrical gradients) so the sheet reads at a glance
  * title block bottom-right with NOT FOR CONSTRUCTION

Usage (see examples/build_co2_capture_pfd.py for a full sheet):

    from pfd_lib import PFD
    d = PFD(1600, 1060)
    d.header([("T-101", "CO2 Absorber", "Packed, 2 beds"), ...])
    d.column(300, 200, 80, 440, kind="packed", beds=2)
    d.pump(520, 700, facing="right")
    d.stream("M 340,640 L 340,700 L 502,700", arrow=True)
    d.flag(420, 700, 4)
    d.stream_table(rows, y=770)
    d.title_block("CO2 CAPTURE UNIT", "PFD-100", rev="B")
    d.save("pfd.svg")

Every symbol method returns a dict of named connection points so routing
code never hard-codes nozzle coordinates twice.

Draw order: equipment bodies -> streams -> stream flags -> labels.
Flags are white-filled and must be drawn after the line they sit on.
"""

import os

FONT = "Inter, 'Helvetica Neue', Helvetica, Arial, sans-serif"

# --- palette -----------------------------------------------------------------
# House style: quiet-balanced intensity (18 % vivid, 82 % muted). Colour
# carries meaning; fills stay light. Colour carries meaning; fills stay light.
INK = "#1c2637"        # body text
SUB = "#606e84"        # secondary text
HAIR = "#e2e8f0"       # rules, grid
PROC = "#2349ac"       # internal process streams (blue)
STEAM = "#bf3c0e"      # steam / condensate (brick red)
CW = "#0284c7"         # cooling water (sky blue)
GAS = "#2a8a3e"        # internal gas / vapour (leaf green)
EQ = "#404d60"         # equipment outline
RED = "#b91c1c"
ACCENT = "#107865"     # duties, stream numbers in the table

# Battery-limit emphasis: main feeds and products entering or leaving the
# sheet are drawn a little stronger than the internal streams; every other
# process stream (including recycles and reflux) stays uniform PROC / GAS.
FEED_LIQ = "#2f436d"   # main liquid feed / product (deep steel blue)
FEED_GAS = "#107865"   # main gas feed / product (deep teal)
RECYCLE = PROC         # kept for compatibility: loops are drawn like any stream
RECYCLE_GAS = GAS

# ---- DIN 2403 pipe-identification colours (fluid groups, RAL signal colours
# per DIN 5381). Optional palette: colour a stream by the fluid it carries.
# Group 4/5 and 8/9 share a main colour; DIN distinguishes them with a red
# (combustible) or black (non-combustible) auxiliary band.
DIN2403 = {
    "water": "#237f52",        # 1  green   RAL 6032  (incl. condensate, cooling water)
    "steam": "#9b2423",        # 2  red     RAL 3001  (water vapour)
    "air": "#7d807b",          # 3  grey    RAL 7004  (darkened for print legibility)
    "gas_combustible": "#e0a100",      # 4  yellow RAL 1003  + red band
    "gas_noncombustible": "#e0a100",   # 5  yellow RAL 1003  + black band
    "acid": "#d05d28",         # 6  orange  RAL 2010
    "alkali": "#924e7d",       # 7  violet  RAL 4008
    "liquid_combustible": "#7b5141",   # 8  brown  RAL 8002  + red band
    "liquid_noncombustible": "#7b5141",  # 9  brown RAL 8002  + black band
    "oxygen": "#1e5288",       # 0  blue    RAL 5005
}
# Chemical dosing lines always use the DIN 2403 colour of the chemical, in
# every palette, so acid and caustic additions stand out on the sheet.
ACID = DIN2403["acid"]
ALKALI = DIN2403["alkali"]

DIN2403_GROUP = {"water": 1, "steam": 2, "air": 3, "gas_combustible": 4,
                 "gas_noncombustible": 5, "acid": 6, "alkali": 7,
                 "liquid_combustible": 8, "liquid_noncombustible": 9, "oxygen": 0}


def _luminance(hexcol):
    h = hexcol.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def readable(col):
    """Text colour for a stream colour: light colours (DIN yellow) fall back to ink."""
    return INK if _luminance(col) > 0.5 else col


# Light tints per equipment family (halfway between pastel and near-white):
# the family reads at a glance, the streams stay the strongest element.
FILLS = {
    "vessel": ("#edf2fa", "#f6f8fc"),
    "column": ("#ecf0fa", "#f6f8fc"),
    "hx": ("#e6fcfe", "#f2fefe"),
    "rot": ("#f3f4ed", "#f9faf6"),
    "reactor": ("#fff1e2", "#fff8f0"),
    "tank": ("#eef3f7", "#f6f9fb"),
    "fired": ("#ffeae6", "#fff4f2"),
    "solid": ("#f0f4eb", "#f8faf5"),
    "chem": ("#eef3f7", "#f6f9fb"),
}
LIQ = "#b7d7fe"
# ---- line-width hierarchy, ISO 10628-1:2014 clause 5.3.1 -------------------
# Ratio 4 : 2 : 1  ->  1.0 mm main flow lines : 0.5 mm equipment, subsidiary
# flows and energy-carrier lines : 0.25 mm valves, instruments, signals.
# The 1600-px canvas is scaled at 2.29 px per mm (between A2 and A1), which
# keeps the 4:2:1 ratio with medium-weight lines on screen.
#
# ONE RULE for every sheet (keeps widths uniform):
#   W_MAIN : every process stream (gas, liquid, recycle, reflux, bleed)
#   W_MED  : utilities (cw, steam, condensate), chemical dosing, make-up water,
#            equipment outlines
#   W_THIN : valves, instruments, signal and reference lines
MM = 1600 / 800.0
W_MAIN = round(1.0 * MM, 2)    # 2.29 px
W_MED = 1.45                   # utilities, dosing, make-up: thicker than 0.5 mm
                               # for legibility, still clearly below W_MAIN
W_THIN = 0.7                   # valves, signals (>= 0.25 mm)
SW = 1.5                       # equipment outline


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def text_width(s, size, bold=False):
    """Rough width estimate; the render check is the real verification."""
    return len(str(s)) * size * (0.60 if bold else 0.55)


class PFD:
    INK, SUB, PROC, STEAM, CW, GAS, EQ = INK, SUB, PROC, STEAM, CW, GAS, EQ

    def __init__(self, w=1600, h=1060, border=True):
        self.w, self.h = w, h
        # QA registry: every symbol, line, text and flag is recorded so that
        # route() can avoid equipment and check() can find collisions in code
        self.obstacles = []    # {"box": (x0, y0, x1, y1), "name", "kind": eq|furn}
        self.wires = []        # {"pts": [(x, y), ...], "id"}
        self.texts = []        # {"box", "s", "internal"}
        self.flags = []        # {"x", "y", "n"}
        self.junctions = []    # (x, y) tee dots
        self._depth = 0        # > 0 while inside a symbol / furniture method
        self.o = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}" font-family="{FONT}">', '<defs>']
        for key, (edge, hi) in FILLS.items():
            # horizontal shading for upright cylinders, vertical for horizontal ones
            self.o.append(
                f'<linearGradient id="g_{key}" x1="0" y1="0" x2="1" y2="0">'
                f'<stop offset="0" stop-color="{edge}"/>'
                f'<stop offset="0.38" stop-color="{hi}"/>'
                f'<stop offset="1" stop-color="{edge}"/></linearGradient>')
            self.o.append(
                f'<linearGradient id="gh_{key}" x1="0" y1="0" x2="0" y2="1">'
                f'<stop offset="0" stop-color="{edge}"/>'
                f'<stop offset="0.38" stop-color="{hi}"/>'
                f'<stop offset="1" stop-color="{edge}"/></linearGradient>')
            self.o.append(
                f'<radialGradient id="gr_{key}" cx="0.38" cy="0.35" r="0.7">'
                f'<stop offset="0" stop-color="{hi}"/>'
                f'<stop offset="1" stop-color="{edge}"/></radialGradient>')
        self.o.append(
            '<pattern id="catalyst" width="8" height="8" patternUnits="userSpaceOnUse">'
            f'<circle cx="4" cy="4" r="1.6" fill="{EQ}" fill-opacity="0.3"/></pattern>')
        self.o.append('</defs>')
        self.o.append(f'<rect width="{w}" height="{h}" fill="#ffffff"/>')
        if border:
            self.o.append(f'<rect x="16" y="16" width="{w-32}" height="{h-32}" '
                          f'fill="none" stroke="{EQ}" stroke-width="1.8"/>')

    def add(self, s):
        self.o.append(s)

    # ================================================================ text
    def txt(self, x, y, s, size=10.5, fill=INK, weight="normal", anchor="start",
            ls=0, italic=False):
        extra = f' letter-spacing="{ls}"' if ls else ""
        if italic:
            extra += ' font-style="italic"'
        tw = text_width(s, size, bold=str(weight) in ("bold", "600", "700"))
        tw += ls * len(str(s))
        x0 = x - (tw if anchor == "end" else tw / 2 if anchor == "middle" else 0)
        self.texts.append({"box": (x0, y - 0.74 * size, x0 + tw, y + 0.22 * size),
                           "s": str(s), "internal": self._depth > 0})
        self.add(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                 f'fill="{fill}" text-anchor="{anchor}"{extra}>{esc(s)}</text>')

    def tag(self, x, y, tag, name=None, duty=None, anchor="middle"):
        """Equipment label placed ON or right beside the equipment:
        bold tag, NAME in small caps-style grey, key duty/size in accent.
        Footprint ~ 3 lines x 13.5 px; check it against nearby lines."""
        self.txt(x, y, tag, size=11.5, weight="600", anchor=anchor)
        if name:
            self.txt(x, y + 14, name, size=9.5, fill=SUB, anchor=anchor)
        if duty:
            self.txt(x, y + 27, duty, size=9, fill=ACCENT, anchor=anchor)

    def sheet_title(self, title, subtitle=None, x=40, y=58):
        """Sheet title top-left (the title block repeats it bottom-right)."""
        self.txt(x, y, title, size=20, weight="bold")
        if subtitle:
            self.txt(x, y + 21, subtitle, size=11, fill=SUB)

    # ================================================================ lines
    _mk = {}

    # ---- line signature: rounded elbows + notched "dart" arrowheads ---------
    ELBOW = 8          # corner radius of every bend in a stream (px)

    def marker(self, color, size=14):
        """Dart arrowhead (notched back) for any colour and size, created on
        first use. Size is in px, so heads stay proportional to the line width:
        ~14 px on main process lines, ~10 px on thin lines."""
        key = (color, size)
        if key not in self._mk:
            mid = "a" + color.lstrip("#") + str(size)
            self.add(f'<defs><marker id="{mid}" viewBox="0 0 10 10" refX="3" refY="5" '
                     f'markerUnits="userSpaceOnUse" markerWidth="{size}" '
                     f'markerHeight="{size}" orient="auto-start-reverse">'
                     f'<path d="M 0,0.6 L 10,5 L 0,9.4 L 3,5 Z" fill="{color}" '
                     f'stroke="{color}" stroke-width="0.4" stroke-linejoin="round"/>'
                     f'</marker></defs>')
            self._mk = {**self._mk, key: mid}
        return self._mk[key]

    @staticmethod
    def _pts(d):
        """Polyline points from an 'M x,y L x,y ...' path, or None if the path
        uses other commands."""
        import re
        if re.search(r"[^MLml0-9.,\s\-]", d):
            return None
        nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", d)]
        pts = [(nums[i], nums[i + 1]) for i in range(0, len(nums) - 1, 2)]
        out = []
        for p in pts:                       # drop repeated points
            if not out or (abs(p[0] - out[-1][0]) > 1e-6 or abs(p[1] - out[-1][1]) > 1e-6):
                out.append(p)
        return out

    def _styled_path(self, d, trim_end=0.0, radius=None):
        """Rounded elbows at every bend and the end pulled back by trim_end
        (so the line stops inside the arrowhead notch)."""
        import math
        pts = self._pts(d)
        if not pts or len(pts) < 2:
            return d
        r0 = self.ELBOW if radius is None else radius
        if trim_end:
            (x0, y0), (x1, y1) = pts[-2], pts[-1]
            L = math.hypot(x1 - x0, y1 - y0)
            if L > trim_end:
                f = (L - trim_end) / L
                pts[-1] = (x0 + (x1 - x0) * f, y0 + (y1 - y0) * f)
        out = [f"M {pts[0][0]:.2f},{pts[0][1]:.2f}"]
        for i in range(1, len(pts) - 1):
            (ax, ay), (bx, by), (cx, cy) = pts[i - 1], pts[i], pts[i + 1]
            l1, l2 = math.hypot(bx - ax, by - ay), math.hypot(cx - bx, cy - by)
            r = min(r0, l1 / 2, l2 / 2)
            if r < 0.5:
                out.append(f"L {bx:.2f},{by:.2f}")
                continue
            p1 = (bx - (bx - ax) / l1 * r, by - (by - ay) / l1 * r)
            p2 = (bx + (cx - bx) / l2 * r, by + (cy - by) / l2 * r)
            out.append(f"L {p1[0]:.2f},{p1[1]:.2f} Q {bx:.2f},{by:.2f} {p2[0]:.2f},{p2[1]:.2f}")
        out.append(f"L {pts[-1][0]:.2f},{pts[-1][1]:.2f}")
        return " ".join(out)

    def stream(self, d, color=PROC, arrow=True, width=None, dash=None, main=True):
        """Process stream. main=True -> 1.0 mm main flow line; main=False ->
        0.5 mm (utilities, chemical dosing, make-up water). Bends are drawn
        with rounded elbows; the arrowhead is a notched dart sized to the line."""
        if width is None:
            width = W_MAIN if main else W_MED
        size = 12 if width >= W_MAIN else 9
        m = f' marker-end="url(#{self.marker(color, size)})"' if arrow else ""
        da = f' stroke-dasharray="{dash}"' if dash else ""
        path = self._styled_path(d, trim_end=0.7 * size if arrow else 0.0)
        self.add(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="{width}" '
                 f'stroke-linejoin="round" stroke-linecap="butt"{da}{m}/>')
        pts = self._pts(d)
        if pts and len(pts) > 1 and self._depth == 0:
            self.wires.append({"pts": pts, "id": len(self.wires) + 1})

    def utility(self, d, color=CW, arrow=True):
        self.stream(d, color=color, arrow=arrow, main=False)

    def junction(self, x, y, color=PROC):
        """Tee / mixing dot. Draw it before routing lines to it, so the router
        keeps their ends exactly on the dot."""
        self.add(f'<circle cx="{x}" cy="{y}" r="3" fill="{color}"/>')
        self.junctions.append((x, y))

    def line_jump(self, x, y, color=PROC, r=8, vertical_under=True):
        """Hop on a horizontal line over a vertical one. Break the horizontal
        path at x-r .. x+r yourself."""
        self.add(f'<path d="M {x-r},{y} A {r} {r} 0 0 1 {x+r},{y}" fill="none" '
                 f'stroke="{color}" stroke-width="2.2"/>')

    # ================================================================ instrumentation
    # Main control loops on a PFD (Kleiber: a PFD shows the main control loops).
    # ISA-5.1 conventions: circle = field instrument, circle in square = DCS /
    # shared display; dashed signal lines with one arrow pointing INTO the
    # receiving device; control valves carry tag and fail position.
    SIG = "#4b5563"

    def signal(self, d, arrow=True):
        """Instrument signal (dashed, thin). Arrow points into the receiver."""
        if "aSigS" not in self._mk.values():
            self.add('<defs><marker id="aSigS" viewBox="0 0 10 10" refX="9" refY="5" '
                     'markerUnits="userSpaceOnUse" markerWidth="8" markerHeight="8" '
                     f'orient="auto-start-reverse"><path d="M 0,0 L 10,5 L 0,10 z" '
                     f'fill="{self.SIG}"/></marker></defs>')
            self._mk = dict(self._mk, **{"__sig": "aSigS"})
        m = ' marker-end="url(#aSigS)"' if arrow else ""
        self.add(f'<path d="{d}" fill="none" stroke="{self.SIG}" stroke-width="1.1" '
                 f'stroke-dasharray="6,4"{m}/>')

    def lead(self, x1, y1, x2, y2):
        """Process connection from a line or vessel wall to a field instrument."""
        self.add(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{EQ}" '
                 f'stroke-width="1.1"/>')

    def instrument(self, cx, cy, func, num, dcs=False, r=19):
        """ISA balloon. dcs=True draws the circle inside a square (DCS function).
        Footprint: cx +/- r (+/- r for the square too)."""
        if dcs:
            self.add(f'<rect x="{cx-r}" y="{cy-r}" width="{2*r}" height="{2*r}" '
                     f'fill="#ffffff" stroke="{EQ}" stroke-width="1.1"/>')
        self.add(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#ffffff" stroke="{EQ}" '
                 f'stroke-width="1.1"/>')
        self.txt(cx, cy - 1.5, func, size=10 if len(func) < 4 else 9, weight="bold",
                 anchor="middle")
        self.txt(cx, cy + 10.5, num, size=8.5, anchor="middle", fill=SUB)

    def cvalve(self, cx, cy, tag=None, fail=None, vertical=False, actuator="up"):
        """Control valve: bow-tie + diaphragm actuator. actuator = 'up'/'down'
        for a horizontal line, 'left'/'right' for a vertical line; put it on
        the side the signal arrives from. Returns the actuator tip (signal
        arrow end point). The tag is written on the opposite side."""
        k = 8
        if not vertical:
            for sx in (-k, k):
                self.add(f'<path d="M {cx+sx},{cy-k*0.8} L {cx+sx},{cy+k*0.8} L {cx},{cy} Z" '
                         f'fill="#ffffff" stroke="{EQ}" stroke-width="1.1"/>')
            sgn = -1 if actuator == "up" else 1
            st = cy + sgn * 15
            self.add(f'<line x1="{cx}" y1="{cy}" x2="{cx}" y2="{st}" stroke="{EQ}" '
                     f'stroke-width="1.1"/>')
            sweep = 1 if sgn < 0 else 0
            self.add(f'<path d="M {cx-9},{st} A 9 7 0 0 {sweep} {cx+9},{st} Z" '
                     f'fill="#ffffff" stroke="{EQ}" stroke-width="1.1"/>')
            tip = (cx, st + sgn * 7)
            if tag:
                ty = cy + 22 if sgn < 0 else cy - 14
                self.txt(cx, ty, f"{tag} ({fail})" if fail else tag, size=9,
                         weight="bold", anchor="middle")
        else:
            for sy in (-k, k):
                self.add(f'<path d="M {cx-k*0.8},{cy+sy} L {cx+k*0.8},{cy+sy} L {cx},{cy} Z" '
                         f'fill="#ffffff" stroke="{EQ}" stroke-width="1.1"/>')
            sgn = -1 if actuator == "left" else 1
            st = cx + sgn * 15
            self.add(f'<line x1="{cx}" y1="{cy}" x2="{st}" y2="{cy}" stroke="{EQ}" '
                     f'stroke-width="1.1"/>')
            sweep = 0 if sgn < 0 else 1
            self.add(f'<path d="M {st},{cy-9} A 7 9 0 0 {sweep} {st},{cy+9} Z" '
                     f'fill="#ffffff" stroke="{EQ}" stroke-width="1.1"/>')
            tip = (st + sgn * 7, cy)
            if tag:
                tx = cx - sgn * 12
                self.txt(tx, cy + 3.5, f"{tag} ({fail})" if fail else tag, size=9,
                         weight="bold", anchor="end" if sgn > 0 else "start")
        return tip

    def line_label(self, x, y, text, anchor="middle", color=None, upper=True):
        """Small-caps label written along a line (e.g. SPRAY, BLEED, CASCADE SP).
        upper=False keeps chemical formulas and units as written (NaOH, pH)."""
        self.txt(x, y, text.upper() if upper else text, size=8.3, fill=color or SUB,
                 anchor=anchor, ls=0.6 if upper else 0.2)

    def flag(self, x, y, n, color=PROC):
        """Stream number in a diamond (Turton convention). Sits ON the line."""
        s = 11 if len(str(n)) < 3 else 13
        self.add(f'<path d="M {x},{y-s} L {x+s},{y} L {x},{y+s} L {x-s},{y} Z" '
                 f'fill="#ffffff" stroke="{color}" stroke-width="1.3"/>')
        self._depth += 1                    # the number belongs to the flag
        self.txt(x, y + 3.3, n, size=9.5, weight="bold", anchor="middle",
                 fill=readable(color))
        self._depth -= 1
        if self._depth == 0:
            self.flags.append({"x": x, "y": y, "n": n, "s": s})

    def end_label(self, x, y, text, anchor="start", color=INK, sub=None):
        """Battery-limit label at the end of an arrow."""
        self.txt(x, y + 4, text, size=11, weight="600", anchor=anchor, fill=color)
        if sub:
            self.txt(x, y + 18, sub, size=9.5, anchor=anchor, fill=SUB)

    def util_label(self, x, y, text, color=CW, anchor="middle"):
        """Short utility code next to a utility stub: cw, cwr, lps, mps, cond."""
        self.txt(x, y, text, size=10, fill=color, anchor=anchor, weight="bold",
                 italic=True)

    # ================================================================ equipment
    def _cyl_v(self, x, y, w, h, fill):
        """Upright vessel with 2:1 elliptical heads. Returns head height."""
        hh = w / 4.0
        d = (f"M {x},{y+hh} A {w/2} {hh} 0 0 1 {x+w},{y+hh} L {x+w},{y+h-hh} "
             f"A {w/2} {hh} 0 0 1 {x},{y+h-hh} Z")
        self.add(f'<path d="{d}" fill="url(#g_{fill})" stroke="{EQ}" '
                 f'stroke-width="{SW}"/>')
        for yy in (y + hh, y + h - hh):  # tangent lines
            self.add(f'<line x1="{x}" y1="{yy}" x2="{x+w}" y2="{yy}" stroke="{EQ}" '
                     f'stroke-width="0.7" stroke-opacity="0.5"/>')
        return hh

    def column(self, x, y, w, h, kind="trays", trays=10, beds=2, fill="column"):
        """Distillation / absorption column. kind = 'trays' | 'packed'.
        Nozzles: top (x+w/2, y), bottom (x+w/2, y+h), walls at x and x+w."""
        hh = self._cyl_v(x, y, w, h, fill)
        top, bot = y + hh + 14, y + h - hh - 14
        if kind == "trays":
            step = (bot - top) / float(trays)
            for i in range(trays + 1):
                yy = top + i * step
                if i % 2 == 0:
                    x0, x1 = x, x + w * 0.72
                else:
                    x0, x1 = x + w * 0.28, x + w
                self.add(f'<line x1="{x0}" y1="{yy:.1f}" x2="{x1}" y2="{yy:.1f}" '
                         f'stroke="{EQ}" stroke-width="0.9"/>')
        else:
            gap = 18
            bh = (bot - top - gap * (beds - 1)) / float(beds)
            for i in range(beds):
                y0 = top + i * (bh + gap)
                x0, x1, y1 = x + 2, x + w - 2, y0 + bh
                self.add(f'<rect x="{x0}" y="{y0:.1f}" width="{w-4}" height="{bh:.1f}" '
                         f'fill="none" stroke="{EQ}" stroke-width="1"/>')
                self.add(f'<path d="M {x0},{y0:.1f} L {x1},{y1:.1f} M {x1},{y0:.1f} '
                         f'L {x0},{y1:.1f}" stroke="{EQ}" stroke-width="1"/>')
        cx = x + w / 2
        return {"top": (cx, y), "bottom": (cx, y + h), "left": x, "right": x + w,
                "cx": cx}

    def vessel_v(self, x, y, w, h, level=None, fill="vessel", demister=False):
        """Vertical drum / separator / knock-out drum. demister=True adds a
        mesh pad below the top head (Edraw 'Knock-out drum')."""
        hh = self._cyl_v(x, y, w, h, fill)
        if demister:
            dy = y + hh + 8
            self.add(f'<rect x="{x+2}" y="{dy}" width="{w-4}" height="9" fill="#ffffff" '
                     f'stroke="{EQ}" stroke-width="0.9"/>')
            for i in range(1, int((w - 4) / 6)):
                xx = x + 2 + i * 6
                self.add(f'<path d="M {xx-3},{dy} L {xx},{dy+9} L {xx+3},{dy}" fill="none" '
                         f'stroke="{EQ}" stroke-width="0.6"/>')
        if level is not None:
            self._liquid_v(x, y, w, h, hh, level)
        return {"top": (x + w / 2, y), "bottom": (x + w / 2, y + h),
                "left": x, "right": x + w, "cx": x + w / 2}

    def _liquid_v(self, x, y, w, h, hh, level):
        d = (f"M {x+1},{level} L {x+w-1},{level} L {x+w-1},{y+h-hh} "
             f"A {w/2-1} {hh-1} 0 0 1 {x+1},{y+h-hh} Z")
        self.add(f'<path d="{d}" fill="{LIQ}" fill-opacity="0.8"/>')
        self.add(f'<line x1="{x+4}" y1="{level}" x2="{x+w-4}" y2="{level}" '
                 f'stroke="{PROC}" stroke-width="1" stroke-dasharray="5,3"/>')

    def drum_h(self, x, y, w, h, level=None, fill="vessel"):
        """Horizontal drum (reflux drum, flash drum). Elliptical heads."""
        hw = h / 4.0
        d = (f"M {x+hw},{y} L {x+w-hw},{y} A {hw} {h/2} 0 0 1 {x+w-hw},{y+h} "
             f"L {x+hw},{y+h} A {hw} {h/2} 0 0 1 {x+hw},{y} Z")
        self.add(f'<path d="{d}" fill="url(#gh_{fill})" stroke="{EQ}" '
                 f'stroke-width="{SW}"/>')
        if level is not None:
            self._n = getattr(self, "_n", 0) + 1
            cid = f"drumclip{self._n}"
            self.add(f'<clipPath id="{cid}"><path d="{d}"/></clipPath>')
            self.add(f'<rect x="{x}" y="{level}" width="{w}" height="{y+h-level}" '
                     f'fill="{LIQ}" fill-opacity="0.8" clip-path="url(#{cid})"/>')
            self.add(f'<line x1="{x+3}" y1="{level}" x2="{x+w-3}" y2="{level}" '
                     f'stroke="{PROC}" stroke-width="1" stroke-dasharray="5,3" '
                     f'clip-path="url(#{cid})"/>')
            # redraw outline on top so the fill never covers the shell line
            self.add(f'<path d="{d}" fill="none" stroke="{EQ}" stroke-width="{SW}"/>')
        return {"top": lambda f: (x + w * f, y), "bottom": lambda f: (x + w * f, y + h),
                "left": (x, y + h / 2), "right": (x + w, y + h / 2), "cx": x + w / 2}

    def reactor(self, x, y, w, h, kind="packed", agitated=False, fill="reactor"):
        """kind='packed' (catalyst bed) | 'cstr' (jacket line, optional agitator)."""
        hh = self._cyl_v(x, y, w, h, fill)
        if kind == "packed":
            self.add(f'<rect x="{x+2}" y="{y+hh+10}" width="{w-4}" '
                     f'height="{h-2*hh-20}" fill="url(#catalyst)" stroke="{EQ}" '
                     f'stroke-width="0.8"/>')
        if agitated:
            cx = x + w / 2
            self.add(f'<line x1="{cx}" y1="{y-24}" x2="{cx}" y2="{y+h*0.72}" '
                     f'stroke="{EQ}" stroke-width="{SW}"/>')
            b = y + h * 0.72
            self.add(f'<path d="M {cx-w*0.3},{b} L {cx+w*0.3},{b}" stroke="{EQ}" '
                     f'stroke-width="3.5"/>')
            self.add(f'<rect x="{cx-11}" y="{y-44}" width="22" height="20" rx="3" '
                     f'fill="url(#g_rot)" stroke="{EQ}" stroke-width="1.3"/>')
            self.txt(cx, y - 30, "M", size=10, weight="bold", anchor="middle")
        return {"top": (x + w / 2, y), "bottom": (x + w / 2, y + h),
                "left": x, "right": x + w, "cx": x + w / 2}

    def tank(self, x, y, w, h, level=None, fill="tank", roof="cone"):
        """Atmospheric storage tank. roof = 'cone' | 'dome' | 'open'
        (Edraw 'Cone Roof Tank', 'Dome Roof Tank', 'Open tank')."""
        r = h * 0.12
        if roof == "dome":
            d = (f"M {x},{y+r} Q {x+w/2},{y-r*0.6} {x+w},{y+r} L {x+w},{y+h} L {x},{y+h} Z")
        elif roof == "open":
            d = f"M {x},{y+r} L {x},{y+h} L {x+w},{y+h} L {x+w},{y+r}"
        else:
            d = f"M {x},{y+r} L {x+w/2},{y} L {x+w},{y+r} L {x+w},{y+h} L {x},{y+h} Z"
        self.add(f'<path d="{d}" fill="url(#g_{fill})" stroke="{EQ}" stroke-width="{SW}"/>')
        if level is not None:
            self.add(f'<rect x="{x+1}" y="{level}" width="{w-2}" height="{y+h-level-1}" '
                     f'fill="{LIQ}" fill-opacity="0.8"/>')
        return {"top": (x + w / 2, y), "bottom": (x + w / 2, y + h),
                "left": x, "right": x + w}

    def hx(self, cx, cy, r=22, fill="hx"):
        """Generic heat exchanger / heater / cooler / condenser / reboiler
        (circle with the utility zig-zag, Turton style). Process passes
        left<->right or bottom<->top; utility uses the remaining two sides."""
        self.add(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#gr_{fill})" '
                 f'stroke="{EQ}" stroke-width="{SW}"/>')
        k = r * 0.62
        self.add(f'<path d="M {cx-r},{cy} L {cx-k},{cy} L {cx-k/2},{cy-k*0.75} '
                 f'L {cx},{cy+k*0.75} L {cx+k/2},{cy-k*0.75} L {cx+k},{cy} L {cx+r},{cy}" '
                 f'fill="none" stroke="{EQ}" stroke-width="1.1" stroke-linejoin="round"/>')
        return {"left": (cx - r, cy), "right": (cx + r, cy),
                "top": (cx, cy - r), "bottom": (cx, cy + r)}

    def shell_tube(self, x, y, w, h=46, fill="hx"):
        """Horizontal shell-and-tube exchanger. Channel heads on both ends.
        Returns nozzle helpers: shell_top(f), shell_bottom(f) for f in 0..1,
        and channel 'left'/'right' end points."""
        ch = h * 0.55
        self.add(f'<rect x="{x+ch}" y="{y}" width="{w-2*ch}" height="{h}" '
                 f'fill="url(#gh_{fill})" stroke="{EQ}" stroke-width="{SW}" '
                 f'/>')
        for xx, sweep in ((x + ch, 0), (x + w - ch, 1)):
            dx = -ch if sweep == 0 else ch
            self.add(f'<path d="M {xx},{y} A {ch} {h/2} 0 0 {sweep} {xx},{y+h} Z" '
                     f'fill="url(#gh_{fill})" stroke="{EQ}" stroke-width="{SW}"/>')
        for i in (0.3, 0.5, 0.7):
            self.add(f'<line x1="{x+ch}" y1="{y+h*i}" x2="{x+w-ch}" y2="{y+h*i}" '
                     f'stroke="{EQ}" stroke-width="0.8" stroke-opacity="0.6"/>')
        span = w - 2 * ch
        return {"left": (x, y + h / 2), "right": (x + w, y + h / 2),
                "shell_top": lambda f: (x + ch + span * f, y),
                "shell_bottom": lambda f: (x + ch + span * f, y + h)}

    def air_cooler(self, x, y, w, h=26, fill="hx"):
        """Air-cooled exchanger: tube bundle box with fan below."""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#gh_{fill})" '
                 f'stroke="{EQ}" stroke-width="{SW}"/>')
        for i in range(1, 6):
            xx = x + w * i / 6.0
            self.add(f'<line x1="{xx}" y1="{y+3}" x2="{xx}" y2="{y+h-3}" stroke="{EQ}" '
                     f'stroke-width="0.6" stroke-opacity="0.6"/>')
        cx = x + w / 2
        self.add(f'<line x1="{cx}" y1="{y+h}" x2="{cx}" y2="{y+h+14}" stroke="{EQ}" '
                 f'stroke-width="1.3"/>')
        self.add(f'<ellipse cx="{cx-14}" cy="{y+h+14}" rx="14" ry="4" fill="#fff" '
                 f'stroke="{EQ}" stroke-width="1.2"/>')
        self.add(f'<ellipse cx="{cx+14}" cy="{y+h+14}" rx="14" ry="4" fill="#fff" '
                 f'stroke="{EQ}" stroke-width="1.2"/>')
        return {"left": (x, y + h / 2), "right": (x + w, y + h / 2)}

    def pump(self, cx, cy, r=17, facing="right", fill="rot", style="classic",
             kind="centrifugal"):
        """Centrifugal pump.
        style='classic' (default): circle with impeller eye, tangential discharge
        nozzle rising on the facing side and a base; clearly different from the
        compressor (trapezoid), fan (circle with blades) and turbine.
        style='iso': ISO 10628-2 circle with chevron to the outlet
        (kind='centrifugal' adds the diameter, 'general' omits it).
        Route the discharge from 'outlet' through 'discharge'."""
        import math
        s_ = 1 if facing == "right" else -1
        if style == "iso":
            self.add(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#gr_{fill})" '
                     f'stroke="{EQ}" stroke-width="{SW}"/>')
            tip = (cx + s_ * r, cy)
            for sg in (-1, 1):
                ang = math.radians(78)
                px, py = cx + s_ * r * math.cos(ang), cy + sg * r * math.sin(ang)
                self.add(f'<line x1="{px:.2f}" y1="{py:.2f}" x2="{tip[0]}" y2="{tip[1]}" '
                         f'stroke="{EQ}" stroke-width="{SW}" stroke-linecap="round"/>')
            if kind == "centrifugal":
                self.add(f'<line x1="{cx-r}" y1="{cy}" x2="{cx+r}" y2="{cy}" stroke="{EQ}" '
                         f'stroke-width="{SW*0.8:.2f}"/>')
            stub = cx + s_ * (r + 10)
            return {"suction": (cx - s_ * r, cy), "discharge": (stub, cy), "outlet": tip}
        # classic
        self.add(f'<path d="M {cx-r*0.9},{cy+r*1.35} L {cx+r*0.9},{cy+r*1.35} '
                 f'L {cx+r*0.55},{cy+r*0.6} L {cx-r*0.55},{cy+r*0.6} Z" fill="#9ba4b0"/>')
        nx0 = cx + s_ * (r - 9)
        nx = min(nx0, cx + s_ * r), max(nx0, cx + s_ * r)
        self.add(f'<rect x="{nx[0]}" y="{cy-r-9}" width="9" height="{r*0.7+9}" '
                 f'fill="url(#g_{fill})" stroke="{EQ}" stroke-width="{SW}"/>')
        self.add(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#gr_{fill})" '
                 f'stroke="{EQ}" stroke-width="{SW}"/>')
        self.add(f'<circle cx="{cx}" cy="{cy}" r="{r*0.28}" fill="none" stroke="{EQ}" '
                 f'stroke-width="1.1"/>')
        top = ((nx[0] + nx[1]) / 2, cy - r - 9)
        return {"suction": (cx - s_ * r, cy), "discharge": top, "outlet": top}

    def _rotary_gas(self, cx, cy, r, flow, converge, fill):
        """Circle with the two ISO 10628-2 chords. converge=True: chords close
        toward the outlet (compressor, fan); False: they open (turbine)."""
        import math
        s_ = 1 if flow == "right" else -1
        self.add(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#gr_{fill})" '
                 f'stroke="{EQ}" stroke-width="{SW}"/>')
        wide, narrow = math.radians(125), math.radians(25)
        a_in, a_out = (wide, narrow) if converge else (math.radians(155), math.radians(55))
        for sg in (-1, 1):
            x1 = cx + s_ * r * math.cos(a_in)
            y1 = cy + sg * r * math.sin(a_in)
            x2 = cx + s_ * r * math.cos(a_out)
            y2 = cy + sg * r * math.sin(a_out)
            self.add(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
                     f'stroke="{EQ}" stroke-width="{SW}" stroke-linecap="round"/>')
        return s_

    def _driver(self, cx, cy, r, driver):
        if driver:
            self.add(f'<line x1="{cx}" y1="{cy+r}" x2="{cx}" y2="{cy+r+14}" stroke="{EQ}" '
                     f'stroke-width="{SW}"/>')
            self.add(f'<circle cx="{cx}" cy="{cy+r+28}" r="14" fill="url(#gr_rot)" '
                     f'stroke="{EQ}" stroke-width="{SW}"/>')
            self.txt(cx, cy + r + 32, driver, size=10, weight="bold", anchor="middle")

    def compressor(self, cx, cy, w=54, h=56, flow="right", fill="rot", driver=None,
                   kind=None):
        """Compressor (legend 'Selectable Compressor'): trapezoid, wide at the
        inlet, narrow at the outlet. driver 'M' / 'ST' is drawn below.
        Distinct at a glance from pumps (round), fans (circle with blades) and
        turbines (trapezoid widening toward the outlet)."""
        s_ = 1 if flow == "right" else -1
        xi, xo = cx - s_ * w / 2, cx + s_ * w / 2
        self.add(f'<path d="M {xi},{cy-h/2} L {xo},{cy-h/4} L {xo},{cy+h/4} L {xi},{cy+h/2} Z" '
                 f'fill="url(#g_{fill})" stroke="{EQ}" stroke-width="{SW}" '
                 f'stroke-linejoin="round"/>')
        if driver:
            self.add(f'<line x1="{cx}" y1="{cy+h*0.36}" x2="{cx}" y2="{cy+h/2+14}" '
                     f'stroke="{EQ}" stroke-width="{SW}"/>')
            self.add(f'<circle cx="{cx}" cy="{cy+h/2+28}" r="14" fill="url(#gr_rot)" '
                     f'stroke="{EQ}" stroke-width="{SW}"/>')
            self.txt(cx, cy + h / 2 + 32, driver, size=10, weight="bold", anchor="middle")
        return {"inlet": (xi, cy), "outlet": (xo, cy)}

    def fan(self, cx, cy, r=22, flow="right", fill="rot", driver=None):
        """Blower / fan to ISO 10628-2 Group 17 (X8164): compressor chords plus
        a three-bladed impeller. Inlet/outlet on the flow axis."""
        import math
        s_ = self._rotary_gas(cx, cy, r, flow, True, fill)
        L = r * 0.55
        for k in range(3):
            a = math.radians(90 + k * 120)
            tx, ty = cx + L * math.cos(a), cy - L * math.sin(a)
            # petal: two quadratic curves from the hub to the blade tip
            nx, ny = -math.sin(a) * L * 0.42, -math.cos(a) * L * 0.42
            mx, my = (cx + tx) / 2, (cy + ty) / 2
            self.add(f'<path d="M {cx},{cy} Q {mx+nx:.2f},{my+ny:.2f} {tx:.2f},{ty:.2f} '
                     f'Q {mx-nx:.2f},{my-ny:.2f} {cx},{cy} Z" fill="none" stroke="{EQ}" '
                     f'stroke-width="{SW*0.8:.2f}" stroke-linejoin="round"/>')
        self._driver(cx, cy, r, driver)
        return {"inlet": (cx - s_ * r, cy), "outlet": (cx + s_ * r, cy)}

    def turbine(self, cx, cy, w=54, h=56, flow="right", fill="rot"):
        """Turbine / expander (legend 'Turbine'): trapezoid, narrow at the
        inlet, wide at the outlet (the compressor mirrored)."""
        s_ = 1 if flow == "right" else -1
        xi, xo = cx - s_ * w / 2, cx + s_ * w / 2
        self.add(f'<path d="M {xi},{cy-h/4} L {xo},{cy-h/2} L {xo},{cy+h/2} L {xi},{cy+h/4} Z" '
                 f'fill="url(#g_{fill})" stroke="{EQ}" stroke-width="{SW}" '
                 f'stroke-linejoin="round"/>')
        return {"inlet": (xi, cy), "outlet": (xo, cy)}

    def fired_heater(self, x, y, w=90, h=130, fill="fired"):
        """Fired heater (legend 'Fired Heater'): radiant box, convection
        hood and stack, process coil and burner flame."""
        self.add(f'<path d="M {x},{y+h*0.35} L {x+w*0.3},{y+h*0.15} L {x+w*0.3},{y} '
                 f'L {x+w*0.7},{y} L {x+w*0.7},{y+h*0.15} L {x+w},{y+h*0.35} L {x+w},{y+h} '
                 f'L {x},{y+h} Z" fill="url(#g_{fill})" stroke="{EQ}" stroke-width="{SW}" '
                 f'/>')
        cx = x + w / 2
        zx0, zx1 = x + w * 0.2, x + w * 0.8
        zy0, zy1 = y + h * 0.42, y + h * 0.62
        zz = f"M {zx0},{zy0}"
        for i in range(1, 7):
            zz += f" L {zx0 + (zx1 - zx0) * i / 6:.1f},{zy1 if i % 2 else zy0}"
        self.add(f'<path d="{zz}" fill="none" stroke="{EQ}" stroke-width="1.1" '
                 f'stroke-linejoin="round"/>')
        h_flame = h * 0.28
        self.add(f'<path d="M {cx},{y+h-6} C {cx-10},{y+h-6-h_flame*0.45} {cx-2},'
                 f'{y+h-6-h_flame*0.7} {cx},{y+h-6-h_flame} C {cx+3},{y+h-6-h_flame*0.7} '
                 f'{cx+10},{y+h-6-h_flame*0.45} {cx},{y+h-6} Z" fill="#e8783c" '
                 f'fill-opacity="0.85"/>')
        # 'inlet' / 'outlet' sit on the straight walls of the radiant box; the
        # upper sides slope (convection hood), so a nozzle there would float
        return {"left": x, "right": x + w, "stack": (cx, y),
                "inlet": (x, y + h * 0.78), "outlet": (x + w, y + h * 0.5)}

    def scrubber(self, x, y, w, h, level, bed=(0.28, 0.66), spray=0.22,
                 demister=0.1, fill="column"):
        """Packed gas scrubber with integral sump: demister pad, spray header,
        packed bed and liquid sump. Fractions are of the height h.
        Returns nozzle helpers incl. 'spray_y' (liquid inlet height) and
        'gas_in_y' (just below the bed, above the liquid)."""
        hh = self._cyl_v(x, y, w, h, fill)
        self._liquid_v(x, y, w, h, hh, level)
        dy0 = y + h * demister
        self.add(f'<rect x="{x+3}" y="{dy0:.1f}" width="{w-6}" height="10" fill="#ffffff" '
                 f'stroke="{EQ}" stroke-width="0.9"/>')
        for i in range(1, int((w - 6) / 6)):
            xx = x + 3 + i * 6
            self.add(f'<line x1="{xx}" y1="{dy0:.1f}" x2="{xx-4}" y2="{dy0+10:.1f}" '
                     f'stroke="{EQ}" stroke-width="0.6"/>')
        b0, b1 = y + h * bed[0], y + h * bed[1]
        self.add(f'<rect x="{x+2}" y="{b0:.1f}" width="{w-4}" height="{b1-b0:.1f}" '
                 f'fill="none" stroke="{EQ}" stroke-width="1"/>')
        self.add(f'<path d="M {x+2},{b0:.1f} L {x+w-2},{b1:.1f} M {x+w-2},{b0:.1f} '
                 f'L {x+2},{b1:.1f}" stroke="{EQ}" stroke-width="1"/>')
        sy = y + h * spray
        self.add(f'<line x1="{x+8}" y1="{sy:.1f}" x2="{x+w}" y2="{sy:.1f}" stroke="{EQ}" '
                 f'stroke-width="1.4"/>')
        n = 4
        for i in range(n):
            nx = x + 14 + i * (w - 28) / (n - 1)
            self.add(f'<path d="M {nx-5},{sy+9:.1f} L {nx+5},{sy+9:.1f} L {nx},{sy:.1f} Z" '
                     f'fill="{EQ}"/>')
        cx = x + w / 2
        return {"top": (cx, y), "bottom": (cx, y + h), "left": x, "right": x + w,
                "cx": cx, "spray_y": sy, "gas_in_y": (b1 + level) / 2}

    # ---------------------------------------------------------------- more symbols
    # Catalogue follows the category layout of the common P&ID/PFD symbol
    # legends (vessels, heat exchangers, pumps/compressors, filters, mixers,
    # crushers, centrifuges, dryers); shapes are drawn here in the house style.
    def heater(self, cx, cy, r=22, fill="hx"):
        """Heater / cooler with the utility shown as a diagonal arrow through
        the circle (legend 'Heater'). Process on the left/right or top/bottom."""
        pts = self.hx(cx, cy, r, fill)
        k = r * 1.25
        self.add(f'<line x1="{cx-k*0.75}" y1="{cy+k*0.75}" x2="{cx+k*0.75}" '
                 f'y2="{cy-k*0.75}" stroke="{EQ}" stroke-width="1.1" '
                 f'marker-end="url(#{self.marker(EQ, 8)})"/>')
        return pts

    def kettle(self, x, y, w=150, h=60, level=True, fill="hx"):
        """Kettle reboiler (legend 'Kettle Heat Exchanger'): tube-bundle channel
        on the left, enlarged shell with vapour space on the right.
        Returns: 'channel' (= 'left', tube side in/out), 'vapour' (top), 'liquid_in'
        (bottom, under the bundle), 'overflow' (bottom right)."""
        cy = y + h / 2
        rs, rb = h * 0.3, h * 0.5
        xa, xb, xe = x + w * 0.3, x + w * 0.45, x + w - rb * 0.45
        d = (f"M {x+6},{cy-rs} L {xa},{cy-rs} L {xb},{cy-rb} L {xe},{cy-rb} "
             f"A {rb*0.45} {rb} 0 0 1 {xe},{cy+rb} L {xb},{cy+rb} L {xa},{cy+rs} "
             f"L {x+6},{cy+rs} A 6 {rs} 0 0 1 {x+6},{cy-rs} Z")
        self._n = getattr(self, "_n", 0) + 1
        cid = f"kclip{self._n}"
        self.add(f'<clipPath id="{cid}"><path d="{d}"/></clipPath>')
        self.add(f'<path d="{d}" fill="url(#gh_{fill})" stroke="{EQ}" stroke-width="{SW}"/>')
        if level:
            ly = cy - rb * 0.25
            self.add(f'<rect x="{xa}" y="{ly}" width="{w}" height="{h}" fill="{LIQ}" '
                     f'fill-opacity="0.8" clip-path="url(#{cid})"/>')
            self.add(f'<line x1="{xb}" y1="{ly}" x2="{x+w-4}" y2="{ly}" stroke="{PROC}" '
                     f'stroke-width="1" stroke-dasharray="5,3" clip-path="url(#{cid})"/>')
        for f in (-0.45, 0.45):                        # U-tube bundle
            self.add(f'<line x1="{x+10}" y1="{cy+rs*f}" x2="{x+w*0.72}" y2="{cy+rs*f}" '
                     f'stroke="{EQ}" stroke-width="1"/>')
        self.add(f'<path d="M {x+w*0.72},{cy-rs*0.45} A {rs*0.45} {rs*0.45} 0 0 1 '
                 f'{x+w*0.72},{cy+rs*0.45}" fill="none" stroke="{EQ}" stroke-width="1"/>')
        self.add(f'<path d="{d}" fill="none" stroke="{EQ}" stroke-width="{SW}"/>')
        return {"left": (x, cy), "channel": (x, cy), "vapour": (x + w * 0.62, cy - rb),
                "liquid_in": (x + w * 0.55, cy + rb), "overflow": (x + w * 0.85, cy + rb)}

    def stack(self, x, top, bottom, w=16, fill="fired"):
        """Flue-gas stack standing on a fired item (fire-tube reboiler, boiler,
        heater): a slim chimney from y=bottom up to y=top, centred on x.
        Returns 'top' (flue gas out) and 'bottom'."""
        self.add(f'<rect x="{x-w/2}" y="{top}" width="{w}" height="{bottom-top}" '
                 f'fill="url(#g_{fill})" stroke="{EQ}" stroke-width="{SW}"/>')
        self.add(f'<rect x="{x-w/2-3}" y="{top}" width="{w+6}" height="5" fill="{EQ}"/>')
        return {"top": (x, top), "bottom": (x, bottom)}

    def connector(self, x, y, label, direction="right", color=PROC, w=40, h=20):
        """Continuation (off-page) connector: a pentagon pointing the way the
        flow goes, carrying a short label (A, B, FG-1...). Draw the same label
        where the line leaves and where it arrives instead of a long line that
        would cross the sheet. (x, y) is where the line attaches: the flat
        back of the pentagon. Returns {'tail': (x, y), 'tip': (...)}."""
        dx, dy = self._DIR[direction]
        if dx:                                   # horizontal pentagon
            b, t = x, x + dx * w
            k = t - dx * h * 0.5
            pts = [(b, y - h / 2), (k, y - h / 2), (t, y), (k, y + h / 2), (b, y + h / 2)]
            cx, cy = (b + k) / 2, y
        else:                                    # vertical pentagon
            b, t = y, y + dy * w
            k = t - dy * h * 0.5
            pts = [(x - h / 2, b), (x - h / 2, k), (x, t), (x + h / 2, k), (x + h / 2, b)]
            cx, cy = x, (b + k) / 2
        d = "M " + " L ".join(f"{px:.1f},{py:.1f}" for px, py in pts) + " Z"
        self.add(f'<path d="{d}" fill="#ffffff" stroke="{color}" stroke-width="1.3" '
                 f'stroke-linejoin="round"/>')
        self.txt(cx, cy + 3.5, label, size=9.5, weight="bold", anchor="middle",
                 fill=readable(color))
        tip = (x + dx * w, y + dy * w)
        return {"tail": (x, y), "tip": tip}

    def plate_hx(self, cx, cy, w=36, h=58, fill="hx"):
        """Plate heat exchanger (legend 'Plate Heat Exchanger'): frame with X."""
        x, y = cx - w / 2, cy - h / 2
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#g_{fill})" '
                 f'stroke="{EQ}" stroke-width="{SW}"/>')
        self.add(f'<path d="M {x},{y} L {x+w},{y+h} M {x+w},{y} L {x},{y+h}" '
                 f'stroke="{EQ}" stroke-width="1"/>')
        return {"left": (x, cy), "right": (x + w, cy), "top": (cx, y), "bottom": (cx, y + h)}

    def hopper(self, x, y, w=60, h=90, fill="solid"):
        """Bin / silo / hopper with conical bottom (legend 'Bin')."""
        hc = h * 0.35
        self.add(f'<path d="M {x},{y} L {x+w},{y} L {x+w},{y+h-hc} L {x+w/2+5},{y+h} '
                 f'L {x+w/2-5},{y+h} L {x},{y+h-hc} Z" fill="url(#g_{fill})" '
                 f'stroke="{EQ}" stroke-width="{SW}"/>')
        return {"top": (x + w / 2, y), "bottom": (x + w / 2, y + h), "left": x, "right": x + w}

    def static_mixer(self, x, y, w=70, h=22, fill="vessel"):
        """In-line static mixer (legend 'In-line Mixer'): pipe body with zig-zag."""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#gh_{fill})" '
                 f'stroke="{EQ}" stroke-width="{SW}"/>')
        z = f"M {x+4},{y+h-4}"
        for i in range(1, 9):
            z += f" L {x+4+(w-8)*i/8:.1f},{y+4 if i % 2 else y+h-4}"
        self.add(f'<path d="{z}" fill="none" stroke="{EQ}" stroke-width="1"/>')
        return {"left": (x, y + h / 2), "right": (x + w, y + h / 2)}

    def centrifuge(self, cx, cy, w=54, h=54, fill="solid"):
        """Centrifuge, solid bowl (legend 'Centrifuge, Solid Shell')."""
        x, y = cx - w / 2, cy - h / 2
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#g_{fill})" '
                 f'stroke="{EQ}" stroke-width="{SW}"/>')
        self.add(f'<path d="M {x+10},{y+8} L {x+10},{y+h-10} L {x+w-10},{y+h-10} '
                 f'L {x+w-10},{y+8}" fill="none" stroke="{EQ}" stroke-width="1.1"/>')
        self.add(f'<line x1="{cx}" y1="{y+h-10}" x2="{cx}" y2="{y+h+8}" stroke="{EQ}" '
                 f'stroke-width="1.2"/>')
        return {"left": (x, cy), "right": (x + w, cy), "top": (cx, y), "bottom": (cx, y + h)}

    def crusher(self, cx, cy, w=50, h=48, fill="solid"):
        """Crusher / grinder (legend 'Crusher'): funnel with a cross."""
        x, y = cx - w / 2, cy - h / 2
        self.add(f'<path d="M {x},{y} L {x+w},{y} L {cx+5},{y+h} L {cx-5},{y+h} Z" '
                 f'fill="url(#g_{fill})" stroke="{EQ}" stroke-width="{SW}" '
                 f'stroke-linejoin="round"/>')
        self.add(f'<path d="M {cx-6},{cy-4} L {cx+6},{cy-4} M {cx},{cy-10} L {cx},{cy+2}" '
                 f'stroke="{EQ}" stroke-width="1.2"/>')
        return {"top": (cx, y), "bottom": (cx, y + h)}

    def dryer(self, x, y, w=60, h=70, fill="fired"):
        """Dryer (legend 'Dryer'): chamfered box with shelves."""
        c = w * 0.18
        self.add(f'<path d="M {x+c},{y} L {x+w-c},{y} L {x+w},{y+c} L {x+w},{y+h} '
                 f'L {x},{y+h} L {x},{y+c} Z" fill="url(#g_{fill})" stroke="{EQ}" '
                 f'stroke-width="{SW}"/>')
        for f in (0.38, 0.55, 0.72):
            self.add(f'<line x1="{x+w*0.25}" y1="{y+h*f}" x2="{x+w*0.75}" y2="{y+h*f}" '
                     f'stroke="{EQ}" stroke-width="1.1"/>')
        return {"left": (x, y + h / 2), "right": (x + w, y + h / 2), "top": (x + w / 2, y),
                "bottom": (x + w / 2, y + h)}

    def ejector(self, x, y, w=70, h=24, fill="rot"):
        """Steam / liquid jet ejector (legend 'Ejector'): nozzle body + diffuser."""
        cy = y + h / 2
        self.add(f'<path d="M {x},{y} L {x+w*0.35},{y} L {x+w},{cy-4} L {x+w},{cy+4} '
                 f'L {x+w*0.35},{y+h} L {x},{y+h} Z" fill="url(#gh_{fill})" stroke="{EQ}" '
                 f'stroke-width="{SW}" stroke-linejoin="round"/>')
        self.add(f'<line x1="{x+w*0.35}" y1="{y}" x2="{x+w*0.35}" y2="{y+h}" stroke="{EQ}" '
                 f'stroke-width="1"/>')
        return {"motive": (x, cy), "suction": (x + w * 0.2, y + h), "outlet": (x + w, cy)}

    def cyclone(self, x, y, w=50, h=110, fill="solid"):
        self.add(f'<path d="M {x},{y} L {x+w},{y} L {x+w},{y+h*0.4} L {x+w*0.62},{y+h} '
                 f'L {x+w*0.38},{y+h} L {x},{y+h*0.4} Z" fill="url(#g_{fill})" '
                 f'stroke="{EQ}" stroke-width="{SW}"/>')
        return {"inlet": (x, y + 14), "top": (x + w / 2, y), "bottom": (x + w / 2, y + h)}

    def filter(self, x, y, w=60, h=60, fill="solid"):
        """Filter / membrane: box with diagonal."""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#g_{fill})" '
                 f'stroke="{EQ}" stroke-width="{SW}"/>')
        self.add(f'<line x1="{x}" y1="{y+h}" x2="{x+w}" y2="{y}" stroke="{EQ}" '
                 f'stroke-width="1.2" stroke-dasharray="6,4"/>')
        return {"left": (x, y + h / 2), "right": (x + w, y + h / 2),
                "top": (x + w / 2, y), "bottom": (x + w / 2, y + h)}

    def valve(self, cx, cy, vertical=False, control=False):
        """Bow-tie valve, optionally with a diaphragm actuator (control valve)."""
        if vertical:
            for sy in (-9, 9):
                self.add(f'<path d="M {cx-7},{cy+sy} L {cx+7},{cy+sy} L {cx},{cy} Z" '
                         f'fill="#ffffff" stroke="{EQ}" stroke-width="{W_THIN}"/>')
        else:
            for sx in (-9, 9):
                self.add(f'<path d="M {cx+sx},{cy-7} L {cx+sx},{cy+7} L {cx},{cy} Z" '
                         f'fill="#ffffff" stroke="{EQ}" stroke-width="{W_THIN}"/>')
            if control:
                self.add(f'<line x1="{cx}" y1="{cy}" x2="{cx}" y2="{cy-14}" stroke="{EQ}" '
                         f'stroke-width="{W_THIN}"/>')
                self.add(f'<path d="M {cx-8},{cy-14} A 8 7 0 0 1 {cx+8},{cy-14} Z" '
                         f'fill="#ffffff" stroke="{EQ}" stroke-width="{W_THIN}"/>')

    # ================================================================ icon library
    def place_symbol(self, name, x, y, size=60, flip=False, tag=None, label=None,
                     duty=None):
        """Place any icon from symbols/symbols.json (117 symbols in 8 categories).
        (x, y) is the top-left of a size x size box. flip=True mirrors it
        left-right. Optional tag/label/duty are written below the icon.
        Returns the icon's ports in sheet coordinates, e.g. ports['inlet']."""
        import json
        import os
        base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "symbols")
        if not hasattr(PFD, "_symdb"):
            with open(os.path.join(base, "symbols.json"), encoding="utf-8") as f:
                PFD._symdb = {s["name"]: s for s in json.load(f)["symbols"]}
        if name not in PFD._symdb:
            raise KeyError(f"unknown symbol '{name}'; see symbols/symbols.json")
        meta = PFD._symdb[name]
        with open(os.path.join(base, meta["file"]), encoding="utf-8") as f:
            body = f.read()
        inner = body[body.index(">") + 1: body.rindex("</svg>")]
        self._n = getattr(self, "_n", 0) + 1
        uid = f"s{self._n}"
        inner = (inner.replace('id="gfill"', f'id="gf{uid}"')
                 .replace("url(#gfill)", f"url(#gf{uid})")
                 .replace('id="clip"', f'id="cl{uid}"')
                 .replace("url(#clip)", f"url(#cl{uid})"))
        k = size / 100.0
        if flip:
            tr = f"translate({x+size},{y}) scale({-k},{k})"
        else:
            tr = f"translate({x},{y}) scale({k})"
        self.add(f'<g transform="{tr}">{inner}</g>')
        ports = {}
        for pn, (px, py) in meta["ports"].items():
            px = (100 - px) if flip else px
            ports[pn] = (round(x + px * k, 2), round(y + py * k, 2))
        if tag:
            self.tag(x + size / 2, y + size + 16, tag, label, duty)
        return ports

    # ================================================================ sheet furniture
    def header(self, items, y=40, x0=40, x1=None, size=11.5):
        """Equipment summary strip across the top. items: (tag, name, duty|None),
        listed left-to-right in the same order the equipment appears below."""
        x1 = x1 or self.w - 40
        n = len(items)
        step = (x1 - x0) / float(n)
        for i, it in enumerate(items):
            tag, name = it[0], it[1]
            duty = it[2] if len(it) > 2 else None
            cx = x0 + step * (i + 0.5)
            self.txt(cx, y + 16, tag, size=size, weight="bold", anchor="middle",
                     fill=INK)
            self.txt(cx, y + 31, name, size=9.5, anchor="middle", fill=SUB)
            if duty:
                self.txt(cx, y + 45, duty, size=8.8, anchor="middle", fill=ACCENT)
        self.add(f'<line x1="{x0}" y1="{y+56}" x2="{x1}" y2="{y+56}" stroke="{HAIR}" '
                 f'stroke-width="1"/>')
        return y + 56

    def stream_table(self, rows, y, x0=40, x1=None, label_w=170, row_h=19, size=9.5):
        """Minimal (booktabs) stream table. rows: list of (label, [values...]);
        the first row is the stream-number row."""
        x1 = x1 or self.w - 40
        ncol = len(rows[0][1])
        cw = (x1 - x0 - label_w) / float(ncol)
        h = row_h * len(rows)
        rule = lambda yy, wd: self.add(
            f'<line x1="{x0}" y1="{yy}" x2="{x1}" y2="{yy}" stroke="{INK}" '
            f'stroke-width="{wd}"/>')
        for r, (label, vals) in enumerate(rows):
            yy = y + r * row_h
            if r > 1:
                self.add(f'<line x1="{x0}" y1="{yy}" x2="{x1}" y2="{yy}" '
                         f'stroke="{HAIR}" stroke-width="0.8"/>')
            head = r == 0
            self.txt(x0 + 2, yy + row_h * 0.68, label, size=size,
                     weight="600" if head else "normal", fill=INK if head else SUB)
            for c, v in enumerate(vals):
                self.txt(x0 + label_w + cw * (c + 0.5), yy + row_h * 0.68, v, size=size,
                         anchor="middle", fill=ACCENT if head else INK,
                         weight="bold" if head else "normal")
        rule(y, 1.2)
        rule(y + row_h, 0.8)
        rule(y + h, 1.2)
        return y + h

    def legend(self, entries, x, y, size=10):
        """entries: (label, color, kind) kind = 'line' | 'utility' | 'dashed' | 'flag'.
        'dashed' is the thin dashed line used for other utilities (fuel gas,
        nitrogen, instrument air: slate with a lowercase code, no new hue)."""
        cx = x
        for label, color, kind in entries:
            if kind == "flag":
                self.add(f'<path d="M {cx+14},{y-9} L {cx+23},{y} L {cx+14},{y+9} '
                         f'L {cx+5},{y} Z" fill="#fff" stroke="{PROC}" stroke-width="1.1"/>')
                self.txt(cx + 14, y + 3.3, "n", size=9, weight="bold", anchor="middle")
            else:
                wd = W_MAIN if kind == "line" else W_MED
                da = ' stroke-dasharray="6,4"' if kind == "dashed" else ""
                self.add(f'<line x1="{cx}" y1="{y}" x2="{cx+24}" y2="{y}" stroke="{color}" '
                         f'stroke-width="{wd}"{da} marker-end="url(#{self.marker(color, 12 if wd >= W_MAIN else 9)})"/>')
            self.txt(cx + 38, y + 3.6, label, size=size, fill=SUB)
            cx += 38 + text_width(label, size) + 26
        return cx

    def notes(self, x, y, heading, lines, size=9.3):
        self.txt(x, y, heading, size=10, weight="bold", ls=0.3)
        for i, s in enumerate(lines):
            self.txt(x, y + 15 + i * 13.5, s, size=size, fill=SUB)

    def logo(self, x, y, w, h, path=None, company=None):
        """Logo cell. path = the client's own logo (PNG, JPG or SVG); it is
        embedded as base64 so the SVG stays a single portable file and is
        scaled to fit the cell without distortion. With no path, a clearly
        fictional SAMPLE logo is drawn so the slot is visible; tell the user
        to supply their own logo file."""
        if path:
            import base64
            import mimetypes
            mime = mimetypes.guess_type(path)[0] or "image/png"
            with open(path, "rb") as f:
                data = base64.b64encode(f.read()).decode("ascii")
            pad = 8
            self.add(f'<image x="{x+pad}" y="{y+pad}" width="{w-2*pad}" '
                     f'height="{h-2*pad}" preserveAspectRatio="xMidYMid meet" '
                     f'href="data:{mime};base64,{data}"/>')
            if company:
                self.txt(x + w / 2, y + h - 4, company, size=8, fill=SUB, anchor="middle")
            return
        # ---- sample placeholder logo (fictional company)
        cx, cy = x + w / 2, y + h * 0.40
        r = h * 0.24
        self.add(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{ACCENT}"/>')
        # stylised column + flow arrow mark
        self.add(f'<rect x="{cx-r*0.28}" y="{cy-r*0.62}" width="{r*0.56}" '
                 f'height="{r*1.24}" rx="{r*0.28}" fill="#ffffff"/>')
        self.add(f'<path d="M {cx-r*0.82},{cy+r*0.12} L {cx+r*0.55},{cy+r*0.12} '
                 f'L {cx+r*0.55},{cy+r*0.34} L {cx+r*0.86},{cy} L {cx+r*0.55},{cy-r*0.34} '
                 f'L {cx+r*0.55},{cy-r*0.12} L {cx-r*0.82},{cy-r*0.12} Z" '
                 f'fill="#ffd166"/>')
        self.txt(cx, y + h * 0.80, company or "ACME PROCESS", size=9, weight="bold",
                 anchor="middle", fill=PROC, ls=0.6)
        self.txt(cx, y + h * 0.93, "SAMPLE LOGO", size=7.5, anchor="middle",
                 fill=RED, ls=0.8)

    def title_block(self, title, dwg_no, rev="A", subtitle=None, date=None,
                    doc_type="Process flow diagram", created="pfd-generator (Claude)",
                    approved="\u2013", sheet="1 / 1", revisions=None, logo=None,
                    company=None, w=600, logo_w=130, project=None):
        """Title block to ISO 7200, bottom-right of the sheet.

        Carries all eight mandatory ISO 7200 fields: legal owner (logo cell),
        title, document type, creator, approval person, identification number
        (drawing no.), date of issue, sheet number; plus the optional revision
        index. A revision table (REV / DATE / DESCRIPTION / BY / CHK / APP) sits
        directly above it and the NOT FOR CONSTRUCTION stamp above that.
        logo = path to the client's logo (PNG/JPG/SVG); None draws the SAMPLE
        placeholder: ask the user for their logo. Never use a long dash in
        any field.
        Footprint: w x 132 px block + 38 px revision table + 34 px stamp."""
        h = 132
        x, y = self.w - 40 - w, self.h - 40 - h
        line = lambda x1, y1, x2, y2, c="#cbd5e1", sw=0.8: self.add(
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{c}" stroke-width="{sw}"/>')

        def field(fx, fy, label, value, size=10.5, bold=True):
            self.txt(fx + 8, fy + 12, label, size=7.5, fill=SUB, ls=0.6)
            self.txt(fx + 8, fy + 28, value, size=size, weight="600" if bold else "normal")

        # ---- revision table
        revs = revisions or [(rev, date or "", "Issued for review", "", "", "")]
        rh = 18
        ty = y - rh * (len(revs) + 1)
        cols = [("REV", 0.0), ("DATE", 0.08), ("DESCRIPTION", 0.27), ("BY", 0.76),
                ("CHK", 0.84), ("APP", 0.92)]
        self.add(f'<rect x="{x}" y="{ty}" width="{w}" height="{rh*(len(revs)+1)}" '
                 f'fill="#ffffff" stroke="{INK}" stroke-width="1"/>')
        for i, rv in enumerate(revs):
            line(x, ty + rh * (i + 1), x + w, ty + rh * (i + 1))
            for (lab, f), val in zip(cols, rv):
                self.txt(x + w * f + 6, ty + rh * (i + 1) + 12.5, val, size=9)
        for lab, f in cols:
            if f:
                line(x + w * f, ty, x + w * f, ty + rh * (len(revs) + 1))
            self.txt(x + w * f + 6, ty + 12, lab, size=7.5, fill=SUB, ls=0.6)

        # ---- stamp
        sw_ = 190
        self.add(f'<rect x="{x+w-sw_}" y="{ty-32}" width="{sw_}" height="24" fill="none" '
                 f'stroke="{RED}" stroke-width="1"/>')
        self.txt(x + w - sw_ / 2, ty - 15, "NOT FOR CONSTRUCTION", size=10.5, weight="600",
                 fill=RED, anchor="middle", ls=0.5)

        # ---- block frame, logo cell (legal owner)
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#ffffff" '
                 f'stroke="{INK}" stroke-width="1"/>')
        line(x + logo_w, y, x + logo_w, y + h)
        self.logo(x, y, logo_w, h, path=logo, company=company)

        # ---- title + supplementary title
        x0, w0 = x + logo_w, w - logo_w
        self.txt(x0 + 10, y + 22, title, size=14, weight="600")
        if subtitle:
            self.txt(x0 + 10, y + 39, subtitle, size=9.5, fill=SUB)
        r1, r2 = y + 48, y + 90
        line(x0, r1, x + w, r1)
        line(x0, r2, x + w, r2)
        # row 2: document type | created by | approved by
        for (lab, val, f) in (("DOCUMENT TYPE", doc_type, 0.0), ("CREATED BY", created, 0.40),
                              ("APPROVED BY", approved, 0.74)):
            if f:
                line(x0 + w0 * f, r1, x0 + w0 * f, r2)
            field(x0 + w0 * f, r1 + 2, lab, val, size=9.5, bold=False)
        # row 3: drawing no. | rev | date of issue | sheet
        for (lab, val, f) in (("DRAWING NO.", dwg_no, 0.0), ("REV", rev, 0.40),
                              ("DATE OF ISSUE", date or "", 0.52), ("SHEET", sheet, 0.80)):
            if f:
                line(x0 + w0 * f, r2, x0 + w0 * f, y + h)
            field(x0 + w0 * f, r2 + 4, lab, val)
        return ty - 32                       # top of the title-block area

    def _mirror(self, start, c2, res):
        """Mirror everything a symbol method just drew about x = c2 / 2 and
        mirror its nozzles to match. Text inside the symbol is moved, not
        flipped, so it stays readable."""
        import re
        body, texts = [], []
        for el in self.o[start:]:
            if el.startswith("<text"):
                xm = re.search(r' x="([-0-9.]+)"', el)
                el = el.replace(xm.group(0), f' x="{c2 - float(xm.group(1)):.2f}"', 1)
                el = el.replace('text-anchor="start"', 'text-anchor="@E"') \
                       .replace('text-anchor="end"', 'text-anchor="start"') \
                       .replace('text-anchor="@E"', 'text-anchor="end"')
                texts.append(el)
            else:
                body.append(el)
        self.o[start:] = ([f'<g transform="translate({c2:.2f},0) scale(-1,1)">'] + body +
                          ['</g>'] + texts)

        def mx(v):
            if callable(v):
                return lambda f, v=v: mx(v(f))
            if isinstance(v, tuple) and len(v) == 2:
                return (round(c2 - v[0], 2), v[1])
            return v
        out = {}
        for k, v in res.items():
            key = {"left": "right", "right": "left"}.get(k, k)
            if k in ("left", "right", "cx") and isinstance(v, (int, float)):
                out[key] = round(c2 - v, 2)
            else:
                out[key] = mx(v)
        return out

    # ================================================================ auto routing
    ROUTE_MARGIN = 14      # px kept clear between a routed line and any symbol
    BEND_COST = 60         # one bend "costs" as much as 60 px of extra pipe
    HUG_COST = 0.6         # extra cost per px run tight along a symbol (prefer mid-gap)
    _DIR = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}
    _OPP = {"up": "down", "down": "up", "left": "right", "right": "left"}

    def _owner(self, p, tol=2.0):
        """(symbol, side) when point p sits on a symbol's outline, else (None, None).
        side is the outward direction of the nozzle: up / down / left / right."""
        best = None
        for o in self.obstacles:
            if o["kind"] != "eq":
                continue
            x0, y0, x1, y1 = o["box"]
            if not (x0 - tol <= p[0] <= x1 + tol and y0 - tol <= p[1] <= y1 + tol):
                continue
            for side, dist in (("left", abs(p[0] - x0)), ("right", abs(p[0] - x1)),
                               ("up", abs(p[1] - y0)), ("down", abs(p[1] - y1))):
                if best is None or dist < best[2]:
                    best = (o, side, dist)
        return (best[0], best[1]) if best else (None, None)

    def _edge_side(self, p, band=90):
        """Battery-limit points near the sheet edge get a horizontal (or
        vertical) approach, so the end label beside the arrow stays clear."""
        if p[0] < band:
            return "right"
        if p[0] > self.w - band:
            return "left"
        if p[1] < band:
            return "down"
        if p[1] > self.h - band:
            return "up"
        return None

    def route(self, a, b, color=PROC, arrow=True, main=True, dash=None,
              start=None, end=None, via=None, start_run=None, end_run=None):
        """Draw a stream from nozzle a to nozzle b along an automatic orthogonal
        path that keeps ROUTE_MARGIN clear of every symbol, the stream table and
        the title block, uses few bends and avoids running on top of lines
        already drawn. Returns the path points (feed them to flag_on()).

        start / end : side the line leaves a / enters b ('up', 'down', 'left',
                      'right'); inferred from the symbol outline when None.
        via         : optional list of points the line must pass through.
        start_run / end_run : minimum straight run (px) out of a / into b
                      before the first / after the last bend, e.g. a run
                      after a valve before the line turns.
        Draw every symbol first, then route, so the router sees all obstacles."""
        a, b = tuple(a), tuple(b)
        a0, b0 = a, b
        if not via:
            a, b = self._align(a, b, start, end)
            if self._pinned(a0):
                a = a0
            if self._pinned(b0):
                b = b0
        if not via and self._owner(b)[0] is None and not self._edge_side(b) \
                and not self._pinned(b):
            side = start or self._owner(a)[1]       # free end: straighten small offsets
            if side in ("up", "down") and 0 < abs(b[0] - a[0]) <= 40:
                b = (a[0], b[1])
            elif side in ("left", "right") and 0 < abs(b[1] - a[1]) <= 40:
                b = (b[0], a[1])
        legs = [a] + [tuple(v) for v in (via or [])] + [b]
        path = []
        for i in range(len(legs) - 1):
            self._runs = (start_run if i == 0 else None,
                          end_run if i == len(legs) - 2 else None)
            seg = self._route_leg(legs[i], legs[i + 1],
                                  start if i == 0 else None,
                                  end if i == len(legs) - 2 else None)
            path += seg if not path else seg[1:]
        path = _simplify(path)
        self.stream("M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in path),
                    color=color, arrow=arrow, main=main, dash=dash)
        if self.wires and self.wires[-1]["pts"][0] == path[0]:
            self.wires[-1]["routed"] = True
        return path

    MAX_SLIDE = 40         # px a nozzle may slide along a flat side to straighten a line

    def _pinned(self, p, tol=1.5):
        """A junction dot or the end of a line already drawn: never move it."""
        if any(abs(p[0] - x) <= tol and abs(p[1] - y) <= tol for x, y in self.junctions):
            return True
        return any(abs(p[0] - q[0]) <= tol and abs(p[1] - q[1]) <= tol
                   for w_ in self.wires for q in (w_["pts"][0], w_["pts"][-1]))

    def _align(self, a, b, start=None, end=None):
        """If two nozzles face each other but miss by a little, slide one of
        them along the flat side it sits on so the line becomes straight."""
        oa, sa = self._owner(a)
        ob, sb = self._owner(b)
        sa, sb = start or sa, end or sb
        if not (sa and sb):
            return a, b
        horiz = {sa, sb} == {"left", "right"}
        vert = {sa, sb} == {"up", "down"}
        if not (horiz or vert):
            return self._align_l(a, b, oa, sa, ob, sb)
        ax = 1 if horiz else 0          # axis that must match (y for horizontal lines)
        if horiz and not ((sa == "right" and b[0] > a[0]) or (sa == "left" and b[0] < a[0])):
            return a, b
        if vert and not ((sa == "down" and b[1] > a[1]) or (sa == "up" and b[1] < a[1])):
            return a, b
        gap = b[ax] - a[ax]
        if gap == 0 or abs(gap) > self.MAX_SLIDE:
            return a, b
        if abs(gap) <= 6:                  # hairline miss between fixed nozzles:
            moved = (b[0], a[1]) if horiz else (a[0], b[1])   # still on the outline
            return a, moved
        for o, side, p, q, first in ((oa, sa, a, b, True), (ob, sb, b, a, False)):
            rule = o and _SLIDE.get(o.get("sym"), {}).get(side)
            if not rule:
                continue
            lo, hi = rule(o["box"])
            if lo <= q[ax] <= hi:
                moved = (p[0], q[1]) if horiz else (q[0], p[1])
                return (moved, b) if first else (a, moved)
        return a, b

    def _align_l(self, a, b, oa, sa, ob, sb):
        """Vertical exit into a horizontal entry (or the reverse) needs one bend,
        unless the exit nozzle sits on the wrong side of the entry stub; then
        slide the slidable nozzle just past it."""
        if sa not in self._DIR or sb not in self._DIR:
            return a, b
        clear = self.ROUTE_MARGIN + 10
        for o, side, p, q, other_side, first in ((oa, sa, a, b, sb, True),
                                                 (ob, sb, b, a, sa, False)):
            rule = o and _SLIDE.get(o.get("sym"), {}).get(side)
            if not rule:
                continue
            ax = 0 if side in ("up", "down") else 1       # p slides along this axis
            # the other end's stub points along `other_side`; p must lie beyond it
            want = q[ax] + self._DIR[other_side][ax] * clear
            sgn = self._DIR[other_side][ax]
            if sgn == 0 or (p[ax] - want) * sgn >= 0:
                continue
            if abs(p[ax] - want) > self.MAX_SLIDE:
                continue
            lo, hi = rule(o["box"])
            if lo <= want <= hi:
                moved = (want, p[1]) if ax == 0 else (p[0], want)
                return (moved, b) if first else (a, moved)
        return a, b

    def stats(self):
        """Readability numbers for the routed lines: bends, short zig-zag
        jogs (inner runs under 30 px) and total length."""
        routed = [w_["pts"] for w_ in self.wires if w_.get("routed")]
        bends = sum(len(p) - 2 for p in routed)
        jogs = sum(1 for p in routed for a_, b_ in zip(p[1:-2], p[2:-1])
                   if abs(a_[0] - b_[0]) + abs(a_[1] - b_[1]) < 30)
        length = sum(abs(a_[0] - b_[0]) + abs(a_[1] - b_[1])
                     for p in routed for a_, b_ in zip(p, p[1:]))
        straight = sum(1 for p in routed if len(p) == 2)
        return {"lines": len(routed), "straight": straight, "bends": bends,
                "jogs": jogs, "length": round(length)}

    def _route_leg(self, p, q, sdir, edir):
        for m in (self.ROUTE_MARGIN, self.ROUTE_MARGIN / 2, 3):
            res = self._astar(p, q, sdir, edir, m)
            if res:
                return res
        print(f"route: no clear path {p} -> {q}; drawn as an L, check it")
        return [p, (q[0], p[1]), q]

    def _astar(self, p, q, sdir, edir, m):
        import heapq
        from bisect import bisect_left, bisect_right
        D = self._DIR
        if sdir is None:
            sdir = self._owner(p)[1] or self._edge_side(p)
        if edir is None:
            edir = self._owner(q)[1] or self._edge_side(q)
        def stub_len(frm, to, side):
            ahead = (to[0] - frm[0]) * D[side][0] + (to[1] - frm[1]) * D[side][1]
            return ahead if 4 <= ahead < m + 2 else m + 2   # do not overshoot
        run_a, run_b = getattr(self, "_runs", (None, None))
        s = p
        if sdir:
            st = stub_len(p, q, sdir) if self._owner(q)[0] is None else m + 2
            st = max(st, run_a or 0)
            s = (p[0] + D[sdir][0] * st, p[1] + D[sdir][1] * st)
        t = q
        if edir:
            st = stub_len(q, p, edir) if self._owner(p)[0] is None else m + 2
            st = max(st, run_b or 0)
            t = (q[0] + D[edir][0] * st, q[1] + D[edir][1] * st)
        blocks = []
        for o in self.obstacles:
            mm = m if o["kind"] == "eq" else 6
            x0, y0, x1, y1 = o["box"]
            blocks.append((x0 - mm, y0 - mm, x1 + mm, y1 + mm))
        lo, hix, hiy = 24.0, self.w - 24.0, self.h - 24.0
        xs, ys = {s[0], t[0], lo, hix}, {s[1], t[1], lo, hiy}
        for x0, y0, x1, y1 in blocks:
            xs |= {x0, x1}
            ys |= {y0, y1}

        def grid(vals, top):
            v = sorted(c for c in vals if lo <= c <= top)
            out = set(v)
            for c0, c1 in zip(v, v[1:]):       # centre channels between symbols
                if c1 - c0 > 40:
                    out.add((c0 + c1) / 2)
            return sorted(out)
        xs = sorted(set(grid(xs, hix)) | {s[0], t[0]})
        ys = sorted(set(grid(ys, hiy)) | {s[1], t[1]})
        xi = {v: i for i, v in enumerate(xs)}
        yi = {v: i for i, v in enumerate(ys)}

        def strictly(px, py, b):
            return b[0] < px < b[2] and b[1] < py < b[3]
        exempt = [b for b in blocks if strictly(*s, b) or strictly(*t, b)]

        def free(px, py):
            return all(not strictly(px, py, b) for b in blocks if b not in exempt)

        # existing lines, indexed per grid line, for overlap / crossing costs
        hseg, vseg = [], []
        for w_ in self.wires:
            for (x1_, y1_), (x2_, y2_) in zip(w_["pts"], w_["pts"][1:]):
                if abs(y1_ - y2_) < 0.5:
                    hseg.append((y1_, min(x1_, x2_), max(x1_, x2_)))
                elif abs(x1_ - x2_) < 0.5:
                    vseg.append((x1_, min(y1_, y2_), max(y1_, y2_)))
        hcross = {y: sorted(x for x, ya, yb in vseg if ya < y < yb) for y in ys}
        vcross = {x: sorted(y for y, xa, xb in hseg if xa < x < xb) for x in xs}
        tboxes = [(b[0] - 4, b[1] - 4, b[2] + 4, b[3] + 4)
                  for b in (t_["box"] for t_ in self.texts if not t_["internal"])]
        eq_blocks = [b for b, o in zip(blocks, self.obstacles) if o["kind"] == "eq"]

        def hugging(a_, b_, horiz):
            """Length of the segment that runs right along a symbol's clearance
            edge; lines read better down the middle of the gap."""
            tot_ = 0.0
            for bx0, by0, bx1, by1 in eq_blocks:
                if horiz:
                    if min(abs(a_[1] - by0), abs(a_[1] - by1)) <= 4:
                        u, v = sorted((a_[0], b_[0]))
                        tot_ += max(0.0, min(v, bx1) - max(u, bx0))
                else:
                    if min(abs(a_[0] - bx0), abs(a_[0] - bx1)) <= 4:
                        u, v = sorted((a_[1], b_[1]))
                        tot_ += max(0.0, min(v, by1) - max(u, by0))
            return tot_

        def cost(a_, b_, horiz):
            L = abs(b_[0] - a_[0]) + abs(b_[1] - a_[1])
            c = L + self.HUG_COST * hugging(a_, b_, horiz)
            for tb in tboxes:                   # text is soft: avoid, never block
                if _seg_rect(a_, b_, tb):
                    c += 800
            if horiz:
                y = a_[1]
                u, v = sorted((a_[0], b_[0]))
                for y2, u2, v2 in hseg:
                    if abs(y2 - y) < 6 and min(v, v2) - max(u, u2) > 1:
                        c += 1500
                cr = hcross[y]
                c += 120 * (bisect_left(cr, v) - bisect_right(cr, u))
            else:
                x = a_[0]
                u, v = sorted((a_[1], b_[1]))
                for x2, u2, v2 in vseg:
                    if abs(x2 - x) < 6 and min(v, v2) - max(u, u2) > 1:
                        c += 1500
                cr = vcross[x]
                c += 120 * (bisect_left(cr, v) - bisect_right(cr, u))
            return c

        need = self._OPP[edir] if edir else None
        h0 = abs(t[0] - s[0]) + abs(t[1] - s[1])
        heap = [(h0, 0.0, 0, s, sdir)]
        came, best, tie = {}, {(s, sdir): 0.0}, 0
        moves = (("right", 1, 0), ("left", -1, 0), ("down", 0, 1), ("up", 0, -1))
        while heap:
            f_, g, _, node, dr = heapq.heappop(heap)
            if node == "T":                     # cheapest arrival at the target
                key, pts = (t, dr), []
                while True:
                    pts.append(key[0])
                    if key not in came:
                        break
                    key = came[key]
                pts.reverse()
                return [p] + pts + [q]
            if g > best.get((node, dr), 1e18):
                continue
            if node == t:
                extra = self.BEND_COST if need and dr and dr != need else 0
                tie += 1
                heapq.heappush(heap, (g + extra, g + extra, tie, "T", dr))
                continue
            i, j = xi[node[0]], yi[node[1]]
            for nd, di, dj in moves:
                if dr and nd == self._OPP[dr]:
                    continue
                ni, nj = i + di, j + dj
                if not (0 <= ni < len(xs) and 0 <= nj < len(ys)):
                    continue
                nxt = (xs[ni], ys[nj])
                mid = ((node[0] + nxt[0]) / 2, (node[1] + nxt[1]) / 2)
                if nxt not in (s, t) and not free(*nxt):
                    continue
                if not free(*mid):
                    continue
                ng = g + cost(node, nxt, di != 0)
                if dr and nd != dr:
                    ng += self.BEND_COST
                if ng < best.get((nxt, nd), 1e18):
                    best[(nxt, nd)] = ng
                    came[(nxt, nd)] = (node, dr)
                    tie += 1
                    hh = abs(t[0] - nxt[0]) + abs(t[1] - nxt[1])
                    heapq.heappush(heap, (ng + hh, ng, tie, nxt, nd))
        return None

    def leave(self, nozzle, length=110, label=None, sub=None, color=PROC, main=True,
              side=None, arrow=True, dash=None):
        """Straight line out of a nozzle in its natural direction (bottom nozzle:
        down, top: up, side: sideways) ending in an arrow and a battery-limit
        label. Use it for products, drains, vents and purges that leave the
        sheet near the equipment. Returns the path (for flag_on)."""
        side = side or self._owner(nozzle)[1] or "right"
        dx, dy = self._DIR[side]
        end = (nozzle[0] + dx * length, nozzle[1] + dy * length)
        path = [tuple(nozzle), end]
        self.stream(f"M {nozzle[0]},{nozzle[1]} L {end[0]},{end[1]}", color=color,
                    main=main, arrow=arrow, dash=dash)
        if label:
            col = INK if color in (PROC, GAS) else color
            if side == "down":
                self.end_label(end[0], end[1] + 12, label, anchor="middle", color=col, sub=sub)
            elif side == "up":
                self.end_label(end[0], end[1] - (36 if sub else 22), label, anchor="middle",
                               color=col, sub=sub)
            elif side == "right":
                self.end_label(end[0] + 8, end[1] - 4, label, color=col, sub=sub)
            else:
                self.end_label(end[0] - 8, end[1] - 4, label, anchor="end", color=col, sub=sub)
        return path

    def flag_on(self, path, n, color=PROC):
        """Put stream flag n on a routed path: the midpoint of the longest
        straight run that does not collide with a symbol, text or other flag."""
        segs = sorted(zip(path, path[1:]),
                      key=lambda ab: -(abs(ab[1][0] - ab[0][0]) + abs(ab[1][1] - ab[0][1])))
        for (x1, y1), (x2, y2) in segs:
            for f in (0.5, 0.3, 0.7, 0.2, 0.8):
                x, y = x1 + (x2 - x1) * f, y1 + (y2 - y1) * f
                box = (x - 13, y - 13, x + 13, y + 13)
                if (not any(_overlap(box, o["box"]) for o in self.obstacles)
                        and not any(_overlap(box, t["box"]) for t in self.texts
                                    if not t["internal"])
                        and not any(abs(fl["x"] - x) < 30 and abs(fl["y"] - y) < 30
                                    for fl in self.flags)):
                    self.flag(round(x, 1), round(y, 1), n, color=color)
                    return (x, y)
        (x1, y1), (x2, y2) = segs[0]
        self.flag((x1 + x2) / 2, (y1 + y2) / 2, n, color=color)
        return ((x1 + x2) / 2, (y1 + y2) / 2)

    def tag_auto(self, sym, tag, name=None, duty=None,
                 prefer=("right", "left", "below", "above")):
        """Place an equipment tag next to a symbol in the first free spot.
        sym = the dict a symbol method returned (it carries the symbol 'box').
        Call it after all streams and flags are drawn so it sees them."""
        x0, y0, x1, y1 = sym["box"] if isinstance(sym, dict) else sym
        lines = [(tag, 11.5, True)] + ([(name, 9.5, False)] if name else []) + \
                ([(duty, 9, False)] if duty else [])
        wmax = max(text_width(s_, sz, b) for s_, sz, b in lines)
        hgt = 14 * (len(lines) - 1) + 12
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        spots = {
            "right": (x1 + 10, cy - hgt / 2 + 9, "start"),
            "left": (x0 - 10, cy - hgt / 2 + 9, "end"),
            "below": (cx, y1 + 18, "middle"),
            "above": (cx, y0 - hgt + 3, "middle"),
        }
        segs = [(a_, b_) for w_ in self.wires for a_, b_ in zip(w_["pts"], w_["pts"][1:])]

        def box_at(x, y, anchor):
            bx0 = x - (wmax if anchor == "end" else wmax / 2 if anchor == "middle" else 0)
            return (bx0 - 3, y - 12, bx0 + wmax + 3, y - 12 + hgt + 4)

        def clear(b):
            return (0 + 12 < b[0] and b[2] < self.w - 12 and 12 < b[1] and b[3] < self.h - 12
                    and not any(_overlap(b, o["box"]) for o in self.obstacles)
                    and not any(_overlap(b, t["box"]) for t in self.texts if not t["internal"])
                    and not any(_seg_rect(a_, b_, b) for a_, b_ in segs)
                    and not any(_overlap(b, (f["x"] - f["s"], f["y"] - f["s"],
                                             f["x"] + f["s"], f["y"] + f["s"]))
                                for f in self.flags))
        order = list(prefer)
        for nudge in (0, 18, -18, 36, -36, 60, -60):
            for side in order:
                x, y, anchor = spots[side]
                if side in ("right", "left"):
                    y += nudge
                else:
                    x += nudge
                if clear(box_at(x, y, anchor)):
                    self.tag(x, y, tag, name, duty, anchor=anchor)
                    return (x, y)
        x, y, anchor = spots[order[0]]
        self.tag(x, y, tag, name, duty, anchor=anchor)
        return (x, y)

    # ================================================================ QA check
    def check(self, verbose=True):
        """Find drafting defects in code instead of by eye. Reports:
        a line passing through a symbol, the table or the title block; text on
        a symbol, on a line or on other text; a flag that is not on its line or
        sits on a symbol. Returns the list of issues (empty = clean)."""
        issues = []
        labels = [t for t in self.texts if not t["internal"]]
        for k, o in enumerate(self.obstacles):      # symbols / sheet blocks on each other
            for u in self.obstacles[k + 1:]:
                if o.get("mounted") or u.get("mounted"):
                    continue                        # a stack stands on its heater
                if _overlap(_shrink(o["box"], 2), _shrink(u["box"], 2)):
                    issues.append(f"{o['name']} overlaps {u['name']}")
            if not (0 <= o["box"][0] and o["box"][2] <= self.w and
                    0 <= o["box"][1] and o["box"][3] <= self.h):
                issues.append(f"{o['name']} runs off the sheet")
        for w_ in self.wires:
            for a_, b_ in zip(w_["pts"], w_["pts"][1:]):
                for o in self.obstacles:
                    if _seg_rect(a_, b_, _shrink(o["box"], 3)):
                        issues.append(f"line {w_['id']} crosses {o['name']} near "
                                      f"({(a_[0]+b_[0])/2:.0f}, {(a_[1]+b_[1])/2:.0f})")
                        break
                for t in labels:
                    if _seg_rect(a_, b_, _shrink(t["box"], 1.5)):
                        issues.append(f"line {w_['id']} runs through text '{t['s']}'")
        for k, t in enumerate(labels):
            for o in self.obstacles:
                tb, ob = _shrink(t["box"], 1), o["box"]
                inside = (ob[0] <= tb[0] and tb[2] <= ob[2] and
                          ob[1] <= tb[1] and tb[3] <= ob[3])
                if o["kind"] == "eq" and _overlap(tb, ob) and not inside:
                    issues.append(f"text '{t['s']}' overlaps {o['name']}")
            for u in labels[k + 1:]:
                if _overlap(_shrink(t["box"], 1), _shrink(u["box"], 1)):
                    issues.append(f"text '{t['s']}' overlaps text '{u['s']}'")
        for fl in self.flags:
            x, y, s = fl["x"], fl["y"], fl["s"]
            on_line = any(_dist_seg((x, y), a_, b_) < 3
                          for w_ in self.wires for a_, b_ in zip(w_["pts"], w_["pts"][1:]))
            if not on_line:
                issues.append(f"flag {fl['n']} at ({x:.0f}, {y:.0f}) is not on a line")
            box = (x - s, y - s, x + s, y + s)
            for o in self.obstacles:
                if _overlap(box, o["box"]):
                    issues.append(f"flag {fl['n']} sits on {o['name']}")
            for t in labels:
                if _overlap(box, _shrink(t["box"], 1)):
                    issues.append(f"flag {fl['n']} overlaps text '{t['s']}'")
        for jx, jy in self.junctions:          # a tee needs 2+ lines touching it
            touching = sum(1 for w_ in self.wires
                           if any(_dist_seg((jx, jy), a_, b_) <= 1.5
                                  for a_, b_ in zip(w_["pts"], w_["pts"][1:])))
            if touching < 2:
                issues.append(f"junction at ({jx:.0f}, {jy:.0f}) has {touching} line(s) on it")
        crossings = self.crossings()
        bendy = [(w_["id"], len(w_["pts"]) - 2, w_["pts"][0], w_["pts"][-1])
                 for w_ in self.wires if w_.get("routed") and len(w_["pts"]) - 2 >= 3]
        if verbose:
            print(f"QA check: {len(issues)} issue(s), {len(crossings)} line crossing(s), "
                  f"{len(bendy)} line(s) with 3+ bends")
            for line in issues[:40]:
                print("  -", line)
            for (i, j, x, y) in crossings[:20]:
                print(f"  ~ lines {i} and {j} cross at ({x:.0f}, {y:.0f}): fewer crossings "
                      f"read better; try mirror=True / facing on a nearby symbol or move it")
            for i, n, a_, b_ in bendy:
                print(f"  ~ line {i} ({a_[0]:.0f},{a_[1]:.0f}) -> ({b_[0]:.0f},{b_[1]:.0f}) has "
                      f"{n} bends: place the symbol so its nozzle faces the other end "
                      f"(e.g. a pump below the line it feeds, a drum outlet beyond the "
                      f"next inlet); some, like a reactor top fed from below, are unavoidable")
        return issues

    def crossings(self):
        """Pairs of lines that cross (not at a shared end or junction):
        [(line_i, line_j, x, y)]. Not errors, but each one costs readability."""
        segs = []
        for w_ in self.wires:
            for a_, b_ in zip(w_["pts"], w_["pts"][1:]):
                segs.append((w_["id"], a_, b_))
        out = []
        for k, (i, a1, b1) in enumerate(segs):
            h1 = abs(a1[1] - b1[1]) < 0.5
            for j, a2, b2 in segs[k + 1:]:
                if i == j:
                    continue
                h2 = abs(a2[1] - b2[1]) < 0.5
                if h1 == h2:
                    continue
                hs, vs = ((a1, b1), (a2, b2)) if h1 else ((a2, b2), (a1, b1))
                y, x = hs[0][1], vs[0][0]
                if (min(hs[0][0], hs[1][0]) + 1 < x < max(hs[0][0], hs[1][0]) - 1 and
                        min(vs[0][1], vs[1][1]) + 1 < y < max(vs[0][1], vs[1][1]) - 1):
                    out.append((min(i, j), max(i, j), x, y))
        return out

    # ================================================================ output
    def save(self, path, formats=(), paper="A3", dpi=None, qa=True):
        """Write the SVG (the editable master). formats=('png', 'pdf') also
        exports a PNG image and a vector PDF on `paper` next to it.
        qa=True runs check() and prints any defects before writing."""
        if qa:
            self.check()
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(self.o + ["</svg>"]))
        if formats:
            export(path, formats, paper=paper, dpi=dpi)
        return path


# ---- geometry helpers for route() and check() --------------------------------
def _simplify(pts):
    """Drop repeated points and middle points of straight runs."""
    out = []
    for p in pts:
        p = (round(p[0], 2), round(p[1], 2))
        if out and abs(p[0] - out[-1][0]) < 0.01 and abs(p[1] - out[-1][1]) < 0.01:
            continue
        if len(out) >= 2:
            (ax, ay), (bx, by) = out[-2], out[-1]
            if (abs(ax - bx) < 0.01 and abs(bx - p[0]) < 0.01) or \
               (abs(ay - by) < 0.01 and abs(by - p[1]) < 0.01):
                out[-1] = p
                continue
        out.append(p)
    return out


def _overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _shrink(b, k):
    return (b[0] + k, b[1] + k, b[2] - k, b[3] - k)


def _seg_rect(a, b, r):
    """True when the axis-parallel segment a-b enters the open rectangle r."""
    if r[0] >= r[2] or r[1] >= r[3]:
        return False
    if abs(a[1] - b[1]) < 0.5:                       # horizontal
        u, v = sorted((a[0], b[0]))
        return r[1] < a[1] < r[3] and u < r[2] and v > r[0]
    if abs(a[0] - b[0]) < 0.5:                       # vertical
        u, v = sorted((a[1], b[1]))
        return r[0] < a[0] < r[2] and u < r[3] and v > r[1]
    n = 20                                           # oblique: sample it
    return any(r[0] < a[0] + (b[0] - a[0]) * i / n < r[2] and
               r[1] < a[1] + (b[1] - a[1]) * i / n < r[3] for i in range(n + 1))


def _dist_seg(p, a, b):
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    L2 = (bx - ax) ** 2 + (by - ay) ** 2
    if L2 == 0:
        return ((p[0] - ax) ** 2 + (p[1] - ay) ** 2) ** 0.5
    f = max(0.0, min(1.0, ((p[0] - ax) * (bx - ax) + (p[1] - ay) * (by - ay)) / L2))
    return ((p[0] - ax - f * (bx - ax)) ** 2 + (p[1] - ay - f * (by - ay)) ** 2) ** 0.5


# ---- every symbol and sheet block registers its footprint automatically -------
def _xywh(a, r):
    return (a["x"], a["y"], a["x"] + a["w"], a["y"] + a["h"])


def _cwh(a, r, extra=0):
    return (a["cx"] - a["w"] / 2, a["cy"] - a["h"] / 2, a["cx"] + a["w"] / 2,
            a["cy"] + a["h"] / 2 + extra)


def _circ(a, r):
    return (a["cx"] - a["r"], a["cy"] - a["r"], a["cx"] + a["r"], a["cy"] + a["r"])


_FOOTPRINT = {
    "column": _xywh, "vessel_v": _xywh, "drum_h": _xywh, "tank": _xywh,
    "shell_tube": _xywh, "fired_heater": _xywh, "scrubber": _xywh, "kettle": _xywh,
    "hopper": _xywh, "static_mixer": _xywh, "dryer": _xywh, "ejector": _xywh,
    "cyclone": _xywh, "filter": _xywh,
    "reactor": lambda a, r: (a["x"], a["y"] - (44 if a["agitated"] else 0),
                             a["x"] + a["w"], a["y"] + a["h"]),
    "air_cooler": lambda a, r: (a["x"], a["y"], a["x"] + a["w"], a["y"] + a["h"] + 18),
    "hx": _circ, "heater": _circ,
    "plate_hx": _cwh, "crusher": _cwh, "turbine": _cwh,
    "centrifuge": lambda a, r: _cwh(a, r, 8),
    "pump": lambda a, r: (a["cx"] - a["r"],
                          a["cy"] - a["r"] - (9 if a["style"] == "classic" else 0),
                          a["cx"] + a["r"],
                          a["cy"] + a["r"] * (1.35 if a["style"] == "classic" else 1)),
    "compressor": lambda a, r: _cwh(a, r, 42 if a["driver"] else 0),
    "fan": lambda a, r: (a["cx"] - a["r"], a["cy"] - a["r"], a["cx"] + a["r"],
                         a["cy"] + a["r"] + (42 if a["driver"] else 0)),
    "place_symbol": lambda a, r: (a["x"], a["y"], a["x"] + a["size"], a["y"] + a["size"]),
    "connector": lambda a, r: (min(r["tail"][0], r["tip"][0]) - (a["h"] / 2 if r["tail"][0] == r["tip"][0] else 0),
                               min(r["tail"][1], r["tip"][1]) - (a["h"] / 2 if r["tail"][1] == r["tip"][1] else 0),
                               max(r["tail"][0], r["tip"][0]) + (a["h"] / 2 if r["tail"][0] == r["tip"][0] else 0),
                               max(r["tail"][1], r["tip"][1]) + (a["h"] / 2 if r["tail"][1] == r["tip"][1] else 0)),
    "stack": lambda a, r: (a["x"] - a["w"] / 2 - 3, a["top"], a["x"] + a["w"] / 2 + 3, a["bottom"]),
}
_MOUNTED = {"stack"}     # drawn on top of another symbol on purpose

# Sides along which a nozzle may slide (by at most MAX_SLIDE) so that a line
# runs straight instead of making a small Z: the flat part of the outline
# only, never a head, a circle or a fixed nozzle (pumps, compressors, hx,
# kettle, column top/bottom). Returns the allowed (lo, hi) along the side.
_SLIDE = {
    "drum_h": {"up": lambda b: (b[0] + (b[3] - b[1]) / 4 + 8, b[2] - (b[3] - b[1]) / 4 - 8),
               "down": lambda b: (b[0] + (b[3] - b[1]) / 4 + 8, b[2] - (b[3] - b[1]) / 4 - 8)},
    "shell_tube": {"up": lambda b: (b[0] + 0.55 * (b[3] - b[1]) + 6, b[2] - 0.55 * (b[3] - b[1]) - 6),
                   "down": lambda b: (b[0] + 0.55 * (b[3] - b[1]) + 6, b[2] - 0.55 * (b[3] - b[1]) - 6)},
    "column": {"left": lambda b: (b[1] + (b[2] - b[0]) / 4 + 14, b[3] - (b[2] - b[0]) / 4 - 14),
               "right": lambda b: (b[1] + (b[2] - b[0]) / 4 + 14, b[3] - (b[2] - b[0]) / 4 - 14)},
    "fired_heater": {"left": lambda b: (b[1] + 0.35 * (b[3] - b[1]) + 6, b[3] - 8),
                     "right": lambda b: (b[1] + 0.35 * (b[3] - b[1]) + 6, b[3] - 8)},
}
_SLIDE["vessel_v"] = _SLIDE["column"]
_SLIDE["tank"] = _SLIDE["column"]
_SLIDE["scrubber"] = _SLIDE["column"]

_SHEET_BLOCKS = {
    "stream_table": lambda s, a, r: (a["x0"], a["y"], a["x1"] or s.w - 40, r),
    "title_block": lambda s, a, r: (s.w - 40 - a["w"], r, s.w - 40, s.h - 40),
    "legend": lambda s, a, r: (a["x"], a["y"] - 10, r, a["y"] + 10),
    "notes": lambda s, a, r: (a["x"], a["y"] - 12,
                              a["x"] + max([text_width(a["heading"], 10, True)] +
                                           [text_width(t, a["size"]) for t in a["lines"]]),
                              a["y"] + 15 + 13.5 * len(a["lines"])),
    "sheet_title": lambda s, a, r: (a["x"], a["y"] - 20,
                                    a["x"] + text_width(a["title"], 20, True),
                                    a["y"] + (25 if a["subtitle"] else 6)),
    "header": lambda s, a, r: (a["x0"], a["y"], a["x1"] or s.w - 40, a["y"] + 56),
}


def _register_footprints():
    import functools
    import inspect

    def wrap(name, rule, kind):
        fn = getattr(PFD, name)
        sig = inspect.signature(fn)

        @functools.wraps(fn)
        def w(self, *args, mirror=False, **kw):
            bound = sig.bind(self, *args, **kw)
            bound.apply_defaults()
            start = len(self.o)
            self._depth += 1
            try:
                res = fn(self, *args, **kw)
            finally:
                self._depth -= 1
            if self._depth == 0:
                a = {k: v for k, v in bound.arguments.items() if k != "self"}
                box = tuple(float(v) for v in
                            (rule(a, res) if kind == "eq" else rule(self, a, res)))
                if mirror and kind == "eq":
                    res = self._mirror(start, box[0] + box[2], res)
                label = name if kind == "furn" else f"{name} at ({box[0]:.0f}, {box[1]:.0f})"
                self.obstacles.append({"box": box, "name": label, "kind": kind,
                                       "sym": name, "mounted": name in _MOUNTED})
                if isinstance(res, dict):
                    res["box"] = box             # for tag_auto()
            return res
        w.__doc__ = (fn.__doc__ or "") + ("\n        mirror=True draws it left-right "
                                            "mirrored (nozzles follow)." if kind == "eq" else "")
        setattr(PFD, name, w)

    for name, rule in _FOOTPRINT.items():
        wrap(name, rule, "eq")
    for name, rule in _SHEET_BLOCKS.items():
        wrap(name, rule, "furn")


_register_footprints()


PAPER_MM = {"A4": (297, 210), "A3": (420, 297), "A2": (594, 420), "A1": (841, 594),
            "A0": (1189, 841), "letter": (279.4, 215.9), "tabloid": (431.8, 279.4)}


def _svg_size(svg_path):
    import re
    with open(svg_path, encoding="utf-8") as f:
        head = f.read(600)
    w = float(re.search(r'width="([0-9.]+)"', head).group(1))
    h = float(re.search(r'height="([0-9.]+)"', head).group(1))
    return w, h


def render(svg_path, png_path, width=None):
    """PNG preview. Default width = 3x the canvas (crisp when zoomed)."""
    return export_png(svg_path, png_path, scale=3 if width is None else None, width=width)


def export_png(svg_path, png_path=None, scale=2, width=None, dpi=None, paper="A3"):
    """Export a PNG image.
    scale  : multiple of the canvas width (default 2x: sharp on screen and in
             posts; 3x quadruples render time for little visible gain)
    width  : exact pixel width (overrides scale)
    dpi    : pixel width for printing the sheet on `paper` at this dpi
             (e.g. dpi=300 on A3 -> 4961 px wide)."""
    import shutil
    import subprocess
    png_path = png_path or svg_path.rsplit(".", 1)[0] + ".png"
    w, h = _svg_size(svg_path)
    if dpi:
        pw, ph = PAPER_MM[paper]
        if h > w:
            pw, ph = ph, pw
        width = int(round(pw / 25.4 * dpi))
    if width is None:
        width = int(round(w * (scale or 2)))
    if shutil.which("rsvg-convert"):                 # fastest, full fidelity
        subprocess.run(["rsvg-convert", "-w", str(width), "-o", png_path, svg_path],
                       check=True)
        return png_path
    try:
        import cairosvg
        cairosvg.svg2png(url=svg_path, write_to=png_path, output_width=width)
        return png_path
    except Exception:                                # not installed / no native cairo
        pass
    try:                                             # pure Python: svglib -> PDF -> PyMuPDF
        import pymupdf
        from svglib.svglib import svg2rlg
        from reportlab.graphics import renderPDF
        tmp = png_path + ".tmp.pdf"
        renderPDF.drawToFile(svg2rlg(svg_path), tmp)
        doc = pymupdf.open(tmp)
        doc[0].get_pixmap(dpi=72 * width / w).save(png_path)
        doc.close()
        os.remove(tmp)
        print("PNG rendered with svglib: arrowheads are not drawn in this preview")
        return png_path
    except Exception:
        print("PNG skipped: install rsvg-convert (librsvg2-bin) or `pip install "
              "cairosvg` (or svglib + pymupdf). The SVG is complete.")
        return None


def export_pdf(svg_path, pdf_path=None, paper="A3"):
    """Export a vector PDF, fitted and centred on a landscape paper sheet
    (A4, A3, A2, A1, A0, letter, tabloid) or paper=None for the native size.
    Text stays text and lines stay vectors, so the PDF prints sharp at any size.
    Uses rsvg-convert; falls back to cairosvg, then svglib + reportlab
    (the svglib fallback drops arrowheads)."""
    import shutil
    import subprocess
    pdf_path = pdf_path or svg_path.rsplit(".", 1)[0] + ".pdf"
    w, h = _svg_size(svg_path)
    if shutil.which("rsvg-convert"):
        cmd = ["rsvg-convert", "-f", "pdf", "-o", pdf_path]
        if paper:
            pw, ph = PAPER_MM[paper]
            if h > w:
                pw, ph = ph, pw
            m = 8.0                                     # margin, mm
            k = min((pw - 2 * m) / w, (ph - 2 * m) / h)  # mm per px
            iw, ih = w * k, h * k
            cmd += ["--page-width", f"{pw}mm", "--page-height", f"{ph}mm",
                    "-w", f"{iw:.2f}mm", "-h", f"{ih:.2f}mm",
                    "--left", f"{(pw-iw)/2:.2f}mm", "--top", f"{(ph-ih)/2:.2f}mm"]
        subprocess.run(cmd + [svg_path], check=True)
        return pdf_path
    try:
        import cairosvg
        cairosvg.svg2pdf(url=svg_path, write_to=pdf_path)
        return pdf_path
    except Exception:                                # not installed / no native cairo
        pass
    try:
        from svglib.svglib import svg2rlg
        from reportlab.graphics import renderPDF
        renderPDF.drawToFile(svg2rlg(svg_path), pdf_path)
        print("PDF rendered with svglib: arrowheads are not drawn")
        return pdf_path
    except Exception:
        print("PDF skipped: install rsvg-convert (librsvg2-bin), cairosvg or svglib. "
              "The SVG is complete.")
        return None


def export(svg_path, formats=("png", "pdf"), paper="A3", scale=2, dpi=None):
    """Export a saved sheet to several formats. Returns {format: path}.
    formats: any of 'png', 'pdf'. The SVG itself stays the editable master.
    PNG and PDF are rendered in parallel (each is an external process)."""
    from concurrent.futures import ThreadPoolExecutor
    jobs = {}
    with ThreadPoolExecutor(max_workers=2) as pool:
        if "png" in formats:
            jobs["png"] = pool.submit(export_png, svg_path, scale=scale, dpi=dpi,
                                      paper=paper or "A3")
        if "pdf" in formats:
            jobs["pdf"] = pool.submit(export_pdf, svg_path, paper=paper)
    return {k: f.result() for k, f in jobs.items()}


if __name__ == "__main__":
    # CLI:  python3 pfd_lib.py sheet.svg [--png] [--pdf] [--paper A3] [--dpi 300]
    import argparse
    ap = argparse.ArgumentParser(description="Export a PFD SVG to PNG and/or PDF")
    ap.add_argument("svg", nargs="+")
    ap.add_argument("--png", action="store_true")
    ap.add_argument("--pdf", action="store_true")
    ap.add_argument("--paper", default="A3", help="A4..A0, letter, tabloid, or 'native'")
    ap.add_argument("--dpi", type=int, default=None)
    ap.add_argument("--scale", type=float, default=2)
    a = ap.parse_args()
    fm = [f for f in ("png", "pdf") if getattr(a, f)] or ["png", "pdf"]
    for sv in a.svg:
        print(export(sv, fm, paper=None if a.paper == "native" else a.paper,
                     scale=a.scale, dpi=a.dpi))
