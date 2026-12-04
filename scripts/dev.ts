import page from '../index.html';

const server = Bun.serve({
  hostname: '127.0.0.1',
  port: Bun.env.PORT ?? 4178,
  development: { hmr: true, console: false },
  routes: { '/': page },
});

console.log(`Atlas development server: ${server.url}`);
