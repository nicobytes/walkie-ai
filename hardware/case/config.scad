// Walkie-ai case parameters (millimetres).
// Draft constants for E11 (test coupon) and E12 (full print); tune after printing.
// Keep in sync with hardware/case/generate.py (CadQuery) and
// panel/src/app/walkie-model.ts (viewer dimensions in cm).

$fn = 48;

// ---------------------------------------------------------------- body
// Interior must fit a Raspberry Pi 5 (85 x 56 mm) and a HAT (56 x 65 mm).
body_w = 68;
body_h = 136;
body_d = 38;
corner_r = 9;
wall = 2.6;
front_depth = body_d / 2;
back_depth = body_d / 2;

// ---------------------------------------------------------------- front layout
// y = 0 is the vertical centre of the body.
speaker_y = 30;
speaker_cols = 11;
speaker_rows = 8;
speaker_pitch = 3.0;
speaker_hole_d = 1.2;   // E11 hypothesis: 1.2 mm holes at 3 mm pitch

led_y = 8;
led_hole_d = 5.0;

button_y = -8;
button_spacing = 18;
button_cap_d = 12;
button_hole_d = button_cap_d + 2 * 0.3;
button_cap_h = 4.0;

mic_y = -52;
mic_hole_d = 2.4;

// ---------------------------------------------------------------- PTT (left side)
ptt_y = 12;
ptt_h = 42;
ptt_d = 20;
ptt_thickness = 4.0;
ptt_clearance = 0.3;

// ---------------------------------------------------------------- bottom USB-C
usb_w = 9.5;
usb_h = 3.4;

// ---------------------------------------------------------------- fasteners
screw_d = 2.4;
screw_boss_d = 7.0;
screw_inset_x = 13;
screw_inset_y = 8;
screw_positions = [
    [-(body_w / 2 - screw_inset_x), body_h / 2 - screw_inset_y],
    [body_w / 2 - screw_inset_x, body_h / 2 - screw_inset_y],
    [-(body_w / 2 - screw_inset_x), -(body_h / 2 - screw_inset_y)],
    [body_w / 2 - screw_inset_x, -(body_h / 2 - screw_inset_y)],
];
