import * as T from 'three/webgpu';
import { cylinder, mesh, ring, turnedGeometry } from './primitives';

const tyreRadius = 0.814;
const referenceBeadDiameterMm = 19 * 25.4;
const referenceBeadRadius = (tyreRadius * referenceBeadDiameterMm) / (referenceBeadDiameterMm + 2 * 225 * 0.45);
const beadDiameterMm = 18 * 25.4;
const beadRadius = (tyreRadius * beadDiameterMm) / (beadDiameterMm + 2 * 225 * 0.5);
const rimScale = beadRadius / referenceBeadRadius;
const profile = [
  [-0.251, 0.574],
  [-0.27, 0.592],
  [-0.284, 0.633],
  [-0.28, 0.688],
  [-0.266, 0.742],
  [-0.248, 0.773],
  [-0.22, 0.797],
  [-0.18, 0.81],
  [-0.158, 0.813],
  [-0.151, 0.804],
  [-0.135, 0.804],
  [-0.128, 0.813],
  [-0.081, 0.814],
  [-0.064, 0.814],
  [-0.058, 0.805],
  [-0.04, 0.805],
  [-0.034, 0.814],
  [0.022, 0.814],
  [0.028, 0.805],
  [0.046, 0.805],
  [0.052, 0.814],
  [0.116, 0.813],
  [0.122, 0.803],
  [0.14, 0.803],
  [0.146, 0.813],
  [0.175, 0.811],
  [0.204, 0.801],
  [0.233, 0.784],
  [0.258, 0.754],
  [0.273, 0.71],
  [0.282, 0.661],
  [0.278, 0.622],
  [0.266, 0.588],
  [0.251, 0.574],
  [0.234, 0.552],
  [-0.234, 0.552],
  [-0.251, 0.574],
];

function tyreProfileRadius(radius: number) {
  return T.MathUtils.mapLinear(radius, referenceBeadRadius, tyreRadius, beadRadius, tyreRadius);
}

function tyreGeometry() {
  const fittedProfile = profile.map(([depth, radius]) => [depth, tyreProfileRadius(radius)]);
  const geometry = turnedGeometry('z', fittedProfile, 0, Math.PI * 2, 288);
  const position = geometry.getAttribute('position');
  const verticesPerBand = 289;
  for (let index = 0; index < position.count; index++) {
    const band = fittedProfile[Math.floor(index / verticesPerBand)];
    if (band[1] < 0.728) continue;
    const u = (index % verticesPerBand) / 288;
    const shoulder = Math.abs(band[0]) / 0.27;
    const groove = Math.sin((u * 72 + band[0] * (1.7 - shoulder)) * Math.PI);
    const depth = T.MathUtils.smoothstep(Math.abs(groove), 0.47, 0.98);
    const fade = T.MathUtils.smoothstep(band[1], 0.728, 0.789);
    const inset = 1 - 0.018 * depth * fade * (0.22 + shoulder * 0.78);
    position.setXY(index, position.getX(index) * inset, position.getY(index) * inset);
  }
  geometry.computeVertexNormals();
  return geometry;
}

type Station = [radius: number, degrees: number, width: number, depth: number];

function spokeGeometry() {
  const positions: number[] = [];
  const machined: number[] = [];
  const cast: number[] = [];

  function addProfile(stations: Station[], direction: number) {
    const angle = direction * Math.PI * 2;
    const offset = positions.length / 3;
    for (const [radius, degrees, width, depth] of stations) {
      const theta = angle + T.MathUtils.degToRad(degrees);
      const u = new T.Vector2(Math.cos(theta), Math.sin(theta));
      const tangent = new T.Vector2(-u.y, u.x);
      const outline: [number, number][] = [
        [-width * 0.36, depth],
        [width * 0.36, depth],
        [width * 0.52, depth - 0.017],
        [width * 0.46, depth - 0.075],
        [-width * 0.46, depth - 0.075],
        [-width * 0.52, depth - 0.017],
      ];
      for (const [shift, z] of outline)
        positions.push(radius * u.x + shift * tangent.x, radius * u.y + shift * tangent.y, z);
    }
    for (let row = 0; row < stations.length - 1; row++) {
      for (let side = 0; side < 6; side++) {
        const a = offset + row * 6 + side;
        const b = offset + row * 6 + ((side + 1) % 6);
        const indices = side === 0 ? machined : cast;
        indices.push(a, a + 6, b, b, a + 6, b + 6);
      }
    }
  }

  for (let i = 0; i < 5; i++) {
    const phase = i / 5 + 0.027;
    for (const side of [-1, 1]) {
      addProfile(
        [
          [0.093, side * 3, 0.049, 0.166],
          [0.162, side * 4.5, 0.045, 0.18],
          [0.261, side * 4.6, 0.047, 0.201],
          [0.332, side * 8.6, 0.052, 0.245],
          [0.416, side * 15.8, 0.051, 0.273],
          [0.5, side * 16.2, 0.046, 0.283],
          [0.577, side * 16.9, 0.065, 0.28],
        ],
        phase,
      );
    }
  }
  const geometry = new T.BufferGeometry();
  geometry.setAttribute('position', new T.Float32BufferAttribute(positions, 3));
  geometry.setIndex([...machined, ...cast]);
  geometry.addGroup(0, machined.length, 0);
  geometry.addGroup(machined.length, cast.length, 1);
  const faces = geometry.toNonIndexed();
  geometry.dispose();
  faces.computeVertexNormals();
  return faces;
}

