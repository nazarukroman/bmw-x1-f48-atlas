import './study.css';
import { html, render } from 'lit';
import * as T from 'three/webgpu';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { createRenderer, rendererBackend } from './webgpu';
import { disposeScene } from './geometry/dispose-scene';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { openBodyOverlays } from './inspection-overlays';
import photoCamera from '../public/inspection/corner-camera.json';
import cornerOrbit from '../public/inspection/corner-orbit.json';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { applyDaylight, createExhibitStage, studioReflections } from './exhibit-studio';
import exterior from '../public/models/inspection/exterior.glb' with { type: 'file' };
import corner from '../public/models/inspection/corner.glb' with { type: 'file' };
import cabin from '../public/models/inspection/cabin.glb' with { type: 'file' };
import cargo from '../public/models/inspection/cargo.glb' with { type: 'file' };
import engine from '../public/models/study/engine.glb' with { type: 'file' };
import tyre from '../public/models/inspection/tyre.glb' with { type: 'file' };
import underfloor from '../public/models/inspection/underfloor.glb' with { type: 'file' };
import exhaust from '../public/models/inspection/exhaust.glb' with { type: 'file' };

import rearRevision from '../public/inspection/rear-revision.jpg' with { type: 'file' };
import frontPoster from '../public/inspection/front-bumper.jpg' with { type: 'file' };
import frontReview from '../public/inspection/front-bumper-review.jpg' with { type: 'file' };
import frontReflections from '../blender/podium/review/front-reflections.jpg' with { type: 'file' };
import stance from '../public/inspection/wheel-stance.jpg' with { type: 'file' };
import panelReview from '../public/inspection/body-lines.jpg' with { type: 'file' };
import seatReview from '../public/inspection/seat-views.jpg' with { type: 'file' };
import frontSeatPoster from '../public/inspection/front-seat.jpg' with { type: 'file' };
import rearSeatPoster from '../public/inspection/rear-seat.jpg' with { type: 'file' };
import rearPoster from '../public/inspection/bumper.jpg' with { type: 'file' };
import switchPoster from '../public/inspection/window-switches.jpg' with { type: 'file' };
import cabinDetails from '../public/inspection/door-seat-comparison.jpg' with { type: 'file' };
import shapeSheet from '../public/inspection/overlays.jpg' with { type: 'file' };
import bodyRevision from '../public/inspection/body-revision.jpg' with { type: 'file' };
import rearConsole from '../public/inspection/rear-console.jpg' with { type: 'file' };
import wheelPhoto from '../public/inspection/wheel-photo.jpg' with { type: 'file' };
import headlampPhoto from '../public/inspection/headlamp-photo.jpg' with { type: 'file' };
import cornerPhoto from '../public/inspection/corner-photo.jpg' with { type: 'file' };
import orbitVideo from '../public/inspection/corner-orbit.mp4' with { type: 'file' };
import cabinSheet from '../public/inspection/cabin-comparison.jpg' with { type: 'file' };
import cargoSheet from '../public/inspection/cargo-comparison.jpg' with { type: 'file' };
import engineSheet from '../blender/review/compare-engine.jpg' with { type: 'file' };
import exhaustSheet from '../public/inspection/exhaust-comparison.jpg' with { type: 'file' };

import reconstructionCorner from '../public/models/study/corner.glb' with { type: 'file' };
import formaRim from '../public/models/study/forma-rim.glb' with { type: 'file' };
import wheelFittings from '../public/models/study/wheel-fittings.glb' with { type: 'file' };

import rotor from '../public/models/study/brake-rotor.glb' with { type: 'file' };
import outlet from '../public/models/study/outlet.glb' with { type: 'file' };
import wheelComparison from '../forma/wheel-comparison.jpg' with { type: 'file' };

