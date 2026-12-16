# hardware — 3D designs and enclosure

The physical design is **parametric OpenSCAD** (text-based, versioned in git).
Files live in [`hardware/case/`](case/):

| File | Purpose |
|---|---|
| `case/config.scad` | All dimensions in mm (body, buttons, grille, PTT, screws) |
| `case/case.scad` | Full case: front shell, back shell, button caps, print plate / assembly |
| `case/coupon.scad` | E11 test coupon: button clearances 0.1/0.2/0.3 mm, grille, LED, mic |

## Open in OpenSCAD

1. Install [OpenSCAD](https://openscad.org/) (or `brew install --cask openscad` on macOS).
2. Open `hardware/case/case.scad`.
3. Pick `part` in the Customizer: `assembly` (preview), `front`, `back`, `caps`,
   or `print_plate` (export STL for printing).
4. Print `coupon.scad` first (E11) and update the clearances in `config.scad`
   with the measured result before printing the full case (E12).

CLI example:

```bash
openscad -D 'part="print_plate"' -o build/case.stl hardware/case/case.scad
openscad -o build/coupon.stl hardware/case/coupon.scad
```

> Status: **draft constants** pending E11/E12 printing on real hardware. The
> Angular panel viewer (`panel/src/app/walkie-model.ts`) mirrors these
> dimensions in cm so the 3D preview matches the physical case.

## Panels / wiring

Wiring and the definitive BOM (`BOM.md`) are produced after E09/E10 (audio path
and GPIO pinout). Draft shopping list: [`docs/shopping-list.md`](../docs/shopping-list.md).