function centerBadge() {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 128;
  const ctx = canvas.getContext('2d')!;
  ctx.fillStyle = '#15191d';
  ctx.fillRect(0, 0, 128, 128);
  for (let i = 0; i < 4; i++) {
    ctx.beginPath();
    ctx.moveTo(64, 64);
    ctx.arc(64, 64, 42, (i * Math.PI) / 2, ((i + 1) * Math.PI) / 2);
    ctx.closePath();
    ctx.fillStyle = i % 2 === 0 ? '#e7edf2' : '#1481b7';
    ctx.fill();
  }
  ctx.font = '600 13px sans-serif';
  ctx.textAlign = 'center';
  ctx.fillStyle = '#e7edf2';
  ctx.fillText('BMW', 64, 17);
  const texture = new T.CanvasTexture(canvas);
  texture.colorSpace = T.SRGBColorSpace;
  return texture;
}

function sidewallInk() {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 512;
  const ctx = canvas.getContext('2d')!;
  ctx.fillStyle = '#858585';
  ctx.font = '500 14px sans-serif';
  ctx.textAlign = 'center';
  for (const [text, start] of [
    ['225/50 R18', -0.34],
    ['OUTSIDE', 2.92],
  ] as const) {
    for (const [i, glyph] of [...text].entries()) {
      ctx.save();
      ctx.translate(256, 256);
      ctx.rotate(start + i * 0.052);
      ctx.fillText(glyph, 0, -218);
      ctx.restore();
    }
  }
  const texture = new T.CanvasTexture(canvas);
  texture.colorSpace = T.SRGBColorSpace;
  return texture;
}

export function createExhibitWheel() {
  const group = new T.Group();
  const cast = new T.MeshStandardMaterial({ color: 0x35373b, metalness: 0.75, roughness: 0.36, side: T.DoubleSide });
  const face = new T.MeshStandardMaterial({ color: 0xc1c2c2, metalness: 0.88, roughness: 0.31, side: T.DoubleSide });
  const rubber = new T.MeshStandardMaterial({ color: 0x212121, metalness: 0, roughness: 0.84 });
  const brake = new T.MeshStandardMaterial({ color: 0x575755, metalness: 0.8, roughness: 0.47 });
  const wheelShadows = new T.MeshStandardMaterial({ color: 0x1c1d1f, metalness: 0.43, roughness: 0.52 });
  mesh(group, tyreGeometry(), rubber);
  const rim = new T.Group();
  rim.scale.set(rimScale, rimScale, 1);
  group.add(rim);
  ring(rim, 'z', referenceBeadRadius, 0.528, 0.47, [0, 0, 0.026], cast);
  ring(rim, 'z', 0.59, 0.572, 0.041, [0, 0, 0.272], face);
  ring(rim, 'z', 0.571, 0.549, 0.026, [0, 0, 0.26], cast);
  ring(group, 'z', 0.42, 0.229, 0.058, [0, 0, 0.096], brake);
  ring(group, 'z', 0.413, 0.407, 0.008, [0, 0, 0.121], wheelShadows);
  ring(group, 'z', 0.291, 0.281, 0.008, [0, 0, 0.128], wheelShadows);
  const spokes = new T.Mesh(spokeGeometry(), [face, cast]);
  spokes.castShadow = spokes.receiveShadow = true;
  rim.add(spokes);
  cylinder(group, 'z', 0.132, 0.11, [0, 0, 0.128], cast, 48);
  ring(group, 'z', 0.076, 0.065, 0.012, [0, 0, 0.185], face);
  const badge = mesh(
    group,
    new T.CircleGeometry(0.069, 40),
    new T.MeshStandardMaterial({
      map: centerBadge(),
      roughness: 0.36,
      metalness: 0.29,
    }),
    [0, 0, 0.192],
  );
  badge.castShadow = false;
  for (let index = 0; index < 5; index++) {
    const angle = ((index + 0.61) / 5) * Math.PI * 2;
    const x = Math.cos(angle) * 0.104;
    const y = Math.sin(angle) * 0.104;
    cylinder(group, 'z', 0.024, 0.018, [x, y, 0.182], wheelShadows, 20);
    cylinder(group, 'z', 0.011, 0.01, [x, y, 0.191], face, 6);
  }
  ring(group, 'z', tyreProfileRadius(0.741), tyreProfileRadius(0.737), 0.006, [0, 0, 0.269], rubber);
  ring(group, 'z', tyreProfileRadius(0.615), tyreProfileRadius(0.61), 0.006, [0, 0, 0.278], rubber);
  const lettering = mesh(
    group,
    new T.RingGeometry(tyreProfileRadius(0.623), tyreRadius, 128),
    new T.MeshBasicMaterial({
      map: sidewallInk(),
      transparent: true,
      opacity: 0.38,
      depthWrite: false,
    }),
    [0, 0, 0.282],
  );
  lettering.castShadow = lettering.receiveShadow = false;
  return group;
}
