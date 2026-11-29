# PFD Style Guide (pfd_lib.py)

How a professional Process Flow Diagram is laid out. These rules follow the
conventions in Turton et al., *Analysis, Synthesis and Design of Chemical
Processes*, ISO 10628 equipment shapes, and the PFDs EPC contractors issue at
FEED stage. Use `scripts/pfd_lib.py` for every PFD. Use `scripts/pid_lib.py` only
when the user asks for instrumentation and control-loop detail (a P&ID-style sheet).

## 1. PFD vs P&ID: choose the right sheet

| User asks for | Library | Shows |
|---|---|---|
| PFD, process flow, block-to-equipment flow, heat & mass balance sheet | `pfd_lib` | Major equipment, all process streams, utilities as stubs, stream numbers, stream table, duties |
| P&ID, control loops, cascade, instrumentation | `pid_lib` | Instruments, signal lines, control valves, failure positions |

A PFD does **not** show instrument balloons, isolation valves, drains, line
sizes or spares. Show at most the few control valves that define the process
(e.g. a pressure letdown). If the user asks for "a PFD with the main control
loops", draw it with `pfd_lib` and add only those loops.

## 2. Sheet anatomy (default canvas 1600 × 1080)

| Zone | y range | Contents |
|---|---|---|
| Sheet title | 40–96 | `d.sheet_title(title, subtitle)` top-left |
| Process area | 110–750 | Equipment and streams |
| Stream table | 770–900 | `d.stream_table(...)` |
| Footer | 905–1040 | Notes / design basis (left), legend (bottom-left), title block + NOT FOR CONSTRUCTION (right) |

Widen the canvas instead of shrinking type when a process has more than ~12
major items or ~18 streams. For very large processes split into sheets
(PFD-100-001, -002) with off-sheet connectors labelled with the sheet number.

## 3. Flow and arrangement

- Main flow runs **left → right**. Feeds enter on the left edge, products leave on the right edge, vents and stacks leave at the top.
- Arrange equipment at its **physical elevation**: columns stand on the same grade line; pumps sit at grade below the vessel they draw from; overhead condensers and reflux drums sit above and to the right of the column they serve; reboilers sit beside the column bottom.
- Recycle streams run back along a dedicated low or high band, never through the middle of the equipment row.
- Give each horizontal run its own elevation band and each vertical run its own corridor (see `layout-rules.md` §2). A PFD with zero crossings is achievable for almost every unit; re-plan before using `line_jump`.

## 4. Equipment symbols

Full list with legend names: `symbol-catalogue.md`.

| Equipment | Method | Tag prefix |
|---|---|---|
| Distillation / absorption column | `column(kind="trays"/"packed")` | T- (or C-) |
| Vertical drum, separator, KO pot | `vessel_v(level=)` | V- |
| Horizontal drum (reflux, flash) | `drum_h(level=)` | V- |
| Reactor, fixed bed / CSTR | `reactor(kind="packed"/"cstr", agitated=)` | R- |
| Storage tank | `tank(level=)` | TK- |
| Packed gas scrubber (demister, sprays, bed, sump) | `scrubber(level=)` | T- / S- |
| Heater, cooler, condenser, reboiler | `hx()` (circle with zig-zag) | E- |
| Shell-and-tube (process/process) | `shell_tube()` | E- |
| Air cooler | `air_cooler()` | E- (or AC-) |
| Fired heater / furnace | `fired_heater()` | H- |
| Centrifugal pump (circle, discharge nozzle, base); `style='iso'` for the ISO chevron | `pump(facing=)` | P- |
| Compressor (trapezoid narrowing to the outlet) | `compressor(flow=, driver=)` | K- (or C-) |
| Fan / blower, ISO 10628-2 Group 17 (compressor chords + three-blade impeller) | `fan(flow=, driver=)` | K- / B- |
| Expander / turbine (trapezoid widening to the outlet) | `turbine(flow=)` | X- / ST- |
| Cyclone | `cyclone()` | CY- |
| Filter, membrane, centrifuge | `filter()` | F- / M- |

