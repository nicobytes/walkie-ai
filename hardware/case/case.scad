// Walkie-ai parametric OpenSCAD case.
// Open in OpenSCAD and choose `part` in the Customizer (or render directly).
// Draft for E11/E12: print fit coupon first, then tune config.scad.

include <config.scad>

part = "assembly"; // [assembly, front, back, caps, print_plate]

module rounded_box(size, radius) {
    hull() {
        for (x = [-1, 1], y = [-1, 1], z = [-1, 1])
            translate([
                x * (size[0] / 2 - radius),
                y * (size[1] / 2 - radius),
                z * (size[2] / 2 - radius),
            ])
                sphere(r = radius);
    }
}

module speaker_holes() {
    for (ix = [0 : speaker_cols - 1], iy = [0 : speaker_rows - 1]) {
        x = (ix - (speaker_cols - 1) / 2) * speaker_pitch;
        y = speaker_y + (iy - (speaker_rows - 1) / 2) * speaker_pitch;
        translate([x, y, -body_d / 2 - 1])
            cylinder(d = speaker_hole_d, h = wall * 3 + 1);
    }
}

module front_cutouts() {
    speaker_holes();

    // RGB LED window
    translate([0, led_y, -body_d / 2 - 1])
        cylinder(d = led_hole_d, h = wall * 3 + 1);

    // MODEL / LANG / RESET button holes
    for (i = [-1, 0, 1]) {
        translate([i * button_spacing, button_y, -body_d / 2 - 1])
            cylinder(d = button_hole_d, h = wall * 3 + 1);
    }

    // Microphone port
    translate([0, mic_y, -body_d / 2 - 1])
        cylinder(d = mic_hole_d, h = wall * 3 + 1);

    // Side PTT window (left side, x negative)
    translate([-body_w / 2, ptt_y, 0])
        cube([wall * 3, ptt_h + ptt_clearance * 2, ptt_d + ptt_clearance * 2], center = true);

    // Bottom USB-C service port
    translate([0, -body_h / 2, 0])
        cube([usb_w, wall * 3, usb_h], center = true);
}

module front_shell() {
    difference() {
        intersection() {
            difference() {
                rounded_box([body_w, body_h, body_d], corner_r);
                translate([0, 0, wall / 2])
                    rounded_box(
                        [body_w - 2 * wall, body_h - 2 * wall, body_d - wall],
                        max(corner_r - wall, 1)
                    );
                front_cutouts();
            }
            translate([0, 0, -front_depth / 2])
                cube([body_w + 8, body_h + 8, front_depth], center = true);
        }
        // Speaker/mic/LED/button cutouts must pass through the clipped shell;
        // subtract them again after clipping to avoid openSCAD CSG ordering quirks.
        front_cutouts();
    }
}

module screw_bosses() {
    for (p = screw_positions) {
        translate([p[0], p[1], 2])
            cylinder(d = screw_boss_d, h = back_depth - wall - 2);
    }
}

module back_shell() {
    difference() {
        intersection() {
            union() {
                difference() {
                    rounded_box([body_w, body_h, body_d], corner_r);
                    translate([0, 0, wall / 2])
                        rounded_box(
                            [body_w - 2 * wall, body_h - 2 * wall, body_d - wall],
                            max(corner_r - wall, 1)
                        );
                }
                screw_bosses();
            }
            translate([0, 0, back_depth / 2])
                cube([body_w + 8, body_h + 8, back_depth], center = true);
        }
        // Screw pilot holes through the back wall and bosses (cylinder axis = Z)
        for (p = screw_positions) {
            translate([p[0], p[1], -1])
                cylinder(d = screw_d, h = body_d + 2);
        }
        // Bottom USB-C opening (back half)
        translate([0, -body_h / 2, 0])
            cube([usb_w, wall * 3, usb_h], center = true);
        // Side PTT opening (back half)
        translate([-body_w / 2, ptt_y, 0])
            cube([wall * 3, ptt_h + ptt_clearance * 2, ptt_d + ptt_clearance * 2], center = true);
    }
}

module small_button_caps() {
    for (i = [-1, 0, 1]) {
        translate([i * button_spacing, button_y, -body_d / 2 - button_cap_h / 2 + 1])
            cylinder(d = button_cap_d, h = button_cap_h);
    }
}

module ptt_cap() {
    translate([-body_w / 2 - ptt_thickness / 2 + 1, ptt_y, 0])
        rounded_box([ptt_thickness, ptt_h, ptt_d], 2);
}

module led_lens() {
    translate([0, led_y, -body_d / 2 - 0.6])
        cylinder(d = led_hole_d - 1, h = 1.2);
}

module caps() {
    small_button_caps();
    ptt_cap();
    led_lens();
}

module assembly() {
    front_shell();
    back_shell();
    caps();
}

module print_plate() {
    // Front and back halves side by side, front face down for printing.
    translate([-(body_w + 10) / 2, 0, 0])
        rotate([180, 0, 0])
            front_shell();
    translate([(body_w + 10) / 2, 0, 0])
        rotate([180, 0, 0])
            back_shell();
    translate([0, -(body_h / 2 + 30), 0])
        rotate([180, 0, 0])
            caps();
}

if (part == "front") {
    front_shell();
} else if (part == "back") {
    back_shell();
} else if (part == "caps") {
    caps();
} else if (part == "print_plate") {
    print_plate();
} else {
    assembly();
}
