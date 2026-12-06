import { Renderer, StandardNodeLibrary, WebGPUBackend } from 'three/webgpu';

export async function createWebGPURenderer(alpha: boolean) {
  if (!navigator.gpu) throw new Error('WebGPU is unavailable');
  const backend = new WebGPUBackend({ alpha, powerPreference: 'high-performance' });
  const renderer = new Renderer(backend, { alpha, antialias: true });
  renderer.library = new StandardNodeLibrary();
  let lostDuringInit = false;
  renderer.onDeviceLost = () => {
    lostDuringInit = true;
  };
  await renderer.init();
  if (lostDuringInit) {
    renderer.dispose();
    throw new Error('WebGPU device lost during initialization');
  }
  return renderer;
}
