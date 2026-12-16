# hardware — 3D designs and enclosure

The physical design is a **fidget-toy walkie** adapted to the Raspberry Pi 5
(8 GB) + HAT, modeled parametrically in CadQuery and exported to STEP/STL.

Design cues from the fidget walkie reference: chunky rounded yellow body,
black mast antenna with red tip, orange fluted LANG knob on top, orange side
PTT, circular silver speaker grille, big RGB status lens, red/green/blue
buttons, black perforated lower front panel, screwed back cover and a bottom
USB-C charger opening. Interior is **62.8 × 130.8 × 32.8 mm** (Pi 5 85×56 mm +
HAT 56×65 mm fit; final fit pending E09/E10/E11).

| File | Purpose |
|---|---|
| `case/generate.py` | **Canonical source**: CadQuery fidget-walkie model → STEP/STL + Angular meshes |
| `case/config.scad`, `case.scad`, `coupon.scad` | Older OpenSCAD draft (legacy; does not match the fidget redesign) |
| `case/exports/case.step` | Multi-part assembly to import/inspect/edit in Onshape |
| `case/exports/<part>.step` | Individual STEP parts |
| `case/exports/print-plate.stl` | Plate 1: front/back shells face-down + front panel + back cover (~148×200 mm) |
| `case/exports/small-parts.stl` | Plate 2: speaker grille/ring, LED ring/lens, buttons, knob, antenna (~126×86 mm) |
| `case/exports/assembly.stl` | Assembled reference mesh |
| `case/exports/coupon.stl` | E11 fit coupon — **print this first** |

## Controls mapping (prototype)

| Physical control | Event |
|---|---|
| Orange side PTT (hold/release) | `ptt_press` / `ptt_release` |
| Orange top rotary knob | `lang` (rotary encoder A/B, config `gpio.lang`/`lang_b`) |
| Red front button | `reset` (clear conversation) |
| Green front button | `model` (future slots; single-slot prototype is a no-op) |
| Blue front button | `lang` shortcut button (same event as knob) |
| Big status lens | RGB LED state/model colour (front ring in silver) |

## Generate exports

```bash
just cad
# or: uv run --with cadquery python hardware/case/generate.py
```

The script writes per-part STLs to `panel/public/models/` so the Angular
Three preview shows the exact CadQuery geometry.

## Onshape workflow

1. `just cad`.
2. In Onshape: **Documents → Import** → choose `hardware/case/exports/case.step`
   (or an individual part `.step`).
3. Measure/adjust in Onshape if needed; for printing use the exported STLs
   (or export STL from Onshape after edits).

## Printing notes

- Print **`coupon.stl`** first (E11) to calibrate button clearances and the
  speaker perforations; update dimensions in `generate.py` and re-run `just cad`.
- Plate 1 fits a 220×220 mm bed; plate 2 is smaller. All shells print face-down
  without supports for the front holes; check overhangs in your slicer.
- Bottom USB-C opening is cut in both shell halves (charger accessible).
- Screws: 4× M3 through the back cover into front bosses.

Wiring and the definitive BOM (`BOM.md`) are produced after E09/E10 (audio path
and GPIO pinout). Draft shopping list: [`docs/shopping-list.md`](../docs/shopping-list.md).
