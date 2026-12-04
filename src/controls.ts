import { action, type View } from './shell';
import { icon, type Icon } from './icons';
import { scenarios } from './simulation';
import type { UiState } from './panels';

function range(key: string, label: string, value: number, min: number, max: number, step: number, unit: string) {
  return `<label class="range-label"><span>${label}<output data-output="${key}">${value}${unit}</output></span><input type="range" data-range="${key}" aria-label="${label}" data-unit="${unit}" value="${value}" min="${min}" max="${max}" step="${step}" style="--fill:${((value - min) / (max - min)) * 100}%"></label>`;
}
export function simSettings(s: UiState) {
  const i = s.inputs;
  return `<label class="settings-preset">Сценарий движения<select id="settings-preset">${scenarios.map((sc) => `<option value="${sc.id}" ${s.scenario === sc.id ? 'selected' : ''}>${sc.name}</option>`).join('')}</select></label><div class="settings-grid">${range('throttle', 'Педаль газа', Math.round(i.throttle * 100), 0, 100, 1, '%')}${range('speed', 'Скорость автомобиля', i.speed, 0, 150, 1, ' км/ч')}${range('steering', 'Угол руля', i.steering, -450, 450, 1, '°')}${range('grip', 'Сцепление с дорогой', Math.round(i.grip * 100), 0, 100, 1, '%')}
  <label class="toggle manual"><input type="checkbox" data-check="manual" ${i.manual === null ? '' : 'checked'}><span></span>Учебное управление муфтой</label><div class="manual-range" ${i.manual === null ? 'hidden' : ''}>${range('manual', 'Команда на замыкание', Math.round((i.manual ?? 0) * 100), 0, 100, 1, '%')}</div></div>
  <p class="dialog-note">Скорость задаёт рассматриваемый момент движения. Доля нажатия педали и команда муфте относятся к органам управления модели. Калибровки BMW закрыты.</p>`;
}
function viewControls(s: UiState) {
  const views: { id: View; name: string; glyph: Icon }[] = [
    { id: 'assembled', name: 'В сборе', glyph: 'box' },
    { id: 'cutaway', name: 'Разрез', glyph: 'scan' },
    { id: 'transparent', name: 'Прозрачно', glyph: 'layers' },
  ];
  return `<div class="control-line"><span class="ctrl-title">${icon('layers')}Вид модели</span><div class="seg">${views.map((v) => `<button data-view="${v.id}" aria-pressed="${s.view === v.id}">${icon(v.glyph)}${v.name}</button>`).join('')}</div></div>`;
}
function playControls(s: UiState) {
  return `<div class="play-controls">${action('play', s.running ? 'pause' : 'play', s.running ? 'Пауза' : 'Пуск', false, 'primary')}${action('step', 'step', 'Шаг вперёд', true)}
  <select aria-label="Скорость воспроизведения" id="playback">${[0.25, 0.5, 1, 2].map((v) => `<option value="${v}" ${s.playback === v ? 'selected' : ''}>${String(v).replace('.', ',')}×</option>`).join('')}</select></div>`;
}
function modelSelect(s: UiState) {
  return `<div class="seg"><button data-model="assembly" aria-pressed="${s.model === 'assembly'}">${icon('box')}Агрегат</button><button data-model="vehicle" aria-pressed="${s.model === 'vehicle'}">${icon('car')}Автомобиль</button></div>`;
}
export function controls(s: UiState) {
  const labels = `<label class="toggle"><input type="checkbox" data-check="labels" ${s.labels ? 'checked' : ''}><span></span>Подписи</label>`;
  const reset = s.hidden.length || s.isolated ? `${action('show-all', 'eye', 'Показать всё')}` : '';
  if (s.mode === 'assembly')
    return (
      viewControls(s) +
      `<div class="control-line explode-line">${range('explode', 'Разборка', Math.round(s.exploded * 100), 0, 100, 1, '%')}${labels}${reset}</div>`
    );
  if (s.mode === 'faults')
    return `<div class="control-line"><span class="ctrl-title">${icon('activity')}Состояние</span><div class="seg health"><button data-damage="no" aria-pressed="${!s.damaged}">${icon('check')}Исправно</button><button data-damage="yes" aria-pressed="${s.damaged}">${icon('warning')}С дефектом</button></div></div><div class="control-line">${playControls(s)}${action('isolate', 'focus', s.isolated ? 'Вся модель' : 'Деталь', false)}${action('sim-settings', 'sliders', 'Нагрузка')}<button data-action="inspect-part" class="icon-btn" title="Карточка выбранной детали" aria-label="Карточка выбранной детали">${icon('info')}</button></div>`;
  if (s.mode === 'diagnostics')
    return `<div class="control-line"><span class="ctrl-title">${icon('box')}Показать</span>${modelSelect(s)}</div><div class="control-line">${labels}${action('inspect-part', 'info', 'Карточка детали')}</div>`;
  return `<div class="control-line"><span class="ctrl-title">${icon('play')}Воспроизведение</span>${playControls(s)}</div><div class="control-line sim-bar">${s.mode === 'vehicle' ? `<label class="scenario-select"><select aria-label="Сценарий движения" id="scenario-select">${scenarios.map((sc) => `<option value="${sc.id}" ${s.scenario === sc.id ? 'selected' : ''}>${sc.name}</option>`).join('')}</select></label>` : modelSelect(s)}${action('sim-settings', 'sliders', 'Параметры')}${reset}</div>`;
}
