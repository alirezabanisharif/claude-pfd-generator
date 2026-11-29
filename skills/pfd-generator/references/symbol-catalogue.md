# Symbol Catalogue

Every equipment symbol in `scripts/pfd_lib.py`, grouped by category in the
same way as the common P&ID/PFD symbol legends (vessels, heat exchangers,
pumps and compressors, filters, mixers, crushers, centrifuges, dryers).
Shapes follow ISO 10628-2 where it defines one and the conventional legend
shape otherwise, always drawn in the house style. See
`examples/symbol-library.png` for the rendered sheet.

**Full icon library:** `symbols/` holds 117 icons with a JSON index and ports (see `symbols/README.md`); the tables below list the parametric drawing functions in `pfd_lib`.

**Use this catalogue for every drawing.** Pick the closest symbol below. If the
process needs equipment that is not here, draw it with the conventional legend
shape (same outline weight, fill family and label style) and add it to the
library rather than improvising a one-off shape.

### Vessels and columns
| Legend name | Call | Tag |
|---|---|---|
| Tray column | `column(kind="trays", trays=n)` | T- / C- |
| Packing column (boxes with X) | `column(kind="packed", beds=n)` | T- |
| Vertical vessel | `vessel_v(level=)` | V- |
| Knock-out drum (demister pad) | `vessel_v(demister=True)` | V- |
| Drum (horizontal) | `drum_h(level=)` | V- |
| Fixed-bed reactor | `reactor(kind="packed")` | R- |
| Mixing vessel / stirred reactor | `reactor(kind="cstr", agitated=True)` | R- |
| Packed scrubber (demister, sprays, bed, sump) | `scrubber(level=)` | T- / S- |
| Cone-roof tank / dome-roof tank / open tank | `tank(roof="cone"/"dome"/"open")` | TK- |
| Bin / hopper / silo | `hopper()` | SI- / H- |
| Cyclone | `cyclone()` | CY- |

### Heat transfer
| Legend name | Call | Tag |
|---|---|---|
| Heat exchanger (utility one side) | `hx()` | E- |
| Heater / cooler (utility arrow) | `heater()` | E- |
| Shell and tube (process both sides) | `shell_tube()` | E- |
| Kettle heat exchanger / kettle reboiler | `kettle()` | E- |
| Plate heat exchanger | `plate_hx()` | E- |
| Air-cooled exchanger | `air_cooler()` | E- / AC- |
| Fired heater / furnace | `fired_heater()` | H- / F- |

### Pumps, compressors, fans
The four rotating machines have clearly different outlines so they are never
confused: pump = circle with discharge nozzle and base; compressor = trapezoid
narrowing to the outlet; turbine = trapezoid widening to the outlet; fan =
circle with blades (ISO 10628-2 Group 17).

| Legend name | Call | Tag |
|---|---|---|
| Centrifugal pump | `pump()` | P- |
| ISO pump (chevron), when the client asks for strict ISO | `pump(style="iso")` | P- |
| Compressor (selectable compressor) | `compressor()` | K- / C- |
| Fan / blower | `fan()` | K- / B- |
| Driver (motor, steam turbine) | `driver="M"` / `"ST"` on compressor or fan | - |
| Turbine / expander | `turbine()` | X- / ST- |
| Ejector | `ejector()` | J- / EJ- |

### Solids, separation, mixing, valves
| Legend name | Call | Tag |
|---|---|---|
| Filter | `filter()` | F- |
| Centrifuge, solid shell | `centrifuge()` | CF- |
| Crusher | `crusher()` | CR- |
| Dryer | `dryer()` | D- |
| In-line (static) mixer | `static_mixer()` | M- |
| Valve / control valve | `valve()`, `valve(control=True)` | - |
