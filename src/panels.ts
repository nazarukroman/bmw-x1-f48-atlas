import { LitElement, html, nothing } from 'lit';
import { live } from 'lit/directives/live.js';
import { repeat } from 'lit/directives/repeat.js';
import { catalog, parts, type Part } from './catalog';
import { scenarios, type SimInputs, type SimFrame } from './simulation';
import { sources } from './sources';
import { action } from './shell';
import { icon, type Icon } from './icons';
import type { UiState } from './ui-state';

const partIcons: Record<string, Icon> = {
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
};
const shortNames: Record<string, string> = {
  assembly: 'Агрегат в сборе',
  clutch: 'Муфта HOC',
  'ring-gear': 'Ведомая шестерня',
  differential: 'Дифференциал',
  'pinion-bearing': 'Подшипники ведущего вала',
  'diff-bearing': 'Подшипники дифференциала',
  ecu: 'Блок управления',
};
const groups = [
  { id: 'rear', name: 'Задний редуктор', glyph: 'gear' },
  { id: 'clutch', name: 'Муфта HOC', glyph: 'layers' },
  { id: 'vehicle', name: 'Трансмиссия', glyph: 'network' },
] as const;
const assembly = catalog.get('assembly')!;

function partIcon(part: Part) {
  return icon(partIcons[part.id] ?? 'components');
}

function railTitle(glyph: Icon, name: string, count?: number) {
  return html`<div class="rail-title">
    ${icon(glyph)}
    <h2>${name}</h2>
    ${count === undefined ? nothing : html`<span class="count">${count}</span>`}
    <button type="button" class="drawer-close icon-btn" data-action="close-drawer" aria-label="Закрыть панель">
      ${icon('close')}
    </button>
  </div>`;
}

function searchableText(value: string) {
  return value.toLocaleLowerCase('ru').replaceAll(/\s+/g, '');
}

function treeRow(part: Part, state: UiState) {
  const selected = state.selected === part.id;
  return html`<button
    type="button"
    class="tree-row ${selected ? 'chosen' : ''}"
    data-part=${part.id}
    aria-pressed=${selected}
    title=${part.name}
  >
    ${partIcon(part)}<span>${shortNames[part.id] ?? part.name}</span>${state.hidden.includes(part.id) ? icon('hide') : nothing}
  </button>`;
}

function treeContent(state: UiState) {
  const query = searchableText(state.query);
  const filtered = parts.filter(
    (part) =>
      !query ||
      [part.name, part.original, part.number ?? '', ...(part.supplies ?? []).map((item) => item.number)].some((value) =>
        searchableText(value).includes(query),
      ),
  );
  if (!filtered.length) return html`<p class="quiet">Совпадений нет. Проверьте номер или название детали.</p>`;
  const ordered = state.mode === 'vehicle' ? [groups[2], groups[0], groups[1]] : groups;
  return html`${filtered.includes(assembly) ? treeRow(assembly, state) : nothing}
  ${repeat(
    ordered,
    (group) => group.id,
    (group) => {
      const children = filtered.filter((part) => part.group === group.id && part.id !== assembly.id);
      if (!children.length) return nothing;
      const open = !!query || !state.folded.has(group.id);
      return html`<section class="tree-group">
        <button type="button" class="group-button" data-fold=${group.id} aria-expanded=${open}>
          ${icon(open ? 'down' : 'right')}${icon(group.glyph)}<span>${group.name}</span>
        </button>
        ${
          open
            ? html`<div class="children">
                ${repeat(
                  children,
                  (part) => part.id,
                  (part) => treeRow(part, state),
                )}
              </div>`
            : nothing
        }
      </section>`;
    },
  )}`;
}

class AtlasOutline extends LitElement {
  static override properties = { state: { attribute: false } };
  declare state: UiState;

  protected override createRenderRoot() {
    return this;
  }

  protected override render() {
    const state = this.state;
    if (!state) return nothing;
    if (state.mode === 'simulation') {
      return html`${railTitle('play', 'Сценарии', scenarios.length)}
        <div class="rail-scroll">
          <div class="choice-list">
            ${scenarios.map((scenario, index) => html`<button type="button" class="choice ${scenario.id === state.scenario ? 'chosen' : ''}" data-scenario=${scenario.id} aria-pressed=${scenario.id === state.scenario}><span class="choice-num">${String(index + 1).padStart(2, '0')}</span><span>${scenario.name}</span></button>`)}
          </div>
        </div>`;
    }
    return html`${railTitle('branch', 'Дерево компонентов')}
      <div class="tree-search">
        ${icon('search')}<input
          type="search"
          id="part-search"
          placeholder="Найти деталь или номер"
          aria-label="Найти деталь или номер"
          .value=${live(state.query)}
        />
      </div>
      <div class="rail-scroll tree" id="tree-content">${treeContent(state)}</div>
      <div class="outline-foot">${icon('components')}<span>${parts.length} компонентов в атласе</span></div>`;
  }
}

export function sourceList(ids: string[] = sources.map((source) => source.id)) {
  return sources
    .filter((source) => ids.includes(source.id))
    .map(
      (source) =>
        html` <a class="source-link" href=${source.url} target="_blank" rel="noreferrer">
          ${icon('file')}<span><b>${source.title}</b><small>${source.scope}</small></span
          >${icon('external')}
        </a>`,
    );
}

function section(title: string, body: string) {
  return html`<section class="info-section">
    <h3>${title}</h3>
    <p>${body}</p>
  </section>`;
}

