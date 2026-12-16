#!/usr/bin/env python3
"""Generate the parametric walkie case with CadQuery.

Outputs (under hardware/case/exports/ and panel/public/models/):
  case.step            multi-part assembly for Onshape / CAD inspection
  front-shell.step     individual STEP parts for Onshape editing
  back-shell.step
  print-plate.stl      front + back + caps laid out for printing
  coupon.stl           E11 fit coupon (separate test print)
  assembly.stl         assembled case (reference / slicers)
  panel/*.stl          per-part meshes for the Angular Three preview

Run:
  uv run --with cadquery python hardware/case/generate.py
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

import cadquery as cq

# Mirrored from config.scad (millimetres). Coordinates here: x width, y height,
# z depth with the front face at +body_d/2 (matches the Angular viewer).
BODY_W = 68.0
BODY_H = 136.0
BODY_D = 38.0
CORNER_R = 9.0
WALL = 2.6

SPEAKER_Y = 30.0
SPEAKER_COLS = 11
SPEAKER_ROWS = 8
SPEAKER_PITCH = 3.0
SPEAKER_HOLE_D = 1.2

LED_Y = 8.0
LED_HOLE_D = 5.0

BUTTON_Y = -8.0
BUTTON_SPACING = 18.0
BUTTON_CAP_D = 12.0
BUTTON_HOLE_D = BUTTON_CAP_D + 2 * 0.3
BUTTON_CAP_H = 4.0

MIC_Y = -52.0
MIC_HOLE_D = 2.4

PTT_Y = 12.0
PTT_H = 42.0
PTT_D = 20.0
PTT_THICKNESS = 4.0
PTT_CLEARANCE = 0.3

USB_W = 9.5
USB_H = 3.4

SCREW_D = 2.4
SCREW_CLEAR_D = 2.9
SCREW_BOSS_D = 7.0
SCREW_INSET_X = 13.0
SCREW_INSET_Y = 8.0
SCREW_POSITIONS = [
    (-(BODY_W / 2 - SCREW_INSET_X), BODY_H / 2 - SCREW_INSET_Y),
    (BODY_W / 2 - SCREW_INSET_X, BODY_H / 2 - SCREW_INSET_Y),
    (-(BODY_W / 2 - SCREW_INSET_X), -(BODY_H / 2 - SCREW_INSET_Y)),
    (BODY_W / 2 - SCREW_INSET_X, -(BODY_H / 2 - SCREW_INSET_Y)),
]


def rounded_box(w: float, h: float, d: float, radius: float) -> cq.Shape:
    return cq.Workplane("XY").box(w, h, d).edges().fillet(radius).val()


def box(w: float, h: float, d: float, cx: float, cy: float, cz: float) -> cq.Shape:
    return cq.Workplane("XY").box(w, h, d).translate((cx, cy, cz)).val()


def cylinder_z(x: float, y: float, z0: float, height: float, radius: float) -> cq.Shape:
    return cq.Solid.makeCylinder(radius, height, cq.Vector(x, y, z0), cq.Vector(0, 0, 1))


def speaker_points() -> list[tuple[float, float]]:
    points: list[tuple[float, float]] = []
    for ix in range(SPEAKER_COLS):
        for iy in range(SPEAKER_ROWS):
            x = (ix - (SPEAKER_COLS - 1) / 2) * SPEAKER_PITCH
            y = SPEAKER_Y + (iy - (SPEAKER_ROWS - 1) / 2) * SPEAKER_PITCH
            points.append((x, y))
    return points


def build_case() -> dict[str, cq.Shape]:
    outer = rounded_box(BODY_W, BODY_H, BODY_D, CORNER_R)
    cavity = rounded_box(
        BODY_W - 2 * WALL,
        BODY_H - 2 * WALL,
        BODY_D - WALL,
        max(CORNER_R - WALL, 1.0),
    ).translate((0, 0, -WALL / 2))
    hollow = outer.cut(cavity)

    front = hollow.intersect(box(BODY_W + 10, BODY_H + 10, BODY_D / 2, 0, 0, BODY_D / 4))
    back = hollow.intersect(box(BODY_W + 10, BODY_H + 10, BODY_D / 2, 0, 0, -BODY_D / 4))

    # Front face cutouts (cylinders run along z through the front wall).
    front_cuts: list[cq.Shape] = [
        cylinder_z(x, y, BODY_D / 2 - WALL - 1, WALL + 2, SPEAKER_HOLE_D / 2)
        for x, y in speaker_points()
    ]
    front_cuts += [
        cylinder_z(0, LED_Y, BODY_D / 2 - WALL - 1, WALL + 2, LED_HOLE_D / 2),
        cylinder_z(0, MIC_Y, BODY_D / 2 - WALL - 1, WALL + 2, MIC_HOLE_D / 2),
    ]
    for i in (-1, 0, 1):
        front_cuts.append(
            cylinder_z(
                i * BUTTON_SPACING, BUTTON_Y, BODY_D / 2 - WALL - 1, WALL + 2, BUTTON_HOLE_D / 2
            )
        )

    # Openings at the split plane (cut both halves).
    ptt_opening = box(
        WALL * 3 + 2,
        PTT_H + 2 * PTT_CLEARANCE,
        PTT_D + 2 * PTT_CLEARANCE,
        -BODY_W / 2,
        PTT_Y,
        0,
    )
    usb_opening = box(USB_W, WALL * 3 + 2, USB_H, 0, -BODY_H / 2, 0)

    front = front.cut(cq.Compound.makeCompound(front_cuts))
    front = front.cut(ptt_opening).cut(usb_opening)
    back = back.cut(ptt_opening).cut(usb_opening)

    # Corner screw posts: front bosses meet the back sleeves at the seam (z=0).
    front_posts: list[cq.Shape] = []
    back_posts: list[cq.Shape] = []
    for x, y in SCREW_POSITIONS:
        # Front boss from front inner wall (z=+BODY_D/2-WALL) to seam z=0.
        boss_h = BODY_D / 2 - WALL
        front_posts.append(
            cq.Solid.makeCylinder(SCREW_BOSS_D / 2, boss_h, cq.Vector(x, y, 0), cq.Vector(0, 0, 1))
        )
        # Back sleeve from seam z=0 to back inner wall.
        back_posts.append(
            cq.Solid.makeCylinder(
                SCREW_BOSS_D / 2, boss_h, cq.Vector(x, y, -boss_h), cq.Vector(0, 0, 1)
            )
        )
    front = front.fuse(cq.Compound.makeCompound(front_posts))
    back = back.fuse(cq.Compound.makeCompound(back_posts))

    # Screw holes: blind pilot in front bosses, through clearance in back sleeves.
    front_holes: list[cq.Shape] = []
    back_holes: list[cq.Shape] = []
    for x, y in SCREW_POSITIONS:
        # Front boss: pilot hole from seam z=0 into boss (leave front wall solid).
        front_holes.append(cylinder_z(x, y, 0, BODY_D / 2 - WALL - 3.0, SCREW_D / 2))
        # Back sleeve + wall: through clearance hole.
        back_holes.append(cylinder_z(x, y, -BODY_D / 2 - 1, BODY_D / 2 + 1, SCREW_CLEAR_D / 2))
    front = front.cut(cq.Compound.makeCompound(front_holes))
    back = back.cut(cq.Compound.makeCompound(back_holes))

    # Button caps / PTT / LED lens as separate printable parts.
    buttons: dict[str, cq.Shape] = {}
    for index, x in enumerate((-BUTTON_SPACING, 0.0, BUTTON_SPACING), start=1):
        z0 = BODY_D / 2 - 1.0
        buttons[f"button-{index}"] = (
            cq.Workplane("XY")
            .workplane(offset=z0)
            .center(x, BUTTON_Y)
            .circle(BUTTON_CAP_D / 2)
            .extrude(BUTTON_CAP_H + 1.0)
            .faces(">Z")
            .edges()
            .fillet(0.5)
            .val()
        )

    ptt_cap = (
        cq.Workplane("XY")
        .box(PTT_THICKNESS + 1.0, PTT_H, PTT_D)
        .edges()
        .fillet(1.8)
        .translate((-BODY_W / 2 - PTT_THICKNESS / 2 + 1.0, PTT_Y, 0))
        .val()
    )
    led_lens = cylinder_z(0, LED_Y, BODY_D / 2 - 0.6, 1.2, (LED_HOLE_D - 1.0) / 2)

    parts: dict[str, cq.Shape] = {
        "front-shell": front,
        "back-shell": back,
        "button-1": buttons["button-1"],
        "button-2": buttons["button-2"],
        "button-3": buttons["button-3"],
        "ptt-cap": ptt_cap,
        "led-lens": led_lens,
    }
    return parts


def build_coupon() -> cq.Shape:
    coupon_w, coupon_h, coupon_t = 100.0, 66.0, 3.0
    plate = cq.Workplane("XY").box(coupon_w, coupon_h, coupon_t).val()
    cuts: list[cq.Shape] = []
    for i in (-1, 0, 1):
        clearance = 0.1 * (i + 2)
        cuts.append(
            cylinder_z(
                i * 25.0,
                18.0,
                -1.0,
                coupon_t + 2,
                (BUTTON_CAP_D + 2 * clearance) / 2,
            )
        )
    cuts.append(cylinder_z(-28.0, -18.0, -1.0, coupon_t + 2, LED_HOLE_D / 2))
    cuts.append(cylinder_z(-12.0, -18.0, -1.0, coupon_t + 2, MIC_HOLE_D / 2))
    for origin_x in (10.0, 42.0):
        for ix in range(5):
            for iy in range(4):
                cuts.append(
                    cylinder_z(
                        origin_x + ix * SPEAKER_PITCH,
                        -26.0 + iy * SPEAKER_PITCH,
                        -1.0,
                        coupon_t + 2,
                        SPEAKER_HOLE_D / 2,
                    )
                )
    return plate.cut(cq.Compound.makeCompound(cuts))


def _bed(shape: cq.Shape, x: float = 0.0, y: float = 0.0, flip_x: bool = False) -> cq.Shape:
    result = shape
    if flip_x:
        result = result.rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), 180)
    bb = result.BoundingBox()
    return result.translate((x - (bb.xmin + bb.xmax) / 2, y - (bb.ymin + bb.ymax) / 2, -bb.zmin))


def export_all(parts: dict[str, cq.Shape], exports: Path, panel_models: Path) -> None:
    exports.mkdir(parents=True, exist_ok=True)
    panel_models.mkdir(parents=True, exist_ok=True)

    # Multi-part assembly for Onshape / CAD viewers.
    assembly = cq.Assembly(name="walkie-case")
    colors = {
        "front-shell": cq.Color(0.16, 0.2, 0.18),
        "back-shell": cq.Color(0.14, 0.17, 0.15),
        "button-1": cq.Color(0.16, 0.24, 0.2),
        "button-2": cq.Color(0.17, 0.24, 0.3),
        "button-3": cq.Color(0.36, 0.17, 0.17),
        "ptt-cap": cq.Color(0.22, 0.27, 0.23),
        "led-lens": cq.Color(0.29, 0.87, 0.5),
    }
    for name, shape in parts.items():
        assembly.add(shape, name=name, color=colors.get(name))

    assembly.save(str(exports / "case.step"))
    for name, shape in parts.items():
        cq.exporters.export(shape, str(exports / f"{name}.step"))

    # Assembled STL for slicers / reference.
    compound = cq.Compound.makeCompound(list(parts.values()))
    cq.exporters.export(
        compound, str(exports / "assembly.stl"), tolerance=0.2, angularTolerance=0.3
    )

    # Print plate: both shells face down, caps placed below.
    print_parts: list[cq.Shape] = [
        _bed(parts["front-shell"], x=-(BODY_W + 14) / 2, flip_x=True),
        _bed(parts["back-shell"], x=(BODY_W + 14) / 2),
    ]
    cap_x = -30.0
    for name in ("button-1", "button-2", "button-3", "ptt-cap", "led-lens"):
        print_parts.append(_bed(parts[name], x=cap_x, y=-(BODY_H / 2 + 26)))
        cap_x += 22.0
    cq.exporters.export(
        cq.Compound.makeCompound(print_parts),
        str(exports / "print-plate.stl"),
        tolerance=0.2,
        angularTolerance=0.3,
    )

    coupon = build_coupon()
    cq.exporters.export(coupon, str(exports / "coupon.stl"), tolerance=0.15, angularTolerance=0.25)
    cq.exporters.export(coupon, str(exports / "coupon.step"))

    # Per-part STL meshes for the Angular Three preview (centred, mm).
    panel_map = {
        "shell-front": parts["front-shell"],
        "shell-back": parts["back-shell"],
        "button-1": parts["button-1"],
        "button-2": parts["button-2"],
        "button-3": parts["button-3"],
        "ptt-cap": parts["ptt-cap"],
        "led-lens": parts["led-lens"],
    }
    for name, shape in panel_map.items():
        cq.exporters.export(
            shape,
            str(panel_models / f"{name}.stl"),
            tolerance=0.15,
            angularTolerance=0.25,
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate walkie case STEP/STL with CadQuery")
    root = Path(__file__).resolve().parent
    parser.add_argument("--exports", type=Path, default=root / "exports")
    parser.add_argument(
        "--panel-models",
        type=Path,
        default=root.parent.parent / "panel" / "public" / "models",
    )
    args = parser.parse_args(argv)

    parts = build_case()
    for name, shape in parts.items():
        if not shape.isValid():
            raise SystemExit(f"invalid CadQuery shape: {name}")
    export_all(parts, args.exports, args.panel_models)
    print(f"exported {len(parts)} parts -> {args.exports}")
    for path in sorted(args.exports.glob("*")):
        if path.is_file():
            print(f"  {path.name}: {path.stat().st_size / 1024:.0f} KiB")
    print(f"panel meshes -> {args.panel_models}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
