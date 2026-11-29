# PFD Icon Library

117 equipment and piping symbols in 8 categories, drawn in the pfd-generator
house style. Categories follow the common P&ID/PFD symbol legends; shapes are
generic engineering symbols (ISO 10628-2 where it defines one).

![Catalogue](catalogue.png)

| Category | Folder | Count |
|---|---|---|
| Vessels, columns, reactors, tanks | `vessels/` | 21 |
| Heat transfer | `heat_transfer/` | 19 |
| Pumps, compressors, fans, drivers | `rotating/` | 19 |
| Separation and filtration | `separation/` | 16 |
| Solids handling, dryers, crushers, conveying | `solids/` | 13 |
| Mixing | `mixing/` | 3 |
| Valves | `valves/` | 17 |
| Piping specials | `piping/` | 9 |

## Files

- `<category>/<name>.svg`: one icon per file, 100 x 100 viewBox, real vector, editable.
- `symbols.json`: the database. Per symbol: `name`, `label`, `category`, `tag_prefix`, `standard`, `file`, and `ports` (named connection points in the 100 x 100 box).
- `catalogue.svg` / `catalogue.png`: contact sheet of every icon.

## Use on a sheet

```python
from pfd_lib import PFD
d = PFD(1600, 1080)
p = d.place_symbol("filter_bag", x=200, y=300, size=110, tag="F-101", label="Bag filter")
d.stream(f"M 40,{p['inlet'][1]} L {p['inlet'][0]},{p['inlet'][1]}")
```

`place_symbol` scales the icon, optionally mirrors it (`flip=True`) and returns
its ports in sheet coordinates.

## Add or change an icon

Edit `scripts/build_symbols.py` (one small function per icon, registered with
`@sym(name, label, category, tag_prefix)`) and run `python3 build_symbols.py`.
