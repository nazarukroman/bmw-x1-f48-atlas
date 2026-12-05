import * as T from 'three/webgpu';
import { child, cylinder, mesh, packStatic, ring, rod, rounded, v, type XYZ } from './primitives';
import { frontAxleX, rearAxleX } from './vehicle';

const doorFront = -2.12;
const doorRear = 0.45;
const doorZ = 2.07;

function surface(parent: T.Group, rows: XYZ[][], material: T.Material) {
  const columns = rows[0].length;
  const points = rows.flat(2);
  const indices: number[] = [];
  for (let row = 0; row < rows.length - 1; row++) {
    for (let col = 0; col < columns - 1; col++) {
      const a = row * columns + col;
      indices.push(a, a + 1, a + columns, a + 1, a + columns + 1, a + columns);
    }
  }
  const geometry = new T.BufferGeometry();
  geometry.setAttribute('position', new T.Float32BufferAttribute(points, 3));
  geometry.setIndex(indices);
  geometry.computeVertexNormals();
  return mesh(parent, geometry, material);
}

function panel(parent: T.Group, points: XYZ[], material: T.Material) {
  const position = points.map(v);
  const normal = position[1].clone().sub(position[0]).cross(position[2].clone().sub(position[0])).normalize();
  const u = position[1].clone().sub(position[0]).normalize();
  const w = normal.clone().cross(u);
  const indices = T.ShapeUtils.triangulateShape(
    position.map((point) => new T.Vector2(point.dot(u), point.dot(w))),
    [],
  );
  const geometry = new T.BufferGeometry();
  geometry.setAttribute('position', new T.Float32BufferAttribute(points.flat(), 3));
  geometry.setIndex(indices.flat());
  geometry.computeVertexNormals();
  return mesh(parent, geometry, material);
}

function trim(parent: T.Group, points: XYZ[], radius: number, material: T.Material) {
  const curve = new T.CatmullRomCurve3(points.map(v), false, 'centripetal');
  return mesh(parent, new T.TubeGeometry(curve, points.length * 5, radius, 6, false), material);
}

function material(color: number, roughness: number, metalness = 0, extra: T.MeshPhysicalMaterialParameters = {}) {
  return new T.MeshPhysicalMaterial({ color, roughness, metalness, side: T.DoubleSide, ...extra });
}

function style() {
  return {
    paint: material(0x323b45, 0.34, 0.67, { clearcoat: 0.65, clearcoatRoughness: 0.23 }),
    edge: material(0x7d8690, 0.31, 0.83),
    black: material(0x1c2227, 0.68),
    seal: material(0x11171c, 0.49),
    glass: material(0x263c43, 0.17, 0.2, { transparent: true, opacity: 0.52, depthWrite: false }),
    lens: material(0x192735, 0.19, 0.42),
    headlight: material(0xe5f6ff, 0.26, 0.25, { emissive: 0x9ccdff, emissiveIntensity: 0.65 }),
    taillight: material(0xa21326, 0.26, 0.24, { emissive: 0xca1320, emissiveIntensity: 0.42 }),
    leather: material(0x333941, 0.76),
    stitching: material(0x65707b, 0.65),
    screen: material(0x102736, 0.23, 0.1, { emissive: 0x214c67, emissiveIntensity: 0.55 }),
  };
}

type BodyStyle = ReturnType<typeof style>;
type SideStation = [x: number, belt: number, width: number];
const sideStations: SideStation[] = [
  [-5.17, 0.74, 1.48],
  [-5.03, 1.08, 1.76],
  [-4.66, 1.24, 2.07],
  [-4.07, 1.26, 2.19],
  [-3.23, 1.31, 2.22],
  [-2.39, 1.37, 2.12],
  [doorFront, 1.39, doorZ],
  [-1.37, 1.34, 2.1],
  [-0.47, 1.29, 2.13],
  [doorRear, 1.29, 2.16],
  [1.42, 1.36, 2.18],
  [2.32, 1.45, 2.22],
  [3.24, 1.53, 2.25],
  [4.08, 1.5, 2.17],
  [4.8, 1.39, 1.91],
  [5.0, 1.32, 1.72],
];

function interpolate(x: number): SideStation {
  const next = sideStations.findIndex((row) => row[0] >= x);
  if (next < 1) return sideStations[next === 0 ? 0 : sideStations.length - 1];
  const [a, b] = [sideStations[next - 1], sideStations[next]];
  const t = (x - a[0]) / (b[0] - a[0]);
  return [x, T.MathUtils.lerp(a[1], b[1], t), T.MathUtils.lerp(a[2], b[2], t)];
}

