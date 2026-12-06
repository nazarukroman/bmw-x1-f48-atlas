import { html, render } from 'lit';
import frontQuarter from '../public/inspection/photo-front-quarter.jpg' with { type: 'file' };
import frontQuarterModel from '../public/inspection/model-front-quarter.webp' with { type: 'file' };
import front from '../public/inspection/photo-front.jpg' with { type: 'file' };
import frontModel from '../public/inspection/model-front.webp' with { type: 'file' };
import rearQuarter from '../public/inspection/photo-rear-quarter.jpg' with { type: 'file' };
import rearQuarterModel from '../public/inspection/model-rear-quarter.webp' with { type: 'file' };
import rear from '../public/inspection/photo-rear.jpg' with { type: 'file' };
import rearModel from '../public/inspection/model-rear.webp' with { type: 'file' };
import profile from '../public/inspection/photo-profile.jpg' with { type: 'file' };
import profileModel from '../public/inspection/model-profile.webp' with { type: 'file' };

const views = [
  { name: 'Передние ¾', photo: frontQuarter, model: frontQuarterModel, source: 'Encar · кадр 01' },
  { name: 'Спереди', photo: front, model: frontModel, source: 'Encar · кадр 03' },
  { name: 'Задние ¾', photo: rearQuarter, model: rearQuarterModel, source: 'Encar · кадр 02' },
  { name: 'Сзади', photo: rear, model: rearModel, source: 'Encar · кадр 04' },
  { name: 'Профиль', photo: profile, model: profileModel, source: 'Авто.ру · Солнечногорск · другой xDrive20i 2022' },
];

export function openBodyOverlays(host: HTMLElement) {
  const dialog = document.createElement('dialog');
  dialog.className = 'study-review overlay-review';
  dialog.setAttribute('aria-label', 'Наложения кузова на фотографии');
  let index = 0;
  let opacity = 45;
  function draw() {
    const view = views[index];
    render(
      html`<div class="overlay-controls">
          <label
            >Ракурс
            <select
              @change=${(event: Event) => {
                index = Number((event.target as HTMLSelectElement).value);
                draw();
              }}
            >
              ${views.map((item, i) => html`<option value=${i} ?selected=${index === i}>${item.name}</option>`)}
            </select></label
          >
          <button autofocus @click=${() => dialog.close()}>Закрыть</button>
        </div>
        <figure>
          <div class="photo-overlay">
            <img src=${view.photo} alt=${'Фотография xDrive20i, ' + view.name} />
            <img src=${view.model} style=${'opacity:' + opacity / 100} alt="Кузов с той же контрольной камеры" />
          </div>
          <figcaption>${view.source}</figcaption>
        </figure>
        <label
          >Непрозрачность модели
          <input
            type="range"
            min="0"
            max="100"
            aria-valuetext=${opacity + '%'}
            .value=${String(opacity)}
            @input=${(event: Event) => {
              opacity = Number((event.target as HTMLInputElement).value);
              draw();
            }}
          />
          <output>${opacity}%</output>
        </label>`,
      dialog,
    );
  }
  draw();
  dialog.addEventListener('close', () => dialog.remove(), { once: true });
  host.append(dialog);
  dialog.showModal();
}