import exteriorPoster from '../public/inspection/exterior.jpg' with { type: 'file' };
import cornerPoster from '../public/inspection/corner.jpg' with { type: 'file' };
import cabinPoster from '../public/inspection/cabin.jpg' with { type: 'file' };
import enginePoster from '../public/inspection/engine.jpg' with { type: 'file' };
import cargoPoster from '../public/inspection/cargo.jpg' with { type: 'file' };
import exhaustPoster from '../public/inspection/exhaust.jpg' with { type: 'file' };
import treadPoster from '../public/inspection/tread.jpg' with { type: 'file' };
import sidewallPoster from '../public/inspection/sidewall.jpg' with { type: 'file' };
import tyrePoster from '../public/inspection/tyre.jpg' with { type: 'file' };
import underfloorPoster from '../public/inspection/underfloor.jpg' with { type: 'file' };
import wheelPoster from '../public/inspection/wheel-poster.jpg' with { type: 'file' };
import formaPoster from '../public/inspection/forma-poster.jpg' with { type: 'file' };
import outletPoster from '../public/inspection/outlet-poster.jpg' with { type: 'file' };
import rotorPoster from '../public/inspection/rotor-poster.jpg' with { type: 'file' };
interface Study {
  name: string;
  url: string;
  note: string;
  direction: [number, number, number];
}
const modes = {
  rotor: {
    name: 'Тормозной диск · Forma',
    url: rotor,
    note: 'Рабочее кольцо и ступичная часть. Размеры по текущей модели.',
    direction: [0.3, 1, 0.52],
  },
  outlet: {
    name: 'Насадка выпуска · Forma',
    url: outlet,
    note: 'Полый патрубок с закатанной кромкой. Диаметры по текущей модели.',
    direction: [0.4, 1, 0.95],
  },
  tyre: {
    name: 'Шина · Opera Gold',
    url: tyre,
    note: 'Kumho Opera Gold · 235/45 ZR18 98W. Шаг блоков и глубина канавок оценочные.',
    direction: [1.18, 0.46, 0.89],
  },
  wheel: {
    name: 'Диск · реконструкция',
    url: reconstructionCorner,
    note: 'Переднее колесо. Ракурс по фото 05.',
    direction: [0.03, 0.28, 1],
  },
  forma: {
    name: 'Диск · Forma',
    url: reconstructionCorner,
    note: 'Диск по фото 05. Глубина посадки и внутренний профиль обода оценочные.',
    direction: [0.03, 0.28, 1],
  },
  exterior: {
    name: 'Кузов',
    url: exterior,
    note: 'Серый металлик. Код краски требует сверки с наклейкой автомобиля.',
    direction: [-0.84, 0.25, 1],
  },
  corner: {
    name: 'Переднее крыло',
    url: corner,
    note: 'Кадр 01 · Encar. Перетащите узел для осмотра. Кнопка «Проверить блики» поворачивает освещение.',
    direction: [-0.79, 0.32, 1.25],
  },
  cabin: {
    name: 'Салон',
    url: cabin,
    note: 'Чёрная кожа, трёхспицевый руль и электронный селектор. Размер активной области экрана пока оценочный.',
    direction: [1, 0.5, 0.35],
  },
  cargo: {
    name: 'Багажник',
    url: cargo,
    note: 'Объём по кадру 24. Для проверки пола и боковин нужны глубина и ширина между арками.',
    direction: [1.3, 0.58, 0.32],
  },
  engine: {
    name: 'Моторный отсек',
    url: engine,
    note: 'Видимые сверху крышки и бачки по кадру 06. Трассы под крышками показаны схематично.',
    direction: [-0.84, 1.38, 0.35],
  },
  underfloor: {
    name: 'Днище',
    url: underfloor,
    note: 'Подвеска, полуоси, редуктор и выпуск xDrive. Форма и расположение деталей восстановлены ориентировочно.',
    direction: [0.032, -1, 0.37],
  },
  exhaust: {
    name: 'Выпуск',
    url: exhaust,
    note: 'Две круглые трубы. Положение правой заслонки задаётся вручную для демонстрации.',
    direction: [1.22, 0.6, -0.49],
  },
} satisfies Record<string, Study>;
type Mode = keyof typeof modes;
const query = new URLSearchParams(location.search);
const requested = query.get('study');
let mode: Mode = requested && Object.hasOwn(modes, requested) ? (requested as Mode) : 'corner';
const posters = {
  tyre: tyrePoster,
  wheel: wheelPoster,
  forma: formaPoster,
  outlet: outletPoster,
  rotor: rotorPoster,
  exterior: exteriorPoster,
  corner: cornerPoster,
  cabin: cabinPoster,
  cargo: cargoPoster,
  engine: enginePoster,
  underfloor: underfloorPoster,
  exhaust: exhaustPoster,
} satisfies Record<Mode, string>;
const reviewSheets: Record<Mode, [string, string][]> = {
  rotor: [],
  outlet: [],
  tyre: [],
  wheel: [['Фото 05 и оба диска', wheelComparison]],
  forma: [['Фото 05 и оба диска', wheelComparison]],
  exterior: [
    ['Передний бампер · фото и исправленная поверхность', frontReview],
    ['Блик под фарой до и после правки', frontReflections],
    ['Посадка колёс и зазоры в арках', stance],
    ['Капот, двери, задние крылья и крышка багажника', panelReview],
    ['Задний бампер и посадка насадок · кадры 02 и 04', rearRevision],
    ['Передний бампер и боковой профиль', bodyRevision],
  ],
  corner: [
    ['Диск и шина · кадр 05', wheelPhoto],
    ['Оптика · кадр 32, зеркально для левой стороны', headlampPhoto],
    ['Кузов · четыре наложения с контрольных камер', shapeSheet],
  ],
  cabin: [
    ['Панель, руль и консоль', cabinSheet],
    ['Сиденья через открытые двери', seatReview],
    ['Задние дефлекторы и разъёмы USB-C', rearConsole],
    ['Дверные карты и задний ряд', cabinDetails],
  ],
  cargo: [['Обшивка багажника', cargoSheet]],
  engine: [['Видимые узлы сверху', engineSheet]],
  underfloor: [],
  exhaust: [['Задняя банка и патрубки', exhaustSheet]],
};
type Lighting = 'daylight' | 'soft' | 'raking';
let selectedLight: Lighting = 'daylight';
let valveOpen = false;
let focusValve = false;
const detailViews = {
  tread: { mode: 'tyre', poster: treadPoster },
  sidewall: { mode: 'tyre', poster: sidewallPoster },
  front: { mode: 'exterior', poster: frontPoster },
  rear: { mode: 'exterior', poster: rearPoster },
  underside: { mode: 'exterior', poster: underfloorPoster },
  'front-axle': { mode: 'underfloor', poster: underfloorPoster },
  'rear-axle': { mode: 'underfloor', poster: underfloorPoster },
  door: { mode: 'cabin', poster: switchPoster },
  console: { mode: 'cabin', poster: cabinPoster },
  'front-seat': { mode: 'cabin', poster: frontSeatPoster },
  'rear-seat': { mode: 'cabin', poster: rearSeatPoster },
} as const;
type DetailView = keyof typeof detailViews;
const requestedView = query.get('view');
let detailView: DetailView | null =
  requestedView && Object.hasOwn(detailViews, requestedView) && detailViews[requestedView as DetailView].mode === mode
    ? (requestedView as DetailView)
    : null;
