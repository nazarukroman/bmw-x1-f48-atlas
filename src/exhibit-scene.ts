import { createRenderer, rendererBackend } from './webgpu';
import * as T from 'three/webgpu';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { buildBody } from './geometry/body';
import { disposeScene } from './geometry/dispose-scene';
import { f48Origin, loadF48Body, unitsPerMetre } from './geometry/f48-lci';
import { buildVehicle, frontAxleX, rearAxleX, wheelTrack } from './geometry/vehicle';
import { materials, mechanism, v, type Mechanism } from './geometry/primitives';
import { createGarage } from './garage';
import { refineExteriorMaterials } from './exterior-materials';
import { initialFrame, type SimFrame } from './simulation';
import { applyDaylight, createExhibitStage, studioReflections } from './exhibit-studio';
import { clutchSteps, exhibitStart, rearLevels, type ExhibitState } from './exhibit-state';

export interface ExhibitCamera {
  position: T.Vector3;
  target: T.Vector3;
  zoom: number;
}

const scale = 0.345;
const axle = new T.Vector3(rearAxleX, -0.16, 0);
const driver = new T.Vector3(0.36, 1.86, 0.99);
const rearMarker = new T.Vector3(rearAxleX, -0.1, wheelTrack + 0.28);
const assemblyOrigin = axle.clone().add(new T.Vector3(-1.31 * scale, 0, 0));
const simplifiedRear = new Set(['housing', 'differential', 'clutch']);
const activeShafts = new Set(['wheels', 'halfshafts', 'propshaft', 'flex-disc']);
const clutchPieces = new Set([
  'clutch',
  'input-shaft',
  'piston',
  'pump',
  'valve',
  'ecu',
  'seal',
  'thrust-bearing',
  'clutch-pack',
  'friction-disc',
  'steel-disc',
]);
const discs = new Set(['clutch-pack', 'friction-disc', 'steel-disc']);
const carBounds = new T.Box3(v([-5.22, -0.9, -2.26]), v([5.12, 2.94, 2.26]));
const carCentre = carBounds.getCenter(new T.Vector3());
const carRadius = carBounds.getBoundingSphere(new T.Sphere()).radius + 0.25;
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

function exteriorHalfHeight(aspect: number) {
  return Math.max(3.56, 6.85 / aspect);
}

function exteriorLens(camera: T.PerspectiveCamera, target: T.Vector3, lens: T.PerspectiveCamera, bounds?: T.Box3) {
  const direction = camera.position.clone().sub(target);
  const distance = direction.length();
  direction.normalize();
  const offset = target.clone().sub(carCentre);
  const projection = offset.dot(direction);
  const clearance = Math.sqrt(carRadius ** 2 - offset.lengthSq() + projection ** 2) - projection;
  lens.copy(camera, false);
  const wall = bounds && new T.Ray(target, direction).intersectBox(bounds, offset);
  const eyeDistance = T.MathUtils.clamp(distance, clearance, wall ? wall.distanceTo(target) : Infinity);
  lens.position.copy(target).addScaledVector(direction, eyeDistance);
  lens.zoom *= eyeDistance / distance;
  const elevation = T.MathUtils.smoothstep(Math.abs(direction.y), 0.025, 0.84);
  const halfHeight = exteriorHalfHeight(camera.aspect);
  lens.zoom /= 1 + elevation * Math.max(0, 8.05 / halfHeight - 1);
  lens.updateProjectionMatrix();
  return lens;
}

