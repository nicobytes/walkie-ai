// Dimensions in cm, mirroring hardware/case/config.scad (mm / 10).
// Layout: x = width, y = height, z = depth (front face at +z, camera at +z).

export interface WalkieModel {
  bodyW: number;
  bodyH: number;
  bodyD: number;
  cornerR: number;
  frontZ: number;
  faceW: number;
  faceH: number;
  faceDepth: number;
  faceZ: number;
  surfaceZ: number;
  speakerY: number;
  speakerCols: number;
  speakerRows: number;
  speakerPitch: number;
  speakerHoleR: number;
  speakerHoles: [number, number, number][];
  ledY: number;
  ledR: number;
  ledBezelR: number;
  buttonY: number;
  buttonXs: number[];
  buttonR: number;
  buttonH: number;
  micY: number;
  micR: number;
  pttY: number;
  pttH: number;
  pttD: number;
  pttT: number;
  pttX: number;
}

const speakerCols = 9;
const speakerRows = 7;
const speakerPitch = 0.3;
const speakerY = 2.6;
const frontZ = 1.4;
const faceZ = frontZ + 0.02;
const surfaceZ = faceZ + 0.09;

const speakerHoles: [number, number, number][] = [];
for (let ix = 0; ix < speakerCols; ix += 1) {
  for (let iy = 0; iy < speakerRows; iy += 1) {
    const x = (ix - (speakerCols - 1) / 2) * speakerPitch;
    const y = speakerY + (iy - (speakerRows - 1) / 2) * speakerPitch;
    speakerHoles.push([x, y, surfaceZ]);
  }
}

export const WALKIE_MODEL: WalkieModel = {
  bodyW: 5.8,
  bodyH: 12.2,
  bodyD: 2.8,
  cornerR: 0.7,
  frontZ,
  faceW: 5.2,
  faceH: 11.6,
  faceDepth: 0.14,
  faceZ,
  surfaceZ,
  speakerY,
  speakerCols,
  speakerRows,
  speakerPitch,
  speakerHoleR: 0.075,
  speakerHoles,
  ledY: 0.4,
  ledR: 0.21,
  ledBezelR: 0.32,
  buttonY: -1.2,
  buttonXs: [-1.7, 0, 1.7],
  buttonR: 0.58,
  buttonH: 0.34,
  micY: -4.4,
  micR: 0.12,
  pttY: 0.5,
  pttH: 3.8,
  pttD: 1.8,
  pttT: 0.55,
  pttX: -(5.8 / 2 + 0.22),
};

export const STATE_COLORS: Record<string, string> = {
  idle: '#4ade80',
  listening: '#fbbf24',
  thinking: '#38bdf8',
  speaking: '#c084fc',
  swapping: '#fb923c',
  error: '#f87171',
  offline: '#64748b',
};

export const MODEL_COLORS: Record<string, string> = {
  'gemma3-1b': '#4ade80',
  'gemma4-e2b': '#60a5fa',
  'phi4-mini': '#c084fc',
};
