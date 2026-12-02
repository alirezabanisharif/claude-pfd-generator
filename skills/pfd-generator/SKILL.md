---
name: pfd-generator
description: Generate a professional process flow diagram (PFD) or conceptual P&ID as an editable SVG, along with the Python script that produced it. PFDs follow textbook/EPC conventions - equipment labelled with tag, name and duty, numbered stream flags, mass-balanced stream table, title block. Use when the user describes a process and asks to draw, diagram, sketch, or visualize it; when they mention a PFD, P&ID, flowsheet, stream table, control loop drawing, or cascade control; or when they ask to edit an existing PFD/P&ID SVG. Not a substitute for an issued-for-design P&ID - does not size equipment or relief devices and does not perform hazard analysis.
---

# PFD Generator

Produce a conceptual PFD as a hand-authored SVG that a process engineer would accept: correct process flow, correct ISA instrumentation, closed control loops, and a layout with zero collisions and zero crossed process lines.

The output is judged by an engineer who will spot a backwards arrowhead, a steam coil above the liquid level, or a label sitting under a balloon. Accuracy and legibility rank above speed.

### Non-negotiable output rules

1. **No hidden text.** Every label must be fully readable. Nothing may sit under a line, balloon, valve, vessel, or another label.
2. **No crossing process lines.** Solve crossings by re-planning elevations, not by drawing over. If one is truly unavoidable, draw a proper line jump (semicircular hop).
3. **Control loops must be complete and directional.** Every loop is measurement → controller → final element, with an arrowhead on each leg. A signal line without an arrowhead is a defect.
4. **Text is real `<text>`, never glyph paths or outlines.** The user must be able to edit labels in a text editor. Never emit a matplotlib/Illustrator-style SVG where letters are `<use>` or `<path>` references.
5. **Minimum font size 8.5.** Tag text 10–11.5, line labels 11–13, title 20–22. Nothing smaller than 8.5 survives a slide deck.
6. **Elevations must be physically true.** See Rule of elevation below.

### Workflow

#### 1. Read the description and fill the gaps

A process description almost always underspecifies the drawing. Before drawing, resolve:

- What is the controlled variable, and what is the final control element?
- Are any loops cascaded? Which is master, which is slave?
- Where does each stream enter and leave the vessel (top, bottom, side; above or below liquid level)?
- What is the heating/cooling medium and its return path?
- Any redundant or voting instruments?

Ask at most 2–3 questions, and only for things that change the drawing. For anything minor, make a defensible engineering assumption and state it in the response afterward. Do not stall the drawing over detail that can be noted as an assumption.

#### 2. Place the symbols (not the lines)

Lay the equipment out left to right in process order on a coarse grid: at least 80 px between neighbouring symbols, about 120 px where several lines must pass between them. Do **not** plan line coordinates: `route()` finds every path (step 3). Only the symbol positions are yours to choose.

- Canvas: about 1450 x 1360 for one column, 1900-2350 x 1320-1400 for a full unit. Keep the bottom ~400 px for the stream table, notes, legend and title block.
- Feeds enter on the left edge, products leave on the right edge (put their end points within 90 px of the edge: the router then arrives horizontally and keeps the end label clear).

**Rule of elevation.** Lay out by physics first, then aesthetics:
- Gravity drains and bottoms products leave the bottom head.
- A submerged coil or sparger enters *below* normal liquid level.
- A free-fall or splash-fill inlet enters *above* level, usually through a top nozzle.
- Vents, relief, and vapor lines leave the top.
- Reflux drums sit above the reflux pump; reboilers sit beside or below the column bottom.

#### 2b. Choose the sheet type

