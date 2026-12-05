import { html, nothing } from 'lit';
import { icon, type Icon } from './icons';
import markUrl from '../public/mark.svg' with { type: 'file' };
import { vehicleProfile } from './vehicle-profile';

export const modes = [
  { id: 'vehicle', name: 'Трансмиссия', icon: 'network', title: 'Трансмиссия автомобиля' },
  { id: 'assembly', name: 'Конструкция', icon: 'layers', title: 'Задний редуктор и муфта' },
  { id: 'simulation', name: 'Симуляция', icon: 'play', title: 'Симуляция работы' },
] as const;
export type Mode = (typeof modes)[number]['id'];
export type View = 'cutaway' | 'assembled' | 'transparent';

export function action(id: string, glyph: Icon, label: string, compact = false, extra = '') {
  return html`<button
    type="button"
    data-action=${id}
    class="${compact ? 'icon-btn' : 'btn'} ${extra}"
    aria-label=${label}
    title=${label}
  >
    ${icon(glyph)}${compact ? nothing : html`<span>${label}</span>`}
  </button>`;
}

export function header(activeMode: Mode) {
  const { name, platform, trim, catalogCode } = vehicleProfile;
  const modelName = `${name} ${platform}`;
  return html` <header class="mast">
      <div class="mast-inner">
        <div class="brand">
          <img src=${markUrl} alt="" />
          <div><strong>Атлас BMW X1 F48</strong><span>Инженерный тренажёр</span></div>
        </div>
        <button
          type="button"
          data-action="vehicle-info"
          aria-label="Карточка автомобиля ${modelName}"
          class="vehicle-ident"
        >
          ${icon('car')}<b>${modelName}</b><span>${trim}</span><i></i><span>${catalogCode}</span>
        </button>
        ${action('help', 'help', 'Справка по управлению', true, 'head-help')}
      </div>
    </header>
    <nav class="mode-nav" aria-label="Разделы атласа">
      <div>
        ${modes.map((mode) => html`<button type="button" data-mode=${mode.id} aria-current=${mode.id === activeMode ? 'page' : nothing}>${icon(mode.icon)}<span>${mode.name}</span></button>`)}
      </div>
    </nav>`;
}

export function pageHeading(activeMode: Mode) {
  const title = modes.find((mode) => mode.id === activeMode)!.title;
  return html`
    <div class="page-head">
      <div>
        <div class="crumb"><span>${vehicleProfile.name}</span>${icon('right')}<span>Атлас трансмиссии</span></div>
        <h1 id="page-title">${title}</h1>
      </div>
      <div class="global-tools">
        <a class="btn" href="#">${icon('car')}Подиум</a>
        ${action('sources', 'book', 'Источники')}${action('fullscreen', 'fullscreen', 'На весь экран', true)}
      </div>
    </div>
  `;
}

export function footer() {
  return html`<footer>
    <span class="local-status"><i></i>Локальный режим</span>
    <span class="footer-tip">${icon('pointer')}Выберите деталь в дереве или на модели</span>
    <span class="footer-car">${vehicleProfile.platform} <b>/</b> ${vehicleProfile.catalogCode}</span>
  </footer>`;
}