let generation = 0;
let active: T.Object3D | undefined;
let status = 'Загружаем модель…';
let error = false;
const world = new T.Scene();
const camera = new T.PerspectiveCamera(34, 1, 0.006, 60);
const matchedCamera = new T.PerspectiveCamera();
const opticalRotation = new T.Quaternion();
let matchedAzimuth = 0;
const orbitDirection = new T.Vector3();
const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const key = new T.DirectionalLight(0xfffbf6);
const fill = new T.HemisphereLight(0xf3f6fa, 0x6d6c71);
const lighting = {
  body: { key: 0.065, fill: 4.9, environment: 1.05 },
  cabin: { key: 2.8, fill: 2.85, environment: 1 },
  parts: { key: 2.15, fill: 1.3, environment: 1.24 },
  raking: { key: 4.1, fill: 0.65, environment: 0.85 },
};
const inspectionLight = new T.DirectionalLight(0xfffcf7, 0);
inspectionLight.position.set(1.4, -4, 1.7);
world.add(key, fill, inspectionLight);
const inspectionBackground = new T.Color(0xced1d4);
const stage = createExhibitStage(-0.009, [-2.71, 2.63], 1.561);
world.add(stage.group);
let renderer: T.Renderer;
let reflections: ReturnType<typeof studioReflections>;
let gpuFailed = false;
let sweepStarted: number | undefined;
let environmentAngle = -0.33;
let controls: OrbitControls;
const host = document.createElement('main');
host.className = 'study';
document.querySelector('#app')!.replaceChildren(host);
host.innerHTML =
  '<header><a href="./">← Атлас автомобиля</a><h1>BMW X1 <span>F48 LCI</span></h1></header><div class="study-stage"><aside class="study-references" aria-label="Контроль переднего узла"></aside><section class="study-live"><h2>Three.js</h2><div class="study-view"></div></section></div><section class="study-tools" aria-label="Осмотр модели"></section>';
const viewport = host.querySelector<HTMLElement>('.study-view')!;
const tools = host.querySelector<HTMLElement>('.study-tools')!;
let pendingFrame = 0;

function references() {
  const section = host.querySelector<HTMLElement>('.study-references')!;
  host.dataset.mode = mode;
  section.hidden = mode !== 'corner';
  if (mode === 'corner')
    render(
      html`<figure>
          <figcaption>Фотография · xDrive20i</figcaption>
          <img src=${cornerPhoto} alt="Левое крыло, фара и переднее колесо на фотографии 01" />
        </figure>
        <figure>
          <figcaption>
            Blender · та же камера
            <a href=${orbitVideo} target="_blank" rel="noopener" aria-label="Видео вращения в Blender и Three.js"
              >Видео</a
            >
          </figcaption>
          <img src=${cornerPoster} alt="Те же детали в Blender, с ракурса фотографии" />
        </figure>`,
      section,
    );
}

function showPoster(message: string) {
  status = message;
  error = true;
  sweepStarted = undefined;
  cancelAnimationFrame(pendingFrame);
  pendingFrame = 0;
  const poster = new Image();
  poster.className = 'study-poster';
  poster.src = detailView ? detailViews[detailView].poster : posters[mode];
  poster.alt = 'Статичный вид · ' + modes[mode].name;
  viewport.replaceChildren(poster);
  delete viewport.dataset.ready;
  viewport.dataset.backend = 'poster';
  host.querySelector('.study-live h2')!.textContent = 'Статичный вид';
  toolsView();
}

