import { html, nothing } from 'lit';
import { live } from 'lit/directives/live.js';
import { action, type View } from './shell';
import { icon, type Icon } from './icons';
import { scenarios } from './simulation';
import type { UiState } from './ui-state';

function range(key: string, label: string, value: number, min: number, max: number, step: number, unit: string) {
  const fill = ((value - min) / (max - min)) * 100;
  return html`<label class="range-label">
    <span>${label}<output data-output=${key}>${value}${unit}</output></span>
    <input
      type="range"
      data-range=${key}
      aria-label=${label}
      .value=${live(String(value))}
      min=${min}
      max=${max}
      step=${step}
      style="--fill:${fill}%"
    />
  </label>`;
}

function scenarioOptions(s: UiState) {
  return scenarios.map(
    (scenario) =>
      html`<option value=${scenario.id} .selected=${live(s.scenario === scenario.id)}>${scenario.name}</option>`,
  );
}

export function simSettings(s: UiState) {
  const inputs = s.inputs;
  return html`<label class="settings-preset"
      >Сценарий движения<select id="settings-preset">
        ${scenarioOptions(s)}
      </select></label
    >
    <div class="settings-grid">
      ${range('throttle', 'Педаль газа', Math.round(inputs.throttle * 100), 0, 100, 1, '%')}
      ${range('speed', 'Скорость автомобиля', inputs.speed, 0, 150, 1, ' км/ч')}
      ${range('steering', 'Угол руля', inputs.steering, -450, 450, 1, '°')}
      ${range('grip', 'Сцепление с дорогой', Math.round(inputs.grip * 100), 0, 100, 1, '%')}
      <label class="toggle manual"
        ><input type="checkbox" data-check="manual" .checked=${live(inputs.manual !== null)} /><span></span>Учебное
        управление муфтой</label
      >
      <div class="manual-range" ?hidden=${inputs.manual === null}>
        ${range('manual', 'Команда на замыкание', Math.round((inputs.manual ?? 0) * 100), 0, 100, 1, '%')}
      </div>
    </div>
    <p class="dialog-note">
      Скорость задаёт рассматриваемый момент движения. Доля нажатия педали и команда муфте относятся к органам
      управления модели. Калибровки BMW закрыты.
    </p>`;
}

const views: { id: View; name: string; glyph: Icon }[] = [
  { id: 'assembled', name: 'В сборе', glyph: 'box' },
  { id: 'cutaway', name: 'Разрез', glyph: 'scan' },
  { id: 'transparent', name: 'Прозрачно', glyph: 'layers' },
];

function viewControls(s: UiState) {
  return html`<div class="control-line">
    <span class="ctrl-title">${icon('layers')}Вид модели</span>
    <div class="seg">
      ${views.map((view) => html`<button type="button" data-view=${view.id} aria-pressed=${s.view === view.id}>${icon(view.glyph)}${view.name}</button>`)}
    </div>
  </div>`;
}

function playControls(s: UiState) {
  return html`<div class="play-controls">
    ${action('play', s.running ? 'pause' : 'play', s.running ? 'Пауза' : 'Пуск', false, 'primary')}
    ${action('step', 'step', 'Шаг вперёд', true)}
    <select aria-label="Скорость воспроизведения" id="playback">
      ${[0.25, 0.5, 1, 2].map((speed) => html`<option value=${speed} .selected=${live(s.playback === speed)}>${String(speed).replace('.', ',')}×</option>`)}
    </select>
  </div>`;
}

function modelSelect(s: UiState) {
  return html`<div class="seg">
    <button type="button" data-model="assembly" aria-pressed=${s.model === 'assembly'}>${icon('box')}Агрегат</button>
    <button type="button" data-model="vehicle" aria-pressed=${s.model === 'vehicle'}>${icon('car')}Автомобиль</button>
  </div>`;
}

export function controls(s: UiState) {
  const reset = s.hidden.length || s.isolated ? action('show-all', 'eye', 'Показать всё') : nothing;
  if (s.mode === 'assembly') {
    return html`${viewControls(s)}
      <div class="control-line explode-line">
        ${range('explode', 'Разборка', Math.round(s.exploded * 100), 0, 100, 1, '%')}
        <label class="toggle"
          ><input type="checkbox" data-check="labels" .checked=${live(s.labels)} /><span></span>Подписи</label
        >
        ${reset}
      </div>`;
  }
  return html`<div class="control-line">
      <span class="ctrl-title">${icon('play')}Воспроизведение</span>${playControls(s)}
    </div>
    <div class="control-line sim-bar">
      ${
        s.mode === 'vehicle'
          ? html`<label class="scenario-select"
              ><select aria-label="Сценарий движения" id="scenario-select">
                ${scenarioOptions(s)}
              </select></label
            >`
          : modelSelect(s)
      }
      ${action('sim-settings', 'sliders', 'Параметры')}${reset}
    </div>`;
}
