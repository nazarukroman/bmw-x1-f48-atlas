import { rm } from 'node:fs/promises';

await rm('dist', { recursive: true, force: true });
const result = await Bun.build({
  entrypoints: ['./index.html'],
  outdir: './dist',
  target: 'browser',
  publicPath: './',
  env: 'disable',
  minify: true,
  splitting: true,
});

console.log(`Built ${result.outputs.length} files in dist/`);