- **PFD** (default when the user says PFD, flowsheet, process flow, or gives a whole process): use `scripts/pfd_lib.py` and follow `references/pfd-style.md`. The sheet carries a title top-left, colour-filled equipment each labelled on the symbol with tag, name and duty, numbered stream diamonds, a stream table that closes its mass balance, notes, legend and a title block. Start from `examples/build_ethanol_column_pfd.py` as the template (automatic routing); `examples/build_hda_pfd.py` shows a computed stream table for a full unit.
- **Colours:** house style: steel-blue process lines, green-teal gas, slightly stronger blue/green only for battery-limit feeds and products (`FEED_LIQ`/`FEED_GAS`), all other process streams uniform, brick-red steam and sky-blue cooling water slightly thinner than process lines. If the user asks for standard pipe colours, use the DIN 2403 palette (`DIN2403` in `pfd_lib`, see `references/pfd-style.md` §4b). Line widths always follow ISO 10628-1 with one rule: every process stream thick (`W_MAIN`); utilities, chemical dosing and make-up water thin. Acid/alkali dosing lines always use DIN 2403 orange/violet; cooling water is blue (supply/return to the battery limit). Colour follows the fluid, never the duty it delivers: any other utility (fuel gas, nitrogen, instrument air, refrigerant) is a thin dashed slate line, `d.stream(path, color=SUB, main=False, dash="6,4")`, with a lowercase code (fg, n2, ia) and legend kind `"dashed"`; never steam red (it would read as steam) and never process green (it would read as a process stream).
- **Icon library:** `symbols/symbols.json` holds 117 icons (vessels, heat transfer, rotating, separation, solids, mixing, valves, piping) with named ports; place any of them with `d.place_symbol(name, x, y, size, tag=, label=, duty=)` and route streams from the returned ports. Read `symbols/symbols.json` to find the right name.
- **Symbols:** pick every equipment symbol from `references/symbol-catalogue.md` (categories as in the common P&ID/PFD legends, shapes per ISO 10628-2). Missing equipment is drawn with the conventional legend shape in the house style and added to the library.
- **Title block and text:** use `title_block()` (ISO 7200 fields + revision table); document type "Process flow diagram" goes in the title block; never use a long dash in any text on the sheet.
- **Line signature:** streams are drawn only through `stream()`/`utility()`, which add rounded elbows and notched dart arrowheads (see `references/pfd-style.md` §4d).
- **Default style is minimal:** equipment with tag/name/duty, process streams, stream flags, stream table, notes and title block, no instruments (see `examples/build_co2_capture_pfd.py` and `examples/build_hda_pfd.py`; the HDA script also shows how to compute the stream table from a basis and assert the balance). **Add main control loops only when the user asks** for control, instrumentation or loops; then use `instrument`, `signal`, `lead`, `cvalve` and `line_label` from `pfd_lib` (see `references/pfd-style.md` §4c).
- **Conceptual P&ID / control sketch** (user asks for control loops, instrumentation, cascade): use `scripts/pid_lib.py` with `references/isa-conventions.md`.

#### 3. Generate the SVG from a parametric script

Write a Python script that emits the SVG. Never hand-type raw SVG, and never hand-type line coordinates for a PFD. Start from `examples/build_ethanol_column_pfd.py` (shortest, fully automatic) and keep this order, because each step sees what the earlier ones drew:

1. **Symbols**: `column`, `vessel_v`, `drum_h`, `reactor`, `tank`, `hx`, `shell_tube`, `kettle`, `air_cooler`, `fired_heater`, `pump`, `compressor`, `fan`, `turbine`, `scrubber`, `cyclone`, `filter`, `place_symbol`... Each registers its footprint and returns its nozzles (plus `box`). Always connect to the returned nozzles, never to a bounding-box edge: e.g. `fired_heater()["inlet"/"outlet"]` sit on the straight walls (the hood slopes), `kettle()["channel"]` is the steam side.
   Fired items get a chimney with `d.stack(x, top, bottom)` (it stands on its heater; route flue gas out of its `top` with `leave()`).
   **Orientation decides most crossings.** Point every symbol's outlet toward where its line goes: `facing="left"` on a pump whose discharge goes left (a reflux pump right of its column), `flow="left"` on compressors, and `mirror=True` on any other symbol (kettle, fired heater, cyclone, ejector...). Mirroring moves the nozzles with the drawing.
2. **Battery-limit labels** go on the line they name: after routing a feed or product, `d.label_end(path, "Wet gas", sub="5 MMSCMD, 70 bar")` puts the label right at the line's open end (just above a horizontal end, beyond the tip of a vertical one). Leave enough straight line at the battery limit for the label plus the stream flag: move the first or last symbol inward rather than lifting the label away from its line. QA reports an end label that is not on its line end. Draw a label after any line that passes close to it (a steam line dropping into a mixing tee), so that line stays straight.
3. **Streams**: `path = d.route(nozzle_a, nozzle_b, color=...)`. For a line that simply leaves the sheet near its nozzle (drain, condensate, vent, purge) use `path = d.leave(nozzle, length, "Label", "sub-label")`: a straight run in the nozzle's own direction with the end label placed for you. The router draws an orthogonal line with few bends, 14 px clear of every symbol, off the text and not on top of earlier lines. It infers the exit/entry side from the nozzle; override with `start="up"`/`end="left"` if needed, or force a corridor with `via=[(x, y)]`. Use `main=False` for utilities. `stream()` with a hand-typed path still works for special cases.
4. **Flags**: `d.flag_on(path, n, color)` puts the stream number on the longest free straight run of that path.
5. **Tags**: `d.tag_auto(symbol, "E-101", "Condenser", "2.1 MW", prefer=("left", "above"))` places tag, name and duty in the first free spot around the symbol.
6. **Sheet blocks**: `stream_table`, `notes`, `legend`, `title_block`, then `d.save(path)`: it writes the SVG and, by default, the PNG, the PDF and the Visio file next to it.