function rendererFailed() {
  gpuFailed = true;
  generation++;
  controls?.dispose();
  reflections?.dispose();
  showPoster('3D недоступно. Показан статичный вид.');
}

function toggleSweep() {
  if (sweepStarted !== undefined) sweepStarted = undefined;
  else sweepStarted = performance.now();
  toolsView();
  invalidate();
}

function inspectionCamera() {
  matchedCamera.copy(camera, false);
  matchedCamera.quaternion.multiply(opticalRotation);
  orbitDirection.copy(camera.position).sub(controls.target);
  const angle = Math.atan2(orbitDirection.x, orbitDirection.z) - matchedAzimuth;
  const samples = cornerOrbit.samples;
  const index = T.MathUtils.euclideanModulo(angle / (Math.PI * 2), 1) * samples.length;
  const lower = Math.floor(index);
  const from = samples[lower];
  const to = samples[(lower + 1) % samples.length];
  const fraction = index - lower;
  matchedCamera.zoom *= T.MathUtils.lerp(from[0], to[0], fraction);
  matchedCamera.view!.offsetX += T.MathUtils.lerp(from[1], to[1], fraction);
  matchedCamera.view!.offsetY += T.MathUtils.lerp(from[2], to[2], fraction);
  matchedCamera.updateProjectionMatrix();
  return matchedCamera;
}

function invalidate() {
  if (pendingFrame || !renderer || gpuFailed || error || !active || document.hidden) return;
  pendingFrame = requestAnimationFrame((time) => {
    pendingFrame = 0;
    if (!active) return;
    controls.update();
    stage.group.visible = mode === 'exterior' && camera.position.y > 0;
    inspectionLight.intensity = mode === 'exterior' ? 2.45 * T.MathUtils.smoothstep(-camera.position.y, 0, 1.1) : 0;
    if (sweepStarted !== undefined) {
      const progress = Math.min(1, (time - sweepStarted) / 5400);
      world.environmentRotation.y = environmentAngle + Math.PI * 2 * progress;
      if (progress === 1) {
        sweepStarted = undefined;
        toolsView();
      }
    }
    try {
      renderer.render(world, mode === 'corner' ? inspectionCamera() : camera);
    } catch {
      rendererFailed();
      return;
    }
    if (sweepStarted !== undefined) invalidate();
    viewport.dataset.calls = String(renderer.info.render.drawCalls);
    viewport.dataset.triangles = String(renderer.info.render.triangles);
    viewport.dispatchEvent(new CustomEvent('study-frame', { detail: time }));
    if (!viewport.dataset.ready) viewport.dataset.ready = mode;
  });
}

function layout() {
  if (!renderer || gpuFailed) return;
  const { width, height } = viewport.getBoundingClientRect();
  if (!width || !height) return;
  renderer.setSize(width, height, false);
  camera.aspect = width / height;
  camera.updateProjectionMatrix();
  if (active) frameModel();
}