function links(ids: string[]) {
  return ids
    .map((id) => catalog.get(id))
    .filter((part): part is Part => part !== undefined)
    .map(
      (part) =>
        html` <button type="button" class="part-chip" data-part=${part.id}>
          ${partIcon(part)}${shortNames[part.id] ?? part.name}${icon('right')}
        </button>`,
    );
}

function partDetail(part: Part) {
  const group = part.group === 'vehicle' ? 'Трансмиссия' : part.group === 'clutch' ? 'Муфта HOC' : 'Задний привод';
  const numberLabel = part.id === assembly.id || part.id === 'clutch' ? 'Сервисный номер' : 'Номер BMW';
  return html` <div class="part-class"><span class="part-glyph">${partIcon(part)}</span><span>${group}</span></div>
    <h2 class="item-name">${part.name}</h2>
    <p class="original">${part.original}</p>
    ${part.number ? html`<div class="part-no"><span>${numberLabel}</span><code>${part.number}</code></div>` : nothing}
    ${section('Назначение', part.purpose)}${section('Принцип работы', part.operation)}
    <section class="info-section">
      <h3>Связанные детали</h3>
      <div class="related-links">${links(part.related)}</div>
    </section>
    ${
      part.supplies?.length
        ? html`<section class="info-section">
            <h3>Каталожные позиции</h3>
            ${part.supplies.map((item) => html`<div class="supply"><span>${item.name}</span><code>${item.number}</code></div>`)}
          </section>`
        : nothing
    }
    <section class="info-section">
      <h3>Источники</h3>
      ${sourceList(part.sources)}
    </section>`;
}

function driveReading(frame: SimFrame) {
  if (frame.time === 0) return 'Нажмите «Пуск» или сделайте шаг, чтобы увидеть рабочее состояние.';
  if (frame.speed === 0)
    return 'Автомобиль стоит. Вращение двигателя и запрос на прижим задаются отдельно от скорости колёс.';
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
  return `${load} ${wheels}`;
}

const meters = [
  ['pumpDemand', 'Запрос насоса'],
  ['pressure', 'Давление HOC'],
  ['closure', 'Прижим дисков'],
  ['rearLoad', 'Нагрузка задней пары'],
] as const;

function meterLabel(value: number, reverse: boolean) {
  if (reverse && value < 0) return 'Обратная';
  const level = Math.abs(value);
  if (level < 0.015) return 'Нет';
  if (level < 0.3) return 'Низк.';
  if (level < 0.66) return 'Средн.';
  return 'Высок.';
}

function simulationDetail(state: UiState, frame: SimFrame) {
  const scenario = scenarios.find((item) => item.id === state.scenario)!;
  const changed = (Object.keys(state.inputs) as (keyof SimInputs)[]).some(
    (key) => state.inputs[key] !== scenario.inputs[key],
  );
  const command =
    state.inputs.manual === null
      ? 'Автоматическая команда муфте.'
      : `Ручная команда муфте — ${Math.round(state.inputs.manual * 100)}%.`;
  const description = changed
    ? `Параметры изменены. Скорость ${state.inputs.speed} км/ч, педаль газа ${Math.round(state.inputs.throttle * 100)}%. ${command}`
    : scenario.description;
  return html`<div class="rail-scroll detail-body">
    <div class="part-class">${icon('play')}<span>Рабочая точка</span></div>
    <h2 class="item-name">${scenario.name}</h2>
    <p class="soft">${description}</p>
    <div class="telemetry">
      <h3>Состояние механизма</h3>
      ${meters.map(
        ([key, label]) =>
          html`<div class="meter-row">
            <div><span>${label}</span><b data-val=${key}>${meterLabel(frame[key], key === 'rearLoad')}</b></div>
            <div class="meter"><i data-meter=${key} style="width:${Math.abs(frame[key]) * 100}%"></i></div>
          </div>`,
      )}
      <small>Шкалы относительные, в учебных единицах.</small>
    </div>
    <p class="note" id="drive-reading">${driveReading(frame)}</p>
    ${section('Путь момента', 'Кардан вращает вход муфты. Прижим пакета связывает его с ведущей шестернёй. Ведомая шестерня вращает коробку дифференциала и передаёт нагрузку к полуосям.')}
    <div class="related-links">${links(['pump', 'piston', 'clutch-pack', 'ring-gear'])}</div>
  </div>`;
}

class AtlasInspector extends LitElement {
  static override properties = { state: { attribute: false }, frame: { attribute: false } };
  declare state: UiState;
  declare frame: SimFrame;

  protected override createRenderRoot() {
    return this;
  }

  protected override render() {
    const state = this.state;
    if (!state) return nothing;
    const head = railTitle('info', 'Инспектор');
    if (state.mode === 'simulation') return html`${head}${simulationDetail(state, this.frame)}`;
    const part = catalog.get(state.selected) ?? assembly;
    const hidden = state.hidden.includes(part.id);
    return html`${head}
      <div class="rail-scroll detail-body">${partDetail(part)}</div>
      ${
        part === assembly
          ? nothing
          : html`<div class="inspector-actions">
              ${action('isolate', 'focus', state.isolated ? 'Выйти из изоляции' : 'Изолировать')}
              ${action('hide-part', hidden ? 'eye' : 'hide', hidden ? 'Показать деталь' : 'Скрыть деталь', true)}
              ${action('related', 'branch', 'Выделить связанные детали', true, state.related ? 'on' : '')}
            </div>`
      }`;
  }
}

customElements.define('atlas-outline', AtlasOutline);
customElements.define('atlas-inspector', AtlasInspector);