function lowerSill(x: number, radius: number) {
  const distance = Math.min(Math.abs(x - frontAxleX), Math.abs(x - rearAxleX));
  return distance < radius ? Math.max(-0.47, -0.15 + Math.sqrt(radius ** 2 - distance ** 2)) : -0.47;
}

function sides(body: T.Group, door: T.Group, sign: number, m: BodyStyle) {
  const opening = sign > 0;
  const rearSeam = 2.38;
  const spans = [
    [-5.17, doorFront - 0.025],
    [doorFront + 0.03, doorRear - 0.025],
    [doorRear + 0.02, rearSeam - 0.018],
    [rearSeam + 0.018, 5.0],
  ];
  for (const [index, [from, to]] of spans.entries()) {
    const hinged = opening && index === 1;
    const parent = hinged ? door : body;
    const local = (x: number, y: number, z: number): XYZ => (hinged ? [x - doorFront, y, z - doorZ] : [x, y, z]);
    const steps = Math.ceil((to - from) / 0.07);
    const samples = Array.from({ length: steps + 1 }, (_, i) => interpolate(T.MathUtils.lerp(from, to, i / steps)));
    const rows = samples.map(([x, belt, width]) => {
      const arch = lowerSill(x, 0.93);
      return [
        local(x, arch, sign * (width - 0.12)),
        local(x, arch + (belt - arch) * 0.22, sign * (width - 0.085)),
        local(x, arch + (belt - arch) * 0.53, sign * (width - 0.026)),
        local(x, arch + (belt - arch) * 0.81, sign * (width + 0.01)),
        local(x, belt - 0.09, sign * width),
        local(x, belt, sign * (width - 0.065)),
      ];
    });
    surface(parent, rows, m.paint);
    surface(
      parent,
      samples.map(([x, , width]) => [
        local(x, lowerSill(x, 0.82) - 0.035, sign * (width - 0.18)),
        local(x, lowerSill(x, 0.93), sign * (width - 0.121)),
      ]),
      m.black,
    );
  }

  const A: XYZ = [doorFront + 0.045, 1.4, sign * 2.02];
  const B: XYZ = [-1.03, 2.6, sign * 1.55];
  const C: XYZ = [doorRear - 0.05, 2.75, sign * 1.58];
  const D: XYZ = [doorRear - 0.07, 1.31, sign * 2.1];
  const rearWindow: XYZ[] = [
    [doorRear + 0.12, 1.33, sign * 2.11],
    [doorRear + 0.1, 2.74, sign * 1.59],
    [1.96, 2.6, sign * 1.62],
    [2.57, 2.28, sign * 1.73],
    [2.35, 1.44, sign * 2.16],
  ];
  const quarter: XYZ[] = [
    [2.47, 1.47, sign * 2.16],
    [2.69, 2.24, sign * 1.74],
    [3.36, 1.97, sign * 1.79],
    [3.61, 1.7, sign * 1.89],
    [3.33, 1.56, sign * 2.08],
  ];
  const frontPoints: XYZ[] = [A, B, C, D];
  if (opening) {
    const local: XYZ[] = frontPoints.map(([x, y, z]) => [x - doorFront, y, z - doorZ]);
    windowPanel(door, local, m);
    rounded(door, [2.35, 0.61, 0.12], [1.29, 0.72, -0.11], m.leather, 0.1);
    rounded(door, [1.38, 0.13, 0.17], [1.48, 0.91, -0.19], m.black);
    rounded(door, [0.29, 0.046, 0.07], [0.87, 1.07, -0.18], m.edge);
  } else {
    windowPanel(body, frontPoints, m);
  }
  windowPanel(body, rearWindow, m);
  windowPanel(body, quarter, m);
  surface(
    body,
    [
      [D, C],
      [rearWindow[0], rearWindow[1]],
    ],
    m.black,
  );
  surface(
    body,
    [
      [rearWindow[4], rearWindow[3]],
      [quarter[0], quarter[1]],
    ],
    m.black,
  );
  trim(
    body,
    [
      [doorFront - 0.04, 1.41, sign * 2.02],
      [-1.1, 2.67, sign * 1.55],
      [0.58, 2.81, sign * 1.55],
      [2.34, 2.52, sign * 1.64],
      [3.53, 1.91, sign * 1.79],
      [3.87, 1.56, sign * 1.93],
    ],
    0.065,
    m.paint,
  );
  rounded(opening ? door : body, [0.35, 0.094, 0.107], opening ? [2.2, 1.15, 0.087] : [0.08, 1.15, -2.157], m.edge);
  rounded(body, [0.36, 0.085, 0.1], [2.02, 1.29, sign * 2.16], m.edge);
  rounded(opening ? door : body, [0.45, 0.19, 0.34], opening ? [0.42, 1.52, 0.19] : [-1.7, 1.52, -2.26], m.paint, 0.08);
  rounded(
    opening ? door : body,
    [0.36, 0.115, 0.038],
    opening ? [0.65, 1.52, 0.18] : [-1.47, 1.52, -2.25],
    m.edge,
    0.035,
  );
  rounded(body, [4.3, 0.11, 0.18], [0.02, -0.47, sign * 1.98], m.black, 0.045);
  trim(
    body,
    [
      [-1.8, -0.45, sign * 2.026],
      [0.25, -0.49, sign * 2.081],
      [2.03, -0.43, sign * 2.053],
    ],
    0.033,
    m.edge,
  );
}

