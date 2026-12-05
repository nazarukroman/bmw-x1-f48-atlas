import * as T from 'three/webgpu';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { tuneExhibitCabin } from './exhibit-cabin';
import { createExhibitWheel } from './exhibit-wheel';
import { frontAxleX, rearAxleX, wheelTrack } from './vehicle';
import f48Model from '../../public/models/f48-lci.glb' with { type: 'file' };

const wheelNames = ['WheelFrontLeft', 'WheelFrontRight', 'WheelRearLeft', 'WheelRearRight'] as const;
type WheelName = (typeof wheelNames)[number];

function addGrilleSlats(shell: T.Object3D) {
  const satinChrome = new T.MeshStandardMaterial({ color: 0x838588, metalness: 0.9, roughness: 0.34 });
  for (const side of [-1, 1]) {
    for (const lateral of [0.16, 0.25, 0.34, 0.43, 0.52, 0.61, 0.7, 0.79, 0.88]) {
      const inset = Math.abs(lateral - 0.51);
      const height = 0.51 - 0.83 * inset * inset - (lateral > 0.75 ? 0.34 * (lateral - 0.75) : 0);
      const slat = new T.Mesh(new RoundedBoxGeometry(0.06, height, 0.023, 1, 0.01), satinChrome);
      slat.position.set(-5.285 + 0.27 * lateral ** 2, 0.69 + lateral * 0.04, side * lateral);
      slat.rotation.z = 0.13;
      slat.castShadow = true;
      slat.receiveShadow = true;
      shell.add(slat);
    }
  }
}

function addXLineSills(shell: T.Object3D) {
  const satin = new T.MeshStandardMaterial({
    color: 0x9fa0a0,
    roughness: 0.39,
    metalness: 0.78,
    side: T.DoubleSide,
  });
  const sections = [
    [-2.23, -0.456, -0.474, 2.062],
    [-1.96, -0.355, -0.47, 2.147],
    [-1.62, -0.325, -0.485, 2.163],
    [1.35, -0.333, -0.49, 2.191],
    [1.75, -0.366, -0.489, 2.18],
    [2.0, -0.469, -0.49, 2.123],
  ];
  for (const side of [-1, 1]) {
    const position = sections.flatMap(([x, top, bottom, z]) => [
      x,
      top,
      side * (z - 0.022),
      x,
      top + (bottom - top) * 0.29,
      side * (z + 0.008),
      x,
      bottom,
      side * (z - 0.013),
    ]);
    const indices: number[] = [];
    for (let row = 0; row < sections.length - 1; row++) {
      for (let col = 0; col < 2; col++) {
        const a = row * 3 + col;
        indices.push(a, a + 3, a + 1, a + 1, a + 3, a + 4);
      }
    }
    const geometry = new T.BufferGeometry();
    geometry.setAttribute('position', new T.Float32BufferAttribute(position, 3));
    geometry.setIndex(indices);
    geometry.computeVertexNormals();
    shell.add(new T.Mesh(geometry, satin));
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
  const styledWheel = createExhibitWheel();
  for (const name of wheelNames) {
    const wheel = new T.Group();
    const rear = name.includes('Rear');
    const right = name.endsWith('Right');
    wheel.position.set(rear ? rearAxleX : frontAxleX, -0.16, right ? -wheelTrack : wheelTrack);
    const wheelFace = styledWheel.clone();
    if (right) wheelFace.rotation.y = Math.PI;
    wheel.add(wheelFace);
    wheel.userData.exhibitPick = rear ? 'rear-axle' : 'wheels';
    root.add(wheel);
    wheels.set(name, wheel);
  }
  if (!shell || !door || !interior || !brakes) throw new Error('Missing body groups in F48 model');

  shell.userData.exhibitPick = 'body';
  door.userData.exhibitPick = 'door';
  interior.userData.exhibitPick = 'interior';
  brakes.userData.exhibitPick = 'wheels';
  shell.add(door);
  addGrilleSlats(shell);
  addXLineSills(shell);
  tuneExhibitCabin(interior, door);

  root.traverse((object) => {
    if (!(object instanceof T.Mesh)) return;
    object.castShadow = true;
    object.receiveShadow = true;
    const materials = [object.material].flat();
    for (const material of materials) {
      const name = material.name;
      if (name === 'black_Shine' && material instanceof T.MeshStandardMaterial) {
        material.roughness = 0.43;
        material.metalness = 0.16;
      }
      if (material instanceof T.MeshStandardMaterial && name === 'Back_lights_texture') {
        material.color.setHex(0xb74346);
        material.roughness = 0.36;
        material.metalness = 0.18;
      }
      if (material instanceof T.MeshStandardMaterial && (name === 'Back_lights_emisive' || name === 'emiss_red_2')) {
        material.emissive.setHex(0xd72d34);
        material.emissiveIntensity = 0.76;
      }
      if (!(material instanceof T.MeshPhysicalMaterial)) continue;
      if (name === 'CarPaint') {
        material.color.setHex(0x44464b);
        material.roughness = 0.33;
        material.metalness = 0.58;
        material.clearcoat = 0.92;
        material.clearcoatRoughness = 0.255;
        material.specularIntensity = 0.91;
        material.envMapIntensity = 1;
      } else if (name === 'glass_D' || name === 'Panorama') {
        material.transmission = 0;
        material.color.setHex(0x313b3c);
        material.roughness = 0.14;
        material.metalness = 0.22;
        material.transparent = true;
        material.depthWrite = false;
        material.opacity = name === 'Panorama' ? 0.67 : 0.45;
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
