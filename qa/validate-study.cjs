const { createHash } = require('node:crypto');
const { readdirSync, readFileSync, writeFileSync } = require('node:fs');
const { resolve } = require('node:path');
const validator = require('gltf-validator');

async function check() {
  const directory = resolve('public/models/study');
  const models = {};
  for (const file of readdirSync(directory)
    .filter((name) => name.endsWith('.glb'))
    .sort()) {
    const bytes = readFileSync(resolve(directory, file));
    const report = await validator.validateBytes(bytes, { uri: file, maxIssues: 10000 });
    models[file] = {
      bytes: bytes.length,
      sha256: createHash('sha256').update(bytes).digest('hex'),
      issues: report.issues,
      stats: report.info,
    };
    console.log(file, report.issues.numErrors, report.issues.numWarnings);
    if (report.issues.numErrors || report.issues.numWarnings) process.exitCode = 1;
  }
  writeFileSync('blender/review/validation.json', JSON.stringify({ validator: validator.version(), models }, null, 2));
}

void check().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
