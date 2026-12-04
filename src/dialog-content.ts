import { html } from 'lit';
import { simSettings } from './controls';
import { icon } from './icons';
import { sourceList } from './panels';
import type { UiState } from './ui-state';
import { vehicleProfile } from './vehicle-profile';
import researchUrl from '../RESEARCH.md' with { type: 'file' };

export type DialogId = 'help' | 'vehicle-info' | 'sources' | 'sim-settings' | 'fullscreen';

export const dialogTitles: Record<DialogId, string> = {
  help: 'Управление атласом',
  'vehicle-info': 'Автомобиль',
  sources: 'Технические источники',
  'sim-settings': 'Параметры движения',
  fullscreen: 'Полноэкранный режим',
};

export function dialogContent(id: DialogId, state: UiState) {
  switch (id) {
    case 'help':
      return html`<dl class="help-grid">
          <dt>Вращать</dt>
          <dd>Перетаскивайте модель мышью или одним пальцем.</dd>
          <dt>Перемещать</dt>
          <dd>Правая кнопка мыши и перетаскивание. На сенсорном экране используйте два пальца.</dd>
          <dt>Масштаб</dt>
          <dd>Колесо мыши, жест двумя пальцами или кнопки + и −.</dd>
          <dt>Клавиатура</dt>
          <dd>Перейдите на модель клавишей Tab. Стрелки вращают, Q и E наклоняют, Home возвращает исходный ракурс.</dd>
          <dt>Детали</dt>
          <dd>
            Выберите компонент на модели или в дереве. Его карточка содержит сведения о назначении, работе и источниках.
          </dd>
        </dl>
        <div class="note">
          Разрез и размеры показаны схематично. Номера деталей для заказа проверяют по VIN и маркировке.
        </div>`;
    case 'vehicle-info': {
      const { name, platform, trim, catalogCode, market, engine, transmission, rearDrive } = vehicleProfile;
      return html`<dl class="vehicle-facts">
          <dt>Модель</dt>
          <dd>${name} ${platform} ${trim}</dd>
          <dt>Каталожный код</dt>
          <dd>${catalogCode} · ${market}</dd>
          <dt>Двигатель</dt>
          <dd>${engine}</dd>
          <dt>Коробка передач</dt>
          <dd>${transmission}</dd>
          <dt>Задний агрегат</dt>
          <dd>${rearDrive.supersededPart} · позиция в каталоге до ${rearDrive.catalogEnd}</dd>
          <dt>Сервисная замена</dt>
          <dd>${rearDrive.servicePart}</dd>
        </dl>
        <p class="dialog-note">
          VIN и маркировка установленного агрегата уточняют индивидуальную комплектацию и совместимость при заказе.
        </p>`;
    }
    case 'sources':
      return html`<p class="soft">
          Схемы семейства F48 и каталог модели 11DG. Даты выпуска и границы применимости указаны для каждого материала.
        </p>
        ${sourceList()}<a class="btn" href=${researchUrl} download="RESEARCH.md"
          >${icon('file')}Скачать исследование</a
        >`;
    case 'sim-settings':
      return simSettings(state);
    case 'fullscreen':
      return html`<p>
        Браузер ограничил полноэкранный режим. Откройте страницу в отдельной вкладке или используйте полноэкранную
        команду браузера.
      </p>`;
  }
}