Use `hx()` when one side is a utility (cw, steam, refrigerant): process goes
through two opposite sides, utility through the other two, utility drawn as a
short labelled stub. Use `shell_tube()` when both sides are process streams
(feed/effluent, lean/rich): it makes the heat-integration visible. Put the
shell-side nozzles at opposite ends for counter-current flow.

Every symbol method returns its connection points. Route streams from those,
never from re-typed coordinates.

## 4b. Line widths and colour: what the standards say

**Line width is the standard; colour is not.** ISO 10628-1:2014 §5.3.1
requires three line widths in a 4 : 2 : 1 ratio (from ISO 128). The 1600-px
canvas is scaled at 2.13 px/mm, so lines are medium weight.

**One rule, applied the same way on every sheet** (keeps widths uniform):

| ISO width | Constant | px | Used for |
|---|---|---|---|
| 1.0 mm | `W_MAIN` | 2.0 | **Every process stream**: gas, liquid, recycle, reflux, reboiler loop, bleed (`stream()` default) |
| 0.5 mm+ | `W_MED` | 1.45 | Utilities (cw, steam, condensate), **chemical dosing**, make-up water (`stream(main=False)` / `utility()`) |
| 0.25 mm | `W_THIN` | 0.7 | Valves, instruments, signal and reference lines |

Never mix widths inside the process category: a reflux or recycle line is as
thick as the feed.

**Chemical dosing colours (every palette).** Acid and alkali dosing lines use
their DIN 2403 colours so additions stand out: `ACID` (orange, RAL 2010) and
`ALKALI` (violet, RAL 4008), thin width, flagged like any stream.

**Cooling water.** Cooling water is blue (`CW`, thin), drawn as supply and
return lines to the battery limit with one-line capital labels
(COOLING WATER SUPPLY / RETURN). Do not draw the cooling tower on a process PFD.

Other ISO 10628-1 rules the sheet follows: main flow left to right and top to
bottom; equipment drawn at its relative elevation; at a crossing of equal-width
lines the vertical line is broken, at unequal widths the thinner line is
broken; arrows at equipment inlets and at incoming/outgoing flows.

**Colour.** None of ISO 10628-1/-2, ANSI/ISA-5.1, Toghraei (*P&ID
Development*, 2019, §4.2.4), Moran or Kleiber prescribes stream colours.
Toghraei notes colour P&IDs are a recent practice, used mainly for pipes and
signals, to make diagrams quicker to read. Therefore:

1. Meaning must survive a black-and-white print. Line width and line type
   (solid / dashed) carry the information; colour only reinforces it.
2. Keep red and blue meaningful in drawings that will be marked up: firms use
   them for revision mark-ups (Toghraei: blue = addition, red = deletion;
   Kleiber: red = additions, blue = deletions, green = comments). Never use
   red for a process line.
3. If the client has a colour convention (often the plant's pipe-marking
   standard, e.g. DIN 2403 in Germany/Benelux, ASME A13.1 in the US), use it.

### DIN 2403 palette (optional, colour by fluid group)

Use when the user or client asks for standard pipe colours, or the plant is in
Germany/Benelux and follows DIN 2403. `from pfd_lib import DIN2403, readable`
and pass `color=DIN2403[...]` per stream:

| Group | Key | Colour (RAL) |
|---|---|---|
| 1 Water, condensate, cooling water | `water` | Green 6032 |
| 2 Steam / water vapour | `steam` | Red 3001 |
| 3 Air | `air` | Grey 7004 |
| 4 / 5 Gases (combustible / non-combustible) | `gas_combustible`, `gas_noncombustible` | Yellow 1003 (+ red / black band) |
| 6 Acids | `acid` | Orange 2010 |
| 7 Alkalis (amines, caustic) | `alkali` | Violet 4008 |
| 8 / 9 Liquids (combustible / non-combustible) | `liquid_combustible`, `liquid_noncombustible` | Brown 8002 (+ red / black band) |
| 0 Oxygen | `oxygen` | Blue 5005 |

Use `readable(colour)` for text that takes a stream colour (yellow falls back
to ink). Put the group number in the legend and add the line "Line colours to
DIN 2403".

## 4c. Main control loops (only on request)

