import { parts, type Part } from './catalog';
import { faults, type Fault } from './faults';
import { diagnose, symptomFields } from './diagnostics';
import { scenarios, type SimInputs, type SimFrame } from './simulation';
import { sources } from './sources';
import { action, escapeText as esc, type Mode, type View } from './shell';
import { icon, type Icon } from './icons';

export const catalog = new Map(parts.map((p) => [p.id, p]));
export const partIcon = (id: string): Icon =>
  ({
    assembly: 'box',
    housing: 'box',
    clutch: 'layers',
    'clutch-pack': 'disc',
    piston: 'bearing',
    pump: 'settings',
    valve: 'sliders',
    ecu: 'sensor',
    seal: 'bearing',
    pinion: 'gear',
    'ring-gear': 'gear',
    differential: 'components',
    'pinion-bearing': 'bearing',
    'diff-bearing': 'bearing',
    engine: 'box',
    gearbox: 'gear',
    wheels: 'bearing',
    propshaft: 'axle',
    'input-shaft': 'axle',
    halfshafts: 'axle',
    support: 'bearing',
    pto: 'branch',
    'front-diff': 'network',
  }[id] as Icon) || 'components';
export interface UiState {
  mode: Mode;
  model: 'assembly' | 'vehicle';
  view: View;
  selected: string;
  scenario: string;
  fault: string;
  damaged: boolean;
  exploded: number;
  labels: boolean;
  running: boolean;
  playback: number;
  hidden: string[];
  isolated: string | null;
  related: boolean;
  query: string;
  folded: Set<string>;
  inspectTab: 'detail' | 'service';
  answers: Record<string, string>;
  inputs: SimInputs;
  drawer: 'outline' | 'inspector' | null;
}
export const shortName = (p: Part) =>
  ({
    assembly: 'Агрегат в сборе',
    clutch: 'Муфта HOC',
    'ring-gear': 'Ведомая шестерня',
    differential: 'Дифференциал',
    'pinion-bearing': 'Подшипники ведущего вала',
    'diff-bearing': 'Подшипники дифференциала',
    ecu: 'Блок управления',
  })[p.id] || p.name;
