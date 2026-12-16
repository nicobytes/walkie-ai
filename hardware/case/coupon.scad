// E11 — 3D test coupon: button clearances, speaker grille, LED bezel, mic port.
// Print this first and pick the tightest clearance that fits by hand.

include <config.scad>

coupon_w = 100;
coupon_h = 66;
coupon_t = 3;

module grille_sample(origin_x, origin_y) {
    for (ix = [0 : 4], iy = [0 : 3])
        translate([origin_x + ix * speaker_pitch, origin_y + iy * speaker_pitch, -1])
            cylinder(d = speaker_hole_d, h = coupon_t + 2);
}

difference() {
    translate([0, 0, coupon_t / 2])
        cube([coupon_w, coupon_h, coupon_t], center = true);

    // Three button holes: 0.1 / 0.2 / 0.3 mm radial clearance.
    for (i = [-1, 0, 1]) {
        clearance = 0.1 * (i + 2);
        translate([i * 25, 18, -1])
            cylinder(d = button_cap_d + 2 * clearance, h = coupon_t + 2);
    }

    // LED window and mic port
    translate([-28, -18, -1])
        cylinder(d = led_hole_d, h = coupon_t + 2);
    translate([-12, -18, -1])
        cylinder(d = mic_hole_d, h = coupon_t + 2);

    // Two speaker grille patches
    grille_sample(10, -26);
    grille_sample(42, -26);
}