function frameModel() {
  if (!active || gpuFailed) return;
  camera.clearViewOffset();
  camera.fov = 34;
  camera.up.set(0, 1, 0);
  const area = viewport.getBoundingClientRect();
  camera.aspect = area.width / area.height;
  if (mode === 'corner') {
    const [w, h] = photoCamera.size;
    const [l, t, r, b] = photoCamera.crop;
    const scale = Math.max((r - l) / area.width, (b - t) / area.height);
    const width = area.width * scale;
    const height = area.height * scale;
    const [px, py] = photoCamera.principal;
    camera.fov = T.MathUtils.radToDeg(2 * Math.atan(h / (2 * photoCamera.focal)));
    camera.setViewOffset(w, h, (w - width + l + r) / 2 - px, (h - height + t + b) / 2 - py, width, height);
    const toWorld = ([x, y, z]: number[]) => new T.Vector3(x, z, -y);
    camera.position.copy(toWorld(photoCamera.eye));
    controls.target.copy(toWorld(cornerOrbit.target));
    orbitDirection.copy(camera.position).sub(controls.target);
    matchedAzimuth = Math.atan2(orbitDirection.x, orbitDirection.z);
    controls.update();
    const basis = new T.Matrix4().makeBasis(
      toWorld(photoCamera.right),
      toWorld(photoCamera.up),
      toWorld(photoCamera.back),
    );
    opticalRotation.copy(camera.quaternion).invert().multiply(new T.Quaternion().setFromRotationMatrix(basis));
    invalidate();
    return;
  }
  camera.updateProjectionMatrix();
  const bounds = new T.Box3().setFromObject(active, true);
  const center = bounds.getCenter(new T.Vector3());
  const direction = new T.Vector3(...modes[mode].direction).normalize();
  if (mode === 'wheel' || mode === 'forma') {
    center.set(-1.355, 0.34, 0.89);
    camera.position.copy(center).addScaledVector(direction, Math.max(1.3, 1.3 / camera.aspect));
  } else if (mode === 'tyre' && detailView === 'tread') {
    direction.set(1, 0.03, 0).normalize();
    camera.position.copy(center).addScaledVector(direction, 0.34 + Math.max(0.392, 0.44 / camera.aspect));
  } else if (mode === 'tyre' && detailView === 'sidewall') {
    center.y += 0.275;
    direction.set(0, 0.13, 1).normalize();
    camera.position.copy(center).addScaledVector(direction, 0.115 + Math.max(0.29, 0.68 / camera.aspect));
  } else if (mode === 'exterior' && detailView === 'front') {
    center.set(-1.97, 0.57, 0);
    direction.set(-2.43, 0.61, -2.13).normalize();
    camera.position.copy(center).addScaledVector(direction, Math.max(2.06, 3.9 / camera.aspect));
  } else if (mode === 'exterior' && detailView === 'rear') {
    center.set(2.05, 0.45, 0.09);
    direction.set(1, 0.2, 0.73).normalize();
    camera.position.copy(center).addScaledVector(direction, Math.max(1.8, 3.5 / camera.aspect));
  } else if (mode === 'underfloor' && (detailView === 'front-axle' || detailView === 'rear-axle')) {
    const front = detailView === 'front-axle';
    center.set(front ? -1.355 : 1.315, 0.29, 0);
    direction.set(front ? 0.53 : -0.53, -1, 0.1).normalize();
    camera.position.copy(center).addScaledVector(direction, Math.max(2.49, 3.69 / camera.aspect));
  } else if (mode === 'exhaust' && focusValve) {
    active.getObjectByName('ExhaustFlap_Right')!.getWorldPosition(center);
    direction.set(1, 0.13, -0.1).normalize();
    camera.position.copy(center).addScaledVector(direction, 0.43);
  } else if (mode === 'cabin') {
    const frontDoor = active.getObjectByName('PassengerDoorFront');
    const rearDoor = active.getObjectByName('PassengerDoorRear');
    if (frontDoor) frontDoor.rotation.y = detailView === 'front-seat' ? 1.15 : 0;
    if (rearDoor) rearDoor.rotation.y = detailView === 'rear-seat' ? 1.15 : 0;
    if (detailView === 'front-seat' || detailView === 'rear-seat') {
      const front = detailView === 'front-seat';
      center.set(front ? 0.07 : 0.82, front ? 0.84 : 0.81, front ? -0.23 : -0.14);
      camera.position.set(front ? -0.13 : 0.8, front ? 1.04 : 1.08, front ? -1 : -0.98);
      camera.fov = T.MathUtils.radToDeg(
        2 * Math.atan(18 / ((front ? 22 : 21) * T.MathUtils.clamp(camera.aspect, 0.92, 1.6))),
      );
      camera.updateProjectionMatrix();
    } else if (detailView === 'door') {
      center.set(-0.333, 0.809, 0.698);
      camera.position
        .copy(center)
        .addScaledVector(new T.Vector3(0.1, 0.85, -0.54).normalize(), Math.max(0.33, 0.42 / camera.aspect));
    } else if (detailView === 'console') {
      center.set(0.29, 0.555, 0);
      camera.position.set(0.581, 0.665, 0.006);
      camera.fov = T.MathUtils.radToDeg(2 * Math.atan(18 / (29 * Math.min(1.57, camera.aspect))));
      camera.updateProjectionMatrix();
    } else {
      center.set(-0.47, 0.83, 0.14);
      camera.position.set(0.325, 1.18, 0.04);
      camera.fov = T.MathUtils.radToDeg(2 * Math.atan(0.865 / T.MathUtils.clamp(camera.aspect, 0.9, 1.82)));
      camera.updateProjectionMatrix();
    }
  } else {
    if (mode === 'underfloor' || detailView === 'underside') {
      center.set(0, 0.3, 0);
      if (camera.aspect < 1) direction.set(0.38, -1, 0.018).normalize();
      else direction.set(...modes.underfloor.direction).normalize();
    }
    const basis = new T.Matrix4().lookAt(direction, new T.Vector3(), camera.up);
    const inverse = new T.Quaternion().setFromRotationMatrix(basis).invert();
    const tangent = Math.tan(T.MathUtils.degToRad(camera.fov * 0.5));
    let distance = 0;
    const local = new T.Vector3();
    active.traverse((node) => {
      if (!(node instanceof T.Mesh)) return;
      const positions = node.geometry.getAttribute('position');
      for (let i = 0; i < positions.count; i++) {
        local.fromBufferAttribute(positions, i).applyMatrix4(node.matrixWorld).sub(center).applyQuaternion(inverse);
        distance = Math.max(
          distance,
          local.z + Math.max(Math.abs(local.x) / (camera.aspect * 0.86), Math.abs(local.y) / 0.79) / tangent,
        );
      }
    });
    camera.position.copy(center).addScaledVector(direction, distance);
  }
  controls.target.copy(center);
  controls.update();
  invalidate();
}

