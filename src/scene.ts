import * as T from 'three/webgpu';
import { color, float, fwidth, mix, positionWorld, smoothstep } from 'three/tsl';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { buildAssembly } from './geometry/assembly';
import { buildVehicle } from './geometry/vehicle';
import { materials } from './geometry/primitives';
import type { Mechanism } from './geometry/primitives';
import { initialFrame, type SimFrame } from './simulation';
import { parts as catalog } from './catalog';
import type { Mode, View } from './shell';

export interface SceneState {
  mode: Mode;
  model: 'assembly' | 'vehicle';
  view: View;
  exploded: number;
  selected: string | null;
  hidden: string[];
  isolated: string | null;
  highlighted: string[];
  labels: boolean;
}
export interface AtlasScene {
  setState: (state: SceneState) => void;
  animate: (frame: SimFrame) => void;
  zoom: (factor: number) => void;
  resetView: () => void;
  focus: (id: string) => void;
  dispose: () => void;
}
const starts: SceneState = {
  mode: 'assembly',
  model: 'assembly',
  view: 'cutaway',
  exploded: 0,
  selected: 'assembly',
  hidden: [],
  isolated: null,
  highlighted: [],
  labels: true,
};
const sceneModels = {
  assembly: { build: buildAssembly, floor: -1.53 },
  vehicle: { build: buildVehicle, floor: -0.937 },
};
const titles: Record<string, string> = Object.fromEntries(catalog.map((part) => [part.id, part.name]));
const defaultCallouts: Record<string, string> = {
  'clutch-pack': 'Пакет фрикционов',
  'ring-gear': 'Ведомая шестерня',
  pump: 'Насос HOC',
  engine: 'Двигатель',
  propshaft: 'Карданный вал',
  housing: 'Задний редуктор',
  clutch: 'Муфта HOC',
};
const plateFamily = new Set(['clutch-pack', 'friction-disc', 'steel-disc']);
const clutchFamily = new Set([
  ...plateFamily,
  'thrust-bearing',
  'clutch',
  'clutch-pack',
  'piston',
  'input-shaft',
  'seal',
  'pump',
  'valve',
  'ecu',
]);
const rearFamily = new Set([
  'housing',
  'pinion',
  'pinion-bearing',
  'diff-bearing',
  'ring-gear',
  'differential',
  'clutch',
  ...clutchFamily,
]);
function includesPart(parent: string | null, id: string) {
  return (
    parent === id ||
    (parent === 'clutch-pack' && plateFamily.has(id)) ||
    (parent === 'assembly' && rearFamily.has(id)) ||
    (parent === 'clutch' && clutchFamily.has(id))
  );
}
function matCleanup(root: T.Object3D, extra: T.Material[]) {
  const geo = new Set<T.BufferGeometry>(),
    mats = new Set<T.Material>(extra),
    tex = new Set<T.Texture>();
  root.traverse((node) => {
    if (node instanceof T.Mesh || node instanceof T.Line) {
      geo.add(node.geometry);
      (Array.isArray(node.material) ? node.material : [node.material]).forEach((m: T.Material) => mats.add(m));
    }
    if (node instanceof T.InstancedMesh) node.dispose();
  });
  mats.forEach((m) => {
    for (const value of Object.values(m)) if (value instanceof T.Texture) tex.add(value);
  });
  geo.forEach((g) => g.dispose());
  mats.forEach((m) => m.dispose());
  tex.forEach((t) => t.dispose());
}
function viewportGrid() {
  const material = new T.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, toneMapped: false });
  const groundPosition = positionWorld.xz;
  const gridLine = (scale: number) => {
    const point = groundPosition.mul(scale);
    const edge = point.sub(0.5).fract().sub(0.5).abs().div(fwidth(point).max(0.0001));
    return float(1).sub(edge.x.min(edge.y).min(1));
  };
  const minor = gridLine(2);
  const major = gridLine(0.5);
  const fade = float(1).sub(smoothstep(2, 14, groundPosition.length()));
  material.colorNode = mix(color(0x233a52), color(0x345170), major);
  material.opacityNode = minor.mul(0.55).max(major.mul(0.7)).mul(fade);
  const plane = new T.Mesh(new T.PlaneGeometry(60, 60), material);
  plane.rotation.x = -Math.PI / 2;
  plane.position.y = sceneModels.assembly.floor;
  return plane;
}
function ns<K extends keyof SVGElementTagNameMap>(tag: K) {
  return document.createElementNS('http://www.w3.org/2000/svg', tag);
}
function svgElement<K extends keyof SVGElementTagNameMap>(tag: K, attrs: Record<string, string>, parent: SVGElement) {
  const element = ns(tag);
  for (const [name, value] of Object.entries(attrs)) element.setAttribute(name, value);
  parent.append(element);
  return element;
}
function looksVisible(obj: T.Object3D, root: T.Object3D) {
  let o: T.Object3D | null = obj;
  while (o && o !== root) {
    if (!o.visible) return false;
    o = o.parent;
  }
  return o === root;
}
function localTilt() {
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}
export async function createAtlasScene(container: HTMLElement, onSelect: (id: string) => void): Promise<AtlasScene> {
  const status = document.createElement('p');
  status.className = 'graphics-status';
  status.setAttribute('role', 'status');
  status.textContent = 'Загружается 3D-модель…';
  container.append(status);
  const renderer = new T.WebGPURenderer({
    antialias: true,
    alpha: false,
    powerPreference: 'high-performance',
    forceWebGL: !navigator.gpu,
  });
  try {
    await renderer.init();
  } catch {
    status.textContent = 'Для 3D-модели нужен WebGPU или WebGL 2. Описания деталей и сценарии доступны в панелях.';
    container.dataset.ready = 'unavailable';
    return {
      setState() {},
      animate() {},
      zoom() {},
      resetView() {},
      focus() {},
      dispose() {
        status.remove();
      },
    };
  }
  container.dataset.renderer = renderer.coordinateSystem === T.WebGPUCoordinateSystem ? 'webgpu' : 'webgl2';
  const world = new T.Scene();
  world.background = new T.Color(0x101a29);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.8));
  renderer.toneMapping = T.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.01;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFShadowMap;
  const canvas = renderer.domElement;
  canvas.style.cssText = 'display:block;width:100%;height:100%;outline-offset:-3px;touch-action:none;';
  canvas.tabIndex = 0;
  canvas.setAttribute('role', 'img');
  canvas.setAttribute(
    'aria-label',
    'Интерактивная модель. Стрелки вращают камеру, Q и E меняют наклон, плюс и минус масштабируют. Выбрать деталь можно в навигаторе.',
  );
  container.append(canvas);
  const svg = ns('svg');
  svg.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;pointer-events:none;overflow:hidden;';
  svg.setAttribute('aria-hidden', 'true');
  container.append(svg);
  const linesLayer = svgElement('g', {}, svg);
  const triadLayer = svgElement('g', {}, svg);
  const cam = new T.OrthographicCamera(-4, 4, 3, -3, 0.045, 120);
  const orbit = new OrbitControls(cam, canvas);
  orbit.enableDamping = !localTilt();
  orbit.dampingFactor = 0.13;
  orbit.rotateSpeed = 0.72;
  orbit.minZoom = 0.3;
  orbit.maxZoom = 12;
  orbit.zoomSpeed = 0.9;
  orbit.panSpeed = 0.78;
  const envRoom = new RoomEnvironment(),
    envMaker = new T.PMREMGenerator(renderer);
  const probe = envMaker.fromScene(envRoom, 0.035);
  world.environment = probe.texture;
  world.environmentIntensity = 0.92;
  envRoom.dispose();
  envMaker.dispose();
  const hemi = new T.HemisphereLight(0xe5f1ff, 0x414b58, 1.24);
  world.add(hemi);
  const key = new T.DirectionalLight(0xffedd9, 2.22);
  key.position.set(-4, 7, 5);
  world.add(key);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  Object.assign(key.shadow.camera, { left: -6, right: 6, bottom: -5, top: 5, near: 0.2, far: 24 });
  key.shadow.normalBias = 0.023;
  key.shadow.bias = -0.0004;
  const rim = new T.DirectionalLight(0xb4d7ff, 2.18);
  rim.position.set(2.8, 3.8, -5);
  world.add(rim);
  const fill = new T.DirectionalLight(0xedf6ff, 0.71);
  fill.position.set(-4, 0, 6);
  world.add(fill);
  const grid = viewportGrid();
  world.add(grid);
  const ground = new T.Mesh(
    new T.PlaneGeometry(60, 60),
    new T.ShadowNodeMaterial({ opacity: 0.29, depthWrite: false }),
  );
  ground.rotation.x = -Math.PI / 2;
  ground.position.y = grid.position.y + 0.006;
  ground.receiveShadow = true;
  world.add(ground);
  const palette = materials();
  const mechanisms = new Map<SceneState['model'], Mechanism>();
  function mechanismFor(id: SceneState['model']) {
    const existing = mechanisms.get(id);
    if (existing) return existing;
    const mechanism = sceneModels[id].build(palette);
    mechanism.root.traverse((node) => {
      if (node instanceof T.Mesh) {
        node.userData.baseMaterial = node.material;
      }
    });
    mechanisms.set(id, mechanism);
    world.add(mechanism.root);
    return mechanism;
  }
  let current: SceneState = { ...starts };
  let model = mechanismFor(current.model);
  let motion = initialFrame();
  let width = 1,
    height = 1;
  let target: T.Vector3 | null = null,
    destination: T.Vector3 | null = null,
    desiredZoom: number | null = null;
  let invalid = true,
    disposed = false,
    onscreen = true,
    explosion = 0,
    frameId = 0,
    previousTime = performance.now();
  const direction = new T.Vector3(-4.4, 3.5, 7.8).normalize();
  let hover: string | null = null;
  const detours = new Map<string, T.Material>();
  const getVariant = (base: T.Material, style: string) => {
    const key = base.uuid + style;
    const saved = detours.get(key);
    if (saved) return saved;
    const mat = base.clone() as T.MeshStandardMaterial;
    if (style === 'ghost') {
      mat.color.setHex(0x8faec6);
      mat.transparent = true;
      mat.opacity = 0.18;
      mat.depthWrite = false;
      mat.roughness = 0.48;
      mat.metalness = 0.27;
    } else {
      const color = style === 'selected' ? 0x448bc4 : style === 'related' ? 0x528a9c : 0x6e9dba;
      mat.color.lerp(new T.Color(color), style === 'related' ? 0.33 : 0.51);
      mat.emissive?.setHex(color);
      mat.emissiveIntensity = 0.09;
    }
    detours.set(key, mat);
    return mat;
  };
  const callouts: {
    id: string;
    box: SVGGElement;
    label: SVGTextElement;
    back: SVGRectElement;
    line: SVGPolylineElement;
    dot: SVGCircleElement;
  }[] = [];
  const shortNames = (id: string) => defaultCallouts[id] ?? titles[id] ?? id;
  function rebuildLabels() {
    linesLayer.replaceChildren();
    callouts.length = 0;
    let ids: string[];
    if (current.isolated && current.isolated !== 'assembly') ids = [current.isolated];
    else if (current.selected && current.selected !== 'assembly' && model.anchors.has(current.selected))
      ids = [current.selected];
    else if (current.model === 'vehicle') ids = ['engine', 'propshaft', 'housing'];
    else if (current.view === 'assembled') ids = ['clutch', 'housing', 'pump'];
    else ids = ['clutch-pack', 'ring-gear', 'pump'];
    for (const id of [...new Set(ids)]) {
      const anchor = model.anchors.get(id);
      if (!current.labels || !anchor || !anchor.part.group.visible) continue;
      const text = shortNames(id);
      const box = svgElement('g', {}, linesLayer);
      const ink = '#83add2';
      const line = svgElement(
        'polyline',
        { fill: 'none', stroke: ink, 'stroke-width': '1', 'stroke-opacity': '.72' },
        box,
      );
      const dot = svgElement('circle', { r: '2.7', fill: ink, stroke: '#0e1b2b', 'stroke-width': '1' }, box);
      const back = svgElement(
        'rect',
        { height: '24', rx: '4', fill: '#172638', 'fill-opacity': '.94', stroke: '#40576d', 'stroke-width': '.8' },
        box,
      );
      const label = svgElement(
        'text',
        { fill: '#dce8f2', 'font-family': 'Inter, Arial, sans-serif', 'font-size': '10.6', 'font-weight': '500' },
        box,
      );
      label.textContent = text;
      box.style.cursor = 'pointer';
      back.style.pointerEvents = 'all';
      label.style.pointerEvents = 'all';
      box.addEventListener('click', () => onSelect(id));
      callouts.push({ id, box, label, back, line, dot });
    }
  }
  function look() {
    for (const part of model.parts) {
      const id = part.id;
      const partVisible =
        !current.hidden.some((item) => includesPart(item, id)) &&
        (!current.isolated || includesPart(current.isolated, id));
      part.group.visible = partVisible;
      const selected = includesPart(current.selected, id) && current.selected !== 'assembly';
      const role = selected ? 'selected' : current.highlighted.includes(id) ? 'related' : hover === id ? 'hover' : '';
      part.group.traverse((n) => {
        if (!(n instanceof T.Mesh)) return;
        const shell = n.userData.shell;
        if (shell === 'lid') n.visible = current.view !== 'cutaway';
        const base = n.userData.baseMaterial as T.Material;
        if (!base) return;
        const variant = shell && current.view === 'transparent' ? 'ghost' : role;
        n.material = variant ? getVariant(base, variant) : base;
      });
    }
    invalid = true;
  }
  const activeAxes = (
    [
      ['X', '#d89689', new T.Vector3(1, 0, 0)],
      ['Y', '#93c2a3', new T.Vector3(0, 1, 0)],
      ['Z', '#83b0e2', new T.Vector3(0, 0, 1)],
    ] as const
  ).map(([name, color, dir]) => {
    const line = svgElement('line', { stroke: color, 'stroke-width': '1.4' }, triadLayer);
    const label = svgElement(
      'text',
      { fill: color, 'font-family': 'monospace', 'font-size': '8.5', 'text-anchor': 'middle' },
      triadLayer,
    );
    label.textContent = name;
    return { line, label, dir };
  });
  function syncLabels() {
    const baseX = 34,
      baseY = height - 60;
    for (const { line, label, dir } of activeAxes) {
      const d = dir.clone().applyQuaternion(cam.quaternion.clone().invert());
      line.setAttribute('x1', String(baseX));
      line.setAttribute('y1', String(baseY));
      line.setAttribute('x2', String(baseX + d.x * 16));
      line.setAttribute('y2', String(baseY - d.y * 16));
      label.setAttribute('x', String(baseX + d.x * 23));
      label.setAttribute('y', String(baseY - d.y * 23 + 3));
    }
    const boxes: { x: number; y: number; w: number }[] = [];
    for (const label of callouts) {
      const anchor = model.anchors.get(label.id)!;
      const projected = anchor.part.group.localToWorld(anchor.at.clone()).project(cam);
      const x = (projected.x + 1) * width * 0.5,
        y = (1 - projected.y) * height * 0.5;
      const inside = x >= 4 && x <= width - 4 && y > 35 && y < height - 29 && Math.abs(projected.z) < 1;
      label.box.style.display = inside ? '' : 'none';
      if (!inside) continue;
      const w = label.label.getComputedTextLength() + 17;
      const lower = label.id === 'pump' || (current.model === 'vehicle' && label.id === 'propshaft');
      const right = label.id === 'ring-gear' || label.id === 'housing' || x > width * 0.6;
      const dir = right ? 1 : -1;
      const xPad = width < 510 ? 15 : 29;
      let left = T.MathUtils.clamp(x + dir * xPad - (right ? 0 : w), 9, Math.max(9, width - w - 10));
      let top = T.MathUtils.clamp(y + (lower ? 38 : -60), 54, Math.max(54, height - 72));
      for (const other of boxes) {
        if (left < other.x + other.w + 4 && other.x < left + w + 4 && Math.abs(top - other.y) < 29)
          top += top < other.y ? -30 : 30;
      }
      top = T.MathUtils.clamp(top, 52, Math.max(53, height - 65));
      if (top < 182 && left + w > width - 50) left = Math.max(7, width - 52 - w);
      if (width < 390 && label.id === 'pump' && callouts.length > 2) {
        label.box.style.display = 'none';
        continue;
      }
      const edge = right ? left : left + w,
        cy = top + 12,
        elbow = edge - dir * 9;
      label.line.setAttribute('points', `${x},${y} ${elbow},${cy} ${edge},${cy}`);
      label.dot.setAttribute('cx', String(x));
      label.dot.setAttribute('cy', String(y));
      label.back.setAttribute('x', String(left));
      label.back.setAttribute('y', String(top));
      label.back.setAttribute('width', String(w));
      label.label.setAttribute('x', String(left + 8.5));
      label.label.setAttribute('y', String(top + 15.8));
      boxes.push({ x: left, y: top, w });
    }
  }
  function fitFrame() {
    const vehicleView = current.model === 'vehicle';
    const w = (vehicleView ? 9.65 : 6.97) * (1 + current.exploded * 0.36);
    const h = vehicleView ? 5.89 : 4.43;
    const visible = Math.max(h, (w * height) / width);
    cam.top = visible / 2;
    cam.bottom = -cam.top;
    cam.right = (cam.top * width) / height;
    cam.left = -cam.right;
    cam.updateProjectionMatrix();
  }
  function pose(id?: string, immediate = false) {
    let aim = new T.Vector3(current.model === 'vehicle' ? -0.14 : -0.21, 0.04, 0);
    let scale = 1;
    if (id && id !== 'assembly') {
      const b = new T.Box3();
      for (const p of model.parts.filter((p) => includesPart(id, p.id) && p.group.visible))
        b.expandByObject(p.group, true);
      if (!b.isEmpty()) {
        const size = b.getSize(new T.Vector3());
        aim = b.getCenter(new T.Vector3());
        scale = T.MathUtils.clamp(
          ((cam.top - cam.bottom) * 0.62) / Math.max(size.y, size.z * 0.77, size.x * 0.87, 0.1),
          1.13,
          3.9,
        );
      }
    }
    const axis = current.model === 'vehicle' ? new T.Vector3(-3.2, 5.1, 7.4).normalize() : direction;
    const pos = aim.clone().addScaledVector(axis, 11);
    if (immediate || localTilt()) {
      orbit.target.copy(aim);
      cam.up.set(0, 1, 0);
      cam.position.copy(pos);
      cam.zoom = scale;
      cam.updateProjectionMatrix();
      orbit.update();
      target = null;
      destination = null;
      desiredZoom = null;
    } else {
      target = aim;
      destination = pos;
      desiredZoom = scale;
    }
    invalid = true;
  }
  const rotateKeys = (horizontal: number, vertical: number) => {
    const off = cam.position.clone().sub(orbit.target),
      s = new T.Spherical().setFromVector3(off);
    s.theta += horizontal;
    s.phi = T.MathUtils.clamp(s.phi + vertical, 0.01, Math.PI - 0.01);
    cam.position.copy(orbit.target).add(new T.Vector3().setFromSpherical(s));
    orbit.update();
    invalid = true;
  };
  function zoom(factor: number) {
    desiredZoom = T.MathUtils.clamp((desiredZoom ?? cam.zoom) * factor, orbit.minZoom, orbit.maxZoom);
    invalid = true;
  }
  const keys = (e: KeyboardEvent) => {
    if (e.altKey || e.metaKey || e.ctrlKey) return;
    if (e.key === '+' || e.key === '=') zoom(1.2);
    else if (e.key === '-') zoom(1 / 1.2);
    else if (e.key === 'Home') pose();
    else if (e.key === 'ArrowLeft') rotateKeys(-0.15, 0);
    else if (e.key === 'ArrowRight') rotateKeys(0.15, 0);
    else if (e.key === 'ArrowUp') rotateKeys(0, -0.13);
    else if (e.key === 'ArrowDown') rotateKeys(0, 0.13);
    else if (e.code === 'KeyQ' || e.code === 'KeyE') {
      cam.up.applyAxisAngle(cam.getWorldDirection(new T.Vector3()), e.code === 'KeyQ' ? -0.14 : 0.14);
      cam.lookAt(orbit.target);
      orbit.update();
      invalid = true;
    } else return;
    e.preventDefault();
  };
  canvas.addEventListener('keydown', keys);
  const ray = new T.Raycaster();
  function pick(e: PointerEvent) {
    const rect = canvas.getBoundingClientRect();
    ray.setFromCamera(
      new T.Vector2(((e.clientX - rect.left) / rect.width) * 2 - 1, 1 - ((e.clientY - rect.top) / rect.height) * 2),
      cam,
    );
    for (const hit of ray.intersectObjects(
      model.parts.filter((p) => p.group.visible).map((p) => p.group),
      true,
    )) {
      if (!looksVisible(hit.object, model.root)) continue;
      if (current.view === 'transparent' && hit.object.userData.shell) continue;
      let node: T.Object3D | null = hit.object;
      while (node && !node.userData.id) node = node.parent;
      if (node?.userData.id) return node.userData.id as string;
    }
    return null;
  }
  let down: { x: number; y: number } | null = null;
  const pointerDown = (e: PointerEvent) => {
    down = { x: e.clientX, y: e.clientY };
    target = null;
    destination = null;
    desiredZoom = null;
    canvas.style.cursor = 'grabbing';
  };
  const pointerUp = (e: PointerEvent) => {
    const start = down;
    down = null;
    canvas.style.cursor = 'grab';
    if (!start || e.button !== 0 || Math.hypot(e.clientX - start.x, e.clientY - start.y) > 4) return;
    const id = pick(e);
    if (id) onSelect(id);
  };
  let lastHover = 0;
  const move = (e: PointerEvent) => {
    if (down || e.pointerType === 'touch' || performance.now() - lastHover < 80) return;
    lastHover = performance.now();
    const id = pick(e);
    if (id !== hover) {
      hover = id;
      look();
    }
    canvas.style.cursor = id ? 'pointer' : 'grab';
  };
  const leave = () => {
    down = null;
    if (hover) {
      hover = null;
      look();
    }
  };
  canvas.addEventListener('pointerdown', pointerDown);
  canvas.addEventListener('pointerup', pointerUp);
  canvas.addEventListener('pointermove', move);
  canvas.addEventListener('pointerleave', leave);
  const cancelPan = () => {
    target = null;
    destination = null;
    desiredZoom = null;
  };
  orbit.addEventListener('start', cancelPan);
  orbit.addEventListener('change', () => {
    invalid = true;
  });
  function resize() {
    width = Math.max(container.clientWidth, 1);
    height = Math.max(container.clientHeight, 1);
    renderer.setSize(width, height, false);
    fitFrame();
    invalid = true;
  }
  const observer = new ResizeObserver(resize);
  observer.observe(container);
  const intersection = new IntersectionObserver((events) => {
    onscreen = events[0].isIntersecting;
    invalid = true;
  });
  intersection.observe(container);
  function refreshModel() {
    for (const p of model.parts) p.group.position.copy(p.base).addScaledVector(p.travel, explosion);
    for (const fn of model.updates) fn(motion, explosion, current.mode === 'simulation');
    model.root.updateMatrixWorld(true);
  }
  function draw(now: number) {
    if (disposed) return;
    frameId = requestAnimationFrame(draw);
    const dt = Math.min(0.08, (now - previousTime) / 1000);
    previousTime = now;
    if (document.hidden || !onscreen) return;
    const alpha = localTilt() ? 1 : 1 - Math.exp(-dt * 11);
    if (Math.abs(explosion - current.exploded) > 0.0003) {
      explosion = T.MathUtils.lerp(explosion, current.exploded, alpha);
      refreshModel();
      invalid = true;
    }
    if (target && destination) {
      orbit.target.lerp(target, alpha);
      cam.position.lerp(destination, alpha);
      cam.lookAt(orbit.target);
      invalid = true;
      if (cam.position.distanceTo(destination) < 0.002) {
        cam.position.copy(destination);
        orbit.target.copy(target);
        destination = null;
        target = null;
      }
    }
    if (desiredZoom !== null) {
      cam.zoom = T.MathUtils.lerp(cam.zoom, desiredZoom, alpha);
      cam.updateProjectionMatrix();
      invalid = true;
      if (Math.abs(cam.zoom - desiredZoom) < 0.001) {
        cam.zoom = desiredZoom;
        desiredZoom = null;
        cam.updateProjectionMatrix();
      }
    }
    orbit.update();
    if (!invalid) return;
    renderer.render(world, cam);
    syncLabels();
    invalid = false;
    status.remove();
    container.dataset.ready = 'true';
  }
  const reportDeviceLost = renderer.onDeviceLost.bind(renderer);
  renderer.onDeviceLost = (info) => {
    if (disposed) return;
    reportDeviceLost(info);
    cancelAnimationFrame(frameId);
    container.dataset.ready = 'lost';
    status.textContent = '3D-графика остановилась. Перезагрузите страницу, чтобы вернуть модель.';
    container.append(status);
  };
  resize();
  pose(undefined, true);
  refreshModel();
  look();
  rebuildLabels();
  frameId = requestAnimationFrame(draw);
  return {
    setState(next) {
      const previous = current;
      current = { ...next };
      if (previous.model !== current.model) {
        model.root.visible = false;
        model = mechanismFor(current.model);
        model.root.visible = true;
        grid.position.y = sceneModels[current.model].floor;
        ground.position.y = grid.position.y + 0.006;
      }
      if (previous.model !== current.model || previous.exploded !== current.exploded) fitFrame();
      if (previous.model !== current.model) pose(undefined, true);
      refreshModel();
      look();
      rebuildLabels();
    },
    animate(next) {
      if (motion === next) return;
      motion = next;
      refreshModel();
      invalid = true;
    },
    focus: (id) => pose(id),
    resetView: () => pose(),
    zoom,
    dispose() {
      disposed = true;
      cancelAnimationFrame(frameId);
      observer.disconnect();
      intersection.disconnect();
      orbit.dispose();
      canvas.removeEventListener('keydown', keys);
      canvas.removeEventListener('pointerdown', pointerDown);
      canvas.removeEventListener('pointerup', pointerUp);
      canvas.removeEventListener('pointermove', move);
      canvas.removeEventListener('pointerleave', leave);
      status.remove();
      matCleanup(world, [...Object.values(palette), ...detours.values()]);
      probe.dispose();
      renderer.dispose();
      svg.remove();
      canvas.remove();
    },
  };
}