export async function createExhibitScene(
  host: HTMLElement,
  onSelect: ((id: string) => void) | undefined,
  onMarker: (x: number, y: number, visible: boolean) => void,
  onStageVisibility: (visible: boolean) => void,
  onDeviceLost: () => void,
  onProgress?: (event: ProgressEvent) => void,
) {
  const renderer = await createRenderer(true);
  let disposed = false;
  let deviceLost = false;
  renderer.onDeviceLost = () => {
    deviceLost = true;
    if (!disposed) onDeviceLost();
  };
  const probe = studioReflections(renderer);
  const groundY = f48Origin.y;
  const [detailedBody, garage] = await Promise.all([
    loadF48Body(onProgress).catch((error) => {
      console.warn('Atlas could not load the detailed F48 body', error);
      return null;
    }),
    onSelect
      ? probe.prepareDaylight().then(() => null)
      : createGarage(unitsPerMetre, f48Origin).catch(async (error) => {
          console.warn('Garage unavailable, using studio lighting', error);
          await probe.prepareDaylight();
          return null;
        }),
  ]);
  if (deviceLost || (!onSelect && !detailedBody)) {
    if (garage) disposeScene(garage.group, [], garage.textures);
    if (detailedBody) disposeScene(detailedBody.root);
    probe.dispose();
    renderer.dispose();
    throw new Error(deviceLost ? 'Graphics device lost while loading the vehicle' : 'Detailed F48 body unavailable');
  }
  const canvas = renderer.domElement;
  canvas.tabIndex = 0;
  canvas.setAttribute('aria-label', 'Модель BMW X1. Стрелки вращают камеру, плюс и минус меняют масштаб.');
  host.append(canvas);
  host.dataset.renderer = rendererBackend(renderer);
  host.dataset.environment = garage ? 'garage' : 'studio';
  renderer.setClearAlpha(0);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
  renderer.toneMapping = T.ACESFilmicToneMapping;
  renderer.shadowMap.enabled = Boolean(onSelect);
  renderer.shadowMap.type = T.PCFShadowMap;

  const world = new T.Scene();

  const light = new T.DirectionalLight(0xfff5eb);
  light.position.set(-4, 8, 5);
  light.castShadow = renderer.shadowMap.enabled;
  light.shadow.mapSize.set(1024, 1024);
  Object.assign(light.shadow.camera, { left: -8, right: 8, top: 7, bottom: -7, far: 27 });
  light.shadow.bias = -0.00025;
  light.shadow.normalBias = 0.035;
  const fill = new T.DirectionalLight(0xecf2ff);
  fill.position.set(5, 4, -6);
  const face = new T.DirectionalLight(0xf7f4ef);
  face.position.set(-8, 3, 0);
  const inspectionLight = new T.DirectionalLight(0xfffcf7, 0);
  inspectionLight.position.set(1.4, -4, 1.7);
  const cabinFill = new T.PointLight(0xf3f4f7, 1.72, 3.6, 2);
  cabinFill.position.set(0.41, 2.22, 1.04);
  cabinFill.visible = false;
  const passengerFill = new T.PointLight(0xccddf1, 0.64, 3.8, 2);
  passengerFill.position.set(0.18, 2.05, -0.8);
  passengerFill.visible = false;
  const sky = new T.HemisphereLight();
  if (!garage) world.add(light, fill, face, cabinFill, passengerFill);
  world.add(inspectionLight, sky);

  const podiumHeight = garage ? groundY : detailedBody ? -0.974 : -0.9;
  const studio = garage ? null : createExhibitStage(podiumHeight, [frontAxleX, rearAxleX], wheelTrack);
  const stage = garage?.group ?? studio!.group;
  world.add(stage);

  const palette = onSelect ? materials() : null;
  const vehicle = palette ? buildVehicle(palette) : mechanism();
  const body = detailedBody ?? buildBody();
  if (garage && detailedBody) refineExteriorMaterials(detailedBody.root);
  const underfloor = detailedBody?.shell.getObjectByName('Underfloor_study');
  host.dataset.appearance = detailedBody ? 'detailed' : 'schematic';
  const glassGhosts = new Map<T.Material, T.MeshStandardMaterial>();
  const bodyGhost = new T.MeshBasicMaterial({
    color: 0x9ba9af,
    side: T.DoubleSide,
    transparent: true,
    opacity: 0.095,
    depthWrite: false,
  });
  const selectedMaterials = new Map<T.Material, T.MeshStandardMaterial>();
  const shellMeshes: T.Mesh[] = [];
  body.shell.traverse((item) => {
    if (!(item instanceof T.Mesh)) return;
    item.userData.normalMaterial = item.material;
    item.userData.normalShadow = item.castShadow;
    shellMeshes.push(item);
  });
  world.add(vehicle.root, body.root);
  const camera = new T.PerspectiveCamera(37, 1, 0.025, garage ? 200 : 100);
  const lens = new T.PerspectiveCamera();
  const controls = new OrbitControls(camera, canvas);
  controls.cursorStyle = 'grab';
  controls.enableDamping = !reducedMotion.matches;
  controls.dampingFactor = 0.16;
  controls.rotateSpeed = 0.68;
  controls.minDistance = 1;
  controls.maxDistance = garage ? 24 : 48;
  if (!onSelect) {
    controls.cursor.copy(carCentre);
    controls.maxTargetRadius = 4;
  }

  let state: ExhibitState = { ...exhibitStart };
  let frame = initialFrame();
  let detail: Mechanism | undefined;
  let detailLoading: Promise<void> | undefined;
  let width = 1;
  let height = 1;
  let onscreen = true;
  let ready = false;
  let frameId = 0;
  let explosion = 0;
  let lastTime = performance.now();
  let transit: { from: ExhibitCamera; to: ExhibitCamera; elapsed: number; entering: boolean; exiting: boolean } | null =
    null;

  function invalidate() {
    if (!disposed && !frameId && onscreen && !document.hidden) frameId = requestAnimationFrame(draw);
  }

  function capture(): ExhibitCamera {
    return { position: camera.position.clone(), target: controls.target.clone(), zoom: camera.zoom };
  }

  function restore(pose: ExhibitCamera) {
    camera.position.copy(pose.position);
    controls.target.copy(pose.target);
    camera.zoom = pose.zoom;
    camera.updateProjectionMatrix();
    camera.lookAt(controls.target);
    invalidate();
  }

  function fit(
    box: T.Box3,
    direction: T.Vector3,
    horizontal: number,
    vertical: number,
    target = box.getCenter(new T.Vector3()),
  ) {
    const basis = new T.Matrix4().lookAt(target.clone().add(direction), target, T.Object3D.DEFAULT_UP);
    const inverse = new T.Quaternion().setFromRotationMatrix(basis).invert();
    const tangent = Math.tan(T.MathUtils.degToRad(camera.fov / 2));
    let distance = 0;
    for (const x of [box.min.x, box.max.x])
      for (const y of [box.min.y, box.max.y])
        for (const z of [box.min.z, box.max.z]) {
          const local = new T.Vector3(x, y, z).sub(target).applyQuaternion(inverse);
          distance = Math.max(
            distance,
            local.z +
              Math.max(
                Math.abs(local.x) / (tangent * camera.aspect * horizontal),
                Math.abs(local.y) / (tangent * vertical),
              ),
          );
        }
    return { position: target.clone().addScaledVector(direction.normalize(), distance), target, zoom: 1 };
  }

  function focusBox(id: string | null) {
    const result = new T.Box3();
    const focus = id === 'assembly' ? null : id;
    const parts = rearLevels.has(state.level) ? (detail?.parts ?? []) : vehicle.parts;
    for (const item of parts) {
      const included =
        focus === null ||
        item.id === focus ||
        (focus === 'clutch' && clutchPieces.has(item.id)) ||
        (focus === 'clutch-pack' && discs.has(item.id));
      if (included) result.expandByObject(item.group);
    }
    return result.isEmpty() ? new T.Box3().setFromCenterAndSize(axle, v([2.3, 1.1, 1.0])) : result;
  }

  function pose(): ExhibitCamera {
    const wide = width > 760;
    if (state.level === 'interior') {
      const lookAt = state.part === 'heater' ? v([-1.57, 0.81, 0.02]) : v([-1.67, 0.99, wide ? 0.49 : 0.4]);
      return {
        position: driver.clone(),
        target: lookAt.sub(driver).normalize().multiplyScalar(0.085).add(driver),
        zoom: wide ? 0.64 : 0.4,
      };
    }
    if (state.level === 'podium') {
      if (garage) {
        const vertical = Math.tan(T.MathUtils.degToRad(camera.fov / 2));
        const distance = exteriorHalfHeight(camera.aspect) / vertical;
        const target = v([0, 1.08, 0]);
        const axis = v([-0.816, 0, 0.903]).normalize();
        const right = new T.Vector3().crossVectors(T.Object3D.DEFAULT_UP, axis);
        target.addScaledVector(right, -0.43);
        const position = target.clone().addScaledVector(axis, distance);
        position.y = groundY + 1.32 * unitsPerMetre;
        return { position, target, zoom: 1 };
      }
      if (state.angle === 'underside' && detailedBody) {
        const direction = camera.aspect < 1 ? v([-0.28, -1, 0.02]) : v([-0.02, -1, 0.28]);
        return fit(carBounds, direction, 0.9, wide || height > 760 ? 0.68 : 0.56, v([0, -0.16, 0]));
      }
      const direction =
        state.angle === 'profile' ? v([-0.04, 0.15, 1]) : wide ? v([-0.95, 0.145, 0.8]) : v([-1.04, 0.17, 0.63]);
      if (detailedBody && !wide && state.angle === 'profile') {
        return fit(carBounds, direction, 0.96, 0.58, v([0, 0.94, 0]));
      }
      const framing = fit(
        carBounds,
        direction,
        wide ? 1.05 : 1.11,
        wide ? 0.81 : 0.58,
        v([wide ? 0 : -0.28, wide ? 0.69 : 0.94, 0]),
      );
      if (detailedBody && state.angle === 'three-quarter') {
        const right = new T.Vector3().crossVectors(T.Object3D.DEFAULT_UP, direction).normalize();
        const shift = wide ? -0.55 : -0.35;
        framing.position.addScaledVector(right, shift);
        framing.target.addScaledVector(right, shift);
        if (wide) {
          framing.zoom = 1.15;
          framing.position.y -= 0.23;
          framing.target.y -= 0.23;
        }
      }
      return framing;
    }
    if (state.level === 'drivetrain' && !state.part)
      return fit(carBounds, v([-0.48, 0.76, 0.85]), 0.9, 0.63, v([0, 0.21, 0]));
    const previous = camera.position.clone().sub(controls.target);
    const side = previous.z < 0 ? -1 : 1;
    const fromRear = previous.x > 0.3;
    const direction = v([fromRear ? 0.51 : -0.51, 0.49, 0.87 * side]);
    const part = state.step === null ? state.part : clutchSteps[state.step].part;
    const box = focusBox(part);
    const aim = box.getCenter(new T.Vector3());
    if (state.level === 'assembly') {
      aim.z = side * 0.28;
      box.union(new T.Box3(v([rearAxleX - 1.6, -0.62, -0.85]), v([rearAxleX + 0.88, 0.4, 1.08])));
    }
    const target = fit(box, direction, wide ? 0.6 : 0.76, wide ? 0.48 : 0.43, aim);
    if (wide) {
      const right = new T.Vector3().crossVectors(T.Object3D.DEFAULT_UP, direction).normalize();
      const shift = target.position.distanceTo(aim) * 0.12;
      target.position.addScaledVector(right, shift);
      target.target.addScaledVector(right, shift);
    } else {
      const vertical = new T.Vector3()
        .crossVectors(direction, new T.Vector3().crossVectors(T.Object3D.DEFAULT_UP, direction))
        .normalize();
      const shift = -target.position.distanceTo(aim) * 0.105;
      target.position.addScaledVector(vertical, shift);
      target.target.addScaledVector(vertical, shift);
    }
    return target;
  }

  function configureOrbit() {
    const inside = state.level === 'interior';
    controls.enablePan = !inside;
    controls.enableZoom = !inside;
    controls.minDistance = !onSelect ? 3.6 : inside ? 0.03 : 0.42;
    if (state.level === 'podium' && detailedBody) controls.maxPolarAngle = Math.PI - 0.01;
    else controls.maxPolarAngle = inside || state.body !== 'visible' ? Math.PI - 0.1 : 1.56;
  }

  function startPose(target: ExhibitCamera, entering = false, exiting = false) {
    const from = capture();
    controls.enableDamping = false;
    controls.update();
    controls.enableDamping = !reducedMotion.matches;
    configureOrbit();
    if (reducedMotion.matches || !ready) {
      transit = null;
      restore(target);
      controls.enabled = true;
      host.dataset.camera = 'settled';
      return;
    }
    restore(from);
    transit = { from, to: target, entering, exiting, elapsed: 0 };
    controls.enabled = false;
    host.dataset.camera = 'moving';
  }

  function exteriorPath(from: T.Vector3, to: T.Vector3, progress: number) {
    if ((onSelect && Math.min(from.y, to.y) > podiumHeight) || !detailedBody) return from.clone().lerp(to, progress);
    const start = new T.Spherical().setFromVector3(from);
    const end = new T.Spherical().setFromVector3(to);
    const yaw = end.theta - start.theta;
    const radius = T.MathUtils.lerp(start.radius, end.radius, progress);
    const clearance = camera.aspect < 1 ? 0.2 * Math.abs(Math.sin(yaw)) * Math.sin(Math.PI * progress) : 0;
    return new T.Vector3().setFromSphericalCoords(
      radius * (1 + clearance),
      T.MathUtils.lerp(start.phi, end.phi, progress),
      start.theta + Math.atan2(Math.sin(yaw), Math.cos(yaw)) * progress,
    );
  }

  function updateTransit(delta: number) {
    if (!transit) return;
    const moving = transit;
    const throughDoor = moving.entering || moving.exiting;
    if (moving.entering && body.door.rotation.y > -0.89) return;
    moving.elapsed += delta;
    const duration = throughDoor ? 1.02 : 0.55;
    const t = Math.min(moving.elapsed / duration, 1);
    const ease = T.MathUtils.smoothstep(t, 0, 1);
    let position: T.Vector3;
    if (throughDoor) {
      const outside = v([0.1, 1.88, 3.08]);
      const first = moving.entering ? moving.from.position : moving.to.position;
      const second = moving.entering ? moving.to.position : moving.from.position;
      const route = moving.entering ? t : 1 - t;
      position =
        route < 0.64
          ? exteriorPath(first, outside, T.MathUtils.smoothstep(route, 0, 0.64))
          : outside.clone().lerp(second, T.MathUtils.smoothstep(route, 0.64, 1));
    } else if (state.level === 'podium') {
      if (onSelect) {
        position = exteriorPath(moving.from.position, moving.to.position, ease);
      } else {
        const from = moving.from.position.clone().sub(moving.from.target);
        const to = moving.to.position.clone().sub(moving.to.target);
        position = exteriorPath(from, to, ease).add(moving.from.target.clone().lerp(moving.to.target, ease));
      }
    } else {
      position = moving.from.position.clone().lerp(moving.to.position, ease);
    }
    restore({
      position,
      target: moving.from.target.clone().lerp(moving.to.target, ease),
      zoom: T.MathUtils.lerp(moving.from.zoom, moving.to.zoom, ease),
    });
    if (t === 1) {
      transit = null;
      controls.enabled = true;
      host.dataset.camera = 'settled';
    }
  }

  function updateBody() {
    const soft = state.level === 'podium' && state.body === 'visible';
    const outdoor = soft || state.level === 'interior' ? probe.daylight : undefined;
    if (garage) {
      garage.illuminate(world, renderer, sky);
    } else if (outdoor) {
      applyDaylight(world, renderer, sky, outdoor);
      light.intensity = fill.intensity = face.intensity = 0;
    } else {
      world.environment = soft ? probe.soft : probe.standard;
      world.environmentIntensity = 1.05;
      world.environmentRotation.y = 0;
      renderer.toneMappingExposure = 0.89;
      light.intensity = soft ? 0.09 : 1.8;
      fill.intensity = soft ? 0.06 : 1.13;
      face.intensity = soft ? 0.02 : 0.32;
      sky.color.setHex(0xf9f6f2);
      sky.groundColor.setHex(0x5d5654);
      sky.intensity = soft ? 4.9 : 0.69;
    }
    host.dataset.body = state.body;
    host.dataset.casing = state.casing;
    body.shell.visible = state.body !== 'hidden';
    if (underfloor) underfloor.visible = state.body === 'visible';
    body.interior.visible = state.body === 'visible' || state.level === 'interior';
    cabinFill.visible = state.level === 'interior';
    passengerFill.visible = cabinFill.visible;
    if (studio) {
      studio.contactShadows.visible = state.body === 'visible';
      studio.setTheme(state.dark ? 'dark' : 'light', outdoor?.shadow);
    }
    for (const object of shellMeshes) {
      const normal = object.userData.normalMaterial as T.Material;
      object.material = normal;
      object.castShadow = Boolean(object.userData.normalShadow);
      if (state.body !== 'ghost') continue;
      object.material = bodyGhost;
      object.castShadow = false;
    }
  }

  function updateStage(eyeHeight: number) {
    const below = eyeHeight <= podiumHeight + 0.01;
    const entering = transit?.entering && transit.elapsed < 0.72;
    const returningBelow = transit?.exiting && transit.to.position.y <= podiumHeight;
    const showStage = state.level === 'podium' || state.level === 'assembly' || state.level === 'drivetrain';
    const visible = !below && !returningBelow && !state.isolated && (showStage || Boolean(entering));
    if (stage.visible !== visible) {
      stage.visible = visible;
      onStageVisibility(visible);
    }
    inspectionLight.intensity =
      (state.level === 'podium' || entering) && state.body === 'visible' && detailedBody
        ? 2.45 * T.MathUtils.smoothstep(podiumHeight - eyeHeight, 0, 2.6)
        : 0;
  }

  function plateOrPart(id: string) {
    const selected = state.step === null ? state.part : clutchSteps[state.step].part;
    return selected === id || (selected === 'clutch-pack' && discs.has(id));
  }

  function showParts() {
    const rear = rearLevels.has(state.level);
    const closeup = state.level === 'clutch' || state.level === 'part';
    if (detailedBody) {
      for (const wheel of detailedBody.wheels.values()) wheel.visible = !closeup && !state.isolated;
      detailedBody.brakes.visible = !closeup && !state.isolated;
    }
    for (const part of vehicle.parts) {
      const drivetrain = state.body !== 'visible' || state.level === 'drivetrain';
      if (detailedBody && part.id === 'wheels') {
        part.group.visible = false;
        continue;
      }
      part.group.visible = closeup
        ? false
        : state.isolated
          ? !rear && plateOrPart(part.id)
          : part.id === 'wheels' ||
            (drivetrain && !(detail && rear && simplifiedRear.has(part.id))) ||
            (rear && activeShafts.has(part.id));
    }
    if (!detail) return;
    detail.root.visible = rear;
    for (const component of detail.parts) {
      component.group.visible =
        !state.isolated ||
        state.part === 'assembly' ||
        plateOrPart(component.id) ||
        (state.part === 'clutch' && clutchPieces.has(component.id));
      component.group.traverse((object) => {
        if (!(object instanceof T.Mesh)) return;
        const surface = object.userData.shell;
        object.visible = surface !== 'lid' || state.casing !== 'cutaway';
        const original = object.userData.normalMaterial as T.MeshStandardMaterial;
        object.material = original;
        const cut = state.casing === 'transparent' && surface;
        const selected = (state.level === 'part' || state.step !== null) && plateOrPart(component.id);
        if (!cut && !selected) return;
        const cache = cut ? glassGhosts : selectedMaterials;
        if (!cache.has(original)) {
          const alternative = original.clone();
          if (cut) {
            alternative.color.setHex(0x8aa6bc);
            alternative.transparent = true;
            alternative.opacity = 0.2;
            alternative.depthWrite = false;
          } else {
            alternative.color.lerp(new T.Color(0xf9b571), 0.48);
            alternative.emissive.setHex(0x43321f);
          }
          cache.set(original, alternative);
        }
        object.material = cache.get(original)!;
      });
    }
  }

  function updateParts() {
    for (const update of vehicle.updates) update(frame, 0, false);
    if (detailedBody) {
      detailedBody.wheels.get('WheelFrontLeft')!.rotation.z = frame.frontLeftAngle;
      detailedBody.wheels.get('WheelFrontRight')!.rotation.z = frame.frontRightAngle;
      detailedBody.wheels.get('WheelRearLeft')!.rotation.z = frame.leftAngle;
      detailedBody.wheels.get('WheelRearRight')!.rotation.z = frame.rightAngle;
    }
    if (detail) {
      for (const part of detail.parts) part.group.position.copy(part.base).addScaledVector(part.travel, explosion);
      for (const update of detail.updates) update(frame, explosion, state.step !== null);
    }
    world.updateMatrixWorld(true);
  }

  async function prepareDetail() {
    if (!palette || detail) return;
    detailLoading ??= import('./geometry/assembly')
      .then(({ buildAssembly }) => {
        if (disposed) return;
        detail = buildAssembly(palette);
        detail.root.position.copy(assemblyOrigin);
        detail.root.scale.setScalar(scale);
        detail.root.traverse((object) => {
          if (object instanceof T.Mesh) object.userData.normalMaterial = object.material;
        });
        world.add(detail.root);
        updateParts();
        showParts();
        invalidate();
      })
      .finally(() => {
        detailLoading = undefined;
      });
    await detailLoading;
  }

  function pick(e: PointerEvent) {
    const rect = canvas.getBoundingClientRect();
    const ray = new T.Raycaster();
    ray.setFromCamera(
      new T.Vector2(((e.clientX - rect.left) / rect.width) * 2 - 1, 1 - ((e.clientY - rect.top) / rect.height) * 2),
      camera,
    );
    const hits = ray.intersectObjects([body.root, vehicle.root, ...(detail?.root.visible ? [detail.root] : [])], true);
    hit: for (const { object } of hits) {
      if ((state.casing === 'transparent' && object.userData.shell) || object instanceof T.Line) continue;
      let pick: string | undefined;
      for (let node: T.Object3D | null = object; node && node !== world; node = node.parent) {
        if (!node.visible || (state.body === 'ghost' && node === body.shell)) continue hit;
        pick ??= (node.userData.exhibitPick ?? node.userData.id) as string | undefined;
      }
      if (pick && pick !== 'body' && pick !== 'interior') return pick;
      if (pick === 'body' || pick === 'interior') return null;
    }
    return null;
  }

  const events = new AbortController();
  const listener = { signal: events.signal };
  if (onSelect) {
    let pointer: { id: number; x: number; y: number; dragged: boolean } | null = null;
    canvas.addEventListener(
      'pointerdown',
      (e) => {
        if (pointer) {
          pointer.dragged = true;
          return;
        }
        if (!controls.enabled || e.button !== 0) return;
        pointer = { id: e.pointerId, x: e.clientX, y: e.clientY, dragged: false };
      },
      listener,
    );
    let hoverTime = 0;
    canvas.addEventListener(
      'pointermove',
      (e) => {
        if (pointer) {
          if (Math.hypot(pointer.x - e.clientX, pointer.y - e.clientY) > 5) pointer.dragged = true;
        } else if (e.pointerType === 'mouse' && performance.now() - hoverTime > 80) {
          hoverTime = performance.now();
          canvas.style.cursor = pick(e) ? 'pointer' : 'grab';
        }
      },
      listener,
    );
    canvas.addEventListener(
      'pointerup',
      (e) => {
        if (pointer?.id !== e.pointerId) return;
        const gesture = pointer;
        pointer = null;
        if (gesture.dragged || Math.hypot(gesture.x - e.clientX, gesture.y - e.clientY) > 5) return;
        const id = pick(e);
        if (id) onSelect(id);
      },
      listener,
    );
    canvas.addEventListener(
      'pointercancel',
      () => {
        pointer = null;
      },
      listener,
    );
    canvas.addEventListener(
      'lostpointercapture',
      () => {
        pointer = null;
      },
      listener,
    );
  }
  canvas.addEventListener(
    'keydown',
    (event) => {
      if (event.ctrlKey || event.altKey || event.metaKey || !controls.enabled) return;
      const step = { ArrowLeft: [-0.15, 0], ArrowRight: [0.15, 0], ArrowUp: [0, -0.15], ArrowDown: [0, 0.15] }[
        event.key
      ];
      if (step) {
        const offset = new T.Spherical().setFromVector3(camera.position.clone().sub(controls.target));
        offset.theta += step[0];
        offset.phi = T.MathUtils.clamp(offset.phi + step[1], 0.05, controls.maxPolarAngle);
        camera.position.copy(controls.target).add(new T.Vector3().setFromSpherical(offset));
        controls.update();
        invalidate();
      } else if (event.key === 'Home') startPose(pose());
      else if (['+', '=', '-'].includes(event.key)) {
        camera.zoom = T.MathUtils.clamp(camera.zoom * (event.key === '-' ? 0.85 : 1.18), 0.65, 3);
        camera.updateProjectionMatrix();
        invalidate();
      } else return;
      event.preventDefault();
    },
    listener,
  );
  controls.addEventListener('change', invalidate);
  document.addEventListener('visibilitychange', invalidate, listener);

  let resized = false;
  const resize = new ResizeObserver(() => {
    const previous = resized && state.level === 'podium' && !transit ? pose() : null;
    const refitPodium =
      previous &&
      camera.zoom === previous.zoom &&
      camera.position.distanceToSquared(previous.position) < 1e-8 &&
      controls.target.distanceToSquared(previous.target) < 1e-8;
    width = Math.max(1, host.clientWidth);
    height = Math.max(1, host.clientHeight);
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    if (garage) camera.fov = T.MathUtils.clamp(2 * T.MathUtils.radToDeg(Math.atan(0.36 / camera.aspect)), 22, 85);
    camera.updateProjectionMatrix();
    if (!resized || refitPodium) {
      restore(pose());
      resized = true;
    }
    invalidate();
  });
  resize.observe(host);
  const intersection = new IntersectionObserver(([entry]) => {
    onscreen = entry.isIntersecting;
    invalidate();
  });
  intersection.observe(host);

  function draw(now: number) {
    if (disposed) return;
    frameId = 0;
    const dt = Math.min(0.09, (now - lastTime) / 1000);
    lastTime = now;
    if (!onscreen || document.hidden || !resized) return;
    const rate = reducedMotion.matches ? 1 : 1 - Math.exp(-dt * 10);
    const turn = state.level === 'interior' || transit?.exiting ? -1.12 : 0;
    if (Math.abs(turn - body.door.rotation.y) > 0.0005) {
      body.door.rotation.y = T.MathUtils.lerp(body.door.rotation.y, turn, rate);
      host.dataset.door = body.door.rotation.y < -0.89 ? 'open' : 'closed';
      invalidate();
    }
    if (Math.abs(state.exploded - explosion) > 0.001) {
      explosion = T.MathUtils.lerp(explosion, state.exploded, rate);
      updateParts();
      invalidate();
    }
    updateTransit(dt);
    if (controls.enabled) controls.update();
    const view = onSelect ? camera : exteriorLens(camera, controls.target, lens, garage?.bounds);
    updateStage(view.position.y);
    try {
      renderer.render(world, view);
    } catch (error) {
      console.error('Could not render vehicle', error);
      cancelAnimationFrame(frameId);
      onDeviceLost();
      return;
    }
    if (onSelect && state.labels && state.level === 'podium') {
      const point = rearMarker.clone();
      point.z = Math.sign(camera.position.z || 1) * rearMarker.z;
      point.project(camera);
      onMarker(
        ((point.x + 1) * width) / 2,
        ((1 - point.y) * height) / 2,
        Math.abs(point.x) < 0.96 && Math.abs(point.y) < 0.9 && Math.abs(point.z) < 1,
      );
    } else if (onSelect) onMarker(0, 0, false);
    if (!ready) host.dataset.ready = 'true';
    ready = true;
  }
  host.dataset.camera = 'settled';
  host.dataset.door = 'closed';
  updateBody();
  showParts();
  updateParts();
  invalidate();
  return {
    capture,
    prepareDetail,
    detailedBody: Boolean(detailedBody),
    setState(next: ExhibitState, nextPose: ExhibitCamera | null | undefined) {
      const previous = state;
      state = next;
      updateBody();
      showParts();
      configureOrbit();
      const entering = previous.level !== 'interior' && state.level === 'interior';
      const exiting = previous.level === 'interior' && state.level !== 'interior';
      if (nextPose !== undefined) startPose(nextPose ?? pose(), entering, exiting);
      invalidate();
    },
    animate(next: SimFrame) {
      frame = next;
      updateParts();
      invalidate();
    },
    focus() {
      canvas.focus({ preventScroll: true });
    },
    dispose() {
      disposed = true;
      cancelAnimationFrame(frameId);
      controls.dispose();
      resize.disconnect();
      intersection.disconnect();
      events.abort();
      canvas.remove();
      disposeScene(
        world,
        [bodyGhost, ...Object.values(palette ?? {}), ...glassGhosts.values(), ...selectedMaterials.values()],
        garage?.textures,
      );
      probe.dispose();
      renderer.dispose();
    },
  };
}

export type ExhibitScene = Awaited<ReturnType<typeof createExhibitScene>>;
