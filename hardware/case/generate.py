#!/usr/bin/env python3
"""Generate the fidget-walkie case with CadQuery.

Inspired by the toy fidget walkie layout: chunky rounded body, top antenna
with red cap, orange fluted LANG knob, orange side PTT, circular speaker with
silver ring, big status LED lens, red/green/blue buttons, perforated lower
front panel and a screwed back cover. Sized for a Raspberry Pi 5 (8 GB) + HAT
(interior ~62.8 x 130.8 x 32.8 mm; draft dimensions pending E09/E10/E11).

Outputs (hardware/case/exports/ and panel/public/models/):
  case.step, <part>.step     CAD parts for Onshape / inspection
  print-plate.stl            parts laid out for printing
  coupon.stl                  E11 fit coupon
  assembly.stl               assembled reference
  panel/*.stl                per-part meshes for the Angular Three preview

Run:
  uv run --with cadquery python hardware/case/generate.py
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Iterable

import cadquery as cq

# ------------------------------------------------------------------ dimensions (mm)
BODY_W = 68.0
BODY_H = 136.0
BODY_D = 38.0
CORNER_R = 12.0
WALL = 2.6
FRONT_Z = BODY_D / 2  # +19

# Circular speaker (top-left)
SPEAKER_X = -12.0
SPEAKER_Y = 32.0
SPEAKER_OPEN_R = 14.0
SPEAKER_GRILLE_R = 13.8
SPEAKER_RING_R = 17.0
SPEAKER_HOLE_R = 1.15
SPEAKER_HOLE_PITCH = 4.2

# Status LED lens (top-right, big orange in the reference becomes RGB lens)
LED_X = 21.0
LED_Y = 34.0
LED_LENS_R = 7.2
LED_RING_R = 8.6

# Buttons: red = RESET, green = MODEL, blue = LANG shortcut
BUTTON_RED_X = 8.5
BUTTON_RED_Y = 34.0
BUTTON_RED_R = 4.2
BUTTON_GREEN_X = 8.5
BUTTON_GREEN_Y = 8.0
BUTTON_GREEN_R = 4.8
BUTTON_BLUE_X = 21.0
BUTTON_BLUE_Y = 8.0
BUTTON_BLUE_R = 4.8
BUTTON_HOLE_CLEARANCE = 0.3

# Rotary encoder knob on top-right
KNOB_X = 17.0
KNOB_R = 10.5
KNOB_HEIGHT = 14.0

# Antenna on top-left
ANTENNA_X = -14.0
ANTENNA_MAST_R = 5.5
ANTENNA_COLLAR_R = 8.0
ANTENNA_MAST_LEN = 25.0
ANTENNA_COLLAR_LEN = 5.0
ANTENNA_CAP_R = 5.6
ANTENNA_CAP_LEN = 7.0

# Side PTT
PTT_Y = 6.0
PTT_H = 44.0
PTT_D = 22.0
PTT_THICKNESS = 6.0
PTT_CLEARANCE = 0.3
PTT_X = -(BODY_W / 2 + PTT_THICKNESS / 2 - 1.5)

# Front black perforated panel
PANEL_PTS: list[tuple[float, float]] = [
    (-25.5, -6.0),
    (25.5, -6.0),
    (25.5, -45.0),
    (10.0, -58.0),
    (-21.0, -58.0),
    (-25.5, -52.0),
]
PANEL_THICKNESS = 1.8
PANEL_HOLE_R = 1.65

# Microphone port at bottom front
MIC_Y = -55.0
MIC_HOLE_R = 1.2

# Bottom USB-C charger opening
USB_W = 9.5
USB_H = 3.6

# Back cover + screw posts
SCREW_D = 2.4
SCREW_CLEAR_D = 2.9
SCREW_BOSS_R = 3.5
SCREW_POSITIONS: list[tuple[float, float]] = [
    (-18.0, -12.0),
    (18.0, -12.0),
    (-18.0, -48.0),
    (18.0, -48.0),
]
BACK_COVER_W = 48.0
BACK_COVER_H = 52.0
BACK_COVER_Y = -30.0


def rounded_box(w: float, h: float, d: float, radius: float) -> cq.Shape:
    return cq.Workplane("XY").box(w, h, d).edges().fillet(radius).val()


def box(w: float, h: float, d: float, cx: float, cy: float, cz: float) -> cq.Shape:
    return cq.Workplane("XY").box(w, h, d).translate((cx, cy, cz)).val()


def cylinder_z(x: float, y: float, z0: float, height: float, radius: float) -> cq.Shape:
    return cq.Solid.makeCylinder(radius, height, cq.Vector(x, y, z0), cq.Vector(0, 0, 1))


def cylinder_y(x: float, y0: float, z: float, height: float, radius: float) -> cq.Shape:
    return cq.Solid.makeCylinder(radius, height, cq.Vector(x, y0, z), cq.Vector(0, 1, 0))


def compound(shapes: Iterable[cq.Shape]) -> cq.Compound:
    return cq.Compound.makeCompound(list(shapes))


def round_cap(
    x: float, y: float, z0: float, r: float, height: float, fillet: float = 0.5
) -> cq.Shape:
    solid = (
        cq.Workplane("XY")
        .workplane(offset=z0)
        .center(x, y)
        .circle(r)
        .extrude(height)
    )
    try:
        return solid.faces(">Z").edges().fillet(fillet).val()
    except Exception:
        return solid.val()


def make_grille_holes() -> list[cq.Shape]:
    holes: list[cq.Shape] = []
    row = 0
    y = SPEAKER_Y - 12.0
    while y <= SPEAKER_Y + 12.0:
        x = SPEAKER_X - 12.0 + (2.1 if row % 2 else 0.0)
        while x <= SPEAKER_X + 12.0:
            if (x - SPEAKER_X) ** 2 + (y - SPEAKER_Y) ** 2 <= 11.6**2:
                holes.append(cylinder_z(x, y, 17.8, 4.0, SPEAKER_HOLE_R))
            x += SPEAKER_HOLE_PITCH
        y += SPEAKER_HOLE_PITCH * 0.86
        row += 1
    return holes


def make_panel() -> cq.Shape:
    panel = (
        cq.Workplane("XY")
        .polyline(PANEL_PTS)
        .close()
        .extrude(PANEL_THICKNESS)
        .translate((0, 0, FRONT_Z - 0.1))
    )
    try:
        panel = panel.edges("|Z").fillet(4.0)
    except Exception:
        pass
    solid = panel.val()
    cuts: list[cq.Shape] = []
    row = 0
    y = -13.0
    while y >= -52.0:
        x = -21.0 + (3.5 if row % 2 else 0.0)
        while x <= 22.0:
            if x > -24.0 and (x < 23.0 or y > -45.0):
                cuts.append(cylinder_z(x, y, FRONT_Z - 1.0, PANEL_THICKNESS + 2.0, PANEL_HOLE_R))
            x += 7.0
        y -= 6.2
        row += 1
    cuts.append(cylinder_z(0, MIC_Y, FRONT_Z - 1.0, PANEL_THICKNESS + 2.0, MIC_HOLE_R))
    return solid.cut(compound(cuts))


def make_rotary_knob() -> cq.Shape:
    central = cq.Workplane("XY").circle(KNOB_R - 1.3).extrude(KNOB_HEIGHT)
    lobes: list[cq.Shape] = []
    import math

    for i in range(14):
        angle = 2 * math.pi * i / 14
        lx = (KNOB_R - 1.35) * math.cos(angle)
        ly = (KNOB_R - 1.35) * math.sin(angle)
        lobes.append(
            cq.Workplane("XY").center(lx, ly).circle(1.75).extrude(KNOB_HEIGHT).val()
        )
    knob = central.union(compound(lobes)).val()
    try:
        knob = knob.faces(">Z").edges().fillet(0.6)
    except Exception:
        pass
    # Build along Z, then rotate so the axis points +Y and sits on top edge.
    knob = knob.rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), -90)
    return knob.translate((KNOB_X, BODY_H / 2, 0))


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

    # Front face cutouts (through front wall)
    front_cuts: list[cq.Shape] = [
        cylinder_z(SPEAKER_X, SPEAKER_Y, FRONT_Z - WALL - 1, WALL + 2, SPEAKER_OPEN_R),
        cylinder_z(LED_X, LED_Y, FRONT_Z - WALL - 1, WALL + 2, LED_LENS_R - 0.2),
        cylinder_z(
            BUTTON_RED_X,
            BUTTON_RED_Y,
            FRONT_Z - WALL - 1,
            WALL + 2,
            BUTTON_RED_R + BUTTON_HOLE_CLEARANCE,
        ),
        cylinder_z(
            BUTTON_GREEN_X,
            BUTTON_GREEN_Y,
            FRONT_Z - WALL - 1,
            WALL + 2,
            BUTTON_GREEN_R + BUTTON_HOLE_CLEARANCE,
        ),
        cylinder_z(
            BUTTON_BLUE_X,
            BUTTON_BLUE_Y,
            FRONT_Z - WALL - 1,
            WALL + 2,
            BUTTON_BLUE_R + BUTTON_HOLE_CLEARANCE,
        ),
        cylinder_z(0, MIC_Y, FRONT_Z - WALL - 1, WALL + 2, MIC_HOLE_R),
    ]
    front = front.cut(compound(front_cuts))

    # Openings at split plane (cut both halves)
    ptt_opening = box(
        WALL * 3 + 2,
        PTT_H + 2 * PTT_CLEARANCE,
        PTT_D + 2 * PTT_CLEARANCE,
        -BODY_W / 2,
        PTT_Y,
        0,
    )
    usb_opening = box(USB_W, WALL * 3 + 2, USB_H, 0, -BODY_H / 2, 0)
    antenna_socket = cylinder_y(
        ANTENNA_X, BODY_H / 2 - 8.0, 0.0, WALL + 8.0, ANTENNA_MAST_R + 0.25
    )
    front = front.cut(ptt_opening).cut(usb_opening).cut(antenna_socket)
    back = back.cut(ptt_opening).cut(usb_opening).cut(antenna_socket)

    # Back-cover screw posts: front bosses meet back sleeves at z=0.
    boss_h = BODY_D / 2 - WALL
    front_posts: list[cq.Shape] = []
    back_posts: list[cq.Shape] = []
    for x, y in SCREW_POSITIONS:
        front_posts.append(
            cq.Solid.makeCylinder(
                SCREW_BOSS_R, boss_h, cq.Vector(x, y, 0), cq.Vector(0, 0, 1)
            )
        )
        back_posts.append(
            cq.Solid.makeCylinder(
                SCREW_BOSS_R, boss_h, cq.Vector(x, y, -boss_h), cq.Vector(0, 0, 1)
            )
        )
    front = front.fuse(compound(front_posts))
    back = back.fuse(compound(back_posts))

    front_holes: list[cq.Shape] = []
    back_holes: list[cq.Shape] = []
    for x, y in SCREW_POSITIONS:
        front_holes.append(cylinder_z(x, y, 0, boss_h - 3.0, SCREW_D / 2))
        back_holes.append(cylinder_z(x, y, -BODY_D / 2 - 1, BODY_D / 2 + 1, SCREW_CLEAR_D / 2))
    front = front.cut(compound(front_holes))
    back = back.cut(compound(back_holes))

    # Speaker ring + perforated grille
    grille = cylinder_z(SPEAKER_X, SPEAKER_Y, 18.2, 2.4, SPEAKER_GRILLE_R)
    grille = grille.cut(compound(make_grille_holes()))
    ring_outer = cylinder_z(SPEAKER_X, SPEAKER_Y, 18.0, 2.8, SPEAKER_RING_R)
    ring_inner = cylinder_z(SPEAKER_X, SPEAKER_Y, 17.5, 4.0, SPEAKER_GRILLE_R - 0.1)
    speaker_ring = ring_outer.cut(ring_inner)

    # Big status LED ring + lens
    led_ring = cylinder_z(LED_X, LED_Y, 18.0, 2.6, LED_RING_R).cut(
        cylinder_z(LED_X, LED_Y, 17.5, 4.0, LED_LENS_R - 0.1)
    )
    led_lens = cylinder_z(LED_X, LED_Y, 18.0, 2.2, LED_LENS_R - 0.2)

    # Colored button caps
    red_button = round_cap(
        BUTTON_RED_X, BUTTON_RED_Y, FRONT_Z - 1.0, BUTTON_RED_R, 3.6, 0.6
    )
    green_button = round_cap(
        BUTTON_GREEN_X, BUTTON_GREEN_Y, FRONT_Z - 1.0, BUTTON_GREEN_R, 3.6, 0.6
    )
    blue_button = round_cap(
        BUTTON_BLUE_X, BUTTON_BLUE_Y, FRONT_Z - 1.0, BUTTON_BLUE_R, 3.6, 0.6
    )

    # Orange ribbed side PTT
    ptt_cap = (
        cq.Workplane("XY")
        .box(PTT_THICKNESS, PTT_H, PTT_D)
        .edges()
        .fillet(2.0)
        .translate((PTT_X, PTT_Y, 0))
        .val()
    )
    ribs: list[cq.Shape] = []
    for rib_y in (-16.0, -8.0, 0.0, 8.0, 16.0):
        ribs.append(box(3.0, 1.2, PTT_D + 1.0, PTT_X - 2.0, PTT_Y + rib_y, 0))
    ptt_cap = ptt_cap.cut(compound(ribs))

    # Antenna mast + red tip cap
    mast = cylinder_y(
        ANTENNA_X,
        BODY_H / 2,
        0.0,
        ANTENNA_COLLAR_LEN,
        ANTENNA_COLLAR_R,
    ).fuse(
        cylinder_y(
            ANTENNA_X,
            BODY_H / 2 + ANTENNA_COLLAR_LEN - 1.0,
            0.0,
            ANTENNA_MAST_LEN + 1.0,
            ANTENNA_MAST_R,
        )
    )
    antenna_cap = (
        cq.Workplane("XY")
        .workplane(offset=0)
        .circle(ANTENNA_CAP_R)
        .extrude(ANTENNA_CAP_LEN)
        .faces(">Z")
        .edges()
        .fillet(1.2)
        .val()
    )
    antenna_cap = antenna_cap.rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), -90)
    antenna_cap = antenna_cap.translate(
        (ANTENNA_X, BODY_H / 2 + ANTENNA_COLLAR_LEN + ANTENNA_MAST_LEN, 0)
    )

    # Back cover plate with screw clearance holes (rounded profile in XY).
    back_cover = (
        cq.Workplane("XY")
        .rect(BACK_COVER_W, BACK_COVER_H)
        .extrude(2.2)
        .edges("|Z")
        .fillet(5.0)
        .translate((0, BACK_COVER_Y, -BODY_D / 2 - 2.6))
        .val()
    )
    cover_holes = [
        cylinder_z(x, y, -BODY_D / 2 - 3.0, 5.0, SCREW_CLEAR_D / 2)
        for x, y in SCREW_POSITIONS
    ]
    back_cover = back_cover.cut(compound(cover_holes))

    panel = make_panel()
    knob = make_rotary_knob()

    return {
        "front-shell": front,
        "back-shell": back,
        "front-panel": panel,
        "speaker-ring": speaker_ring,
        "speaker-grille": grille,
        "led-ring": led_ring,
        "led-lens": led_lens,
        "button-red": red_button,
        "button-green": green_button,
        "button-blue": blue_button,
        "ptt-cap": ptt_cap,
        "rotary-knob": knob,
        "antenna-mast": mast,
        "antenna-cap": antenna_cap,
        "back-cover": back_cover,
    }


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
                (BUTTON_GREEN_R * 2 + 2 * clearance) / 2,
            )
        )
    cuts.append(cylinder_z(-28.0, -18.0, -1.0, coupon_t + 2, LED_LENS_R))
    cuts.append(cylinder_z(-12.0, -18.0, -1.0, coupon_t + 2, MIC_HOLE_R))
    for origin_x in (8.0, 38.0):
        for ix in range(5):
            for iy in range(4):
                cuts.append(
                    cylinder_z(
                        origin_x + ix * 4.0,
                        -26.0 + iy * 4.0,
                        -1.0,
                        coupon_t + 2,
                        SPEAKER_HOLE_R,
                    )
                )
    return plate.cut(compound(cuts))


def _bed(shape: cq.Shape, x: float, y: float, flip_x: bool = False) -> cq.Shape:
    result = shape
    if flip_x:
        result = result.rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), 180)
    bb = result.BoundingBox()
    return result.translate(
        (x - (bb.xmin + bb.xmax) / 2, y - (bb.ymin + bb.ymax) / 2, -bb.zmin)
    )


def export_all(parts: dict[str, cq.Shape], exports: Path, panel_models: Path) -> None:
    exports.mkdir(parents=True, exist_ok=True)
    panel_models.mkdir(parents=True, exist_ok=True)

    colors = {
        "front-shell": cq.Color(0.96, 0.77, 0.12),
        "back-shell": cq.Color(0.96, 0.77, 0.12),
        "front-panel": cq.Color(0.10, 0.11, 0.11),
        "speaker-ring": cq.Color(0.78, 0.80, 0.82),
        "speaker-grille": cq.Color(0.78, 0.80, 0.82),
        "led-ring": cq.Color(0.78, 0.80, 0.82),
        "led-lens": cq.Color(0.96, 0.48, 0.09),
        "button-red": cq.Color(0.86, 0.16, 0.14),
        "button-green": cq.Color(0.16, 0.62, 0.42),
        "button-blue": cq.Color(0.18, 0.45, 0.75),
        "ptt-cap": cq.Color(0.96, 0.48, 0.09),
        "rotary-knob": cq.Color(0.96, 0.48, 0.09),
        "antenna-mast": cq.Color(0.09, 0.10, 0.10),
        "antenna-cap": cq.Color(0.88, 0.16, 0.14),
        "back-cover": cq.Color(0.96, 0.77, 0.12),
    }
    assembly = cq.Assembly(name="walkie-fidget-case")
    for name, shape in parts.items():
        assembly.add(shape, name=name, color=colors.get(name))
        cq.exporters.export(shape, str(exports / f"{name}.step"))
    assembly.save(str(exports / "case.step"))

    all_shapes = list(parts.values())
    cq.exporters.export(
        compound(all_shapes), str(exports / "assembly.stl"), tolerance=0.2, angularTolerance=0.3
    )

    # Print plate 1 (fits 220 x 220 mm): both shells face-down + big panels.
    plate_parts: list[cq.Shape] = [
        _bed(parts["front-shell"], x=-(BODY_W + 12) / 2, y=30.0, flip_x=True),
        _bed(parts["back-shell"], x=(BODY_W + 12) / 2, y=30.0, flip_x=False),
        _bed(parts["front-panel"], x=-40.0, y=-76.0),
        _bed(parts["back-cover"], x=40.0, y=-76.0),
    ]
    cq.exporters.export(
        compound(plate_parts),
        str(exports / "print-plate.stl"),
        tolerance=0.2,
        angularTolerance=0.3,
    )

    # Print plate 2: small parts in rows (fits 160 x 160 mm easily).
    small_names = [
        "speaker-ring",
        "speaker-grille",
        "led-ring",
        "led-lens",
        "button-red",
        "button-green",
        "button-blue",
        "ptt-cap",
        "rotary-knob",
        "antenna-mast",
        "antenna-cap",
    ]
    small_parts: list[cq.Shape] = []
    row_x = -70.0
    row_y = 0.0
    row_max_h = 0.0
    for name in small_names:
        shape = parts[name]
        bb = shape.BoundingBox()
        w = bb.xmax - bb.xmin
        h = bb.ymax - bb.ymin
        if row_x + w > 70.0:
            row_x = -70.0
            row_y -= row_max_h + 8.0
            row_max_h = 0.0
        small_parts.append(_bed(shape, x=row_x + w / 2, y=row_y - h / 2))
        row_x += w + 6.0
        row_max_h = max(row_max_h, h)
    cq.exporters.export(
        compound(small_parts),
        str(exports / "small-parts.stl"),
        tolerance=0.2,
        angularTolerance=0.3,
    )

    coupon = build_coupon()
    cq.exporters.export(
        coupon, str(exports / "coupon.stl"), tolerance=0.15, angularTolerance=0.25
    )
    cq.exporters.export(coupon, str(exports / "coupon.step"))

    for name, shape in parts.items():
        cq.exporters.export(
            shape,
            str(panel_models / f"{name}.stl"),
            tolerance=0.15,
            angularTolerance=0.25,
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate fidget walkie case STEP/STL")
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
