import { createRequire } from 'node:module';
import { resolve } from 'node:path';
import { readFile, writeFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';

const require = createRequire(resolve(process.argv[2], 'package.json'));
const { NodeIO } = require('@gltf-transform/core');
const { ALL_EXTENSIONS } = require('@gltf-transform/extensions');
const { meshopt, prune } = require('@gltf-transform/functions');
const { MeshoptDecoder, MeshoptEncoder } = require('meshoptimizer');
const sharp = require('sharp');
const { validateBytes, version } = require('gltf-validator');
await Promise.all([MeshoptEncoder.ready, MeshoptDecoder.ready]);
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({
  'meshopt.encoder': MeshoptEncoder,
  'meshopt.decoder': MeshoptDecoder,
});
const results = {};
for (const mode of ['exterior', 'corner', 'cabin', 'exhaust', 'cargo', 'underfloor', 'tyre']) {
  const file = 'public/models/inspection/' + mode + '.glb';
  const doc = await io.read(file);
  doc.getRoot().setExtras({
    author: 'Ddiaz Design and atlas contributors',
    license: 'CC BY-NC-SA 4.0',
    source: 'https://sketchfab.com/3d-models/2020-bmw-x1-xdrive-18d-4ca3a2247af44e51919074565ed93486',
    target: 'BMW X1 F48 LCI xDrive20i 2022',
  });
  for (const texture of doc.getRoot().listTextures()) {
    const im = sharp(Buffer.from(texture.getImage()));
    const opaque = (await im.stats()).isOpaque;
    texture.setImage(
      await (opaque ? im.removeAlpha().jpeg({ quality: 92, chromaSubsampling: '4:4:4' }) : im.png()).toBuffer(),
    );
    texture.setMimeType(opaque ? 'image/jpeg' : 'image/png');
  }
  doc
    .getRoot()
    .listExtensionsUsed()
    .find((ext) => ext.extensionName === 'EXT_texture_webp')
    ?.dispose();
  await doc.transform(prune({ keepLeaves: true }));
  const plain = await validateBytes(await io.writeBinary(doc), { maxIssues: 150 });
  await doc.transform(meshopt({ encoder: MeshoptEncoder, level: 'medium' }));
  await io.write(file, doc);
  const payload = await readFile(file);
  const packed = await validateBytes(payload, { maxIssues: 150 });
  results[mode] = {
    bytes: payload.length,
    sha256: createHash('sha256').update(payload).digest('hex'),
    uncompressed: plain.issues,
    compressed: packed.issues,
  };
  console.log(
    mode,
    payload.length,
    'raw',
    plain.issues.numErrors,
    plain.issues.numWarnings,
    'packed',
    packed.issues.numErrors,
    packed.issues.numWarnings,
  );
  if ([plain, packed].some((report) => report.issues.numErrors || report.issues.numWarnings)) process.exitCode = 1;
}
await writeFile(
  'blender/podium/review/gltf-validation.json',
  JSON.stringify({ validator: version(), models: results }, null, 2) + '\n',
);