**Default is the minimal sheet without instruments.** When the user asks for
control loops or instrumentation, add the **main control loops** (Kleiber,
*Process Engineering*, §1.1: a PFD may include them). Draw them with `pfd_lib`'s ISA-5.1 primitives; full rules in
`isa-conventions.md`:

- `instrument(cx, cy, "LT", "201")` field transmitter (circle);
  `instrument(..., dcs=True)` controller in the DCS (circle in square).
- `lead()` thin solid connection from the line or vessel wall to the transmitter.
- `signal(path)` dashed, one arrow pointing INTO the receiver.
- `cvalve(cx, cy, "LV-201", "FC", actuator=...)` control valve with fail
  position; put the actuator on the side the signal arrives from. It returns
  the actuator tip, the end point of the controller's signal.
- Dosing pumps and fans with speed control: end the controller signal at the
  pump or fan body and name it with `line_label` ("FAN SPEED (VFD)").

Loops to show as a minimum: level of every vessel with a liquid inventory,
pH or analysis that sets a chemical dose, temperature that sets a utility
valve, pressure that sets a fan/compressor, flow of every bleed or product.
Keep every loop compact: transmitter, controller and valve close together.
Signal lines may cross process lines only when there is no other route, and
never cross other signal lines.

**Labels.** Minimal sheet: `end_label(name, sub="to ...")`. Sheet with
control loops: battery-limit labels in bold capitals on one line
("OFF-GAS FROM PROCESS", "SPENT CAUSTIC TO WWTP"). `line_label()` for short
grey capitals along a line ("SPRAY LIQUOR", "BLEED"); use `upper=False` for
formulas and units (NaOH, pH).

## 4d. Line signature (what makes our sheets recognisable)

Every stream drawn with `stream()` / `utility()` automatically gets:

- **Rounded elbows**: each bend is filleted with radius `PFD.ELBOW` (8 px).
  Route with plain `M ... L ...` orthogonal paths; the library rounds them.
- **Dart arrowheads**: a notched arrowhead sized to the line (12 px on process
  lines, 9 px on thin lines). The line is pulled back so it stops inside the
  notch and the tip lands exactly on the nozzle or battery limit.
- One width per category (§4b), flat colours, no shadows.

Do not draw streams with raw `d.add('<path ...>')`; they would lose the
signature. Signal lines stay straight-cornered and dashed (ISA).

## 5. Streams

- **Process**: `d.stream(path)`, dark navy, 2.2 px, arrowhead at the receiving end.
- **Product / vent gas**: `color=GAS` (green) when it helps the reader follow the product.
- **Utilities**: `d.utility(path, CW|STEAM)`, 1.5 px, a short stub (30–60 px) with a lowercase code: `cw`/`cwr`, `lps`/`mps`/`hps`, `cond`, `bfw`, `fg`, `rw`, `n2`. Utilities never travel across the sheet.
- Join streams with `d.junction()` (a dot). A tee without a dot reads as a crossing.
- Every stream leaving the sheet ends in an arrow with `d.end_label()`: bold destination plus a grey "to/from …" line. Place the label 30 px **above** a horizontal line so the second line clears the stroke.

## 6. Stream numbers and the stream table

- Every process stream carries a diamond flag (`d.flag(x, y, n)`), drawn **after** the line. Utilities are not numbered.
- Number in the direction of flow, starting at the main feed. Product and recycle streams continue the sequence.
- Place each flag on a straight segment at least 20 px from any bend, arrowhead or nozzle.
- The stream table has one column per flag, with the same numbers. Minimum rows: temperature, pressure, vapour fraction, total mass flow. Add the key component flows (the ones the process exists to move).
- **The table must close.** Check every mixer, splitter, column and drum: Σ in = Σ out for total flow and for each component row. Write the check in the script. A stream table that does not balance is the first thing a reviewer will find.
- When values are estimated rather than simulated, say so in note 2 on the sheet.

## 7. Equipment labels: on the equipment

Every item carries its own label **on or immediately beside the symbol**,
never only in a separate list: `d.tag(x, y, tag, name, duty)` writes the bold
tag, the NAME in small grey capitals, and one key figure in blue (MW for
exchangers and drivers, kW for pumps, tray or bed count for columns).