Compute the stream table from a stated basis and `assert` the mass balance around every unit (see `examples/build_hda_pfd.py`).

For P&IDs, `scripts/pid_lib.py` provides `bubble`, `cvalve`, `pipe`, `sig`, `vessel`, `agitator`, `steam_trap`, `line_jump`, `legend`, `txt`. Read that file and `references/isa-conventions.md` before writing the script.

#### 4. Check in code, then look once

`d.save()` runs `d.check()` and prints every drafting defect it finds: a line through a symbol, the table or the title block; text on a line, on a symbol or on other text; a flag that is not on its line or sits on a label; sheet blocks overlapping or running off the sheet. **Fix every reported issue and re-run until it prints `QA check: 0 issue(s)`.** Keep the default text sizes: they are sized to stay readable when the sheet is fitted to A3 or a screen. All sheet text grows automatically with the canvas (`d.ts`, 1.0 up to 1500 x 1060 px, up to 1.4 on larger sheets; 0.9 times that for the table, notes and legend), so never pass smaller `size=` values to compensate. Define the note lines and legend entries first, then place the stream table with `tbl_end = d.stream_table(rows, y=d.table_y(len(rows), notes=NOTES, legend=LEGEND))`: it ends above the title block and leaves room for the notes and legend below it. Then `d.notes(40, tbl_end + 36 * d.ts, heading, NOTES)` and `d.legend(LEGEND, x=40, y=H - 50)`; both wrap to the space left of the title block. The table, notes and legend use a larger scale (`d.tsb`) than the process labels. If the table then meets the process area (QA reports a symbol, line, flag or text on the stream_table), make the canvas taller. It also lists every line with 3+ bends: almost always a symbol on the wrong side of the nozzle it connects to. Place symbols so each line needs at most one bend: equipment in one process train on one level (outlet height = next inlet height), a pump below the nozzle it feeds, a drum outlet beyond the inlet it drops into, a compressor inlet above the drum it draws from. The router itself snaps near-aligned nozzles straight (it slides a nozzle along the flat side of a drum, shell or vessel wall by up to 40 px). Draw a junction dot before routing lines to it. `d.stats()` gives bends and jogs per sheet. It also lists line crossings: not errors, but reduce them by turning a symbol (`facing`, `flow`, `mirror=True`) or moving it. A recycle loop often needs exactly one crossing; trying two or three positions in a loop shows quickly whether a crossing is avoidable. When a connection must reach the inside of a loop from outside it (e.g. flash gas to a burner), use a pair of continuation connectors instead of a crossing line: `d.connector(x, y, "A", direction="up")` where the line leaves and the same label where it arrives. Each run takes about a second and needs no image. Typical fixes: move a symbol 40-80 px, give `route()` a `start`/`end` side or a `via` point, enlarge the canvas so the table clears the title block.

Then render once and look once, for what code cannot judge: does each line leave and enter on the physically right side, does the sheet read left to right, is anything misleading. While iterating, `d.save(path, formats=())` writes the SVG only and runs QA in about a second. If `rsvg-convert` is on the PATH, the PNG renders with arrowheads and gradients; use `export_png(svg, scale=1, min_width=0)` for a quick preview; the delivered PNG is 2x the canvas and at least 4961 px wide (A3 at 300 dpi), so table numbers stay sharp when zoomed. PNG, PDF and VSDX are exported in parallel. With no `rsvg-convert` and no `cairosvg` (common in sandboxes without internet), the library draws the PDF itself with `reportlab` (vector, with arrowheads) and the PNG with Pillow. Do not build the PDF with another tool (browser print, wkhtmltopdf): the library's own PDF is vector and fitted to the paper.

If no renderer is available, deliver the SVG and the VSDX (pure Python, always works) with the `check()` result and say plainly which format could not be made and that the sheet was not visually inspected.

#### 5. Deliver

