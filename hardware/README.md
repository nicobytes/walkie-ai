# hardware — 3D designs and enclosure

The physical design is **parametric CAD in code** (CadQuery, Python) with
STEP + STL exports that open in slicers and in Onshape.

| File | Purpose |
|---|---|
| `case/generate.py` | **Canonical source**: CadQuery model → STEP/STL exports + Angular preview meshes |
| `case/config.scad`, `case.scad`, `coupon.scad` | Legacy OpenSCAD mirror of the same dimensions (keep in sync) |
| `case/exports/case.step` | Multi-part assembly to import/inspect/edit in Onshape |
| `case/exports/*-shell.step`, `*-cap.step`, etc. | Individual STEP parts |
| `case/exports/print-plate.stl` | Front + back shells + caps laid out for printing |
| `case/exports/assembly.stl` | Assembled reference mesh |
| `case/exports/coupon.stl` | E11 fit coupon — **print this first** |

## Generate exports

```bash
just cad
# or: uv run --with cadquery python hardware/case/generate.py
```

The script also writes per-part STLs to `panel/public/models/` so the Angular
Three preview shows the exact CadQuery geometry.

## Onshape workflow

1. `just cad`.
2. In Onshape: **Documents → Import** → choose `hardware/case/exports/case.step`
   (or an individual part `.step`).
3. Measure/adjust in Onshape if needed; for printing use the exported STLs
   (or export STL from Onshape after edits).

> The reference `google-gemma/gemma-translator` repo only ships STL files (for
> its screen + keypad translator chassis), not its Onshape document. Those STLs
> are not compatible with this screenless walkie layout; this repo keeps its
> own parametric source.

## Printing notes

- **Draft dimensions**: body 68 × 136 × 38 mm, interior fits a Raspberry Pi 5
  (85 × 56 mm) and a HAT (56 × 65 mm); final fit depends on E09/E10 hardware.
- Print `coupon.stl` first (E11) to calibrate button clearances (0.1/0.2/0.3 mm),
  speaker grille and LED/mic openings; update dims in `generate.py` + `config.scad`.
- `print-plate.stl` lays parts face-down: shells on the build plate, no supports
  expected for the front/side holes; check overhangs in your slicer.
- Screws: 4× M3 self-tapping through the back sleeves into front bosses
  (25–30 mm length); LED lens/buttons/PTT cap are separate press-fit/glue-free parts.

Wiring and the definitive BOM (`BOM.md`) are produced after E09/E10 (audio path
and GPIO pinout). Draft shopping list: [`docs/shopping-list.md`](../docs/shopping-list.md).
