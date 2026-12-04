const directory = new URL('../dist/', import.meta.url);
const index = Bun.file(new URL('index.html', directory));
if (!(await index.exists())) throw new Error('Run bun run build before starting the preview.');

const files = new Bun.Glob('**/*').scanSync({ cwd: Bun.fileURLToPath(directory) });
const routes = Object.fromEntries(
  Array.from(files, (path) => [`/${path}`, new Response(Bun.file(new URL(path, directory)))]),
);
const server = Bun.serve({
  hostname: '127.0.0.1',
  port: Bun.env.PORT ?? 4180,
  routes: { ...routes, '/': new Response(index) },
});

console.log(`Atlas preview: ${server.url}`);