**Always deliver all four files, plus the script, unless the user asks for fewer.** A reply with only the SVG is incomplete:
- **SVG**: the editable master (real text, real vectors).
- **PDF**: vector, fitted to a landscape paper sheet, fonts embedded: `export_pdf(svg, paper="A3")` (A4 to A0, letter, tabloid).
- **PNG**: image for slides and posts: `export_png(svg, dpi=300, paper="A3")` for print quality, or the default 2x canvas width.
- **VSDX**: editable Microsoft Visio drawing on the same paper size, every line, outline and label its own shape: `export_vsdx(svg, paper="A3")`. Pure Python, needs no renderer. Gradients become flat colours; an embedded logo image is left out (say so if the user supplied one).

`d.save(path)` writes all four in one call and prints `Files: ...`; from a shell, `python3 scripts/pfd_lib.py sheet.svg --png --pdf --vsdx --paper A3 --dpi 300`. Check that line and present every file it lists. If it prints `MISSING:`, say which format is missing and quote the reason printed above it. The PDF always has a last-resort route (a 300 dpi image PDF via Pillow), so a missing PDF means an error worth reporting.

Save all four files and the script where the user can reach them and present every one of them (on claude.ai: copy them to `/mnt/user-data/outputs/` and present each file, not only the SVG): use the path they asked for, otherwise the current working directory — or `/mnt/user-data/outputs/` when that directory exists (claude.ai). Keep the generator script alongside it, and mention it exists — the user will want revisions.

In the response, state briefly:
- Engineering assumptions made
- Anything in the description that could not be drawn and why
- Any design concern noticed while drawing (e.g. free-fall entry will entrain air; a bottom outlet with no isolation valve). Flagging these is a large part of the value.

### Instrumentation, condensed

Full detail in `references/isa-conventions.md`. The rules that matter most:

- **Balloon type encodes location.** Plain circle = field mounted. Circle inside a square = DCS / shared display. Getting this wrong makes controllers look like local gauges.
- **Tag = function letters + loop number.** First letter is the measured variable (F, L, P, T, A), following letters the function (I indicator, C controller, T transmitter, V valve). Every element of one loop shares a loop number: `TIC-101`, `TI-101`, `TV-101`.
- **Signal lines are dashed, process lines are solid and heavier.** Distinguish by weight and dash, and put both in the legend.
- **Arrow direction is semantic.** Into the controller = measurement. Out of the controller = output. A cascade master's output arrows into the slave controller and is labeled as a remote setpoint.
- **Show valve failure position** (FC, FO, FL) next to each control valve tag. It is one of the first things a reviewer looks for.
- Controllers can carry one short tuning or action note (e.g. "direct acting"), placed in dead space, never on a line.

### Sheet furniture

Include unless the user says otherwise:

- Title and one-line subtitle naming the service and the control scheme
- `NOT FOR CONSTRUCTION` stamp in red outline, top right — mandatory on any conceptual drawing
- Legend covering exactly the line types used, and no others
- Design basis note (duty, flows, residence time, valve position at design) — this is what makes the drawing defensible in a review
- Revision identifier
- **Company logo (PFD title block).** `title_block(logo="path/to/logo.png", company="Client name")` embeds the user's own logo (PNG, JPG or SVG) in the logo cell, scaled to fit. If the user has not attached a logo, draw the sheet with the built-in placeholder (fictional "ACME PROCESS — SAMPLE LOGO") and say in the response: *"The title block shows a sample logo. Send me your company logo (PNG or SVG, ideally on a transparent background) and I'll put it in."* Never fetch a real company's logo from the web or redraw one; use only a file the user supplies.

Also state, in the drawing or the response, what a conceptual P&ID deliberately omits: relief devices, isolation and drain valves, vents, line numbers, insulation and tracing, and equipment sizing. Without that note a reader may assume the scope is complete.

### Style

Restrained engineering palette, not a marketing graphic. Working defaults:

| Element | Color | Weight |
|---|---|---|
| Process liquid | `#1d4e89` | 2.4 |
| Steam / condensate | `#a34a28` | 2.4 |
| Instrument signal | `#50565f` | 1.35, dash `7,5.5` |
| Equipment outline | `#343a46` | 1.6–2.2 |
| Body text | `#111418` | — |
| Secondary text | `#5a6472` | — |
| Vessel shell / liquid | `#f7f8fa` / `#dce8f5` | — |
| NOT FOR CONSTRUCTION | `#b02418` | 1.4 |

Add one color per additional service (cooling water, nitrogen, product) and put each in the legend. Balloons and valves get white fill so process lines do not show through them.

### What this skill does not do

It draws conceptual P&IDs. It is not a substitute for an issued-for-design P&ID, does not size equipment or relief devices, and does not perform hazard analysis. Say so if the user's framing suggests they expect otherwise.
