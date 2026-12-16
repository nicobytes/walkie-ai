// Walkie-ai case parameters (millimetres).
// Draft constants for E11 (test coupon) and E12 (full print); tune after printing.
// Keep in sync with panel/src/app/walkie-model.ts (viewer dimensions in cm).

$fn = 48;

// ---------------------------------------------------------------- body
body_w = 58;
body_h = 122;
body_d = 28;
corner_r = 7;
wall = 2.4;
front_depth = body_d / 2;
back_depth = body_d / 2;

// ---------------------------------------------------------------- front layout
// y = 0 is the vertical centre of the body.
speaker_y = 26;
speaker_cols = 9;
speaker_rows = 7;
speaker_pitch = 3.0;
speaker_hole_d = 1.2;   // E11 hypothesis: 1.2 mm holes at 3 mm pitch

led_y = 4;
led_hole_d = 5.0;

button_y = -12;
button_spacing = 17;
button_cap_d = 12;
button_hole_d = button_cap_d + 2 * 0.3;
button_cap_h = 4.0;

mic_y = -44;
mic_hole_d = 2.4;

// ---------------------------------------------------------------- PTT (left side)
ptt_y = 5;
ptt_h = 38;
ptt_d = 18;
ptt_thickness = 4.0;
ptt_clearance = 0.3;

// ---------------------------------------------------------------- bottom USB-C
usb_w = 9.5;
usb_h = 3.4;

// ---------------------------------------------------------------- fasteners
screw_d = 2.4;
screw_boss_d = 6.5;
screw_inset = 7;
screw_positions = [
    [body_w / 2 - screw_inset, body_h / 2 - screw_inset],
    [-(body_w / 2 - screw_inset), body_h / 2 - screw_inset],
    [body_w / 2 - screw_inset, -(body_h / 2 - screw_inset)],
    [-(body_w / 2 - screw_inset), -(body_h / 2 - screw_inset)],
];
