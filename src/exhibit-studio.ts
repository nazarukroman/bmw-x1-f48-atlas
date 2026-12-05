import * as T from 'three/webgpu';

interface Panel {
  position: [number, number, number];
  target: [number, number, number];
  size: [number, number];
  strength: number;
  tint: number;
}

const panels: Panel[] = [
  { position: [-1.5, 7.2, 0.4], target: [0, 0, 0], size: [11.5, 2.85], strength: 3.7, tint: 0xffffff },
  { position: [0.4, 3.5, 6.9], target: [0, 0.6, 0], size: [14.6, 1.22], strength: 6.3, tint: 0xf3f3f5 },
  { position: [-7.8, 4.1, 4.0], target: [-1.4, 0, 0], size: [4.7, 4.1], strength: 3.2, tint: 0xf6f8fc },
  { position: [1.5, 4.3, -6.2], target: [0, 0, 0], size: [12.8, 1.42], strength: 4.9, tint: 0xe4eef9 },
  { position: [5.7, 2.6, 5.1], target: [1.8, 0.8, 0], size: [2.9, 1.7], strength: 2.2, tint: 0xf9fbff },
  { position: [-3.2, 1.4, 7.3], target: [-1, 0.1, 0], size: [12.5, 2.7], strength: 0.96, tint: 0xeef3f9 },
];

function softboxMap() {
  const size = 128;
  const data = new Uint8Array(size * size * 4);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const a = Math.abs(((x + 0.5) / size) * 2 - 1);
      const b = Math.abs(((y + 0.5) / size) * 2 - 1);
      const edge = (1 - T.MathUtils.smoothstep(a, 0.57, 1)) * (1 - T.MathUtils.smoothstep(b, 0.55, 1));
      const white = Math.round(255 * edge);
      const i = (y * size + x) * 4;
      data.set([white, white, white, 255], i);
    }
  }
  const texture = new T.DataTexture(data, size, size, T.RGBAFormat);
  texture.minFilter = texture.magFilter = T.LinearFilter;
  texture.needsUpdate = true;
  return texture;
}

export function studioReflections(renderer: T.WebGPURenderer) {
  const room = new T.Scene();
  room.background = new T.Color(0.085, 0.083, 0.084);
  const diffuse = new T.Mesh(
    new T.BoxGeometry(26, 20, 22),
    new T.MeshBasicMaterial({ color: new T.Color(0.077, 0.074, 0.075), side: T.BackSide }),
  );
  diffuse.position.y = 6.5;
  room.add(diffuse);
  const map = softboxMap();
  const boxes = panels.map(({ position, target, size, strength, tint }) => {
    const material = new T.MeshBasicMaterial({
      color: new T.Color(tint).multiplyScalar(strength),
      map,
      toneMapped: false,
    });
    const panel = new T.Mesh(new T.PlaneGeometry(...size), material);
    panel.position.set(...position);
    panel.lookAt(...target);
    room.add(panel);
    return panel;
  });
  const generator = new T.PMREMGenerator(renderer);
  const probe = generator.fromScene(room, 0.018);
  generator.dispose();
  map.dispose();
  for (const mesh of [diffuse, ...boxes]) {
    mesh.material.dispose();
    mesh.geometry.dispose();
  }
  return probe;
}

function floorGrain() {
  const size = 128;
  const data = new Uint8Array(size * size * 4);
  let random = 12893;
  for (let i = 0; i < data.length; i += 4) {
    random = (Math.imul(random, 1664525) + 1013904223) >>> 0;
    const shade = 202 + (random >>> 28) * 3;
    data.set([shade, shade, shade, 255], i);
  }
  const texture = new T.DataTexture(data, size, size, T.RGBAFormat);
  texture.wrapS = texture.wrapT = T.RepeatWrapping;
  texture.repeat.set(22, 22);
  texture.generateMipmaps = true;
  texture.minFilter = T.LinearMipMapLinearFilter;
  texture.magFilter = T.LinearFilter;
  texture.needsUpdate = true;
  return texture;
}

function radialMap() {
  const size = 128;
  const data = new Uint8Array(size * size * 4);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const distance = Math.hypot(((x + 0.5) / size) * 2 - 1, ((y + 0.5) / size) * 2 - 1);
      const value = Math.round(255 * (1 - T.MathUtils.smoothstep(distance, 0.12, 0.99)));
      const i = (y * size + x) * 4;
      data.set([value, value, value, 255], i);
    }
  }
  const texture = new T.DataTexture(data, size, size, T.RGBAFormat);
  texture.minFilter = texture.magFilter = T.LinearFilter;
  texture.needsUpdate = true;
  return texture;
}

export function createExhibitStage(height: number, axleXs: [number, number], wheelTrack: number) {
  const group = new T.Group();
  const contactShadows = new T.Group();
  const grain = floorGrain();
  const fade = radialMap();
  const platform = new T.Mesh(
    new T.CylinderGeometry(5.83, 5.88, 0.087, 128),
    new T.MeshStandardMaterial({
      color: 0x171719,
      roughness: 0.79,
      metalness: 0.16,
      envMapIntensity: 0.43,
      map: grain,
      bumpMap: grain,
      bumpScale: 0.011,
    }),
  );
  platform.position.y = height - 0.042;
  platform.receiveShadow = true;

  const brushedEdge = new T.Mesh(
    new T.TorusGeometry(5.839, 0.011, 8, 128),
    new T.MeshStandardMaterial({ color: 0x565352, roughness: 0.35, metalness: 0.87 }),
  );
  brushedEdge.rotation.x = -Math.PI / 2;
  brushedEdge.position.y = height - 0.016;

  const floor = new T.Mesh(
    new T.PlaneGeometry(38, 39),
    new T.MeshStandardMaterial({
      color: 0x272625,
      roughness: 0.89,
      metalness: 0.05,
      envMapIntensity: 0.36,
      transparent: true,
      alphaMap: fade,
      map: grain,
    }),
  );
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = height - 0.096;
  floor.receiveShadow = true;
  floor.renderOrder = -1;
  group.add(floor, platform, brushedEdge, contactShadows);

  const shadow = new T.MeshBasicMaterial({
    color: 0x0c0807,
    alphaMap: fade,
    transparent: true,
    depthWrite: false,
    opacity: 0.74,
    toneMapped: false,
  });
  const footprint = new T.PlaneGeometry();
  function dropShadow(x: number, z: number, length: number, width: number) {
    const decal = new T.Mesh(footprint, shadow);
    decal.rotation.x = -Math.PI / 2;
    decal.position.set(x, height + 0.009, z);
    decal.scale.set(length, width, 1);
    contactShadows.add(decal);
  }
  dropShadow(0.04, 0, 10.7, 5.9);
  for (const x of axleXs) {
    for (const side of [-1, 1]) dropShadow(x, side * wheelTrack, 1.74, 0.97);
  }

  return {
    group,
    contactShadows,
    setTheme(dark: boolean) {
      platform.material.color.setHex(dark ? 0x171719 : 0x666668);
      floor.material.color.setHex(dark ? 0x2b2928 : 0xb5bbbf);
    },
  };
}
