import './style.css';
import { faults } from './faults';
import { diagnose } from './diagnostics';
import { initialFrame, scenarios, stepSimulation } from './simulation';
import { catalog, inspector, outline, sourceList, treeContent, updateMeters, type UiState } from './panels';
import { controls, simSettings } from './controls';
import { modes, renderShell, type Mode, type View } from './shell';
import { createAtlasScene } from './scene';
import researchUrl from '../RESEARCH.md?url';
import { icon } from './icons';

const root = document.querySelector<HTMLElement>('#app')!;
root.innerHTML = renderShell();
const byId = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
const dialog = byId<HTMLDialogElement>('dialog');
const initialScenario = scenarios.find((sc) => sc.id === 'acceleration')!;
const state: UiState = {
  mode: 'assembly',
  model: 'assembly',
  view: 'cutaway',
  selected: 'assembly',
  scenario: initialScenario.id,
  fault: faults[0].id,
  damaged: true,
  exploded: 0,
  labels: true,
  running: false,
  playback: 1,
  hidden: [],
  isolated: null,
  related: false,
  query: '',
  folded: new Set(['vehicle']),
  inspectTab: 'detail',
  answers: {},
  inputs: { ...initialScenario.inputs },
  drawer: null,
};
let frame = initialFrame();
let lastUpdate = performance.now();
let lastPanelUpdate = 0;
let disposeHandle = 0;
const scene = createAtlasScene(byId('scene'), (id) => selectPart(id));
function updateViewFoot() {
  const caption = byId('view-scale');
  if (state.model === 'vehicle' && ['vehicle', 'simulation'].includes(state.mode)) {
    caption.innerHTML =
      '<span class="flow-key"><b>Поток момента</b><span><i></i>Передняя ось</span><span><i class="rear-flow"></i>Задняя ось</span></span>';
    caption.title =
      'Движение маркеров показывает направление потока мощности, размер — относительную нагрузку. Вращение вала сохраняется и без маркеров.';
  } else if (state.model === 'assembly' && state.mode === 'simulation') {
    caption.innerHTML =
      '<span class="flow-key"><b>Нагрузка</b><span><i class="rear-flow"></i>Тяга</span><span><i></i>Обратный момент</span></span>';
    caption.title = 'Пятно контакта и реакции опор показаны условно. Цвет обозначает направление нагрузки.';
  } else {
    caption.textContent = 'Геометрия схематична';
    caption.title = '';
  }
}
function setScene() {
  updateViewFoot();
  const ids =
    state.mode === 'diagnostics'
      ? diagnose(state.answers).map((r) => r.part)
      : state.related
        ? (catalog.get(state.selected)?.related ?? [])
        : [];
  const highlighted = [
    ...new Set(
      ids.map((id) => {
        const p = catalog.get(id);
        if (state.model !== 'vehicle' || !p || p.group === 'vehicle') return id;
        return p.group === 'clutch' ? 'clutch' : 'housing';
      }),
    ),
  ];
  scene.setState({ ...state, highlighted, fault: state.mode === 'faults' && state.damaged ? state.fault : null });
}
function syncLink() {
  const params = new URLSearchParams({ mode: state.mode, model: state.model, part: state.selected, view: state.view });
  if (state.mode === 'faults') params.set('fault', state.fault);
  if (state.mode === 'simulation') params.set('scenario', state.scenario);
  history.replaceState(null, '', `#${params}`);
}
function updateOutline() {
  const rail = byId('outline'),
    previousScroll = rail.querySelector('.rail-scroll')?.scrollTop ?? 0;
  rail.innerHTML = outline(state);
  rail.querySelector('.rail-scroll')!.scrollTop = previousScroll;
  rail.classList.toggle('drawer-open', state.drawer === 'outline');
}
function updateInspector() {
  byId('inspector').innerHTML = inspector(state);
  if (state.mode === 'simulation') updateMeters(frame);
}
function render() {
  document.querySelectorAll<HTMLButtonElement>('[data-mode]').forEach((b) => {
    if (b.dataset.mode === state.mode) b.setAttribute('aria-current', 'page');
    else b.removeAttribute('aria-current');
  });
  const mode = modes.find((m) => m.id === state.mode)!;
  byId('page-title').textContent = mode.title;
  byId('view-caption').textContent =
    state.model === 'vehicle'
      ? 'Компоновка трансмиссии'
      : state.isolated
        ? 'Изолированная деталь'
        : state.view === 'cutaway'
          ? 'Разрез агрегата'
          : state.view === 'assembled'
            ? 'Агрегат в сборе'
            : 'Прозрачный корпус';
  byId('model-ref').textContent = state.model === 'vehicle' ? 'F48 / xDrive' : 'Сборка / 33 10 8 871 238';
  updateOutline();
  updateInspector();
  byId('controls').innerHTML = controls(state);
  setScene();
  syncLink();
}
function showDialog(title: string, html: string) {
  byId('dialog-title').textContent = title;
  byId('dialog-body').innerHTML = html;
  if (!dialog.open) dialog.showModal();
  dialog.scrollTop = 0;
}
function setScenario(id: string) {
  const sc = scenarios.find((x) => x.id === id);
  if (!sc) return;
  state.scenario = sc.id;
  state.inputs = { ...sc.inputs };
  frame = initialFrame();
  scene.animate(frame);
}
function setFault(id: string) {
  const f = faults.find((x) => x.id === id);
  if (!f) return;
  state.fault = id;
  state.selected = f.parts[0];
  state.model = catalog.get(state.selected)?.group === 'vehicle' ? 'vehicle' : 'assembly';
  state.isolated = null;
  state.hidden = [];
  state.damaged = true;
  state.exploded = 0;
  frame = initialFrame();
  scene.animate(frame);
}
function changeMode(id: Mode, save = true) {
  state.mode = id;
  state.drawer = null;
  state.running = false;
  state.query = '';
  state.isolated = null;
  state.hidden = [];
  state.related = false;
  state.exploded = 0;
  state.inspectTab = 'detail';
  state.selected = 'assembly';
  state.view = 'cutaway';
  state.model = id === 'vehicle' || id === 'diagnostics' ? 'vehicle' : 'assembly';
  state.folded = new Set(id === 'vehicle' ? ['rear', 'clutch'] : ['vehicle']);
  if (id === 'faults') setFault(state.fault);
  if (id === 'vehicle') state.selected = 'engine';
  frame = initialFrame();
  scene.animate(frame);
  if (save) {
    render();
    scene.resetView();
  }
}
function restoreLink() {
  const params = new URLSearchParams(location.hash.slice(1));
  const mode = modes.find((m) => m.id === params.get('mode'));
  if (mode) changeMode(mode.id, false);
  const fault = params.get('fault'),
    sc = params.get('scenario'),
    part = catalog.get(params.get('part') ?? '');
  if (fault && state.mode === 'faults') setFault(fault);
  if (sc && state.mode === 'simulation') setScenario(sc);
  if (part) {
    state.selected = part.id;
    if (part.group === 'vehicle') state.model = 'vehicle';
    else if (state.mode === 'assembly' || state.mode === 'vehicle') state.model = 'assembly';
    state.folded.delete(part.group);
  }
  const model = params.get('model');
  if (model === 'assembly' || model === 'vehicle') state.model = model;
  const v = params.get('view');
  if (v === 'assembled' || v === 'cutaway' || v === 'transparent') state.view = v;
  render();
}
function selectPart(id: string) {
  const p = catalog.get(id);
  if (!p) return;
  if (dialog.open) dialog.close();
  if (['vehicle', 'assembly'].includes(state.mode)) {
    const newMode = p.group === 'vehicle' ? 'vehicle' : 'assembly';
    if (newMode !== state.mode) {
      const search = state.query;
      changeMode(newMode, false);
      state.query = search;
    }
  }
  state.selected = id;
  state.model = p.group === 'vehicle' ? 'vehicle' : 'assembly';
  state.drawer = null;
  state.isolated = null;
  state.related = false;
  const reveal = new Set([id, 'assembly']);
  if (p.group === 'clutch') reveal.add('clutch');
  if (id === 'friction-disc' || id === 'steel-disc') reveal.add('clutch-pack');
  state.hidden = state.hidden.filter((h) => !reveal.has(h));
  state.folded.delete(p.group);
  state.inspectTab = 'detail';
  render();
  scene.focus(id);
  byId('announcement').textContent = p.name;
}
function advance(seconds: number) {
  frame = stepSimulation(
    frame,
    state.inputs,
    seconds,
    state.scenario,
    state.mode === 'faults' && state.damaged ? state.fault : undefined,
  );
  scene.animate(frame);
}
function tick(now: number) {
  if (state.running && !document.hidden) {
    advance(Math.min((now - lastUpdate) / 1000, 0.1) * state.playback);
    if (now - lastPanelUpdate > 180) {
      updateMeters(frame);
      lastPanelUpdate = now;
    }
  }
  lastUpdate = now;
  disposeHandle = requestAnimationFrame(tick);
}
function selectModel(model: 'assembly' | 'vehicle') {
  state.model = model;
  state.selected = 'assembly';
  state.isolated = null;
  state.related = false;
  render();
  scene.resetView();
}
function help() {
  showDialog(
    'Управление атласом',
    `<dl class="help-grid"><dt>Вращать</dt><dd>Перетаскивайте модель мышью или одним пальцем.</dd><dt>Перемещать</dt><dd>Правая кнопка мыши и перетаскивание. На сенсорном экране используйте два пальца.</dd><dt>Масштаб</dt><dd>Колесо мыши, жест двумя пальцами или кнопки + и −.</dd><dt>Клавиатура</dt><dd>Перейдите на модель клавишей Tab. Стрелки вращают, Q и E наклоняют, Home возвращает исходный ракурс.</dd><dt>Детали</dt><dd>Выберите компонент на модели или в дереве. Его карточка содержит сведения о работе, ремонте и источниках.</dd></dl><div class="note">Разрез, размеры и величина видимого дефекта условны. Номера деталей для заказа проверяют по VIN и маркировке.</div>`,
  );
}
function explainPart() {
  const p = catalog.get(state.selected) ?? catalog.get('assembly')!;
  const html = inspector({ ...state, mode: 'assembly', selected: p.id });
  const temp = document.createElement('div');
  temp.innerHTML = html;
  showDialog(p.name, temp.querySelector('.detail-body')!.innerHTML);
}
async function handleAction(id: string) {
  switch (id) {
    case 'fullscreen':
      try {
        if (document.fullscreenElement) await document.exitFullscreen();
        else await document.documentElement.requestFullscreen();
      } catch {
        showDialog(
          'Полноэкранный режим',
          '<p>Браузер ограничил полноэкранный режим. Откройте страницу в отдельной вкладке или используйте полноэкранную команду браузера.</p>',
        );
      }
      return;
    case 'help':
      help();
      return;
    case 'vehicle-info':
      showDialog(
        'Автомобиль',
        `<dl class="vehicle-facts"><dt>Модель</dt><dd>BMW X1 F48 LCI xDrive20i</dd><dt>Каталожный код</dt><dd>11DG · ECE</dd><dt>Двигатель</dt><dd>B46D · бензин, 2,0 л</dd><dt>Коробка передач</dt><dd>GA8G45AW · 8 ступеней</dd><dt>Задний агрегат</dt><dd>33108841514 · позиция в каталоге до 02.2024</dd><dt>Сервисная замена</dt><dd>33108871238</dd></dl><p class="dialog-note">VIN и маркировка установленного агрегата уточняют индивидуальную комплектацию и совместимость при заказе.</p>`,
      );
      return;
    case 'sources':
      showDialog(
        'Технические источники',
        `<p class="soft">Схемы семейства F48 и каталог модели 11DG. Даты выпуска и границы применимости указаны для каждого материала.</p>${sourceList()}<a class="btn" href="${researchUrl}" download="RESEARCH.md">${icon('file')}Скачать исследование</a>`,
      );
      return;
    case 'close-dialog':
      dialog.close();
      return;
    case 'outline':
      state.drawer = 'outline';
      updateOutline();
      byId('outline').querySelector<HTMLElement>('button')?.focus();
      return;
    case 'close-drawer':
      state.drawer = null;
      updateOutline();
      document.querySelector<HTMLElement>('.mobile-tools [data-action=outline]')?.focus();
      return;
    case 'inspector':
      byId('inspector').scrollIntoView({ block: 'start', behavior: 'instant' });
      return;
    case 'reset-view':
      scene.resetView();
      return;
    case 'zoom-in':
      scene.zoom(1.22);
      return;
    case 'zoom-out':
      scene.zoom(1 / 1.22);
      return;
    case 'inspect-part':
      explainPart();
      return;
    case 'related':
      state.related = !state.related;
      break;
    case 'isolate':
      state.isolated = state.isolated ? null : state.selected;
      state.hidden = state.hidden.filter((h) => h !== state.selected);
      render();
      if (state.isolated) scene.focus(state.selected);
      else scene.resetView();
      return;
    case 'hide-part':
      state.hidden = state.hidden.includes(state.selected)
        ? state.hidden.filter((h) => h !== state.selected)
        : [...state.hidden, state.selected];
      state.isolated = null;
      break;
    case 'show-all':
      state.hidden = [];
      state.isolated = null;
      break;
    case 'clear-answers':
      state.answers = {};
      selectModel('vehicle');
      return;
    case 'sim-settings':
      showDialog('Параметры движения', simSettings(state));
      return;
    case 'play':
      state.running = !state.running;
      lastUpdate = performance.now();
      break;
    case 'step':
      state.running = false;
      advance(0.12 * state.playback);
      break;
    default:
      return;
  }
  render();
}
root.addEventListener('click', (e) => {
  const b = (e.target as Element).closest<HTMLButtonElement>('button');
  if (!b) return;
  if (e.detail === 0) {
    const section = b.closest<HTMLElement>('#controls,#inspector,#outline,#dialog-body');
    const attribute = b.getAttributeNames().find((name) => name.startsWith('data-'));
    if (section?.id && attribute) {
      const selector = `[${attribute}="${CSS.escape(b.getAttribute(attribute) ?? '')}"]`;
      queueMicrotask(() => {
        if (document.activeElement !== document.body || dialog.open) return;
        section.querySelector<HTMLElement>(selector)?.focus({ preventScroll: true });
      });
    }
  }
  const { mode, part, fold, fault, scenario, view, action: act, damage, model, inspectTab } = b.dataset;
  if (act) {
    void handleAction(act);
    return;
  }
  if (mode) {
    changeMode(mode as Mode);
    return;
  }
  if (part) {
    selectPart(part);
    return;
  }
  if (fold) {
    if (state.folded.has(fold)) state.folded.delete(fold);
    else state.folded.add(fold);
    updateOutline();
    return;
  }
  if (fault) {
    setFault(fault);
    state.drawer = null;
    render();
    scene.resetView();
    return;
  }
  if (scenario) {
    setScenario(scenario);
    state.drawer = null;
    render();
    return;
  }
  if (inspectTab) {
    state.inspectTab = inspectTab as UiState['inspectTab'];
    if (dialog.open) explainPart();
    else updateInspector();
    return;
  }
  if (model) {
    selectModel(model as UiState['model']);
    return;
  }
  if (view) {
    state.view = view as View;
    if (view === 'assembled') state.exploded = 0;
    render();
    return;
  }
  if (damage) {
    state.damaged = damage === 'yes';
    render();
  }
});
root.addEventListener('input', (evt) => {
  const input = evt.target as HTMLInputElement;
  if (input.id === 'part-search') {
    state.query = input.value;
    byId('tree-content').innerHTML = treeContent(state);
    return;
  }
  const key = input.dataset.range;
  if (!key) return;
  const value = Number(input.value);
  document.querySelector<HTMLOutputElement>(`[data-output="${key}"]`)!.value = `${value}${input.dataset.unit}`;
  input.style.setProperty(
    '--fill',
    `${((value - Number(input.min)) / (Number(input.max) - Number(input.min))) * 100}%`,
  );
  switch (key) {
    case 'explode':
      state.exploded = value / 100;
      setScene();
      break;
    case 'throttle':
    case 'grip':
    case 'manual':
      state.inputs[key] = value / 100;
      break;
    case 'speed':
    case 'steering':
      state.inputs[key] = value;
      break;
  }
});
root.addEventListener('change', (evt) => {
  const input = evt.target as HTMLInputElement;
  if (input.dataset.check === 'labels') {
    state.labels = input.checked;
    setScene();
    return;
  }
  if (input.dataset.check === 'manual') {
    state.inputs.manual = input.checked ? 0 : null;
    byId('dialog-body').innerHTML = simSettings(state);
    return;
  }
  if (input.dataset.answer) {
    state.answers[input.dataset.answer] = input.value;
    const top = diagnose(state.answers)[0];
    state.selected = top?.part ?? 'assembly';
    state.model = catalog.get(state.selected)?.group === 'vehicle' ? 'vehicle' : 'assembly';
    updateInspector();
    byId('controls').innerHTML = controls(state);
    setScene();
    syncLink();
    byId('model-ref').textContent = state.model === 'vehicle' ? 'F48 / xDrive' : 'Сборка / 33 10 8 871 238';
    byId('view-caption').textContent = state.model === 'vehicle' ? 'Компоновка трансмиссии' : 'Разрез агрегата';
    byId('announcement').textContent = `Вариантов для проверки: ${diagnose(state.answers).length}`;
    return;
  }
  if (input.id === 'settings-preset') {
    setScenario(input.value);
    byId('dialog-body').innerHTML = simSettings(state);
    render();
    return;
  }
  if (input.id === 'playback') state.playback = Number(input.value);
  if (input.id === 'scenario-select') {
    setScenario(input.value);
    render();
  }
});
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && state.drawer) {
    void handleAction('close-drawer');
  }
});
document.addEventListener('pointerdown', (e) => {
  if (
    state.drawer === 'outline' &&
    !byId('outline').contains(e.target as Node) &&
    !(e.target as Element).closest('[data-action=outline]')
  ) {
    state.drawer = null;
    updateOutline();
  }
});
dialog.addEventListener('close', () => {
  if (state.mode === 'simulation') updateInspector();
});
window.addEventListener('hashchange', restoreLink);
restoreLink();
disposeHandle = requestAnimationFrame(tick);
if (import.meta.hot)
  import.meta.hot.dispose(() => {
    cancelAnimationFrame(disposeHandle);
    scene.dispose();
  });
