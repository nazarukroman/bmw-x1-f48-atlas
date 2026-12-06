import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { resolve } from 'node:path';
import { readFile, writeFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';

const dependencies = createRequire(resolve(process.argv[2], 'package.json'));
const { NodeIO } = dependencies('@gltf-transform/core');
const { ALL_EXTENSIONS } = dependencies('@gltf-transform/extensions');
const { MeshoptDecoder } = dependencies('meshoptimizer');
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder });

function worldPositions(node, primitive) {
  const m = node.getWorldMatrix();
  const position = primitive.getAttribute('POSITION');
  const result = [];
  for (let i = 0; i < position.getCount(); i++) {
    const [x, y, z] = position.getElement(i, []);
    const gltf = [0, 1, 2].map((k) => m[k] * x + m[4 + k] * y + m[8 + k] * z + m[12 + k]);
    result.push([gltf[0], -gltf[2], gltf[1]]);
  }
  return result;
}

function measureTip(node) {
  const vertices = node
    .getMesh()
    .listPrimitives()
    .flatMap((p) => worldPositions(node, p));
  const lo = [Infinity, Infinity, Infinity],
    hi = [-Infinity, -Infinity, -Infinity];
  for (const point of vertices)
    for (let i = 0; i < 3; i++) {
      lo[i] = Math.min(lo[i], point[i]);
      hi[i] = Math.max(hi[i], point[i]);
    }
  return { maxX: hi[0], centerY: (lo[1] + hi[1]) / 2, centerZ: (lo[2] + hi[2]) / 2, diameter: hi[1] - lo[1] };
}

function opening(node, y, tipZ) {
  const section = [];
  for (const p of node.getMesh().listPrimitives()) {
    const pts = worldPositions(node, p);
    const faces = p.getIndices()?.getArray() ?? pts.map((_, i) => i);
    for (let face = 0; face < faces.length; face += 3) {
      const intersections = [];
      for (let edge = 0; edge < 3; edge++) {
        const a = pts[faces[face + edge]],
          b = pts[faces[face + ((edge + 1) % 3)]];
        if (a[1] > y === b[1] > y) continue;
        const t = (y - a[1]) / (b[1] - a[1]);
        intersections.push([a[0] + t * (b[0] - a[0]), a[2] + t * (b[2] - a[2])]);
      }
      if (intersections.length === 2) section.push(intersections);
    }
  }
  for (let mm = 0; mm < 160; mm++) {
    const z = tipZ + mm / 1000;
    let x = -Infinity;
    for (const [a, b] of section) {
      if (a[1] > z === b[1] > z) continue;
      x = Math.max(x, a[0] + ((b[0] - a[0]) * (z - a[1])) / (b[1] - a[1]));
    }
    if (Number.isFinite(x)) return { x, z };
  }
  throw new Error('Missing local crown above outlet');
}

const round = (x) => Math.round(x * 1e6) / 1000;
async function inspect(file, legacy = false) {
  const doc = await io.read(file);
  const nodes = new Map(
    doc
      .getRoot()
      .listNodes()
      .map((n) => [n.getName(), n]),
  );
  const apron = nodes.get(legacy ? 'Rear diffuser' : 'Rear apron xLine');
  const outlets = {};
  for (const side of ['L', 'R']) {
    const tip = measureTip(nodes.get('Tailpipe_' + side));
    const out = {
      maxXmm: round(tip.maxX),
      centerYmm: round(tip.centerY),
      centerZmm: round(tip.centerZ),
      diameterMm: round(tip.diameter),
    };
    if (apron) {
      const crown = opening(apron, tip.centerY, tip.centerZ);
      Object.assign(out, {
        crownXmm: round(crown.x),
        crownZmm: round(crown.z),
        advanceMm: round(tip.maxX - crown.x),
        topClearanceMm: round(crown.z - tip.centerZ - tip.diameter / 2),
      });
      if (!legacy) {
        assert.ok(out.advanceMm > 2 && out.advanceMm < 12);
        assert.ok(out.topClearanceMm >= 7 && out.topClearanceMm < 11);
      }
    }
    assert.ok(Math.abs(out.diameterMm - 94) < 0.25);
    outlets[side] = out;
  }
  assert.ok(Math.abs(outlets.R.centerYmm - outlets.L.centerYmm - 1110) < 0.3);
  const valve = nodes.get('ExhaustFlap_Right');
  if (!legacy) {
    const [x, h, z] = valve.getWorldTranslation().map(round);
    assert.ok(Math.abs(x - 2117) < 0.25 && Math.abs(h - 316) < 0.25 && Math.abs(z + 555) < 0.25);
  }
  return {
    sha256: createHash('sha256')
      .update(await readFile(file))
      .digest('hex'),
    outlets,
  };
}

const dir = resolve(process.argv[3]);
const modes = {};
if (process.argv[5]) modes.previousExterior = await inspect(resolve(process.argv[5]), true);
for (const mode of ['exterior', 'exhaust', 'underfloor']) modes[mode] = await inspect(resolve(dir, mode + '.glb'));
for (const mode of ['exhaust', 'underfloor'])
  for (const side of ['L', 'R'])
    for (const field of ['maxXmm', 'centerYmm', 'centerZmm', 'diameterMm'])
      assert.ok(Math.abs(modes[mode].outlets[side][field] - modes.exterior.outlets[side][field]) < 0.25);
await writeFile(
  process.argv[4],
  JSON.stringify(
    {
      method:
        'Coordinates in Blender axes, in mm. Along each pipe centreline in the rear view, step upwards by 1 mm. At the first intersection with the apron section, take the rearmost skin X. Subtract it from the rearmost X of the rolled lip.',
      vehicleMeasurement: false,
      models: modes,
    },
    null,
    2,
  ) + '\n',
);
console.log(JSON.stringify(modes.exterior.outlets));
