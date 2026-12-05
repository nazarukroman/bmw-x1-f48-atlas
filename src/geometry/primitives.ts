import * as T from 'three/webgpu';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import type { SimFrame } from '../simulation';

export type XYZ = [number, number, number];
export type Axis = 'x' | 'y' | 'z';
export type Surface = 'shell' | 'lid';
export type MakeUp = (frame: SimFrame, explode: number, showLoads: boolean) => void;
export const tau = Math.PI * 2;
export const v = (p: XYZ) => new T.Vector3(...p);
const axes = { x: new T.Vector3(1, 0, 0), y: new T.Vector3(0, 1, 0), z: new T.Vector3(0, 0, 1) };

function metal(color: number, roughness: number, metalness = 0.84) {
  return new T.MeshStandardMaterial({ color, roughness, metalness, envMapIntensity: 1.05 });
}

export function materials() {
  const cast = metal(0x707c82, 0.64, 0.64);
  const sample = document.createElement('canvas');
  sample.width = sample.height = 128;
  const ctx = sample.getContext('2d')!;
  const pixels = ctx.createImageData(128, 128);
  let seed = 41;
  for (let i = 0; i < pixels.data.length; i += 4) {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    const k = 90 + (seed / 4294967296) * 150;
    pixels.data.set([k, k, k, 255], i);
  }
  ctx.putImageData(pixels, 0, 0);
  const noise = new T.CanvasTexture(sample);
  noise.wrapS = noise.wrapT = T.RepeatWrapping;
  noise.repeat.set(6, 5);
  cast.bumpMap = noise;
  cast.bumpScale = 0.021;
  return {
    cast,
    edge: metal(0xcbd3d5, 0.29),
    silver: metal(0xa2adb3, 0.37),
    gear: metal(0x65737b, 0.32),
    shaft: metal(0x687781, 0.29),
    dark: metal(0x38454e, 0.41),
    black: metal(0x222931, 0.46, 0.41),
    rubber: metal(0x20262b, 0.78, 0.07),
    recess: metal(0x121a21, 0.6, 0.18),
    copper: metal(0xac7646, 0.45, 0.71),
    brass: metal(0xc7a15e, 0.35),
    steel: metal(0xd2dbdd, 0.21),
    fluid: new T.MeshStandardMaterial({
      color: 0x43b6c8,
      roughness: 0.35,
      metalness: 0.25,
      transparent: true,
      opacity: 0.65,
    }),
    blue: metal(0x4b9ed8, 0.35, 0.5),
  };
}
export type Palette = ReturnType<typeof materials>;
export type Part = { id: string; group: T.Group; base: T.Vector3; travel: T.Vector3 };
export type Mechanism = {
  root: T.Group;
  parts: Part[];
  updates: MakeUp[];
  anchors: Map<string, { part: Part; at: T.Vector3 }>;
};
export function mechanism(): Mechanism {
  return { root: new T.Group(), parts: [], updates: [], anchors: new Map() };
}
export function part(model: Mechanism, id: string, at: XYZ, travel: XYZ = [0, 0, 0], anchor: XYZ = [0, 0, 0]): T.Group {
  const group = new T.Group();
  group.position.set(...at);
  group.userData.id = id;
  const entry = { id, group, base: v(at), travel: v(travel) };
  model.parts.push(entry);
  model.root.add(group);
  if (!model.anchors.has(id)) model.anchors.set(id, { part: entry, at: v(anchor) });
  return group;
}
export function mesh(
  parent: T.Object3D,
  geometry: T.BufferGeometry,
  material: T.Material,
  at: XYZ = [0, 0, 0],
  shell?: Surface,
) {
  const object = new T.Mesh(geometry, material);
  object.position.set(...at);
  object.castShadow = object.receiveShadow = true;
  if (shell) object.userData.shell = shell;
  parent.add(object);
  return object;
}
export function child(parent: T.Object3D, at: XYZ = [0, 0, 0]) {
  const group = new T.Group();
  group.position.set(...at);
  parent.add(group);
  return group;
}
export function rounded(parent: T.Object3D, size: XYZ, at: XYZ, material: T.Material, radius = 0.07) {
  return mesh(parent, new RoundedBoxGeometry(...size, 2, Math.min(radius, ...size.map((n) => n * 0.45))), material, at);
}
export function orient(object: T.Object3D, axis: Axis) {
  object.quaternion.setFromUnitVectors(axes.y, axes[axis]);
  return object;
}
export function cylinder(
  parent: T.Object3D,
  axis: Axis,
  radius: number,
  length: number,
  at: XYZ,
  material: T.Material,
  faces = 48,
  endRadius = radius,
) {
  return orient(mesh(parent, new T.CylinderGeometry(endRadius, radius, length, faces), material, at), axis);
}
export function rod(parent: T.Object3D, p0: XYZ, p1: XYZ, r: number, material: T.Material, faces = 14) {
  const a = v(p0),
    b = v(p1);
  const o = mesh(parent, new T.CylinderGeometry(r, r, a.distanceTo(b), faces), material);
  o.position.copy(a).lerp(b, 0.5);
  o.quaternion.setFromUnitVectors(axes.y, b.sub(a).normalize());
  return o;
}
export function pipe(parent: T.Object3D, points: XYZ[], r: number, material: T.Material) {
  return mesh(
    parent,
    new T.TubeGeometry(new T.CatmullRomCurve3(points.map(v)), Math.max(16, points.length * 6), r, 8, false),
    material,
  );
}
export function around(axis: Axis, axial: number, radial: number, angle: number): XYZ {
  const c = radial * Math.cos(angle),
    s = radial * Math.sin(angle);
  if (axis === 'x') return [axial, c, s];
  if (axis === 'y') return [s, axial, c];
  return [c, s, axial];
}
export function turnedGeometry(axis: Axis, profile: number[][], from = 0, to = tau, segments = 80) {
  const ringCount = Math.ceil((Math.abs(to - from) / tau) * segments);
  const coords: number[] = [],
    indices: number[] = [],
    uv: number[] = [];
  for (let r = 0; r < profile.length; r++) {
    const [axial, radial] = profile[r];
    for (let a = 0; a <= ringCount; a++) {
      coords.push(...around(axis, axial, radial, from + ((to - from) * a) / ringCount));
      uv.push(a / ringCount, r / (profile.length - 1));
    }
  }
  for (let r = 0; r < profile.length - 1; r++)
    for (let a = 0; a < ringCount; a++) {
      const i = r * (ringCount + 1) + a,
        j = i + ringCount + 1;
      indices.push(i, i + 1, j, j, i + 1, j + 1);
    }
  const geo = new T.BufferGeometry();
  geo.setAttribute('position', new T.Float32BufferAttribute(coords, 3));
  geo.setAttribute('uv', new T.Float32BufferAttribute(uv, 2));
  geo.setIndex(indices);
  geo.computeVertexNormals();
  return geo;
}
export function turned(
  parent: T.Object3D,
  axis: Axis,
  profile: number[][],
  material: T.Material,
  at: XYZ = [0, 0, 0],
  from = 0,
  to = tau,
  shell?: Surface,
) {
  return mesh(parent, turnedGeometry(axis, profile, from, to), material, at, shell);
}
export function ring(
  parent: T.Object3D,
  axis: Axis,
  outer: number,
  inner: number,
  length: number,
  at: XYZ,
  mat: T.Material,
  from = 0,
  to = tau,
  shell?: Surface,
) {
  const half = length * 0.5;
  const c = Math.min(0.025, length * 0.18, (outer - inner) * 0.2);
  const profile = [
    [-half, inner + c],
    [-half, outer - c],
    [-half + c, outer],
    [half - c, outer],
    [half, outer - c],
    [half, inner + c],
    [half - c, inner],
    [-half + c, inner],
    [-half, inner + c],
  ];
  return turned(parent, axis, profile, mat, at, from, to, shell);
}
export function instances(parent: T.Object3D, geo: T.BufferGeometry, mat: T.Material, transforms: T.Matrix4[]) {
  const o = new T.InstancedMesh(geo, mat, transforms.length);
  transforms.forEach((m, i) => o.setMatrixAt(i, m));
  o.castShadow = o.receiveShadow = true;
  parent.add(o);
  return o;
}
export function repeatRadially(
  parent: T.Object3D,
  axis: Axis,
  count: number,
  geo: T.BufferGeometry,
  mat: T.Material,
  at: XYZ,
  phase = 0,
) {
  const base = new T.Matrix4().makeTranslation(...at);
  const matrices = Array.from({ length: count }, (_, i) =>
    new T.Matrix4().makeRotationAxis(axes[axis], phase + (tau * i) / count).multiply(base),
  );
  return instances(parent, geo, mat, matrices);
}
export function fasteners(
  parent: T.Object3D,
  axis: Axis,
  at: XYZ[],
  size: number,
  p: Palette,
  dir = 1,
  shell?: Surface,
) {
  const rot = new T.Quaternion().setFromUnitVectors(axes.y, axes[axis].clone().multiplyScalar(dir));
  const layers = [
    [size * 1.2, 0.035, 0, 24, p.gear],
    [size, 0.09, 0.048, 6, p.edge],
    [size * 0.46, 0.006, 0.096, 6, p.recess],
  ] as const;
  for (const [radius, h, d, n, m] of layers) {
    const mats = at.map((pos) =>
      new T.Matrix4().compose(v(pos).addScaledVector(axes[axis], d * dir), rot, new T.Vector3(1, 1, 1)),
    );
    const obj = instances(parent, new T.CylinderGeometry(radius, radius, h, n), m, mats);
    if (shell) obj.userData.shell = shell;
  }
}
export function annularBolts(
  parent: T.Object3D,
  axis: Axis,
  n: number,
  axial: number,
  r: number,
  size: number,
  p: Palette,
  phase = 0,
  dir = 1,
) {
  fasteners(
    parent,
    axis,
    Array.from({ length: n }, (_, i) => around(axis, axial, r, phase + (tau * i) / n)),
    size,
    p,
    dir,
  );
}
export function ball(parent: T.Object3D, r: number, at: XYZ, mat: T.Material) {
  return mesh(parent, new T.SphereGeometry(r, 16, 10), mat, at);
}
export function packStatic(root: T.Object3D) {
  const groups = new Map<string, T.Mesh[]>();
  for (const item of [...root.children]) {
    if (
      !(item instanceof T.Mesh) ||
      item instanceof T.InstancedMesh ||
      Array.isArray(item.material) ||
      item.userData.moving
    )
      continue;
    const key = item.material.uuid + String(item.userData.shell ?? '');
    const list = groups.get(key) ?? [];
    list.push(item);
    groups.set(key, list);
  }
  for (const items of groups.values()) {
    if (items.length < 3) continue;
    const preserveUv =
      items[0].material instanceof T.MeshStandardMaterial &&
      Boolean(items[0].material.bumpMap) &&
      items.every((object) => object.geometry.hasAttribute('uv'));
    const geometries = items.map((object) => {
      object.updateMatrix();
      const copy = object.geometry.index ? object.geometry.toNonIndexed() : object.geometry.clone();
      copy.applyMatrix4(object.matrix);
      for (const name of Object.keys(copy.attributes))
        if (name !== 'position' && name !== 'normal' && !(preserveUv && name === 'uv')) copy.deleteAttribute(name);
      return copy;
    });
    const merged = mergeGeometries(geometries);
    if (!merged) continue;
    const material = items[0].material;
    if (Array.isArray(material)) continue;
    const combined = mesh(root, merged, material);
    combined.userData = { ...items[0].userData };
    geometries.forEach((g) => g.dispose());
    items.forEach((o) => {
      root.remove(o);
      o.geometry.dispose();
    });
  }
}
