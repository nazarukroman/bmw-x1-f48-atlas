import * as T from 'three/webgpu';
import { float, mix, normalMap, output, smoothstep, texture, uv, vec2, vec4 } from 'three/tsl';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { disposeScene } from './geometry/dispose-scene';

import forestUrl from '../public/outdoors/forest.hdr' with { type: 'file' };
import canopyUrl from '../public/outdoors/canopy.webp' with { type: 'file' };
import gravelUrl from '../public/outdoors/gravel.webp' with { type: 'file' };
import gravelNormalUrl from '../public/outdoors/gravel-normal.webp' with { type: 'file' };
import litterUrl from '../public/outdoors/litter.webp' with { type: 'file' };
import litterNormalUrl from '../public/outdoors/litter-normal.webp' with { type: 'file' };
import moistureUrl from '../public/outdoors/moisture.webp' with { type: 'file' };
import contactUrl from '../public/inspection/daylight-shadow.webp' with { type: 'file' };
import vergeUrl from '../public/outdoors/verge.glb' with { type: 'file' };
import vergeShadowUrl from '../public/outdoors/verge-shadow.webp' with { type: 'file' };

const YAW = -0.52;

async function loadMaps() {
  const manager = new T.LoadingManager();
  const loader = new T.ImageBitmapLoader(manager).setOptions({ imageOrientation: 'flipY' });
  const resources = new Set<T.Texture>();
  async function loadImage(url: string, color = false, tile = false) {
    const image = await loader.loadAsync(url);
    const map = new T.Texture(image);
    map.flipY = false;
    resources.add(map);
    if (color) map.colorSpace = T.SRGBColorSpace;
    if (tile) {
      map.wrapS = map.wrapT = T.RepeatWrapping;
      map.anisotropy = 4;
    }
    map.needsUpdate = true;
    return map;
  }
  const timeout = window.setTimeout(() => manager.abort(), 15000);
  const [verge, ...maps] = await Promise.allSettled([
    new GLTFLoader(manager).loadAsync(vergeUrl),
    new HDRLoader(manager).loadAsync(forestUrl),
    loadImage(canopyUrl, true),
    loadImage(gravelUrl, true, true),
    loadImage(gravelNormalUrl, false, true),
    loadImage(litterUrl, true, true),
    loadImage(litterNormalUrl, false, true),
    loadImage(moistureUrl, false, true),
    loadImage(contactUrl),
    loadImage(vergeShadowUrl),
  ]);
  window.clearTimeout(timeout);
  const vegetation = verge.status === 'fulfilled' ? verge.value.scene : null;
  if (maps[0].status === 'fulfilled') resources.add(maps[0].value);
  const [light, canopy, gravel, gravelNormal, litter, litterNormal, moisture, contact, vergeShadow] = maps.map(
    (result) => {
      if (result.status === 'fulfilled') return result.value;
      disposeScene(vegetation, [], resources);
      throw result.reason;
    },
  );
  light.mapping = T.EquirectangularReflectionMapping;
  canopy.wrapS = T.RepeatWrapping;
  moisture.wrapS = moisture.wrapT = T.MirroredRepeatWrapping;
  return {
    light,
    canopy,
    gravel,
    gravelNormal,
    litter,
    litterNormal,
    moisture,
    contact,
    vergeShadow,
    vegetation,
    resources,
  };
}

type Maps = Awaited<ReturnType<typeof loadMaps>>;

