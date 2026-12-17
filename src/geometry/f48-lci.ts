import * as T from 'three/webgpu';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { frontAxleX, rearAxleX } from './vehicle';
import exterior from '../../public/models/inspection/exterior.glb' with { type: 'file' };

const wheelNames = ['WheelFrontLeft', 'WheelFrontRight', 'WheelRearLeft', 'WheelRearRight'] as const;
export const unitsPerMetre = (rearAxleX - frontAxleX) / 2.67;
export const f48Origin = new T.Vector3(frontAxleX + 1.355 * unitsPerMetre, -0.16 - 0.34 * unitsPerMetre, 0);

export async function loadF48Body(onProgress?: (event: ProgressEvent) => void) {
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  const { scene: root } = await loader.loadAsync(exterior, onProgress);
  const part = (name: string) => {
    const node = root.getObjectByName(name);
    if (!node) throw new Error(`Missing F48 part: ${name}`);
    return node;
  };
  const shell = part('Exterior');
  const door = part('DriverDoor');
  const interior = part('Cabin');
  const brakes = part('Brakes');
  const wheels = new Map(wheelNames.map((name) => [name, part(name)]));
  for (const [name, wheel] of wheels) wheel.userData.exhibitPick = name.includes('Rear') ? 'rear-axle' : 'wheels';
  shell.userData.exhibitPick = 'body';
  door.userData.exhibitPick = 'door';
  interior.userData.exhibitPick = 'interior';
  brakes.userData.exhibitPick = 'wheels';
  root.scale.setScalar(unitsPerMetre);
  root.position.copy(f48Origin);
  root.traverse((object) => {
    if (!(object instanceof T.Mesh)) return;
    object.castShadow = ![object.material].flat().some((mat) => mat.transparent);
    object.receiveShadow = true;
  });
  return { root, shell, door, interior, brakes, wheels };
}
