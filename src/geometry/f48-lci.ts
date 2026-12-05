import * as T from 'three/webgpu';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import f48Model from '../../public/models/f48-lci.glb' with { type: 'file' };

const wheelNames = ['WheelFrontLeft', 'WheelFrontRight', 'WheelRearLeft', 'WheelRearRight'] as const;
type WheelName = (typeof wheelNames)[number];

function addGrilleSlats(shell: T.Object3D) {
  const satinChrome = new T.MeshStandardMaterial({ color: 0x858e97, metalness: 0.86, roughness: 0.29 });
  for (const side of [-1, 1]) {
    for (const lateral of [0.16, 0.25, 0.34, 0.43, 0.52, 0.61, 0.7, 0.79, 0.88]) {
      const inset = Math.abs(lateral - 0.51);
      const height = 0.51 - 0.83 * inset * inset - (lateral > 0.75 ? 0.34 * (lateral - 0.75) : 0);
      const slat = new T.Mesh(new RoundedBoxGeometry(0.06, height, 0.028, 1, 0.012), satinChrome);
      slat.position.set(-5.285 + 0.27 * lateral ** 2, 0.69 + lateral * 0.04, side * lateral);
      slat.rotation.z = 0.13;
      slat.castShadow = true;
      slat.receiveShadow = true;
      shell.add(slat);
    }
  }
}

export async function loadF48Body() {
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  const { scene: root } = await loader.loadAsync(f48Model);
  const shell = root.getObjectByName('Exterior');
  const door = root.getObjectByName('DriverDoor');
  const interior = root.getObjectByName('Cabin');
  const brakes = root.getObjectByName('Brakes');
  const wheels = new Map<WheelName, T.Object3D>();
  for (const name of wheelNames) {
    const wheel = root.getObjectByName(name);
    if (!wheel) throw new Error(`Missing ${name} in F48 body`);
    wheel.userData.exhibitPick = name.includes('Rear') ? 'rear-axle' : 'wheels';
    wheels.set(name, wheel);
  }
  if (!shell || !door || !interior || !brakes) throw new Error('Missing body groups in F48 model');

  shell.userData.exhibitPick = 'body';
  door.userData.exhibitPick = 'door';
  interior.userData.exhibitPick = 'interior';
  brakes.userData.exhibitPick = 'wheels';
  shell.add(door);
  addGrilleSlats(shell);

  root.traverse((object) => {
    if (!(object instanceof T.Mesh)) return;
    object.castShadow = true;
    object.receiveShadow = true;
    const materials = [object.material].flat();
    for (const material of materials) {
      const name = material.name;
      if (name === 'Tire_texture' && material instanceof T.MeshStandardMaterial) {
        material.metalness = 0;
        material.roughness = 0.87;
        material.metalnessMap = null;
        material.roughnessMap = null;
      }
      if (!(material instanceof T.MeshPhysicalMaterial)) continue;
      if (name === 'glass_D' || name === 'Panorama') {
        material.transmission = 0;
        material.color.setHex(0x48616b);
        material.roughness = 0.12;
        material.metalness = 0.17;
        material.transparent = true;
        material.depthWrite = false;
        material.opacity = name === 'Panorama' ? 0.53 : 0.34;
      } else if (material.transmission > 0) {
        material.transmission = 0;
        material.transparent = true;
        material.depthWrite = false;
      }
      if (material.transparent) object.castShadow = false;
    }
  });

  return { root, shell, door, interior, brakes, wheels };
}
