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
        self.o = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}" font-family="{FONT}">', '<defs>']
        for name, col in (("aProc", PROC), ("aSteam", STEAM), ("aCw", CW),
                          ("aGas", GAS), ("aSub", SUB)):
            self.o.append(
                f'<marker id="{name}" viewBox="0 0 10 10" refX="9" refY="5" '
                f'markerUnits="userSpaceOnUse" markerWidth="12" markerHeight="12" '
                f'orient="auto-start-reverse">'
                f'<path d="M 0,0 L 10,5 L 0,10 z" fill="{col}"/></marker>')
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
            '<pattern id="packing" width="9" height="9" patternUnits="userSpaceOnUse">'
            f'<path d="M 0,0 L 9,9 M 9,0 L 0,9" stroke="{EQ}" stroke-width="0.6" '
            'stroke-opacity="0.45"/></pattern>')
        self.o.append(
            '<pattern id="catalyst" width="8" height="8" patternUnits="userSpaceOnUse">'
            f'<circle cx="4" cy="4" r="1.6" fill="{EQ}" fill-opacity="0.3"/></pattern>')
        self.o.append('<filter id="shadow" x="-10%" y="-10%" width="130%" height="130%">'
                      '<feDropShadow dx="1.5" dy="2" stdDeviation="1.6" '
                      'flood-color="#1b2a41" flood-opacity="0.18"/></filter>')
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
    _mk = {PROC: "aProc", STEAM: "aSteam", CW: "aCw", GAS: "aGas", SUB: "aSub"}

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

    def utility(self, d, color=CW, arrow=True):
        self.stream(d, color=color, arrow=arrow, main=False)

    def junction(self, x, y, color=PROC):
        self.add(f'<circle cx="{x}" cy="{y}" r="3" fill="{color}"/>')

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
        self.txt(x, y + 3.3, n, size=9.5, weight="bold", anchor="middle",
                 fill=readable(color))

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
        return {"left": x, "right": x + w, "stack": (cx, y)}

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
        Returns: 'left' (tube side in/out), 'vapour' (top), 'liquid_in'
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
        return {"left": (x, cy), "vapour": (x + w * 0.62, cy - rb),
                "liquid_in": (x + w * 0.55, cy + rb), "overflow": (x + w * 0.85, cy + rb)}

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
        """entries: (label, color, kind) kind = 'line' | 'flag'."""
        cx = x
        for label, color, kind in entries:
            if kind == "flag":
                self.add(f'<path d="M {cx+14},{y-9} L {cx+23},{y} L {cx+14},{y+9} '
                         f'L {cx+5},{y} Z" fill="#fff" stroke="{PROC}" stroke-width="1.1"/>')
                self.txt(cx + 14, y + 3.3, "n", size=9, weight="bold", anchor="middle")
            else:
                wd = W_MAIN if kind == "line" else W_MED
                self.add(f'<line x1="{cx}" y1="{y}" x2="{cx+24}" y2="{y}" stroke="{color}" '
                         f'stroke-width="{wd}" marker-end="url(#{self.marker(color, 12 if wd >= W_MAIN else 9)})"/>')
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

    # ================================================================ output
    def save(self, path, formats=(), paper="A3", dpi=None):
        """Write the SVG (the editable master). formats=('png', 'pdf') also
        exports a PNG image and a vector PDF on `paper` next to it."""
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(self.o + ["</svg>"]))
        if formats:
            export(path, formats, paper=paper, dpi=dpi)
        return path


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


def export_png(svg_path, png_path=None, scale=3, width=None, dpi=None, paper="A3"):
    """Export a PNG image.
    scale  : multiple of the canvas width (default 3x)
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
        width = int(round(w * (scale or 3)))
    if shutil.which("rsvg-convert"):
        subprocess.run(["rsvg-convert", "-w", str(width), "-o", png_path, svg_path],
                       check=True)
        return png_path
    try:
        import cairosvg
        cairosvg.svg2png(url=svg_path, write_to=png_path, output_width=width)
        return png_path
    except ImportError:
        raise RuntimeError("PNG export needs rsvg-convert (librsvg) or cairosvg")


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
    except ImportError:
        pass
    from svglib.svglib import svg2rlg
    from reportlab.graphics import renderPDF
    renderPDF.drawToFile(svg2rlg(svg_path), pdf_path)
    return pdf_path


def export(svg_path, formats=("png", "pdf"), paper="A3", scale=3, dpi=None):
    """Export a saved sheet to several formats. Returns {format: path}.
    formats: any of 'png', 'pdf'. The SVG itself stays the editable master."""
    out = {}
    if "png" in formats:
        out["png"] = export_png(svg_path, scale=scale, dpi=dpi, paper=paper or "A3")
    if "pdf" in formats:
        out["pdf"] = export_pdf(svg_path, paper=paper)
    return out


if __name__ == "__main__":
    # CLI:  python3 pfd_lib.py sheet.svg [--png] [--pdf] [--paper A3] [--dpi 300]
    import argparse
    ap = argparse.ArgumentParser(description="Export a PFD SVG to PNG and/or PDF")
    ap.add_argument("svg", nargs="+")
    ap.add_argument("--png", action="store_true")
    ap.add_argument("--pdf", action="store_true")
    ap.add_argument("--paper", default="A3", help="A4..A0, letter, tabloid, or 'native'")
    ap.add_argument("--dpi", type=int, default=None)
    ap.add_argument("--scale", type=float, default=3)
    a = ap.parse_args()
    fm = [f for f in ("png", "pdf") if getattr(a, f)] or ["png", "pdf"]
    for sv in a.svg:
        print(export(sv, fm, paper=None if a.paper == "native" else a.paper,
                     scale=a.scale, dpi=a.dpi))
