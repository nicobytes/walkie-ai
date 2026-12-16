// Viewer metadata for the CadQuery fidget-walkie STLs (mm -> cm scale 0.1).
// Meshes themselves come from panel/public/models/*.stl (just cad).

export interface WalkieModel {
  ledY: number;
  frontZ: number;
  floorY: number;
  backScrews: [number, number, number][];
  frontScrews: [number, number, number][];
}

export const WALKIE_MODEL: WalkieModel = {
  ledY: 3.4,
  frontZ: 2.1,
  floorY: -6.9,
  // Back-cover screws (mm, on the back face; meshes live inside the 0.1-scaled group).
  backScrews: [
    [-18, -12, -21.8],
    [18, -12, -21.8],
    [-18, -48, -21.8],
    [18, -48, -21.8],
  ],
  // Four small screws around the speaker ring on the front (mm).
  frontScrews: [
    [-25, 45, 19.4],
    [1, 45, 19.4],
    [-25, 19, 19.4],
    [1, 19, 19.4],
  ],
};

export const STATE_COLORS: Record<string, string> = {
  idle: '#60a5fa',
  listening: '#fbbf24',
  thinking: '#38bdf8',
  speaking: '#c084fc',
  swapping: '#fb923c',
  error: '#f87171',
  offline: '#94a3b8',
};

export const MODEL_COLORS: Record<string, string> = {
  'gemma3-1b': '#4ade80',
  'gemma4-e2b': '#60a5fa',
  'phi4-mini': '#c084fc',
};