function isExterior() {
  return mode === 'exterior' || mode === 'corner';
}

function lightMode(): Lighting {
  if (selectedLight === 'daylight' && (!isExterior() || !reflections?.daylight)) return 'soft';
  return selectedLight;
}

function light() {
  const current = lightMode();
  viewport.dataset.light = current;
  const outdoor = current === 'daylight' ? reflections.daylight : undefined;
  stage.setTheme('studio', outdoor?.shadow);
  if (outdoor) {
    applyDaylight(world, renderer, fill, outdoor);
    environmentAngle = world.environmentRotation.y;
    key.intensity = 0;
    invalidate();
    return;
  }
  fill.color.setHex(0xf3f6fa);
  fill.groundColor.setHex(mode === 'underfloor' ? 0xe1e3e4 : 0x6d6c71);
  const hardLight = current === 'raking';
  const softBody = !hardLight && isExterior();
  const softCabin = !hardLight && mode === 'cabin';
  const preset = hardLight ? lighting.raking : softBody ? lighting.body : softCabin ? lighting.cabin : lighting.parts;
  world.environment = softBody ? reflections.soft : reflections.standard;
  key.color.set(hardLight ? 0xffcb94 : 0xfffbf6);
  key.intensity = preset.key;
  key.position.set(...((hardLight ? [-3.4, 1.7, -1.8] : [-2.8, 5, 3.1]) as [number, number, number]));
  if (mode === 'underfloor') key.position.y *= -1;
  if (mode === 'tyre') {
    if (hardLight) key.position.set(1.5, 3.2, -3.5);
    else key.position.set(3.2, 4.1, 2.6);
    fill.groundColor.setHex(0xc1c4c7);
  }
  fill.intensity = preset.fill * (mode === 'tyre' ? 1.48 : 1);
  renderer.toneMappingExposure = mode === 'corner' ? (hardLight ? 1.55 : 1.2) : 1;
  world.environmentIntensity = preset.environment;
  environmentAngle = hardLight ? 1.18 : mode === 'corner' ? 4.35 : -0.33;
  if (softCabin) {
    key.position.set(-0.8, 1, -2);
    fill.color.setHex(0xe8f0ff);
    fill.groundColor.setHex(0xa09a90);
    renderer.toneMappingExposure = 1.18;
    environmentAngle = 2.55;
  }
  world.environmentRotation.y = environmentAngle;
  invalidate();
}

function prepareCabin(model: T.Object3D) {
  const trim = new Set(['doors', 'steering_wheel', 'Torpeda', 'Tonel', 'Potolok']);
  const materials = new Set<T.MeshStandardMaterial>();
  model.traverse((node) => {
    if (!(node instanceof T.Mesh)) return;
    for (const material of [node.material].flat()) {
      if (material instanceof T.MeshStandardMaterial) materials.add(material);
    }
  });
  for (const material of materials) {
    const name = material.name;
    if (material.map) material.map.anisotropy = 4;
    const seat = name === 'front_seat' || name === 'back_seat';
    if (seat || trim.has(name)) {
      material.color.setScalar(seat ? 2.55 : 1.65);
      material.roughness = name === 'Torpeda' ? 0.57 : 0.51;
      if (material instanceof T.MeshPhysicalMaterial) material.specularIntensity = 0.37;
    } else if (name === 'Seat | charcoal grain') {
      material.color.setScalar(0.018);
      material.roughness = 0.61;
    } else if (name === 'Seat | armrest insert') {
      material.color.setScalar(0.012);
    } else if (name.includes('satin')) {
      material.color.setScalar(0.335);
      material.roughness = 0.34;
    }
  }
}

function applyValve() {
  const disc = active?.getObjectByName('ExhaustFlap_Right');
  if (disc) disc.rotation.z = valveOpen ? -T.MathUtils.degToRad(82) : 0;
  viewport.dataset.valve = String(disc?.rotation.z ?? '');
  invalidate();
}

