# Claude PFD Generator

**Describe a process in plain English. Get a professional process flow diagram.**

A [Claude skill](https://code.claude.com/docs/en/skills) that turns a process description into an editable PFD in the style of textbook and EPC-contractor flowsheets: equipment labelled with tag, name and duty, numbered streams, a mass-balanced stream table and an ISO 7200 title block. Output as SVG, vector PDF, PNG and an editable Microsoft Visio file (.vsdx).

![Toluene hydrodealkylation PFD](skills/pfd-generator/examples/hda-unit-pfd.png)

*Toluene hydrodealkylation (HDA) to benzene: feed/effluent exchanger, fired heater, adiabatic reactor, flash drum, recycle compressor with purge, benzene column and toluene recycle. The stream table is computed from a stated basis and the mass balance closes around every unit. [SVG](skills/pfd-generator/examples/hda-unit-pfd.svg) · [PDF](skills/pfd-generator/examples/hda-unit-pfd.pdf) · [Visio](skills/pfd-generator/examples/hda-unit-pfd.vsdx) · [Script](skills/pfd-generator/examples/build_hda_pfd.py)*

![Methanol synthesis PFD](skills/pfd-generator/examples/methanol-unit-pfd.png)

*Natural gas to methanol: steam reformer, syngas cooler, make-up and recycle compressors, BFW-cooled converter, HP separator with purge, refining column. Every line routed automatically. [SVG](skills/pfd-generator/examples/methanol-unit-pfd.svg) · [PDF](skills/pfd-generator/examples/methanol-unit-pfd.pdf) · [Visio](skills/pfd-generator/examples/methanol-unit-pfd.vsdx) · [Script](skills/pfd-generator/examples/build_methanol_pfd.py)*

![MEA CO2 capture PFD](skills/pfd-generator/examples/co2-capture-unit-pfd.png)

*MEA post-combustion CO₂ capture unit. [SVG](skills/pfd-generator/examples/co2-capture-unit-pfd.svg) · [PDF](skills/pfd-generator/examples/co2-capture-unit-pfd.pdf) · [Script](skills/pfd-generator/examples/build_co2_capture_pfd.py)*

Also included: a TEG gas dehydration unit ([PNG](skills/pfd-generator/examples/teg-dehydration-pfd.png) · [Script](skills/pfd-generator/examples/build_teg_dehydration_pfd.py)). Shortest starting point: a single ethanol-water column ([PNG](skills/pfd-generator/examples/ethanol-column-pfd.png) · [Script](skills/pfd-generator/examples/build_ethanol_column_pfd.py)).

## Features

- Every equipment item labelled on the drawing with tag, name and duty
- Numbered stream diamonds and a stream table (T, P, vapour fraction, flows) with mass-balance checks
- Clear stream colours: process, gas, main feeds and products, steam, cooling water
- Signature line style: rounded elbows and notched dart arrowheads
- Automatic routing: lines keep clear of equipment, text and each other; stream numbers and tags placed in free space
- Built-in QA check: reports every line through a symbol, text collision, misplaced flag and line crossing
- Any symbol can be mirrored (`mirror=True`) to untangle lines; a full unit builds and exports in under a second
- Straight, readable lines: near-aligned nozzles are snapped straight, no zig-zag jogs, and the check reports any line with 3 or more bends
- ISO 10628-1 line widths and ISO 10628-2 equipment shapes
- ISO 7200 title block with your company logo, revision table, created/approved by, sheet number
- 117-icon equipment library with named connection ports
- Main control loops (ISA-5.1) when you ask for them
- Export to editable SVG, vector PDF (A4 to A0), high-resolution PNG and editable Visio (.vsdx)

## Icon library

117 equipment and piping icons in 8 categories, each a standalone SVG with named connection ports, indexed in [`symbols/symbols.json`](skills/pfd-generator/symbols/symbols.json):

![PFD icon library](skills/pfd-generator/symbols/catalogue.png)

## What you get

- An editable SVG. Every label is real text, so you can change it in a browser, PowerPoint, Visio, Inkscape or Illustrator.
- A vector PDF on A3 (or A4 to A0) and a high-resolution PNG.
- A Visio drawing (.vsdx) on the same paper size: every line, outline and label is a separate shape you can move and edit.
- The Python script that generated the drawing, so Claude can revise it when you ask for a change.
- The engineering assumptions Claude made, and any design concerns it noticed while drawing.

## Install

### Claude.ai or the Claude desktop app (no terminal)

1. Download **`pfd-generator.zip`** from this repository's [Releases](https://github.com/alirezabanisharif/claude-pfd-generator/releases) page, or use **Code → Download ZIP** on this page. Both work. Leave it zipped.
2. In **Settings → Capabilities**, turn on **Code execution and file creation**.
3. Open **Plugins** in the sidebar, select **Add → Upload a plugin**, drop in the ZIP and select **Upload**. *Pfd generator* then appears under **Your plugins**.

### Claude Code

Copy `skills/pfd-generator` into `~/.claude/skills/` (or into `<project>/.claude/skills/` for a single project), then restart Claude Code.

Or install it as a plugin:

```text
/plugin marketplace add alirezabanisharif/claude-pfd-generator
/plugin install pfd-generator@claude-pfd-generator
```

## Draw your first PFD

Type a process description into Claude, for example:

> Draw a PFD of an MEA CO₂ capture unit: flue gas blower, packed absorber, lean/rich cross exchanger, stripper with condenser, reflux drum and reboiler. Include a stream table.

> Draw a PFD of a toluene hydrodealkylation unit with feed/effluent exchanger, fired heater, reactor, flash drum, recycle compressor and benzene column. Include a stream table.

Claude may ask two or three questions first. It then lays out the sheet, draws it, renders it, checks it against a QA list, fixes what it finds and delivers the SVG, PDF, PNG and Visio files with the script. To change something, say so in the same conversation ("move the reboiler to the right", "add a water wash section").

## Add your company logo

Every PFD title block has a logo cell. Until you provide one, it shows a fictional **ACME PROCESS · SAMPLE LOGO** placeholder. To use your own, attach your logo to the chat (PNG or SVG, ideally with a transparent background) and say *"put this logo in the title block"*. The logo is embedded inside the SVG, so the file stays self-contained. You must supply the logo yourself; the skill never downloads or recreates a company's logo.

## How it works

The skill gives Claude a drawing workflow, engineering conventions and reusable SVG components:

- `scripts/pfd_lib.py`: PFD symbols, automatic routing and labelling, QA check, stream table, title block and PNG/PDF/Visio export
- `scripts/pid_lib.py`: P&ID primitives (instrument balloons, control valves, signal lines)
- `references/pfd-style.md`: PFD layout conventions and QA checklist
- `references/layout-rules.md` and `references/isa-conventions.md`: collision geometry and ISA-5.1 rules

Claude places the equipment; the library does the rest. `route()` draws every stream as an orthogonal line that keeps clear of equipment, text and other lines; `flag_on()` and `tag_auto()` put stream numbers and equipment tags in free space; any symbol can be turned with `mirror=True`. On save, `check()` reports in code every line through a symbol, text collision, misplaced flag and line crossing, so defects are fixed in a one-second loop instead of by repeated visual inspection. Claude then looks at the rendered sheet once. A full unit (24 streams) builds, checks and exports to SVG, PNG, PDF and Visio in under a second.

## Repository layout

```text
.claude-plugin/marketplace.json     Claude Code plugin listing
skills/pfd-generator/
  SKILL.md                          Drawing workflow
  references/                       PFD style, layout rules, ISA conventions
  scripts/                          pfd_lib.py, pid_lib.py, requirements.txt
  examples/                         Example sheets and the scripts that drew them
```

## Limits

The output is a conceptual PFD. It is not an issued-for-design document, does not size equipment or relief devices, and does not replace a process simulation or a HAZOP. Stream tables in examples are illustrative. A qualified engineer must review every drawing before relying on it.

## Credits & license

Built on the MIT-licensed pfd-generator by Scott Duncan.
PFD edition, icon library and style by Alireza Banisharif.

[MIT License](LICENSE). Review every drawing before use: the output is a conceptual PFD and does not replace engineering judgment.
