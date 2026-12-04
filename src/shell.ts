import { icon, type Icon } from './icons';

export const modes = [
  {
    id: 'vehicle',
    name: 'Трансмиссия',
    icon: 'network',
    title: 'Трансмиссия автомобиля',
    sub: 'Привод от двигателя до колёс',
  },
  {
    id: 'assembly',
    name: 'Конструкция',
    icon: 'layers',
    title: 'Задний редуктор и муфта',
    sub: 'Устройство заднего приводного агрегата',
  },
  {
    id: 'simulation',
    name: 'Симуляция',
    icon: 'play',
    title: 'Симуляция работы',
    sub: 'Кинематика и нагрузка в движении',
  },
  {
    id: 'faults',
    name: 'Неисправности',
    icon: 'activity',
    title: 'Неисправности агрегата',
    sub: 'Сравнение исправного и повреждённого механизма',
  },
  {
    id: 'diagnostics',
    name: 'Диагностика',
    icon: 'scan',
    title: 'Диагностика по симптомам',
    sub: 'Признаки и проверки возможных причин шума',
  },
] as const;
export type Mode = (typeof modes)[number]['id'];
export type View = 'cutaway' | 'assembled' | 'transparent';

export function action(id: string, glyph: Icon, label: string, compact = false, extra = '') {
  return `<button type="button" data-action="${id}" class="${compact ? 'icon-btn' : 'btn'} ${extra}" aria-label="${label}" title="${label}">${icon(glyph)}${compact ? '' : `<span>${label}</span>`}</button>`;
}
export function escapeText(value: string) {
  return value.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;');
}
export function renderShell() {
  return `<header class="mast"><div class="mast-inner">
    <div class="brand"><img src="${import.meta.env.BASE_URL}mark.svg" alt=""><div><strong>Атлас привода</strong><span>Инженерный тренажёр</span></div></div>
    <button data-action="vehicle-info" aria-label="Карточка автомобиля BMW X1 F48 LCI" class="vehicle-ident">${icon('car')}<b>BMW X1 F48 LCI</b><span>xDrive20i</span><i></i><span>2022</span></button>
    ${action('help', 'help', 'Справка по управлению', true, 'head-help')}</div></header>
    <nav class="mode-nav" aria-label="Разделы атласа"><div>${modes.map((m) => `<button type="button" data-mode="${m.id}">${icon(m.icon)}<span>${m.name}</span></button>`).join('')}</div></nav>
    <main><div class="page-head"><div><div class="crumb"><span>BMW X1</span>${icon('right')}<span>Атлас трансмиссии</span></div><h1 id="page-title"></h1></div>
    <div class="global-tools">${action('sources', 'book', 'Источники')}${action('fullscreen', 'fullscreen', 'На весь экран', true)}</div></div>
    <div class="mobile-tools">${action('outline', 'menu', 'Навигатор')}${action('inspector', 'info', 'Инспектор')}</div>
    <div class="workspace" id="workspace">
      <aside class="outline rail" id="outline" aria-label="Навигатор"></aside>
      <section class="stage-column" aria-label="Интерактивная модель">
        <div class="viewport" id="viewport"><div class="scene-surface" id="scene"></div>
          <div class="view-head"><span class="view-indicator"><i></i><span id="view-caption"></span></span><span class="model-ref" id="model-ref"></span></div>
          <div class="view-tools">${action('zoom-in', 'plus', 'Приблизить', true)}${action('zoom-out', 'minus', 'Отдалить', true)}<hr>${action('reset-view', 'focus', 'Исходный ракурс', true)}</div>
          <div class="view-foot"><span>${icon('orbit')}<span>Вращайте модель</span></span><span id="view-scale">Геометрия схематична</span></div>
        </div>
        <section class="stage-controls" id="controls" aria-label="Управление моделью"></section>
      </section>
      <aside class="inspector rail" id="inspector" aria-label="Инспектор"></aside>
    </div>
    <footer><span class="local-status"><i></i>Локальный режим</span><span class="footer-tip">${icon('pointer')}Выберите деталь в дереве или на модели</span><span class="footer-car">F48 LCI <b>/</b> 11DG</span></footer>
    </main>
    <dialog id="dialog" aria-labelledby="dialog-title"><div class="dialog-head"><h2 id="dialog-title"></h2>${action('close-dialog', 'close', 'Закрыть', true)}</div><div id="dialog-body"></div></dialog>
    <div id="announcement" class="sr-only" role="status"></div>`;
}