- Drums and large vessels: put the label **inside**, in the vapour space above the liquid level (make the drum tall enough: about 80 px).
- Columns: beside the shell, on the side with no nozzles at that height.
- Pumps, compressors, exchangers: below or beside, clear of the suction, discharge and utility stubs.
- After placing, zoom-check every label against lines passing nearby: a vertical stream through a label is the most common defect.

The sheet title sits top-left (`d.sheet_title`). The older top header strip
(`d.header`) is still available but is not the default; use it only if the user
asks for an equipment list across the top.

## 8. Colour and finish (house style, balanced intensity)

Balanced intensity (halfway between a quiet slate sheet and a vivid
presentation sheet): white background, light tints per equipment family
(vessels/columns blue, exchangers cyan, pumps and compressors cream, reactors
and fired heaters warm), 1.5 px dark-slate outlines, no shadows, fine lines with rounded
elbows and dart arrowheads (§4d). All process streams are slate; colour is
used only where it carries meaning:

| Colour | Hex | Used for |
|---|---|---|
| Blue | `#6f88c9` | All internal process streams |
| Leaf green | `#73b281` | Gas / vapour and product gas; duties and stream numbers in the table |
| Sky blue | `#0284c7` | Cooling water |
| Brick red | `#bf3c0e` | Steam / condensate |
| DIN orange / violet | `#d05d28` / `#924e7d` | Acid / alkali dosing lines |
| Red | `#b91c1c` | NOT FOR CONSTRUCTION only |

**Battery-limit emphasis** (constants in `pfd_lib`): main feeds and products
that enter or leave the sheet use `FEED_LIQ` (`#76849f`, deep steel blue) / `FEED_GAS`
(`#62a69a`, deep teal), a little stronger than the internal streams. Every other process
stream, recycles and reflux included, is uniform `PROC` / `GAS`. Steam and
cooling water use `W_MED` (1.45 px), visible but below the process lines.

Flags take the colour of the stream they sit on. Put the classes used on the
sheet in the legend.

Do not add more colours. If a new utility is needed (refrigerant, nitrogen,
fuel gas) use a dashed slate line with a lowercase code rather than a new hue.
The stream table is booktabs style: three horizontal rules, hairline row
separators, no vertical lines, no filled header.

## 8b. Title block (ISO 7200) and text rules

- `title_block()` carries the eight mandatory ISO 7200 fields: legal owner
  (logo cell), title, document type ("Process flow diagram"), created by,
  approved by, drawing number (identification number), date of issue and
  sheet; plus the revision index. A revision table (REV / DATE / DESCRIPTION /
  BY / CHK / APP) sits on top of it, the NOT FOR CONSTRUCTION stamp above.
- The document type "Process flow diagram" is written in the title block,
  not in the big sheet title; the drawing number carries the PFD prefix
  (PFD-100-001). The sheet title top-left names the unit only.
- Never use a long dash (em dash) anywhere on the sheet. Use a space, a comma,
  "and" or a vertical bar ( | ) between items.

## 9. PFD QA checklist (in addition to layout-rules.md §6)

- [ ] Left → right flow; feeds left, products right, vents top
- [ ] Physical elevations: pumps at grade, condenser/drum above, reboiler beside the sump
- [ ] Every process stream has a flag; flag numbers match the table columns 1..n with no gaps
- [ ] Mass balance closes around every unit (total and component rows)
- [ ] Every equipment item has tag, name and key duty on or beside its symbol
- [ ] Every main loop drawn: transmitter -> controller -> final element, arrows into receivers, valve tag with fail position
- [ ] No signal crossing another signal; no label under a line or valve
- [ ] Utilities are short labelled stubs, not routed lines
- [ ] No sub-label (from/to line) sitting on its own stream
- [ ] Tags clear of motors, nozzles and lines (zoom-check at 4000 px)
- [ ] ISO 7200 title block complete (owner, title, document type, created, approved, drawing no., date, sheet), revision table, NOT FOR CONSTRUCTION
- [ ] No long dashes in any text
- [ ] Notes state the design basis and what the PFD omits
