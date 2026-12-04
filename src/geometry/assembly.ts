import * as T from 'three';
import {
  annularBolts,
  around,
  ball,
  child,
  cylinder,
  fasteners,
  instances,
  mechanism,
  mesh,
  packStatic,
  part,
  pipe,
  repeatRadially,
  ring,
  rod,
  rounded,
  tau,
  turned,
  v,
} from './primitives.ts';
import type { Axis, Mechanism, Palette, Surface, XYZ } from './primitives.ts';

type Station = [number, number, number];
const cutStart = 2.11,
  cutEnd = 5.92;

function castingPoint([x, h, w]: Station, angle: number, inset: number): XYZ {
  const facet = 1 + 0.022 * Math.cos(4 * angle) - 0.014 * Math.cos(7 * angle);
  return [x, Math.cos(angle) * (h - inset) * facet, Math.sin(angle) * (w - inset) * facet];
}
function casting(parent: T.Object3D, stations: Station[], p: Palette, from: number, to: number, role: Surface) {
  const faces: number[] = [],
    edges: number[] = [],
    uv: number[] = [];
  const tri = (target: number[], a: XYZ, b: XYZ, c: XYZ) => target.push(...a, ...b, ...c);
  const quad = (target: number[], a: XYZ, b: XYZ, c: XYZ, d: XYZ) => {
    tri(target, a, b, c);
    tri(target, a, c, d);
  };
  const steps = Math.ceil((to - from) * 12);
  for (let i = 0; i < stations.length - 1; i++) {
    const lo = stations[i],
      hi = stations[i + 1];
    for (let j = 0; j < steps; j++) {
      const a = from + ((to - from) * j) / steps,
        b = from + ((to - from) * (j + 1)) / steps;
      quad(faces, castingPoint(lo, a, 0), castingPoint(lo, b, 0), castingPoint(hi, b, 0), castingPoint(hi, a, 0));
      quad(
        faces,
        castingPoint(hi, a, 0.13),
        castingPoint(hi, b, 0.13),
        castingPoint(lo, b, 0.13),
        castingPoint(lo, a, 0.13),
      );
      if (i === 0)
        quad(
          edges,
          castingPoint(lo, b, 0),
          castingPoint(lo, a, 0),
          castingPoint(lo, a, 0.13),
          castingPoint(lo, b, 0.13),
        );
      if (i === stations.length - 2)
        quad(
          edges,
          castingPoint(hi, a, 0),
          castingPoint(hi, b, 0),
          castingPoint(hi, b, 0.13),
          castingPoint(hi, a, 0.13),
        );
    }
    quad(
      edges,
      castingPoint(lo, from, 0),
      castingPoint(hi, from, 0),
      castingPoint(hi, from, 0.13),
      castingPoint(lo, from, 0.13),
    );
    quad(
      edges,
      castingPoint(hi, to, 0),
      castingPoint(lo, to, 0),
      castingPoint(lo, to, 0.13),
      castingPoint(hi, to, 0.13),
    );
  }
  for (const [vertices, mat] of [
    [faces, p.cast],
    [edges, p.edge],
  ] as const) {
    const geo = new T.BufferGeometry();
    geo.setAttribute('position', new T.Float32BufferAttribute(vertices, 3));
    uv.length = 0;
    for (let j = 0; j < vertices.length; j += 3) uv.push(vertices[j] * 0.7, vertices[j + 1] + vertices[j + 2]);
    geo.setAttribute('uv', new T.Float32BufferAttribute(uv, 2));
    geo.computeVertexNormals();
    mesh(parent, geo, mat, [0, 0, 0], role);
  }
}
function housing(parent: T.Group, stations: Station[], p: Palette) {
  casting(parent, stations, p, cutStart, cutEnd, 'shell');
  casting(parent, stations, p, cutEnd, cutStart + tau, 'lid');
}
function flange(parent: T.Group, x: number, r: number, p: Palette) {
  for (const [a, b, s] of [
    [cutStart, cutEnd, 'shell'],
    [cutEnd, cutStart + tau, 'lid'],
  ] as const) {
    ring(parent, 'x', r, r - 0.14, 0.1, [x, 0, 0], p.edge, a, b, s);
    ring(parent, 'x', r + 0.012, r - 0.018, 0.019, [x - 0.044, 0, 0], p.dark, a, b, s);
    const points = Array.from({ length: 12 }, (_, i) => 0.25 + (i * tau) / 12)
      .filter((angle) => (angle >= cutStart && angle < cutEnd) === (s === 'shell'))
      .map((angle) => around('x', x - 0.055, r - 0.07, angle));
    fasteners(parent, 'x', points, 0.073, p, -1, s);
  }
}
function eye(parent: T.Group, x: number, y: number, z: number, r: number, p: Palette) {
  ring(parent, 'z', r, r * 0.49, 0.41, [x, y, z], p.cast);
  ring(parent, 'z', r * 0.56, r * 0.4, 0.425, [x, y, z], p.rubber);
  ring(parent, 'z', r * 0.41, r * 0.29, 0.44, [x, y, z], p.edge);
}
function gearTooth(
  axis: Axis,
  root: number,
  tip: number,
  width: number,
  toothCount: number,
  bevel: number,
  twist: number,
) {
  const coords: number[] = [];
  const period = tau / toothCount;
  const sections = [
    [-0.5, 0.75],
    [-0.35, 1],
    [0.18, 1],
    [0.5, 0.72],
  ];
  const points: XYZ[][] = sections.map(([s, k]) => {
    const lean = twist * period * s;
    const shift = bevel * s;
    return [
      [root + shift, -0.48],
      [tip + shift - 0.025, -0.25 * k],
      [tip + shift, 0.16 * k],
      [root + shift, 0.46],
    ].map(([r, a]) => around(axis, s * width, r, a * period + lean));
  });
  const quad = (a: XYZ, b: XYZ, c: XYZ, d: XYZ) => coords.push(...a, ...b, ...c, ...a, ...c, ...d);
  for (let s = 0; s < points.length - 1; s++)
    for (let i = 0; i < 4; i++) {
      const j = (i + 1) % 4;
      quad(points[s][i], points[s][j], points[s + 1][j], points[s + 1][i]);
    }
  quad(points[0][3], points[0][2], points[0][1], points[0][0]);
  quad(...(points[3] as [XYZ, XYZ, XYZ, XYZ]));
  const geo = new T.BufferGeometry();
  geo.setAttribute('position', new T.Float32BufferAttribute(coords, 3));
  geo.computeVertexNormals();
  return geo;
}
function teeth(
  parent: T.Group,
  axis: Axis,
  n: number,
  root: number,
  tip: number,
  width: number,
  p: Palette,
  bevel: number,
  twist: number,
) {
  return repeatRadially(
    parent,
    axis,
    n,
    gearTooth(axis, root, tip, width, n, bevel, twist),
    p.silver,
    [0, 0, 0],
    0.012,
  );
}
function bearings(
  parent: T.Group,
  axis: Axis,
  r: number,
  inner: number,
  p: Palette,
  model: Mechanism,
  kind: 'pinion' | 'diff',
  sign = 1,
) {
  ring(parent, axis, r, r - 0.066, 0.175, [0, 0, 0], p.silver);
  ring(parent, axis, inner + 0.067, inner, 0.205, [0, 0, 0], p.steel);
  const cage = child(parent),
    center = (r + inner) * 0.5;
  const rollerGeo = new T.CylinderGeometry((r - inner) * 0.26, (r - inner) * 0.3, 0.125, 12);
  const rotations = Array.from({ length: 16 }, (_, i) => {
    const a = (tau * i) / 16;
    const location = v(around(axis, 0, center, a));
    const ray = v(around(axis, sign, 0.2, a)).normalize();
    return new T.Matrix4().compose(
      location,
      new T.Quaternion().setFromUnitVectors(new T.Vector3(0, 1, 0), ray),
      new T.Vector3(1, 1, 1),
    );
  });
  instances(cage, rollerGeo, p.steel, rotations);
  ring(cage, axis, center + 0.019, center - 0.02, 0.018, around(axis, sign * 0.089, 0, 0), p.brass);
  const pits = child(parent);
  for (let i = 0; i < 13; i++) {
    const a = 0.7 + (i % 7) * 0.121 + (i % 3) * 0.013;
    const pit = ball(
      pits,
      0.015 + (i % 3) * 0.004,
      around(axis, sign * 0.091, r - 0.032 - (i % 2) * 0.013, a),
      p.recess,
    );
    pit.scale[axis] = 0.25;
  }
  const preloadRing = ring(
    parent,
    axis,
    r - 0.001,
    r - 0.064,
    0.034,
    around(axis, sign * 0.096, 0, 0),
    p.copper,
    0.38,
    2.4,
  );
  const reactionMaterial = new T.MeshBasicMaterial({ color: 0xe8aa51 });
  const reaction = child(parent);
  cylinder(reaction, 'y', 0.015, 0.23, [0, 0.115, 0], reactionMaterial, 8);
  cylinder(reaction, 'y', 0.057, 0.112, [0, 0.28, 0], reactionMaterial, 10, 0);
  const bearingBase = kind === 'pinion' ? new T.Vector3(0.58, 0.84, 0.21) : new T.Vector3(0.2, 0.84, 0.58);
  const direction = new T.Vector3();
  model.updates.push((f, _e, fault, mode) => {
    cage.rotation[axis] = (kind === 'pinion' ? -f.pinionAngle : f.carrierAngle) * 0.42;
    pits.visible = fault === (kind === 'pinion' ? 'pinion-wear' : 'carrier-wear');
    const preloaded = kind === 'pinion' && fault === 'preload';
    preloadRing.visible = preloaded;
    cage.position[axis] = preloaded ? sign * 0.045 : 0;
    direction.copy(bearingBase);
    direction[axis] *= Math.sign(f.rearLoad) || 1;
    direction.normalize();
    reaction.visible = mode === 'simulation' && Math.abs(f.rearLoad) > 0.012;
    reaction.position.copy(direction).multiplyScalar(r + 0.04);
    reaction.quaternion.setFromUnitVectors(new T.Vector3(0, 1, 0), direction);
    reaction.scale.setScalar(0.87 + 0.77 * Math.abs(f.rearLoad));
    reactionMaterial.color.setHex(f.rearLoad < 0 ? 0x79cef6 : 0xe8aa51);
  });
}
function pads(parent: T.Group, axis: Axis, rad: number, p: Palette) {
  const slots = new T.BoxGeometry(0.012, 0.102, 0.014);
  repeatRadially(parent, axis, 36, slots, p.recess, [0.029, rad, 0], 0.025);
}
function addClutch(model: Mechanism, p: Palette) {
  const body = part(model, 'clutch', [-1.59, 0, 0], [-0.9, 0, 0], [0, 0.82, -0.45]);
  housing(
    body,
    [
      [-1.0, 0.48, 0.49],
      [-0.96, 0.55, 0.54],
      [-0.76, 0.6, 0.6],
      [-0.63, 0.76, 0.75],
      [-0.52, 0.91, 0.89],
      [-0.33, 0.96, 0.95],
      [0.67, 1.0, 0.98],
      [0.91, 0.89, 0.9],
      [1.01, 0.86, 0.86],
    ],
    p,
  );
  flange(body, 0.79, 1.015, p);
  flange(body, -0.49, 0.96, p);
  for (let j = 0; j < 9; j++) {
    const a = cutStart + 0.12 + (j * (cutEnd - cutStart - 0.26)) / 8;
    const outer = (x: number, r: number) => around('x', x, r, a);
    const rib = rod(body, outer(-0.57, 0.88), outer(0.67, 0.98), 0.043, p.cast, 6);
    rib.userData.shell = 'shell';
  }
  const shaft = part(model, 'input-shaft', [-2.3, 0, 0], [-1.6, 0, 0], [-0.72, 0.27, 0.1]);
  const drive = child(shaft);
  turned(
    drive,
    'x',
    [
      [-1.24, 0.05],
      [-1.24, 0.16],
      [-1.2, 0.19],
      [-1.06, 0.19],
      [-1.0, 0.26],
      [-0.67, 0.26],
      [-0.61, 0.34],
      [-0.38, 0.34],
      [-0.3, 0.24],
      [-0.065, 0.24],
      [-0.044, 0.3],
      [0.004, 0.3],
      [0.005, 0.05],
    ],
    p.shaft,
  );
  ring(drive, 'x', 0.846, 0.24, 0.055, [-0.1, 0, 0], p.gear);
  for (let i = 0; i < 6; i++) {
    const a = (i * tau) / 6 + 0.08;
    const rib = rounded(drive, [1.49, 0.042, 0.085], around('x', 0.628, 0.841, a), p.gear, 0.016);
    rib.rotation.x = a;
  }
  ring(drive, 'x', 0.53, 0.19, 0.14, [-0.76, 0, 0], p.dark);
  ring(drive, 'x', 0.51, 0.22, 0.039, [-0.845, 0, 0], p.edge);
  annularBolts(drive, 'x', 6, -0.875, 0.39, 0.075, p, 0.2, -1);
  for (let i = 0; i < 10; i++) ring(drive, 'x', 0.19, 0.17, 0.009, [-1.2 + i * 0.015, 0, 0], p.dark);
  repeatRadially(drive, 'x', 22, new T.BoxGeometry(0.2, 0.027, 0.034), p.silver, [-1.07, 0.19, 0]);
  const se = part(model, 'seal', [-2.53, 0, 0], [-1.22, 0.08, 0], [0, 0.36, 0.16]);
  ring(se, 'x', 0.418, 0.255, 0.085, [0, 0, 0], p.rubber);
  ring(se, 'x', 0.355, 0.268, 0.026, [-0.061, 0, 0], p.black);
  const oilDrop = ball(se, 0.089, [-0.04, -0.44, 0.21], p.oil);
  oilDrop.scale.y = 1.65;
  const pack = part(model, 'clutch-pack', [-1.53, 0, 0], [-0.78, 0.16, 0], [0, 0.71, 0.24]);
  const row: { g: T.Group; x: number; input: boolean; wear: T.Group | null }[] = [];
  for (let i = 0; i < 13; i++) {
    const x = (i - 6) * 0.085;
    const input = i % 2 === 0;
    const plateId = i === 6 ? 'friction-disc' : i === 7 ? 'steel-disc' : null;
    const parent = plateId ? part(model, plateId, [-1.53, 0, 0], [-0.78, 0.16, 0], [x, 0.67, 0.29]) : pack;
    const g = child(parent, [x, 0, 0]);
    const outer = input ? 0.805 : 0.77;
    ring(g, 'x', outer, input ? 0.454 : 0.393, 0.052, [0, 0, 0], input ? p.copper : p.silver);
    const wear = input ? child(g) : null;
    if (wear) {
      for (const [j, start] of [0.45, 2.39, 4.62].entries()) {
        const end = start + 0.54 - j * 0.07;
        for (const side of [-1, 1]) {
          ring(wear, 'x', 0.73, 0.6, 0.001, [side * 0.0392, 0, 0], p.gear, start, end);
          ring(wear, 'x', 0.69, 0.674, 0.001, [side * 0.04, 0, 0], p.recess, start + 0.04, end - 0.06);
        }
        ring(wear, 'x', 0.807, 0.794, 0.048, [0, 0, 0], p.dark, start, end);
      }
      packStatic(wear);
    }
    if (input) {
      ring(g, 'x', 0.75, 0.54, 0.015, [0.031, 0, 0], p.brass);
      ring(g, 'x', 0.75, 0.54, 0.015, [-0.031, 0, 0], p.brass);
      pads(g, 'x', 0.674, p);
      repeatRadially(g, 'x', 18, new T.BoxGeometry(0.049, 0.085, 0.093), p.copper, [0, 0.806, 0]);
    } else {
      repeatRadially(g, 'x', 16, new T.BoxGeometry(0.052, 0.083, 0.079), p.gear, [0, 0.391, 0]);
    }
    row.push({ g, x, input, wear });
    packStatic(g);
  }
  const pistonTravel = 1.02 * (1.13 - 0.76);
  const piston = part(model, 'piston', [-2.24, 0, 0], [-1.2, 0.2, 0], [0, 0.63, 0]);
  const plunger = child(piston);
  ring(plunger, 'x', 0.794, 0.382, 0.115, [0, 0, 0], p.silver);
  ring(plunger, 'x', 0.755, 0.39, 0.043, [-0.07, 0, 0], p.dark);
  ring(plunger, 'x', 0.75, 0.46, 0.028, [-0.103, 0, 0], p.brass);
  for (const [x, travel, moving] of [
    [-2.17, -1.35, true],
    [-0.905, -0.19, false],
  ] as const) {
    const support = part(model, 'thrust-bearing', [x, 0, 0], [travel, 0.2, 0], [0, 0.57, 0.18]);
    const thrust = child(support);
    model.updates.push((f) => {
      thrust.position.x = moving ? pistonTravel * f.stroke : 0;
    });
    ring(thrust, 'x', 0.7, 0.5, 0.016, [0, 0, 0], p.gear);
    repeatRadially(thrust, 'x', 28, new T.CylinderGeometry(0.012, 0.012, 0.132, 8), p.steel, [0.018, 0.6, 0]);
  }
  const pump = part(model, 'pump', [-1.5, -0.6, 0.95], [-0.12, -0.56, 0.77], [0, 0.13, 0.12]);
  turned(
    pump,
    'x',
    [
      [-0.64, 0.04],
      [-0.64, 0.215],
      [-0.58, 0.25],
      [-0.51, 0.25],
      [-0.46, 0.235],
      [0.28, 0.235],
      [0.36, 0.25],
      [0.41, 0.235],
      [0.51, 0.175],
      [0.6, 0.175],
      [0.61, 0.02],
    ],
    p.black,
  );
  ring(pump, 'x', 0.25, 0.23, 0.34, [0.2, 0, 0], p.silver);
  ring(pump, 'x', 0.257, 0.23, 0.043, [0.4, 0, 0], p.edge);
  ring(pump, 'x', 0.259, 0.225, 0.06, [-0.39, 0, 0], p.dark);
  const pumpImpeller = child(pump, [-0.63, 0, 0]);
  cylinder(pumpImpeller, 'x', 0.174, 0.024, [0, 0, 0], p.gear);
  repeatRadially(
    pumpImpeller,
    'x',
    5,
    new T.CylinderGeometry(0.026, 0.026, 0.08, 12).rotateZ(Math.PI / 2),
    p.brass,
    [-0.042, 0.113, 0],
  );
  rounded(pump, [0.36, 0.22, 0.26], [-0.31, 0.19, 0.09], p.black, 0.046);
  for (const x of [-0.36, 0.34]) {
    rod(pump, [x, 0.04, -0.49], [x, 0.02, -0.17], 0.09, p.cast);
    fasteners(pump, 'z', [[x, 0.1, 0.18]], 0.068, p);
  }
  const valve = part(model, 'valve', [-0.76, 0.55, -0.67], [0, 0.8, -0.29], [0, 0.16, 0]);
  cylinder(valve, 'y', 0.106, 0.22, [0, 0, 0], p.brass, 6);
  cylinder(valve, 'y', 0.078, 0.12, [0, 0.135, 0], p.dark);
  const ecu = part(model, 'ecu', [-1.08, 0.26, -0.97], [0.05, 0.58, -0.58], [0, 0.33, 0.06]);
  rounded(ecu, [0.96, 0.23, 0.63], [0, 0, 0], p.black);
  rounded(ecu, [0.87, 0.036, 0.55], [0, 0.125, 0], p.gear, 0.02);
  for (let i = 0; i < 8; i++) rounded(ecu, [0.055, 0.056, 0.46], [-0.335 + i * 0.095, 0.15, -0.015], p.dark, 0.014);
  rounded(ecu, [0.29, 0.19, 0.23], [-0.31, -0.01, 0.39], p.black, 0.025);
  pipe(
    body,
    [
      [-0.6, -0.33, 1.0],
      [-0.85, -0.08, 0.86],
      [-0.84, 0.51, 0.52],
      [-0.64, 0.9, -0.35],
      [0.12, 0.52, -0.92],
    ],
    0.032,
    p.rubber,
  );
  const hydraulic = child(body);
  pipe(
    hydraulic,
    [
      [-0.03, -0.5, 0.73],
      [-0.12, -0.68, 0.58],
      [-0.5, -0.66, 0.34],
      [-0.58, -0.47, 0.27],
    ],
    0.032,
    p.fluid,
  );
  const pulse = ball(hydraulic, 0.054, [-0.12, -0.67, 0.58], p.fluid);
  model.updates.push((f, e, fault) => {
    drive.rotation.x = -f.inputAngle;
    row.forEach(({ g, x, input, wear }) => {
      g.position.x = x * (1.13 + 1.52 * e) + (0.51 - x) * (1.13 - 0.76) * f.stroke;
      g.rotation.x = input ? -f.inputAngle : -f.pinionAngle;
      if (wear) wear.visible = fault === 'clutch-wear';
    });
    plunger.position.x = pistonTravel * f.stroke;
    pumpImpeller.rotation.x = f.pumpAngle;
    hydraulic.visible = f.pressure > 0.015;
    pulse.scale.setScalar(0.5 + 0.5 * f.pressure);
    oilDrop.visible = fault === 'seal-leak';
  });
}
function addDrive(model: Mechanism, p: Palette) {
  const body = part(model, 'housing', [0, 0, 0], [0.23, -0.35, 0], [2.1, 0.6, -0.49]);
  const stations: Station[] = [
    [-0.6, 0.85, 0.84],
    [-0.48, 0.98, 0.94],
    [-0.31, 1.0, 0.95],
    [0.13, 1.07, 0.99],
    [0.4, 1.23, 1.04],
    [0.76, 1.3, 1.1],
    [1.13, 1.37, 1.14],
    [1.8, 1.34, 1.13],
    [2.2, 1.24, 1.04],
    [2.53, 1.01, 0.91],
    [2.7, 0.7, 0.68],
    [2.75, 0.51, 0.52],
  ];
  housing(body, stations, p);
  flange(body, -0.44, 0.99, p);
  for (const angle of [2.25, 2.6, 3.02, 3.53, 4.01, 4.47, 5.05, 5.6]) {
    const pts = stations.slice(2, -1).map((st) => castingPoint(st, angle, -0.012));
    const rib = pipe(body, pts, 0.055, p.cast);
    rib.userData.shell = 'shell';
  }
  for (const x of [0.56, 1.09, 1.63, 2.0]) {
    const station = stations.reduce((best, s) => (Math.abs(s[0] - x) < Math.abs(best[0] - x) ? s : best), stations[0]);
    const pts = Array.from({ length: 12 }, (_, i) =>
      castingPoint(
        [x, station[1] + 0.014, station[2] + 0.01],
        cutStart + 0.03 + (i * (cutEnd - cutStart - 0.07)) / 11,
        0,
      ),
    );
    const rib = pipe(body, pts, 0.049, p.cast);
    rib.userData.shell = 'shell';
  }
  for (const [x, y, z, rx, ry] of [
    [1.94, 1.18, -0.59, 1.6, 0.8],
    [2.59, -0.7, 0.65, 2.07, -0.55],
    [-0.39, -0.87, 0.58, -0.04, -0.69],
  ]) {
    eye(body, x, y, z, 0.236, p);
    rod(body, [rx, ry, z - 0.13], [x, y - 0.12, z - 0.13], 0.145, p.cast, 7);
  }
  const fill = child(body, [2.34, -0.22, 0.82]);
  cylinder(fill, 'z', 0.116, 0.08, [0, 0, 0], p.edge, 6);
  cylinder(fill, 'z', 0.058, 0.008, [0, 0, 0.043], p.recess, 6);
  const pinion = part(model, 'pinion', [-0.01, 0, 0], [0.24, 0.26, 0.04], [0.23, 0.3, 0.21]);
  const spin = child(pinion);
  turned(
    spin,
    'x',
    [
      [-2.1, 0.03],
      [-2.1, 0.354],
      [-2.06, 0.39],
      [-0.97, 0.39],
      [-0.92, 0.3],
      [-0.65, 0.3],
      [-0.58, 0.35],
      [-0.43, 0.35],
      [-0.36, 0.26],
      [-0.01, 0.26],
      [0.025, 0.41],
      [0.23, 0.53],
      [0.35, 0.48],
      [0.38, 0.04],
    ],
    p.shaft,
  );
  const head = child(spin, [0.19, 0, 0]);
  teeth(head, 'x', 20, 0.422, 0.52, 0.28, p, -0.085, -0.98);
  for (const x of [-0.75, -0.69, -0.63]) ring(spin, 'x', 0.329, 0.3, 0.022, [x, 0, 0], p.edge);
  for (const [i, x] of [-0.35, -0.03].entries()) {
    const b = part(model, 'pinion-bearing', [x, 0, 0], [0.2 + i * 0.16, 0.46 + i * 0.07, 0.1], [0, 0.38, 0.12]);
    bearings(b, 'x', 0.52, 0.288, p, model, 'pinion', i === 0 ? -1 : 1);
  }
  const cx = 1.31;
  const crown = part(model, 'ring-gear', [cx, 0, -0.48], [0.2, 0.5, -0.8], [0, 0.94, 0.02]);
  const ringSpin = child(crown);
  turned(
    ringSpin,
    'z',
    [
      [-0.16, 0.57],
      [-0.16, 0.85],
      [-0.13, 0.97],
      [-0.07, 1.025],
      [0.04, 1.029],
      [0.085, 0.988],
      [0.195, 0.9],
      [0.1, 0.74],
      [0.05, 0.63],
      [0.05, 0.57],
      [-0.16, 0.57],
    ],
    p.gear,
  );
  const flank = child(ringSpin, [0, 0, 0.076]);
  const crownTeeth = teeth(flank, 'z', 34, 0.917, 1.069, 0.19, p, -0.12, -1.09);
  annularBolts(ringSpin, 'z', 10, 0.099, 0.742, 0.073, p, 0.21);
  ring(ringSpin, 'z', 0.82, 0.8, 0.021, [0, 0, 0.104], p.silver);
  const damagedTooth = new T.Matrix4();
  crownTeeth.getMatrixAt(4, damagedTooth);
  const clipped = damagedTooth.clone().multiply(new T.Matrix4().makeScale(0.956, 0.956, 0.35));
  const ca = part(model, 'differential', [cx, 0, 0], [0.38, 0.29, 0.4], [0.2, 0.39, 0.28]);
  const carrier = child(ca);
  for (const s of [-1, 1]) {
    const side = child(carrier, [0, 0, s * 0.4]);
    ring(side, 'z', s < 0 ? 0.75 : 0.54, 0.27, 0.16, [0, 0, 0], p.gear);
    ring(side, 'z', 0.388, 0.23, 0.22, [0, 0, s * 0.12], p.silver);
  }
  for (let i = 0; i < 3; i++) {
    const a = 0.63 + (tau * i) / 3;
    const lo = around('z', -0.34, 0.65, a),
      hi = around('z', 0.39, 0.465, a + 0.46);
    const arc = pipe(
      carrier,
      [lo, around('z', -0.13, 0.684, a + 0.13), around('z', 0.15, 0.637, a + 0.3), hi],
      0.093,
      p.gear,
    );
    arc.scale.setScalar(1);
  }
  const crossPin = rod(carrier, [0, -0.5, 0], [0, 0.5, 0], 0.067, p.edge);
  crossPin.rotation.y = 0;
  const spiders: T.Group[] = [];
  for (const sign of [-1, 1]) {
    const s = child(carrier, [0, sign * 0.27, 0]);
    turned(
      s,
      'y',
      [
        [-0.09, 0.05],
        [-0.09, 0.24],
        [0.09, 0.17],
        [0.09, 0.05],
        [-0.09, 0.05],
      ],
      p.gear,
    );
    teeth(s, 'y', 12, 0.16, 0.231, 0.14, p, -0.065, 0.1);
    if (sign < 0) s.rotation.z = Math.PI;
    spiders.push(s);
  }
  const sides: T.Group[] = [];
  for (const sign of [-1, 1]) {
    const s = child(ca, [0, 0, sign * 0.22]);
    cylinder(s, 'z', 0.28, 0.15, [0, 0, 0], p.gear, 32, 0.205);
    teeth(s, 'z', 16, 0.213, 0.303, 0.16, p, -sign * 0.066, 0.16);
    sides.push(s);
    const shaft = child(s, [0, 0, sign * 0.52]);
    turned(
      shaft,
      'z',
      [
        [-0.58, 0.05],
        [-0.58, 0.175],
        [-0.48, 0.19],
        [0.33, 0.19],
        [0.38, 0.23],
        [0.56, 0.23],
        [0.6, 0.16],
        [0.6, 0.05],
      ],
      p.shaft,
    );
    repeatRadially(shaft, 'z', 18, new T.BoxGeometry(0.04, 0.026, 0.17), p.edge, [0.211, 0, sign * 0.48]);
    const bc = part(model, 'diff-bearing', [cx, 0, sign * 0.72], [0.43, 0.34, sign * 1.32], [0.22, 0.18, 0]);
    bearings(bc, 'z', 0.42, 0.241, p, model, 'diff', sign);
  }
  const oil = part(model, 'housing', [1.12, -0.94, 0.04], [0.23, -0.35, 0]);
  const pool = ball(oil, 0.77, [0, 0, 0], p.oil);
  pool.scale.set(1.15, 0.23, 0.89);
  const marks = child(body, [cx, 0, -0.48]);
  const spot = ball(marks, 0.085, [-0.97, 0.045, 0.12], p.red);
  spot.scale.x = 0.31;
  const contactMaterial = new T.MeshBasicMaterial({ color: 0xe8aa51 });
  const contact = ball(marks, 0.106, [-0.99, 0, 0.13], contactMaterial);
  contact.scale.set(0.43, 1, 0.67);
  const freePlay = child(crown, [0, 0, 0.18]);
  const rangeMaterial = new T.MeshBasicMaterial({ color: 0xff8556 });
  const firstLimit = 2.1;
  const secondLimit = 2.36;
  ring(freePlay, 'z', 1.14, 1.105, 0.024, [0, 0, 0], rangeMaterial, firstLimit, secondLimit);
  for (const limit of [firstLimit, secondLimit]) {
    rod(freePlay, around('z', 0, 1.03, limit), around('z', 0, 1.19, limit), 0.014, rangeMaterial);
  }
  let toothIsDamaged = false;
  model.updates.push((f, _e, fault, mode) => {
    spin.rotation.x = -f.pinionAngle;
    spin.position.y = fault === 'gear-mesh' ? 0.055 : 0;
    freePlay.visible = fault === 'backlash';
    ringSpin.rotation.z = f.carrierAngle;
    carrier.rotation.z = f.carrierAngle;
    sides[0].rotation.z = f.rightAngle;
    sides[1].rotation.z = f.leftAngle;
    spiders[0].rotation.y = -f.spiderAngle;
    spiders[1].rotation.y = f.spiderAngle;
    const damage = fault === 'chipped-tooth';
    if (damage !== toothIsDamaged) {
      crownTeeth.setMatrixAt(4, damage ? clipped : damagedTooth);
      crownTeeth.instanceMatrix.needsUpdate = true;
      toothIsDamaged = damage;
    }
    pool.visible = mode === 'faults';
    pool.position.y = fault === 'low-oil' ? -0.15 : 0;
    pool.scale.set(
      fault === 'low-oil' ? 0.62 : 1.15,
      fault === 'low-oil' ? 0.045 : 0.18,
      fault === 'low-oil' ? 0.57 : 0.89,
    );
    const load = Math.abs(f.rearLoad);
    contact.visible = mode === 'simulation' && load > 0.012;
    contact.position.y = f.rearLoad < 0 ? -0.105 : 0.105;
    contact.scale.set(0.35 + load * 0.32, 0.82 + load, 0.56 + load * 0.25);
    contactMaterial.color.setHex(f.rearLoad < 0 ? 0x79cef6 : 0xe8aa51);
    spot.visible = fault === 'gear-mesh';
  });
}
export function buildAssembly(p: Palette) {
  const m = mechanism();
  addClutch(m, p);
  addDrive(m, p);
  for (const component of m.parts) packStatic(component.group);
  return m;
}