function forestRoad(maps: Maps) {
  const material = new T.MeshStandardNodeMaterial({ transparent: true, depthWrite: true });
  const p = uv().sub(0.5).mul(24);
  const baseUV = p.div(3.9);
  const edgeUV = p.div(1.8);
  const gravel = texture(maps.gravel, baseUV).rgb;
  const leaves = texture(maps.litter, edgeUV).rgb;
  const patches = texture(maps.moisture, p.mul(vec2(0.23, 0.35)).add(0.71)).r;
  const grains = texture(maps.moisture, p.mul(0.95).add(0.17)).r;
  const distance = p.y.add(p.x.mul(0.07)).abs();
  const edge = distance.add(patches.sub(0.5).mul(1.8)).add(grains.sub(0.5).mul(0.8));
  const litter = smoothstep(1.12, 1.88, edge.add(leaves.r.mul(3.5)));
  const bed = mix(gravel, leaves, litter);
  const water = patches.add(grains.mul(0.36)).sub(bed.g.mul(0.4));
  const wet = smoothstep(0.22, 0.7, water);
  const pool = smoothstep(0.69, 0.76, water).mul(litter.oneMinus());
  const stoneNormals = texture(maps.gravelNormal, baseUV).rgb;
  const leafNormals = texture(maps.litterNormal, edgeUV).rgb;
  const relief = mix(stoneNormals, leafNormals, litter);
  const contact = texture(maps.contact, p.div(vec2(6.4, 4)).add(0.5)).r;
  const occlusion = maps.vegetation ? texture(maps.vergeShadow, uv()).r : float(1);
  const light = float(1).sub(contact.mul(0.93)).mul(occlusion);
  material.colorNode = bed.mul(mix(0.55, 0.19, wet));
  material.normalNode = normalMap(relief, vec2(mix(1.19, 0.032, pool)));
  material.roughnessNode = mix(0.82, 0.37, wet).sub(pool.mul(0.29));
  material.outputNode = vec4(output.rgb.mul(light).mul(0.66), output.a);
  const clearing = edge.add(smoothstep(4, 10, p.x.abs()).mul(2.1));
  material.opacityNode = smoothstep(2.9, 4.9, clearing)
    .oneMinus()
    .mul(smoothstep(8, 11.4, p.length()).oneMinus());
  const road = new T.Mesh(new T.PlaneGeometry(24, 24), material);
  road.rotation.x = -Math.PI / 2;
  road.renderOrder = -2;
  return road;
}

function createCanopy(map: T.Texture) {
  const radius = 12.8;
  const horizon = 2.36;
  const geometry = new T.SphereGeometry(1, 192, 128);
  const points = geometry.attributes.position;
  const point = new T.Vector3();
  for (let i = 0; i < points.count; i++) {
    point.fromBufferAttribute(points, i);
    const length = Math.hypot(point.x, point.z);
    const scale = radius / Math.max(length, 0.45);
    const base = Math.min(scale, (radius * 0.61) / Math.max(-point.y, 0.001));
    const y = point.y < 0 ? horizon * (1 + (point.y * base) / (radius * 0.61)) : horizon + point.y * scale;
    points.setXYZ(i, point.x * base, y - 0.006, -point.z * base);
  }
  const material = new T.MeshBasicMaterial({ map, depthWrite: false });
  material.color.setRGB(2.98, 3.68, 4.03);
  const dome = new T.Mesh(geometry, material);
  dome.rotation.y = YAW;
  dome.renderOrder = -3;
  return dome;
}

export async function createForest(metres: number, origin: number, height: number) {
  const maps = await loadMaps();
  const group = new T.Group();
  group.position.set(origin, height, 0);
  group.scale.setScalar(metres);
  const dome = createCanopy(maps.canopy);
  group.add(dome, forestRoad(maps));
  if (maps.vegetation) group.add(maps.vegetation);

  function illuminate(world: T.Scene, renderer: T.Renderer, sky: T.HemisphereLight) {
    world.environment = maps.light;
    world.environmentRotation.y = YAW;
    world.environmentIntensity = 0.455;
    sky.color.setHex(0xe4f4ff);
    sky.groundColor.setHex(0xada493);
    sky.intensity = 1.04;
    renderer.toneMappingExposure = 1.06;
  }

  return { group, illuminate, textures: maps.resources, canopy: maps.canopy };
}
