import * as T from 'three/webgpu';
import {
  annularBolts,
  around,
  child,
  cylinder,
  fasteners,
  mechanism,
  mesh,
  packStatic,
  part,
  repeatRadially,
  ring,
  rod,
  rounded,
  tau,
  turned,
  v,
} from './primitives.ts';
import type { Mechanism, Palette, XYZ } from './primitives.ts';

export const frontAxleX = -3.32;
export const rearAxleX = 3.05;
export const wheelTrack = 1.93;
const forward = frontAxleX;
const rear = rearAxleX;
const track = wheelTrack;
function powertrain(m: Mechanism, p: Palette) {
  const engine = part(m, 'engine', [forward - 0.14, 0.43, -0.25], [0, 0, 0], [-0.18, 0.65, 0]);
  rounded(engine, [1.13, 0.93, 1.58], [0, 0, 0], p.cast, 0.15);
  rounded(engine, [1.12, 0.21, 1.63], [-0.03, 0.55, 0], p.black, 0.08);
  rounded(engine, [0.86, 0.09, 1.31], [-0.045, 0.69, 0], p.dark, 0.05);
  for (let j = 0; j < 4; j++) {
    const z = -0.57 + j * 0.38;
    rounded(engine, [0.58, 0.095, 0.078], [-0.01, 0.736, z], p.gear, 0.035);
    cylinder(engine, 'y', 0.105, 0.07, [0.36, 0.67, z], p.black);
    const pipe = rod(engine, [-0.45, 0.25, z], [-0.66, -0.11, z + 0.05], 0.09, p.silver);
    pipe.receiveShadow = true;
  }
  fasteners(
    engine,
    'y',
    [
      [0.43, 0.68, 0.62],
      [0.43, 0.68, -0.62],
      [-0.43, 0.68, 0.62],
      [-0.43, 0.68, -0.62],
    ],
    0.05,
    p,
  );
  const crank = child(engine, [0, -0.22, -0.86]);
  cylinder(crank, 'z', 0.248, 0.15, [0, 0, 0], p.gear);
  annularBolts(crank, 'z', 4, -0.09, 0.15, 0.034, p, 0, -1);
  const gearbox = part(m, 'gearbox', [forward, 0.04, 0.83], [0, 0, 0], [0, 0.36, 0]);
  turned(
    gearbox,
    'z',
    [
      [-0.39, 0.08],
      [-0.39, 0.51],
      [-0.3, 0.57],
      [-0.2, 0.58],
      [0.05, 0.51],
      [0.29, 0.45],
      [0.38, 0.34],
      [0.43, 0.18],
      [0.43, 0.08],
    ],
    p.cast,
  );
  ring(gearbox, 'z', 0.57, 0.49, 0.075, [0, 0, -0.28], p.silver);
  for (let k = 0; k < 8; k++) {
    const a = (tau * k) / 8;
    rod(gearbox, around('z', -0.17, 0.54, a), around('z', 0.3, 0.42, a), 0.031, p.silver, 8);
  }
  const diff = part(m, 'front-diff', [forward + 0.26, -0.16, 0.47], [0, 0, 0], [0.18, 0.24, 0.22]);
  cylinder(diff, 'z', 0.32, 0.73, [0, 0, 0], p.gear, 36);
  ring(diff, 'z', 0.35, 0.26, 0.07, [0, 0, 0.26], p.edge);
  const pto = part(m, 'pto', [forward + 0.49, -0.13, 0.04], [0, 0, 0], [0.12, 0.29, 0.1]);
  rounded(pto, [0.6, 0.53, 0.57], [0, 0, 0], p.cast, 0.18);
  ring(pto, 'x', 0.32, 0.18, 0.12, [0.26, 0, 0], p.edge);
  annularBolts(pto, 'x', 6, 0.32, 0.245, 0.035, p);
  m.updates.push((f) => {
    crank.rotation.z = f.engineAngle;
  });
}
function wheelset(m: Mechanism, p: Palette, x: number, front: boolean) {
  for (const sign of [-1, 1]) {
    const center = part(m, 'wheels', [x, -0.16, sign * track], [0, 0, 0], [0.2, 0.57, 0]);
    if (!front) center.userData.exhibitPick = 'rear-axle';
    const steering = child(center),
      rim = child(steering);
    const profile = [
      [-0.238, 0.47],
      [-0.248, 0.54],
      [-0.218, 0.64],
      [-0.184, 0.7],
      [-0.132, 0.725],
      [0.132, 0.725],
      [0.184, 0.7],
      [0.218, 0.64],
      [0.248, 0.54],
      [0.238, 0.47],
      [-0.238, 0.47],
    ];
    turned(rim, 'z', profile, p.rubber);
    ring(rim, 'z', 0.495, 0.415, 0.45, [0, 0, 0], p.silver);
    cylinder(rim, 'z', 0.16, 0.11, [0, 0, 0.14 * sign], p.gear);
    for (const z of [-0.115, 0, 0.115]) {
      ring(rim, 'z', 0.728, 0.716, 0.02, [0, 0, z], p.recess);
    }
    const rib = new T.BoxGeometry(0.009, 0.073, 0.14).rotateX(-0.37);
    repeatRadially(rim, 'z', 60, rib, p.black, [0.717, 0, -0.13]);
    repeatRadially(rim, 'z', 60, rib, p.black, [0.717, 0, 0.13], 0.035);
    const spoke = new T.BoxGeometry(0.309, 0.062, 0.077).rotateZ(0.21);
    repeatRadially(rim, 'z', 10, spoke, p.silver, [0.29, 0, sign * 0.145], 0.01);
    annularBolts(rim, 'z', 5, sign * 0.215, 0.111, 0.032, p, 0, sign);
    const shafts = part(m, 'halfshafts', [x, -0.16, 0]);
    const spin = child(shafts);
    cylinder(spin, 'z', 0.069, 1.32, [0, 0, sign * 1.11], p.shaft);
    for (const c of [0.6, 1.64]) {
      for (let k = 0; k < 5; k++)
        ring(spin, 'z', 0.137 - (k % 2) * 0.02, 0.062, 0.056, [0, 0, sign * (c + (k - 2) * 0.047)], p.rubber);
    }
    m.updates.push((f) => {
      const angle = front ? (sign > 0 ? f.frontLeftAngle : f.frontRightAngle) : sign > 0 ? f.leftAngle : f.rightAngle;
      rim.rotation.z = spin.rotation.z = angle;
      steering.rotation.y = front ? ((f.steering / 15) * Math.PI) / 180 : 0;
    });
    packStatic(rim);
  }
}
function rearAxle(m: Mechanism, p: Palette) {
  const shell = part(m, 'housing', [rear, -0.16, 0], [0, 0, 0], [0.3, 0.34, 0.3]);
  rounded(shell, [1.05, 0.8, 0.85], [0, 0, 0], p.cast, 0.255);
  ring(shell, 'z', 0.4, 0.3, 0.13, [0.025, 0, 0.36], p.edge);
  annularBolts(shell, 'z', 7, 0.43, 0.342, 0.04, p, 0.2);
  for (let i = 0; i < 5; i++) rounded(shell, [0.047, 0.64, 0.79], [-0.28 + i * 0.13, -0.036, 0], p.gear, 0.14);
  const clutch = part(m, 'clutch', [rear - 0.7, -0.16, 0], [0, 0, 0], [0, 0.3, 0]);
  turned(
    clutch,
    'x',
    [
      [-0.3, 0.04],
      [-0.3, 0.21],
      [-0.23, 0.31],
      [-0.15, 0.33],
      [0.26, 0.34],
      [0.29, 0.27],
      [0.29, 0.04],
    ],
    p.silver,
  );
  ring(clutch, 'x', 0.343, 0.31, 0.053, [0.14, 0, 0], p.dark);
  annularBolts(clutch, 'x', 8, -0.22, 0.27, 0.037, p, 0.12, -1);
  const sh = part(m, 'propshaft', [0, -0.16, 0.04], [0, 0, 0], [0, 0.08, 0]);
  const spin = child(sh);
  for (const [a, b] of [
    [forward + 0.79, -0.2],
    [-0.02, rear - 0.98],
  ]) {
    cylinder(spin, 'x', 0.093, b - a, [(a + b) / 2, 0, 0], p.shaft);
    for (const x of [a + 0.07, b - 0.07]) ring(spin, 'x', 0.117, 0.091, 0.09, [x, 0, 0], p.silver);
    rounded(spin, [0.22, 0.011, 0.04], [(a + b) / 2, 0.094, 0.022], p.edge, 0.007);
  }
  const flex = part(m, 'flex-disc', [rear - 1.04, -0.16, 0.04]);
  const joint = child(flex);
  ring(joint, 'x', 0.213, 0.092, 0.12, [0, 0, 0], p.rubber);
  annularBolts(joint, 'x', 6, 0.077, 0.154, 0.035, p);
  const sup = part(m, 'support', [-0.14, -0.16, 0.04], [0, 0, 0], [0, 0.2, 0]);
  ring(sup, 'x', 0.208, 0.114, 0.15, [0, 0, 0], p.rubber);
  ring(sup, 'x', 0.238, 0.194, 0.14, [0, 0, 0], p.silver);
  rounded(sup, [0.15, 0.12, 0.65], [0, -0.18, 0], p.dark, 0.033);
  const diff = part(m, 'differential', [rear + 0.01, -0.16, 0], [0, 0, 0], [0, 0, 0.46]);
  const side = child(diff);
  cylinder(side, 'z', 0.197, 1.03, [0, 0, 0], p.shaft);
  m.updates.push((f) => {
    joint.rotation.x = spin.rotation.x = -f.inputAngle;
    side.rotation.z = f.carrierAngle;
  });
}
function flows(m: Mechanism) {
  const blue = new T.MeshBasicMaterial({ color: 0x7ed9ff });
  const warm = new T.MeshBasicMaterial({ color: 0xffc56e });
  const paths: [XYZ[], boolean][] = [
    [
      [
        [forward, 0.48, -0.4],
        [forward, 0.48, 0.66],
        [forward, 0.13, 0.82],
      ],
      false,
    ],
    ...[-1, 1].map(
      (sign) =>
        [
          [
            [forward, 0.11, 0.48],
            [forward, 0.11, sign * 1.18],
            [forward, 0.11, sign * 1.81],
          ],
          false,
        ] as [XYZ[], boolean],
    ),
    [
      [
        [forward + 0.28, 0.11, 0.38],
        [forward + 0.7, 0.12, 0.04],
        [rear - 0.62, 0.12, 0.04],
        [rear, 0.28, 0.04],
      ],
      true,
    ],
    ...[-1, 1].map(
      (sign) =>
        [
          [
            [rear, 0.28, 0.04],
            [rear, 0.14, sign * 0.68],
            [rear, 0.13, sign * 1.82],
          ],
          true,
        ] as [XYZ[], boolean],
    ),
  ];
  for (const [points, isRear] of paths) {
    const curve = new T.CurvePath<T.Vector3>();
    for (let j = 1; j < points.length; j++) curve.add(new T.LineCurve3(v(points[j - 1]), v(points[j])));
    const group = child(m.root);
    group.userData.flow = true;
    const line = new T.Line(
      new T.BufferGeometry().setFromPoints(curve.getPoints(35)),
      new T.LineBasicMaterial({ color: isRear ? 0xc88b43 : 0x429bc0, transparent: true, opacity: 0.66 }),
    );
    group.add(line);
    const count = Math.max(2, Math.round(curve.getLength() * 2.15));
    const dots = Array.from({ length: count }, () =>
      mesh(group, new T.SphereGeometry(0.036, 9, 6), isRear ? warm : blue),
    );
    m.updates.push((f) => {
      const load = isRear ? f.rearLoad : f.frontLoad;
      group.visible = Math.abs(load) > 0.019;
      for (let i = 0; i < count; i++) {
        const fraction = T.MathUtils.euclideanModulo(i / count + f.carrierAngle * 0.07 * Math.sign(load), 1);
        dots[i].position.copy(curve.getPointAt(fraction));
        dots[i].scale.setScalar(0.68 + 0.7 * Math.abs(load));
      }
    });
  }
}
export function buildVehicle(p: Palette) {
  const m = mechanism();
  powertrain(m, p);
  rearAxle(m, p);
  wheelset(m, p, forward, true);
  wheelset(m, p, rear, false);
  flows(m);
  for (const component of m.parts) packStatic(component.group);
  return m;
}