function showReview() {
  const dialog = document.createElement('dialog');
  dialog.className = 'study-review';
  dialog.setAttribute('aria-label', 'Сравнение с референсами');
  render(
    html`<button autofocus @click=${() => dialog.close()}>Закрыть</button> ${reviewSheets[mode].map(
        ([caption, src]) =>
          html`<figure>
            <figcaption>${caption}</figcaption>
            <a href=${src} target="_blank" rel="noopener"><img src=${src} alt=${caption} /></a>
          </figure>`,
      )}`,
    dialog,
  );
  dialog.addEventListener('close', () => dialog.remove(), { once: true });
  host.append(dialog);
  dialog.showModal();
}
function detailButton(view: DetailView, label: string) {
  return html`<button
    aria-pressed=${detailView === view}
    @click=${() => {
      detailView = detailView === view ? null : view;
      const url = new URL(location.href);
      if (detailView) url.searchParams.set('view', detailView);
      else url.searchParams.delete('view');
      history.replaceState(null, '', url);
      frameModel();
      toolsView();
    }}
  >
    ${label}
  </button>`;
}

function toolsView() {
  const currentLight = lightMode();
  render(
    html`<div class="study-inputs">
        <label
          >Узел
          <select
            aria-label="Узел"
            .value=${mode}
            @change=${(e: Event) => void select((e.target as HTMLSelectElement).value as Mode)}
          >
            ${Object.entries(modes).map(([id, item]) => html`<option value=${id} ?selected=${id === mode}>${item.name}</option>`)}
          </select></label
        >
        <label
          >Свет
          <select
            aria-label="Свет"
            ?disabled=${gpuFailed || error}
            @change=${(e: Event) => {
              selectedLight = (e.target as HTMLSelectElement).value as Lighting;
              sweepStarted = undefined;
              light();
              toolsView();
            }}
          >
            ${isExterior() && reflections?.daylight ? html`<option value="daylight" ?selected=${currentLight === 'daylight'}>Дневной</option>` : ''}
            <option value="soft" ?selected=${currentLight === 'soft'}>Рассеянный</option>
            <option value="raking" ?selected=${currentLight === 'raking'}>Скользящий</option>
          </select></label
        >
        <button ?disabled=${gpuFailed || error} @click=${frameModel}>Вернуть ракурс</button>
        ${
          (mode === 'corner' || mode === 'exterior' || mode === 'cabin' || mode === 'tyre') && !gpuFailed && !error
            ? html`<button aria-pressed=${sweepStarted !== undefined} @click=${toggleSweep}>
                ${sweepStarted === undefined ? 'Проверить блики' : 'Остановить свет'}
              </button>`
            : ''
        }
        ${mode === 'corner' || mode === 'exterior' ? html`<button @click=${() => openBodyOverlays(host)}>Наложения кузова</button>` : ''}
        ${reviewSheets[mode].length ? html`<button @click=${showReview}>Сравнить с фото</button>` : ''}
        ${
          mode === 'cabin' && !gpuFailed && !error
            ? html`${detailButton('front-seat', 'Переднее сиденье')}${detailButton('rear-seat', 'Задний ряд')}${detailButton('door', 'Стеклоподъёмники')}${detailButton('console', 'Задние дефлекторы')}`
            : ''
        }
        ${mode === 'exterior' && !gpuFailed && !error ? html`${detailButton('front', 'Передний бампер')}${detailButton('rear', 'Задний бампер')}${detailButton('underside', 'Снизу')}` : ''}
        ${mode === 'tyre' && !gpuFailed && !error ? html`${detailButton('tread', 'Протектор')}${detailButton('sidewall', 'Боковина')}` : ''}
        ${mode === 'underfloor' && !gpuFailed && !error ? html`${detailButton('front-axle', 'Передняя ось')}${detailButton('rear-axle', 'Задняя ось')}` : ''}
        ${
          mode === 'exhaust' && !gpuFailed && !error
            ? html`<button
                  aria-pressed=${focusValve}
                  @click=${() => {
                    focusValve = !focusValve;
                    frameModel();
                    toolsView();
                  }}
                >
                  Правая труба
                </button>
                <button
                  aria-pressed=${valveOpen}
                  @click=${() => {
                    valveOpen = !valveOpen;
                    applyValve();
                    toolsView();
                  }}
                >
                  ${valveOpen ? 'Закрыть заслонку' : 'Открыть заслонку'}
                </button>`
            : ''
        }
      </div>
      <p role="status">
        ${status || modes[mode].note} ${error ? html`<button @click=${() => location.reload()}>Повторить</button>` : ''}
      </p>`,
    tools,
  );
}

function mountTyre(wheel: T.Object3D, replacement: T.Object3D) {
  wheel.traverse((node) => {
    if (!(node instanceof T.Mesh)) return;
    const name = node.material.name;
    if (name === 'Tyre tread blocks' || name === 'Tyre sidewall') node.visible = false;
  });
  replacement.position.set(0, 0, 0);
  wheel.add(replacement);
}

