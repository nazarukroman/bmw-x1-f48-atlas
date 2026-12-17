import * as T from 'three/webgpu';
import { float, output, texture, uv, vec2, vec4 } from 'three/tsl';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import { disposeScene } from './geometry/dispose-scene';

import lightUrl from '../public/garage/garage.hdr' with { type: 'file' };
import northUrl from '../public/garage/north.webp' with { type: 'file' };
import eastUrl from '../public/garage/east.webp' with { type: 'file' };
import southUrl from '../public/garage/south.webp' with { type: 'file' };
import westUrl from '../public/garage/west.webp' with { type: 'file' };
import ceilingUrl from '../public/garage/ceiling.webp' with { type: 'file' };
import groundUrl from '../public/garage/ground.webp' with { type: 'file' };
import contactUrl from '../public/inspection/daylight-shadow.webp' with { type: 'file' };

const length = 14;
const width = 10;
const height = 4;

async function loadGarage() {
  const manager = new T.LoadingManager();
  const images = new T.ImageBitmapLoader(manager).setOptions({ imageOrientation: 'flipY' });
  const textures = new Set<T.Texture>();
  async function image(url: string) {
    const map = new T.Texture(await images.loadAsync(url));
    textures.add(map);
    map.flipY = false;
    if (url !== contactUrl) map.colorSpace = T.SRGBColorSpace;
    map.anisotropy = 4;
    map.needsUpdate = true;
    return map;
  }
  const timeout = window.setTimeout(() => manager.abort(), 15000);
  const results = await Promise.allSettled([
    new HDRLoader(manager).loadAsync(lightUrl),
    image(northUrl),
    image(eastUrl),
    image(southUrl),
    image(westUrl),
    image(ceilingUrl),
    image(groundUrl),
    image(contactUrl),
  ]);
  window.clearTimeout(timeout);
  if (results[0].status === 'fulfilled') textures.add(results[0].value);
  const [light, north, east, south, west, ceiling, ground, contact] = results.map((result) => {
    if (result.status === 'fulfilled') return result.value;
    disposeScene(null, [], textures);
    throw result.reason;
  });
  light.mapping = T.EquirectangularReflectionMapping;
  return { light, north, east, south, west, ceiling, ground, contact, textures };
}

function concrete(map: T.Texture, shadow: T.Texture) {
  const material = new T.MeshStandardNodeMaterial({ map, roughness: 0.39 });
  material.color.setScalar(0.57);
  const local = uv()
    .sub(0.5)
    .mul(vec2(length / 6.4, width / 4))
    .add(0.5);
  const shade = float(1).sub(texture(shadow, local).r.mul(0.96));
  material.outputNode = vec4(output.rgb.mul(shade), output.a);
  return material;
}

export async function createGarage(unitsPerMetre: number, origin: T.Vector3) {
  const maps = await loadGarage();
  const group = new T.Group();
  group.position.copy(origin);
  group.scale.setScalar(unitsPerMetre);
  const wall = (map: T.Texture) => new T.MeshBasicMaterial({ map, toneMapped: false });
  function panel(w: number, h: number, material: T.Material, x: number, y: number, z: number, pitch = 0, yaw = 0) {
    const mesh = new T.Mesh(new T.PlaneGeometry(w, h), material);
    mesh.position.set(x, y, z);
    mesh.rotation.set(pitch, yaw, 0);
    group.add(mesh);
  }
  panel(length, height, wall(maps.north), 0, height / 2, -width / 2);
  panel(length, height, wall(maps.south), 0, height / 2, width / 2, 0, Math.PI);
  panel(width, height, wall(maps.east), length / 2, height / 2, 0, 0, -Math.PI / 2);
  panel(width, height, wall(maps.west), -length / 2, height / 2, 0, 0, Math.PI / 2);
  panel(length, width, wall(maps.ceiling), 0, height, 0, Math.PI / 2);
  panel(length, width, concrete(maps.ground, maps.contact), 0, 0, 0, -Math.PI / 2);
  const bounds = new T.Box3().setFromObject(group).expandByScalar(-0.08);
  bounds.min.y = -100;

  function illuminate(world: T.Scene, renderer: T.Renderer, sky: T.HemisphereLight) {
    world.environment = maps.light;
    world.environmentIntensity = 0.68;
    sky.color.setHex(0xeff5ff);
    sky.groundColor.setHex(0xb6a798);
    sky.intensity = 0.56;
    renderer.toneMappingExposure = 0.94;
  }

  return { group, bounds, illuminate, textures: maps.textures };
}