function windowPanel(parent: T.Group, points: XYZ[], m: BodyStyle) {
  const win = panel(parent, points, m.glass);
  win.castShadow = false;
  trim(parent, [...points, points[0]], 0.037, m.seal);
}

function loft(body: T.Group, rows: [x: number, height: number, width: number, edge: number][], m: T.Material) {
  surface(
    body,
    rows.map(([x, height, width, edge]) => [
      [x, edge, -width],
      [x, T.MathUtils.lerp(edge, height, 0.63), -width * 0.82],
      [x, height - 0.028, -width * 0.5],
      [x, height, 0],
      [x, height - 0.028, width * 0.5],
      [x, T.MathUtils.lerp(edge, height, 0.63), width * 0.82],
      [x, edge, width],
    ]),
    m,
  );
}

function fascia(body: T.Group, m: BodyStyle) {
  loft(
    body,
    [
      [-5.17, 1.02, 1.6, 0.74],
      [-5.04, 1.24, 1.81, 1.08],
      [-4.67, 1.35, 2.07, 1.24],
      [-4.1, 1.42, 2.19, 1.26],
      [-3.23, 1.51, 2.22, 1.31],
      [-2.39, 1.53, 2.12, 1.37],
      [doorFront - 0.12, 1.49, 2.08, 1.39],
    ],
    m.paint,
  );
  loft(
    body,
    [
      [-1.12, 2.71, 1.55, 2.61],
      [-0.72, 2.83, 1.62, 2.7],
      [0.25, 2.89, 1.64, 2.76],
      [1.29, 2.86, 1.63, 2.71],
      [2.24, 2.72, 1.65, 2.57],
      [2.64, 2.61, 1.64, 2.46],
    ],
    m.paint,
  );
  rounded(body, [0.64, 1.21, 3.83], [-4.79, 0.24, 0], m.paint, 0.27);
  surface(
    body,
    [
      [
        [-5.18, 1.01, -1.58],
        [-5.21, 1.03, 0],
        [-5.18, 1.01, 1.58],
      ],
      [
        [-5.14, 0.73, -1.69],
        [-5.19, 0.75, 0],
        [-5.14, 0.73, 1.69],
      ],
      [
        [-5.01, 0.52, -1.93],
        [-5.17, 0.48, 0],
        [-5.01, 0.52, 1.93],
      ],
    ],
    m.paint,
  );
  rounded(body, [0.34, 0.35, 2.45], [-5.08, -0.13, 0], m.black, 0.13);
  for (const y of [-0.225, -0.13, -0.035]) rod(body, [-5.253, y, -1.1], [-5.253, y, 1.1], 0.016, m.edge);
  rounded(body, [0.48, 1.85, 3.68], [4.73, 0.45, 0], m.paint, 0.24);
  rounded(body, [0.32, 0.37, 3.45], [4.91, -0.3, 0], m.black, 0.14);
  windowPanel(
    body,
    [
      [-2.27, 1.5, -1.91],
      [-1.11, 2.66, -1.55],
      [-1.11, 2.66, 1.55],
      [-2.27, 1.5, 1.91],
    ],
    m,
  );
  windowPanel(
    body,
    [
      [2.58, 2.58, -1.65],
      [4.75, 1.375, -1.86],
      [4.75, 1.375, 1.86],
      [2.58, 2.58, 1.65],
    ],
    m,
  );
  cylinder(body, 'y', 0.086, 0.02, [-4.88, 1.294, 0], m.edge, 24);
  cylinder(body, 'y', 0.06, 0.029, [-4.88, 1.303, 0], m.screen, 24);

  for (const sign of [-1, 1]) {
    const grille: XYZ[] = [
      [-5.23, 0.28, sign * 0.09],
      [-5.27, 0.34, sign * 0.67],
      [-5.22, 0.78, sign * 0.82],
      [-5.16, 1.02, sign * 0.62],
      [-5.19, 1.04, sign * 0.17],
      [-5.23, 0.93, sign * 0.08],
      [-5.23, 0.28, sign * 0.09],
    ];
    panel(body, grille.slice(0, -1), m.seal);
    trim(body, grille, 0.041, m.edge);
    for (const offset of [0.16, 0.26, 0.36, 0.46, 0.56, 0.66, 0.74])
      rod(
        body,
        [-5.274, offset > 0.65 ? 0.49 : 0.34, sign * offset],
        [-5.225, offset > 0.65 ? 0.87 : 0.99, sign * offset],
        0.025,
        m.edge,
      );
    const lensPoint = (z: number, y: number, trimDepth = 0): XYZ => [
      -5.36 + (z - 0.88) * 0.55 - (y - 0.9) * 0.065 - trimDepth,
      y,
      sign * z,
    ];
    const lamp: XYZ[] = [
      lensPoint(0.91, 0.84),
      lensPoint(0.98, 0.98),
      lensPoint(1.52, 1.11),
      lensPoint(1.94, 1.18),
      lensPoint(2.01, 1.09),
      lensPoint(1.83, 0.91),
      lensPoint(1.39, 0.81),
      lensPoint(1.06, 0.78),
    ];
    panel(body, lamp, m.lens);
    trim(body, [...lamp, lamp[0]], 0.021, m.edge);
    for (const base of [1.02, 1.44])
      trim(
        body,
        [
          lensPoint(base, base === 1.02 ? 0.91 : 1.0, 0.021),
          lensPoint(base + 0.045, base === 1.02 ? 0.84 : 0.9, 0.021),
          lensPoint(base + 0.2, base === 1.02 ? 0.855 : 0.922, 0.021),
          lensPoint(base + 0.32, base === 1.02 ? 0.96 : 1.06, 0.021),
        ],
        0.018,
        m.headlight,
      );
    trim(
      body,
      [
        [4.98, 1.12, sign * 1.26],
        [4.99, 1.11, sign * 1.63],
        [4.83, 1.17, sign * 1.95],
        [4.51, 1.31, sign * 2.06],
      ],
      0.091,
      m.taillight,
    );
    trim(
      body,
      [
        [-0.94, 2.72, sign * 1.29],
        [-0.53, 2.91, sign * 1.34],
        [1.52, 2.91, sign * 1.34],
        [2.41, 2.66, sign * 1.35],
      ],
      0.039,
      m.edge,
    );
    rounded(body, [0.34, 0.2, 0.59], [-5.06, 0.28, sign * 1.45], m.black, 0.08);
  }
}

