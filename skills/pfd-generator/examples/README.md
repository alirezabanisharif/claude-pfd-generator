# Examples

Every drawing here was produced by the skill. Each SVG uses real `<text>` elements, so tags and notes can be edited directly. Re-run a `build_*.py` script to regenerate its sheet.

| File | Description |
|---|---|
| `hda-unit-pfd.svg` | Toluene hydrodealkylation to benzene (Unit 300): fired heater, reactor, flash, recycle compressor with purge, benzene column, toluene recycle. 20-stream table computed from the basis with balance checks. Built by `build_hda_pfd.py`. |
| `co2-capture-unit-pfd.svg` | MEA CO₂ capture unit (Unit 100): full PFD with every item labelled on the drawing, 15 numbered streams, mass-balanced stream table and title block. Built by `build_co2_capture_pfd.py`. |
| `symbol-library.svg` | The `pfd_lib` equipment symbols not used in the CO₂ example. Built by `build_symbol_library.py`. |
| `c-201-distillation-column.svg` | Conceptual P&ID of depropanizer C-201 with reflux and reboiler control loops (original `pid_lib` example). |

All are conceptual and `NOT FOR CONSTRUCTION`.
