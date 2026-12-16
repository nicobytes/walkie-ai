# E11 — 3D-printed test coupon

- **Status:** pending
- **Phase / needs:** Phase 3 — 3D printer, chosen buttons/LED/speaker/HAT
- **Question:** Which printed tolerances make the parts fit without glue or
  post-processing?
- **Hypothesis:** a 0.2 mm nozzle-clearance / 0.3 mm press-fit works for
  button caps and LED bezel; speaker grille 1.2 mm holes at 3 mm pitch is
  acoustically fine; HAT needs 1 mm clearance above the USB/Ethernet stack.
- **Method:** print a single coupon plate with: 4 button holes at 0.1/0.2/0.3 mm
  clearances, speaker grille samples, LED window, mic port, a HAT standoff
  stack sample. Measure fit and try 3 button caps. Then print one case half at
  0.2 mm layers and check assembly.
- **Metrics:** `clearance_ok_mm`, `grille_ok`, `assembly_time_min`, `reprint_needed`
- **Decision rule:** choose the tightest clearance that assembles by hand
  without tools; record final values as constants in `hardware/case/config.scad`.
- **Unblocks:** E12 full case print; `hardware/case/` parameter defaults.