function cabin(interior: T.Group, m: BodyStyle) {
  rounded(interior, [6.81, 0.18, 3.93], [0.34, -0.31, 0], m.black, 0.14);
  rounded(interior, [1.07, 0.49, 3.69], [-1.86, 1.15, 0], m.black, 0.17);
  rounded(interior, [0.95, 0.062, 3.36], [-1.48, 1.103, 0], m.edge, 0.026);
  rounded(interior, [0.54, 0.29, 0.98], [-1.68, 1.4, 0.98], m.seal, 0.095);
  rounded(interior, [0.055, 0.19, 0.74], [-1.395, 1.42, 0.98], m.lens, 0.045);
  for (const z of [0.77, 1.19]) {
    ring(interior, 'x', 0.081, 0.076, 0.014, [-1.364, 1.42, z], m.edge, 0.42, 5.86);
    for (const angle of [0.5, 0.95, 1.4, 1.85, 2.3, 2.75, 3.2, 3.65, 4.1, 4.55, 5.0, 5.45])
      rod(
        interior,
        [-1.355, 1.42 + Math.cos(angle) * 0.059, z + Math.sin(angle) * 0.059],
        [-1.355, 1.42 + Math.cos(angle) * 0.074, z + Math.sin(angle) * 0.074],
        0.002,
        m.headlight,
        4,
      );
    rod(interior, [-1.35, 1.42, z], [-1.35, 1.455, z - 0.043], 0.004, m.taillight, 6);
  }
  rounded(interior, [0.12, 0.36, 0.71], [-1.74, 1.62, 0], m.black, 0.065);
  rounded(interior, [0.043, 0.28, 0.61], [-1.664, 1.63, 0], m.screen, 0.031);
  for (const [y, z, length] of [
    [1.69, -0.078, 0.27],
    [1.63, -0.13, 0.16],
    [1.575, -0.06, 0.3],
  ]) {
    rounded(interior, [0.006, 0.009, length], [-1.641, y, z], m.edge, 0.003);
  }
  for (const z of [-1.49, -0.32, 0.32, 1.63]) {
    rounded(interior, [0.06, 0.115, 0.31], [-1.324, 1.2, z], m.seal, 0.035);
    for (const y of [1.173, 1.209, 1.244])
      rod(interior, [-1.286, y, z - 0.116], [-1.286, y, z + 0.116], 0.009, m.edge, 5);
  }
  const wheel = child(interior, [-1.12, 1.36, 0.98]);
  wheel.rotation.z = -0.2;
  ring(wheel, 'x', 0.4, 0.337, 0.075, [0, 0, 0], m.leather);
  cylinder(wheel, 'x', 0.135, 0.103, [0.03, 0, 0], m.black, 30);
  for (const angle of [1.38, 3.14, 4.9])
    rod(
      wheel,
      [0.02, Math.cos(angle) * 0.1, Math.sin(angle) * 0.1],
      [0.02, Math.cos(angle) * 0.366, Math.sin(angle) * 0.366],
      0.038,
      m.edge,
      8,
    );

  rounded(interior, [2.46, 0.54, 0.68], [-0.2, 0.15, 0], m.black, 0.12);
  rounded(interior, [0.72, 0.075, 0.54], [-0.61, 0.455, 0], m.edge);
  rod(interior, [-0.76, 0.46, 0.11], [-0.79, 0.68, 0.11], 0.044, m.edge);
  rounded(interior, [0.13, 0.12, 0.13], [-0.79, 0.69, 0.11], m.leather, 0.045);
  rounded(interior, [0.63, 0.12, 0.55], [0.64, 0.48, 0], m.leather, 0.048);

  for (const z of [-0.98, 0.98]) {
    rounded(interior, [1.18, 0.275, 0.99], [0.17, 0.19, z], m.leather, 0.105);
    const back = child(interior, [0.74, 0.71, z]);
    back.rotation.z = -0.15;
    rounded(back, [0.26, 0.97, 0.91], [0, 0, 0], m.leather, 0.11);
    rounded(back, [0.2, 0.36, 0.62], [0.024, 0.67, 0], m.leather, 0.081);
    for (const edge of [-0.36, 0.36]) {
      rounded(back, [0.17, 0.91, 0.18], [-0.12, 0.035, edge], m.leather, 0.073);
      rod(back, [-0.21, -0.34, edge], [-0.21, 0.4, edge], 0.009, m.stitching, 5);
    }
  }
  rounded(interior, [0.98, 0.29, 3.47], [2.12, 0.27, 0], m.leather, 0.11);
  const back = rounded(interior, [0.27, 0.89, 3.4], [2.59, 0.73, 0], m.leather, 0.12);
  back.rotation.z = -0.23;
  for (const z of [-1.03, 0, 1.03]) rounded(interior, [0.23, 0.24, 0.54], [2.69, 1.29, z], m.leather);
}

export function buildBody() {
  const m = style();
  const root = new T.Group();
  const shell = child(root);
  shell.userData.exhibitPick = 'body';
  const door = child(shell, [doorFront, 0, doorZ]);
  door.userData.exhibitPick = 'door';
  const interior = child(root);
  interior.userData.exhibitPick = 'interior';
  sides(shell, door, 1, m);
  sides(shell, door, -1, m);
  fascia(shell, m);
  cabin(interior, m);
  packStatic(shell);
  packStatic(door);
  packStatic(interior);
  return { root, shell, door, interior };
}