async function select(next: Mode) {
  const token = ++generation;
  if (mode !== next) detailView = null;
  mode = next;
  error = false;
  sweepStarted = undefined;
  world.environmentRotation.y = environmentAngle;
  references();
  focusValve = false;
  valveOpen = false;
  delete viewport.dataset.ready;
  status = 'Загружаем модель…';
  const url = new URL(location.href);
  url.searchParams.set('study', mode);
  if (!detailView) url.searchParams.delete('view');
  history.replaceState(null, '', url);
  if (active) {
    world.remove(active);
    disposeScene(active);
    active = undefined;
  }
  if (gpuFailed) {
    showPoster('3D недоступно. Показан статичный вид.');
    return;
  }
  if (!renderer) {
    toolsView();
    return;
  }
  viewport.replaceChildren(renderer.domElement);
  const backend = rendererBackend(renderer);
  viewport.dataset.backend = backend;
  host.querySelector('.study-live h2')!.textContent = backend === 'webgpu' ? 'Three.js · WebGPU' : 'Three.js · WebGL 2';
  toolsView();
  try {
    const [asset, tyreAsset] = await Promise.all([
      loader.loadAsync(modes[next].url),
      next === 'wheel' || next === 'forma' ? loader.loadAsync(tyre) : undefined,
      isExterior() ? reflections.prepareDaylight() : undefined,
    ]);
    const model = asset.scene;
    if (tyreAsset) {
      const rubber = tyreAsset.scene.getObjectByName('TyreFrontLeft')!;
      const wheel = model.getObjectByName('Wheel_FrontL')!;
      if (next === 'wheel') {
        mountTyre(wheel, rubber);
        wheel.rotation.z -= 0.15;
      } else {
        const [fittings, rim] = await Promise.all([loader.loadAsync(wheelFittings), loader.loadAsync(formaRim)]);
        const attachment = fittings.scene.getObjectByName('Wheel_FrontL')!;
        mountTyre(attachment, rubber);
        attachment.rotation.z -= 0.15;
        rim.scene.rotation.x = Math.PI / 2;
        rim.scene.position.copy(wheel.position);
        wheel.visible = false;
        model.add(fittings.scene, rim.scene);
      }
    }
    if (generation !== token) {
      disposeScene(model);
      return;
    }
    if (next === 'cabin') prepareCabin(model);
    active = model;
    world.add(model);
    const onStage = mode === 'exterior';
    const whole = mode === 'exterior';
    world.background = mode === 'corner' || onStage ? null : inspectionBackground;
    viewport.dataset.stage = String(onStage);
    stage.group.scale.setScalar(whole ? 0.5 : 0.18);
    stage.group.position.set(whole ? 0 : -1.355, 0, whole ? 0 : 0.78);
    stage.contactShadows.visible = whole;
    light();
    frameModel();
    applyValve();
    status = '';
  } catch (cause) {
    if (generation !== token) return;
    console.error('Study model load failed', cause);
    showPoster('Не удалось загрузить модель. Показан статичный вид.');
  }
  toolsView();
}

async function init() {
  renderer = await createRenderer(true);
  renderer.onDeviceLost = rendererFailed;
  renderer.setClearColor(0x000000, 0);
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.6));
  renderer.toneMapping = T.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1;
  viewport.append(renderer.domElement);
  renderer.domElement.tabIndex = 0;
  renderer.domElement.setAttribute(
    'aria-label',
    'Трёхмерная модель. Перетаскивание вращает сцену, колесо меняет масштаб. Стрелки поворачивают, плюс и минус приближают и отдаляют.',
  );
  controls = new OrbitControls(camera, renderer.domElement);
  controls.minDistance = 0.065;
  controls.maxDistance = 15;
  controls.addEventListener('change', invalidate);
  renderer.domElement.addEventListener('keydown', (e) => {
    const delta = camera.position.clone().sub(controls.target);
    const orbit = new T.Spherical().setFromVector3(delta);
    switch (e.key) {
      case 'ArrowLeft':
        orbit.theta -= 0.12;
        break;
      case 'ArrowRight':
        orbit.theta += 0.12;
        break;
      case 'ArrowUp':
        orbit.phi -= 0.12;
        break;
      case 'ArrowDown':
        orbit.phi += 0.12;
        break;
      case '+':
      case '=':
        orbit.radius = Math.max(0.07, orbit.radius * 0.88);
        break;
      case '-':
        orbit.radius = Math.min(15, orbit.radius * 1.12);
        break;
      default:
        return;
    }
    e.preventDefault();
    orbit.makeSafe();
    camera.position.copy(controls.target).add(new T.Vector3().setFromSpherical(orbit));
    controls.update();
  });
  reflections = studioReflections(renderer);
  light();
  layout();
  new ResizeObserver(layout).observe(viewport);
  document.addEventListener('visibilitychange', invalidate);
  await select(mode);
}
references();
toolsView();
void init().catch((cause) => {
  console.error('Study renderer failed', cause);
  rendererFailed();
});
