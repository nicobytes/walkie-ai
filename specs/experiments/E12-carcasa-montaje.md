# E12 — Full case print and assembly

- **Status:** pending
- **Phase / needs:** Phase 3 — 3D printer + all hardware from E09/E10
- **Question:** Does the complete parametric OpenSCAD case assemble with the
  Pi 5, HAT, speaker, mic, battery and buttons, and hold up to daily use?
- **Hypothesis:** the case prints in ≤ 4 parts, assembles with screws only,
  has no rattle, speaker is audible at 75% volume, and PTT is comfortable for
  a 10 s hold.
- **Method:** export STL from `hardware/case/case.scad` (parameters from E11),
  print, assemble, run a 30 min conversation soak test, drop test from 1 m
  onto a hard floor (optional), measure case weight and hand feel.
- **Metrics:** `print_time_h`, `filament_g`, `parts_count`, `soak_failures`,
  `weight_g`
- **Decision rule:**
  - assembles with screws only, soak test passes → tag `hw-v1`.
  - any structural failure → update `config.scad` parameters and reprint the
    affected part only.
- **Depends on:** E09, E10, E11
- **Unblocks:** project v1 release, demo video, README photos.
