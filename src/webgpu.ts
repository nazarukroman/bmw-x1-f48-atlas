import { WebGPUCoordinateSystem, WebGPURenderer, type Renderer } from 'three/webgpu';

export function rendererBackend(renderer: Renderer) {
  return renderer.coordinateSystem === WebGPUCoordinateSystem ? 'webgpu' : 'webgl2';
}

export async function createRenderer(alpha: boolean) {
  const renderer = new WebGPURenderer({
    alpha,
    antialias: true,
    powerPreference: 'high-performance',
    forceWebGL: !navigator.gpu,
  });
  let lostDuringInit = false;
  renderer.onDeviceLost = () => {
    lostDuringInit = true;
  };
  await renderer.init();
  if (lostDuringInit) {
    renderer.dispose();
    throw new Error('Graphics device lost during initialization');
  }
  return renderer;
}