function railTitle(glyph: Icon, name: string, count?: string) {
  return `<div class="rail-title">${icon(glyph)}<h2>${name}</h2>${count ? `<span class="count">${count}</span>` : ''}<button class="drawer-close icon-btn" data-action="close-drawer" aria-label="Закрыть панель">${icon('close')}</button></div>`;
}
const groups = [
  { id: 'rear', name: 'Задний редуктор', glyph: 'gear' as Icon },
  { id: 'clutch', name: 'Муфта HOC', glyph: 'layers' as Icon },
  { id: 'vehicle', name: 'Трансмиссия', glyph: 'network' as Icon },
];
export function partNumbers(p: Part) {
  return [p.number ?? '', ...(p.supplies || []).map((s) => s.number)].filter(Boolean);
}
function treeRow(p: Part, s: UiState) {
  return `<button class="tree-row ${s.selected === p.id ? 'chosen' : ''}" data-part="${p.id}" aria-pressed="${s.selected === p.id}" title="${esc(p.name)}">${icon(partIcon(p.id))}<span>${esc(shortName(p))}</span>${s.hidden.includes(p.id) ? icon('hide') : ''}</button>`;
}
export function treeContent(s: UiState) {
  const q = s.query.trim().toLocaleLowerCase('ru').replaceAll(/\s+/g, '');
  const candidates = parts.filter(
    (p) =>
      !q ||
      [p.name, p.original, ...partNumbers(p)].some((t) => t.toLocaleLowerCase('ru').replaceAll(/\s+/g, '').includes(q)),
  );
  if (!candidates.length) return '<p class="quiet">Совпадений нет. Проверьте номер или название детали.</p>';
  const ordered = s.mode === 'vehicle' ? [groups[2], groups[0], groups[1]] : groups;
  const assembly = catalog.get('assembly')!;
  return `${candidates.includes(assembly) ? treeRow(assembly, s) : ''}${ordered
    .map((g) => {
      const children = candidates.filter((p) => p.group === g.id && p.id !== 'assembly');
      if (!children.length) return '';
      const open = !!q || !s.folded.has(g.id);
      return `<section class="tree-group"><button class="group-button" data-fold="${g.id}" aria-expanded="${open}">${icon(open ? 'down' : 'right')}${icon(g.glyph)}<span>${g.name}</span></button>${open ? `<div class="children">${children.map((p) => treeRow(p, s)).join('')}</div>` : ''}</section>`;
    })
    .join('')}`;
}
export function outline(s: UiState) {
  if (s.mode === 'faults')
    return (
      railTitle('activity', 'Неисправности', String(faults.length)) +
      `<div class="rail-scroll"><div class="choice-list">${faults.map((f) => `<button data-fault="${f.id}" class="choice ${s.fault === f.id ? 'chosen' : ''}">${icon(partIcon(f.parts[0]))}<span>${f.name}</span></button>`).join('')}</div></div>`
    );
  if (s.mode === 'simulation')
    return (
      railTitle('play', 'Сценарии', String(scenarios.length)) +
      `<div class="rail-scroll"><div class="choice-list">${scenarios.map((p, i) => `<button class="choice ${p.id === s.scenario ? 'chosen' : ''}" data-scenario="${p.id}"><span class="choice-num">${String(i + 1).padStart(2, '0')}</span><span>${p.name}</span></button>`).join('')}</div></div>`
    );
  if (s.mode === 'diagnostics')
    return (
      railTitle('sliders', 'Симптомы') +
      `<div class="rail-scroll symptom-form">${symptomFields.map((f) => `<label>${esc(f.label)}<select data-answer="${f.id}">${f.options.map((o) => `<option value="${esc(o.value)}" ${s.answers[f.id] === o.value ? 'selected' : ''}>${esc(o.label)}</option>`).join('')}</select></label>`).join('')}${action('clear-answers', 'reset', 'Сбросить ответы')}</div>`
    );
  return (
    railTitle('branch', 'Дерево компонентов') +
    `<div class="tree-search">${icon('search')}<input type="search" id="part-search" placeholder="Найти деталь или номер" aria-label="Найти деталь или номер" value="${esc(s.query)}"></div><div class="rail-scroll tree" id="tree-content">${treeContent(s)}</div><div class="outline-foot">${icon('components')}<span>${parts.length} компонентов в атласе</span></div>`
  );
}
export function sourceList(ids: string[] = sources.map((s) => s.id)) {
  return sources
    .filter((s) => ids.includes(s.id))
    .map(
      (s) =>
        `<a class="source-link" href="${esc(s.url)}" target="_blank" rel="noreferrer">${icon('file')}<span><b>${esc(s.title)}</b><small>${esc(s.scope)}</small></span>${icon('external')}</a>`,
    )
    .join('');
}
function section(title: string, body: string) {
  return `<section class="info-section"><h3>${title}</h3><p>${esc(body)}</p></section>`;
}
function links(ids: string[]) {
  return ids
    .map((id) => catalog.get(id))
    .filter((p): p is Part => Boolean(p))
    .map(
      (p) =>
        `<button class="part-chip" data-part="${p.id}">${icon(partIcon(p.id))}${esc(shortName(p))}${icon('right')}</button>`,
    )
    .join('');
}
function partDetail(p: Part, s: UiState) {
  const all = p.id === 'assembly';
  const heading = all ? 'Задний приводной агрегат' : p.name;
  return `<div class="part-class"><span class="part-glyph">${icon(partIcon(p.id))}</span><span>${p.group === 'vehicle' ? 'Трансмиссия' : p.group === 'clutch' ? 'Муфта HOC' : 'Задний привод'}</span></div>
  <h2 class="item-name">${esc(heading)}</h2><p class="original">${esc(p.original)}</p>
  ${p.number ? `<div class="part-no"><span>${all || p.id === 'clutch' ? 'Сервисный номер' : 'Номер BMW'}</span><code>${esc(p.number)}</code></div>` : ''}
  <div class="info-tabs"><button data-inspect-tab="detail" aria-pressed="${s.inspectTab === 'detail'}">Описание</button><button data-inspect-tab="service" aria-pressed="${s.inspectTab === 'service'}">Обслуживание</button></div>
  ${s.inspectTab === 'detail' ? section('Назначение', p.purpose) + section('Принцип работы', p.operation) + `<section class="info-section"><h3>Связанные детали</h3><div class="related-links">${links(p.related)}</div></section>` : section('Возможные неисправности', p.faults) + section('Ремонт и замена', p.service) + (p.supplies?.length ? `<section class="info-section"><h3>Каталожные позиции</h3>${p.supplies.map((o) => `<div class="supply"><span>${esc(o.name)}</span><code>${esc(o.number)}</code></div>`).join('')}</section>` : '')}
  <section class="info-section"><h3>Источники</h3>${sourceList(p.sources)}</section>`;
}
function faultDetail(f: Fault, s: UiState) {
  return `<div class="part-class fault-color">${icon('activity')}<span>Сценарий неисправности</span></div><h2 class="item-name">${f.name}</h2>
  ${section(s.damaged ? 'С дефектом' : 'Исправный узел', s.damaged ? f.damaged : f.healthy)}
  <div class="related-links">${links(f.parts)}</div>${section('Под нагрузкой', f.load)}${section('Звук и условия', f.sound)}${section('Проверка в сервисе', f.check)}${section('Снятие и ремонт', f.repair)}<section class="info-section"><h3>Источники</h3>${sourceList(f.sources)}</section>`;
}
function scenarioDescription(s: UiState) {
  const scenario = scenarios.find((p) => p.id === s.scenario)!;
  const changed = (Object.keys(s.inputs) as (keyof SimInputs)[]).some((k) => s.inputs[k] !== scenario.inputs[k]);
  if (!changed) return scenario.description;
  const control =
    s.inputs.manual === null
      ? 'Автоматическая команда муфте.'
      : `Ручная команда муфте — ${Math.round(s.inputs.manual * 100)}%.`;
  return `Параметры изменены. Скорость ${s.inputs.speed} км/ч, педаль газа ${Math.round(s.inputs.throttle * 100)}%. ${control}`;
}
export function inspector(s: UiState) {
  const head = railTitle(
    s.mode === 'diagnostics' ? 'scan' : 'info',
    s.mode === 'diagnostics' ? 'Возможные причины' : 'Инспектор',
  );
  if (s.mode === 'diagnostics') {
    const results = diagnose(s.answers);
    return (
      head +
      `<div class="rail-scroll detail-body"><h2 class="item-name">Что проверить</h2><p class="soft">Ответы помогают выбрать проверку для сервиса. Окончательный вывод требует осмотра.</p>${!results.length ? '<div class="note">Укажите признаки звука слева. Если сочетание неспецифично, потребуется локализация источника.</div>' : results.map((r) => `<article class="candidate"><button data-part="${r.part}" class="candidate-name">${icon(partIcon(r.part))}${esc(catalog.get(r.part)?.name ?? r.part)}${icon('right')}</button>${r.for.length ? section('В пользу версии', r.for.join(' ')) : ''}${r.against.length ? section('Ослабляет версию', r.against.join(' ')) : ''}${section('Как проверить', r.check)}</article>`).join('')}</div>`
    );
  }
  if (s.mode === 'faults')
    return (
      head +
      `<div class="rail-scroll detail-body">${faultDetail(
        faults.find((f) => f.id === s.fault)!,
        s,
      )}</div>`
    );
  if (s.mode === 'simulation') {
    const sc = scenarios.find((x) => x.id === s.scenario)!;
    return (
      head +
      `<div class="rail-scroll detail-body"><div class="part-class">${icon('play')}<span>Рабочая точка</span></div><h2 class="item-name">${sc.name}</h2><p class="soft">${scenarioDescription(s)}</p>
    <div class="telemetry"><h3>Состояние механизма</h3>${[
      ['pumpDemand', 'Запрос насоса'],
      ['pressure', 'Давление HOC'],
      ['closure', 'Прижим дисков'],
      ['rearLoad', 'Нагрузка задней пары'],
    ]
      .map(
        ([key, name]) =>
          `<div class="meter-row"><div><span>${name}</span><b data-val="${key}">—</b></div><div class="meter"><i data-meter="${key}"></i></div></div>`,
      )
      .join('')}<small>Шкалы относительные, в учебных единицах.</small></div><p class="note" id="drive-reading"></p>
    ${section('Путь момента', 'Кардан вращает вход муфты. Прижим пакета связывает его с ведущей шестернёй. Ведомая шестерня вращает коробку дифференциала и передаёт нагрузку к полуосям.')}<div class="related-links">${links(['pump', 'piston', 'clutch-pack', 'ring-gear'])}</div></div>`
    );
  }
  const p = catalog.get(s.selected) ?? catalog.get('assembly')!;
  return (
    head +
    `<div class="rail-scroll detail-body">${partDetail(p, s)}</div>${p.id !== 'assembly' ? `<div class="inspector-actions">${action('isolate', 'focus', s.isolated ? 'Выйти из изоляции' : 'Изолировать')}${action('hide-part', s.hidden.includes(p.id) ? 'eye' : 'hide', s.hidden.includes(p.id) ? 'Показать деталь' : 'Скрыть деталь', true)}${action('related', 'branch', 'Выделить связанные детали', true, s.related ? 'on' : '')}</div>` : ''}`
  );
}
export function updateMeters(frame: SimFrame) {
  const reading = document.getElementById('drive-reading');
  if (reading) {
    const load =
      frame.rearLoad < -0.005
        ? 'Обратный момент нагружает другую сторону зубьев.'
        : frame.rearLoad > 0.005
          ? 'Муфта передаёт тягу, зубья и опоры нагружены.'
          : 'Задняя ось катится свободно. Обе стороны муфты могут вращаться.';
    const wheels =
      Math.abs(frame.steering) > 1
        ? `Внутреннее ${frame.steering > 0 ? 'левое' : 'правое'} колесо вращается медленнее внешнего.`
        : 'На прямой оба задних колеса вращаются одинаково.';
    reading.textContent =
      frame.time === 0
        ? 'Нажмите «Пуск» или сделайте шаг, чтобы увидеть рабочее состояние.'
        : frame.speed === 0
          ? 'Автомобиль стоит. Вращение двигателя и запрос на прижим задаются отдельно от скорости колёс.'
          : load + ' ' + wheels;
  }
  for (const key of ['pressure', 'closure', 'rearLoad', 'pumpDemand'] as const) {
    const meter = document.querySelector<HTMLElement>(`[data-meter="${key}"]`);
    if (!meter) continue;
    const value = frame[key],
      level = Math.abs(value);
    meter.style.width = `${level * 100}%`;
    document.querySelector(`[data-val="${key}"]`)!.textContent =
      key === 'rearLoad' && value < 0
        ? 'Обратная'
        : level < 0.015
          ? 'Нет'
          : level < 0.3
            ? 'Низк.'
            : level < 0.66
              ? 'Средн.'
              : 'Высок.';
  }
}
