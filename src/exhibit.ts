import exteriorPoster from '../public/inspection/exterior.jpg' with { type: 'file' };
import portrait from '../public/garage/portrait.webp' with { type: 'file' };
import tablet from '../public/garage/tablet.webp' with { type: 'file' };
import landscape from '../public/garage/landscape.webp' with { type: 'file' };
import panorama from '../public/garage/panorama.webp' with { type: 'file' };
import './exhibit.css';
import { LitElement, html, nothing, type PropertyValues } from 'lit';
import { live } from 'lit/directives/live.js';
import { icon } from './icons';
import { vehicleProfile } from './vehicle-profile';
import type { Part } from './catalog';
import { initialFrame, scenarios, stepSimulation } from './simulation';
import {
  clutchSteps,
  exhibitPart,
  exhibitStart,
  findParts,
  rearLevels,
  systems,
  type BodyLayer,
  type ExhibitAngle,
  type ExhibitState,
} from './exhibit-state';
import type { ExhibitCamera, ExhibitScene } from './exhibit-scene';

type Overlay = 'search' | 'systems' | 'layers' | 'text';
type Theme = 'system' | 'dark';
type HistoryEntry = { state: ExhibitState; camera?: ExhibitCamera };

const bodyLayers: { id: BodyLayer; name: string }[] = [
  { id: 'visible', name: 'Кузов виден' },
  { id: 'ghost', name: 'Прозрачный кузов' },
  { id: 'hidden', name: 'Кузов скрыт' },
];

const accuracy = 'Геометрия схематична. Форма, размеры и отделка условны.';
const demoInputs = scenarios.find((item) => item.id === 'acceleration')!.inputs;
const themePreference = window.matchMedia('(prefers-color-scheme: dark)');

function storedTheme(): Theme {
  try {
    return localStorage.getItem('atlas-theme') === 'dark' ? 'dark' : 'system';
  } catch {
    return 'system';
  }
}

class AtlasExhibit extends LitElement {
  static override properties = {
    state: { state: true },
    overlay: { state: true },
    query: { state: true },
    graphics: { state: true },
    loadingDetail: { state: true },
    playing: { state: true },
    announcement: { state: true },
    cardClosed: { state: true },
    detailedBody: { state: true },
    stageVisible: { state: true },
  };

  declare private state: ExhibitState;
  declare private overlay: Overlay | null;
  declare private query: string;
  declare private graphics: 'loading' | 'ready' | 'error';
  declare private loadingDetail: boolean;
  declare private playing: boolean;
  declare private announcement: string;
  declare private cardClosed: boolean;
  declare private detailedBody: boolean;
  declare private stageVisible: boolean;
  private theme = storedTheme();
  private scene?: ExhibitScene;
  private buildRevision = 0;
  private navigationRevision = 0;
  private history: HistoryEntry[] = [];
  private events?: AbortController;
  private activeFrame = initialFrame();
  private raf = 0;
  private stepTime = 0;
  private priorTick = 0;
  private detailReady = false;

  constructor() {
    super();
    this.state = { ...exhibitStart, dark: this.theme === 'dark' || themePreference.matches };
    this.overlay = null;
    this.query = '';
    this.graphics = 'loading';
    this.loadingDetail = false;
    this.playing = false;
    this.announcement = '';
    this.cardClosed = false;
    this.detailedBody = false;
    this.stageVisible = true;
  }

  protected override createRenderRoot() {
    return this;
  }

  private get controls() {
    return this.hasAttribute('controls');
  }

  override connectedCallback() {
    super.connectedCallback();
    this.events = new AbortController();
    const options = { signal: this.events.signal };
    themePreference.addEventListener('change', this.syncTheme, options);
    if (this.controls) document.addEventListener('keydown', this.shortcuts, options);
    void this.updateComplete.then(() => this.mountScene());
  }

  override disconnectedCallback() {
    this.buildRevision++;
    this.navigationRevision++;
    this.stopDemo();
    this.events?.abort();
    this.scene?.dispose();
    this.scene = undefined;
    super.disconnectedCallback();
  }

  protected override updated(changes: PropertyValues) {
    if (!changes.has('overlay')) return;
    const dialog = this.querySelector('dialog');
    if (!dialog) return;
    if (this.overlay) {
      if (!dialog.open) dialog.showModal();
      const selector = this.overlay === 'search' ? '#exhibit-search' : '.exhibit-dialog-close';
      dialog.querySelector<HTMLElement>(selector)?.focus();
    } else if (dialog.open) dialog.close();
  }

  private async mountScene() {
    const host = this.querySelector<HTMLElement>('#exhibit-scene');
    if (!host || !this.isConnected) return;
    const revision = ++this.buildRevision;
    this.graphics = 'loading';
    this.detailReady = false;
    this.stageVisible = true;
    this.scene?.dispose();
    this.scene = undefined;
    delete host.dataset.ready;
    delete host.dataset.renderer;
    const loading = this.querySelector<HTMLElement>('.exhibit-loading');
    loading?.style.removeProperty('--download');
    try {
      const { createExhibitScene } = await import('./exhibit-scene');
      const marker = this.querySelector<HTMLElement>('#rear-marker');
      const scene = await createExhibitScene(
        host,
        this.controls ? (id) => this.pick(id) : undefined,
        (x, y, visible) => {
          if (!marker) return;
          marker.style.setProperty('--marker-x', `${x}px`);
          marker.style.setProperty('--marker-y', `${y}px`);
          marker.hidden = !visible;
        },
        (visible) => {
          this.stageVisible = visible;
        },
        () => {
          if (revision === this.buildRevision && this.isConnected) this.failGraphics();
        },
        (event) => {
          if (!loading || revision !== this.buildRevision || !event.lengthComputable || !event.total) return;
          loading.style.setProperty('--download', String(Math.min(1, event.loaded / event.total)));
        },
      );
      if (!this.isConnected || revision !== this.buildRevision) {
        scene.dispose();
        return;
      }
      this.scene = scene;
      this.detailedBody = scene.detailedBody;
      this.graphics = 'ready';
      await this.applyState(null);
    } catch (error) {
      console.warn('Atlas graphics initialization failed', error);
      if (revision === this.buildRevision && this.isConnected) this.failGraphics();
    }
  }

  private failGraphics() {
    this.buildRevision++;
    this.navigationRevision++;
    this.stopDemo();
    this.scene?.dispose();
    this.scene = undefined;
    this.graphics = 'error';
    this.loadingDetail = false;
    const host = this.querySelector<HTMLElement>('#exhibit-scene');
    if (host) host.dataset.ready = 'unavailable';
    const marker = this.querySelector<HTMLElement>('#rear-marker');
    if (marker) marker.hidden = true;
  }

  private async applyState(pose?: ExhibitCamera | null) {
    if (!this.scene) return;
    const scene = this.scene;
    const revision = ++this.navigationRevision;
    const needsDetail = rearLevels.has(this.state.level) && !this.detailReady;
    if (!needsDetail) this.loadingDetail = false;
    if (needsDetail) {
      this.loadingDetail = true;
      try {
        scene.setState(this.state, undefined);
        await scene.prepareDetail();
      } catch (error) {
        console.warn('Atlas detail loading failed', error);
        if (revision === this.navigationRevision) this.failGraphics();
        return;
      }
      if (!this.isConnected || revision !== this.navigationRevision) return;
      this.detailReady = true;
      this.loadingDetail = false;
    }
    scene.setState(this.state, pose);
    scene.animate(this.activeFrame);
  }

  private patch(changes: Partial<ExhibitState>, pose?: ExhibitCamera | null) {
    this.state = { ...this.state, ...changes };
    void this.applyState(pose);
  }

  private go(changes: Partial<ExhibitState>, name: string) {
    this.history.push({ state: this.state, camera: this.scene?.capture() });
    this.cardClosed = false;
    this.stopDemo();
    this.activeFrame = initialFrame();
    this.overlay = null;
    this.patch({ ...changes, step: null, isolated: false, exploded: 0 }, null);
    this.announcement = name;
    void this.focusSceneHeading();
  }

  private async focusSceneHeading() {
    await this.updateComplete;
    this.querySelector<HTMLElement>('.exhibit-heading')?.focus({ preventScroll: true });
  }

  private back() {
    const previous = this.history.pop();
    this.cardClosed = false;
    this.stopDemo();
    this.activeFrame = initialFrame();
    if (!previous) {
      this.reassemble();
      return;
    }
    this.state = { ...previous.state, dark: this.state.dark, labels: this.state.labels };
    void this.applyState(previous.camera ?? null);
    this.announcement = this.cardTitle();
    void this.focusSceneHeading();
  }

  private reassemble() {
    const returnCamera = this.history[0]?.camera;
    this.history = [];
    this.cardClosed = false;
    this.stopDemo();
    this.activeFrame = initialFrame();
    this.overlay = null;
    this.patch({ ...exhibitStart, labels: this.state.labels, dark: this.state.dark }, returnCamera ?? null);
    this.announcement = 'Машина собрана';
    void this.focusSceneHeading();
  }

  private rear() {
    this.go({ level: 'assembly', part: 'assembly', body: 'ghost', casing: 'assembled' }, 'Задний привод');
  }

  private openClutch() {
    this.go({ level: 'clutch', part: 'clutch', body: 'hidden', casing: 'cutaway' }, 'Муфта полного привода');
  }

  private interior(id: string) {
    this.go({ level: 'interior', part: id, body: 'visible' }, 'Салон');
  }

  private selectPart(id: string) {
    if (id === 'assembly' || id === 'rear-axle') {
      this.rear();
      return;
    }
    if (id === 'clutch') {
      this.openClutch();
      return;
    }
    if (id === 'door' || id === 'interior' || id === 'heater') {
      this.interior(id);
      return;
    }
    const part = exhibitPart(id);
    if (!part) return;
    const rear = part.group !== 'vehicle';
    this.go({ level: rear ? 'part' : 'drivetrain', part: id, body: 'hidden', casing: 'cutaway' }, part.name);
  }

  private pick(id: string) {
    if (this.state.level === 'interior' || this.state.step !== null) return;
    if (id === 'door') {
      this.interior(id);
      return;
    }
    if (id === 'rear-axle' || (this.state.level === 'podium' && ['housing', 'clutch', 'differential'].includes(id))) {
      if (this.state.level === 'podium') this.rear();
      return;
    }
    if (this.state.level === 'assembly' && this.state.casing === 'assembled' && id !== 'clutch') return;
    if (
      (this.state.level === 'clutch' || this.state.level === 'assembly') &&
      ['friction-disc', 'steel-disc'].includes(id)
    )
      id = 'clutch-pack';
    if (id !== this.state.part) this.selectPart(id);
    else if (this.cardClosed) void this.setCardClosed(false);
  }

  private setAngle(angle: ExhibitAngle) {
    this.patch({ angle }, null);
  }

  private syncTheme = () => this.patch({ dark: this.theme === 'dark' || themePreference.matches });

  private toggleTheme() {
    this.theme = this.theme === 'system' ? 'dark' : 'system';
    try {
      localStorage.setItem('atlas-theme', this.theme);
    } catch {}
    this.syncTheme();
  }

  private shortcuts = (event: KeyboardEvent) => {
    if (event.defaultPrevented || event.ctrlKey || event.metaKey || event.altKey) return;
    const editable = event.target instanceof HTMLElement && event.target.closest('input, textarea, [contenteditable]');
    if (event.key === 'Escape' && !this.overlay && !this.cardClosed && this.state.level !== 'podium') {
      event.preventDefault();
      void this.setCardClosed(true);
    }
    if (event.key === '/' && !editable && !this.overlay) {
      event.preventDefault();
      this.overlay = 'search';
    }
  };

  private setStep(index: number, reset = true) {
    if (reset) this.stepTime = 0;
    this.activeFrame = initialFrame();
    const inputs = { ...demoInputs, manual: [0.37, 0.73, 1][index] };
    this.activeFrame = stepSimulation(this.activeFrame, inputs, [0.08, 0.58, 0.85][index], 'acceleration');
    this.patch({ step: index, casing: 'cutaway', isolated: false, exploded: 0 }, null);
    this.announcement = clutchSteps[index].title;
  }

  private startDemo() {
    this.history.push({ state: this.state, camera: this.scene?.capture() });
    this.setStep(0);
  }

  private stopDemo() {
    this.playing = false;
    cancelAnimationFrame(this.raf);
  }

  private toggleDemo() {
    if (this.playing) {
      this.stopDemo();
      return;
    }
    this.playing = true;
    this.priorTick = performance.now();
    this.raf = requestAnimationFrame(this.tickDemo);
  }

  private tickDemo = (now: number) => {
    if (!this.playing || this.state.step === null) return;
    const dt = Math.min(0.1, (now - this.priorTick) / 1000);
    this.priorTick = now;
    if (!document.hidden && !this.overlay) {
      this.stepTime += dt;
      if (this.stepTime >= 4) {
        if (this.state.step === clutchSteps.length - 1) {
          this.stopDemo();
          return;
        }
        this.setStep(this.state.step + 1);
      }
      const inputs = { ...demoInputs, manual: [0.37, 0.73, 1][this.state.step] };
      this.activeFrame = stepSimulation(this.activeFrame, inputs, dt, 'acceleration');
      this.scene?.animate(this.activeFrame);
    }
    this.raf = requestAnimationFrame(this.tickDemo);
  };

  private cardTitle() {
    if (this.state.level === 'assembly') return 'Задний привод';
    if (this.state.level === 'interior') return 'Салон';
    return exhibitPart(this.state.part ?? '')?.name ?? 'Трансмиссия и полный привод';
  }

  private async setCardClosed(closed: boolean) {
    this.cardClosed = closed;
    await this.updateComplete;
    this.querySelector<HTMLElement>(closed ? '#exhibit-show-card' : '#exhibit-card .exhibit-heading')?.focus({
      preventScroll: true,
    });
  }

  private closeCardButton() {
    return html`<button
      type="button"
      class="exhibit-card-close"
      aria-label="Закрыть карточку"
      @click=${() => this.setCardClosed(true)}
    >
      ${icon('close')}
    </button>`;
  }

  private partNumbers(part: Part) {
    if (!part.number) return nothing;
    const items = [
      { name: part.id === 'assembly' ? 'Агрегат в сборе' : 'Номер BMW', number: part.number },
      ...(part.supplies ?? []),
    ];
    return html`<dl class="exhibit-part-numbers">
      ${items.map(
        ({ name, number }) =>
          html`<div>
            <dt>${part.id === 'assembly' ? (name.match(/до \d{2}\/\d{4}/)?.[0] ?? name) : name}</dt>
            <dd>
              <a
                href=${`https://www.realoem.com/bmw/enUS/partxref?q=${number}`}
                target="_blank"
                rel="noopener noreferrer"
                >${number}</a
              >
            </dd>
          </div>`,
      )}
    </dl>`;
  }

  private details() {
    const state = this.state;
    if (state.step !== null) return this.demoCard(state.step);
    if (state.level === 'podium') return nothing;
    const part = exhibitPart(state.part ?? '');
    return html`<aside id="exhibit-card" class="exhibit-card" aria-label="Карточка узла" ?hidden=${this.cardClosed}>
      <div class="exhibit-card-head">
        <h1 class="exhibit-heading" tabindex="-1">${this.cardTitle()}</h1>
        ${this.closeCardButton()}
      </div>
      ${part ? this.partNumbers(part) : nothing}
      ${
        state.level === 'assembly'
          ? html`<div class="exhibit-card-actions">
              <button class="exhibit-primary" @click=${this.openClutch}>Открыть муфту ${icon('right')}</button>
              ${state.casing === 'cutaway' ? html`<button @click=${() => this.selectPart('clutch-pack')}>Пакет дисков</button>` : nothing}
            </div>`
          : nothing
      }
      ${
        state.level === 'clutch'
          ? html`<div class="exhibit-card-actions">
              <button class="exhibit-primary" @click=${() => this.selectPart('clutch-pack')}>
                Пакет дисков ${icon('right')}
              </button>
              <button @click=${this.startDemo}>Как работает муфта</button>
              <button
                @click=${() => {
                  this.overlay = 'text';
                }}
              >
                Читать без 3D
              </button>
            </div>`
          : nothing
      }
      ${state.level === 'interior' && state.part !== 'heater' ? html`<p>Осмотрите руль, приборную панель, центральную консоль и сиденья. Вращайте взгляд мышью, пальцем или стрелками.</p>` : nothing}
      ${
        part && part.id !== 'assembly' && state.part !== 'door'
          ? html` <p>${part.purpose}</p>
              <p>${part.operation}</p>
              ${
                state.level !== 'interior' && part.related.length
                  ? html`<details class="exhibit-links">
                      <summary>Связанные детали</summary>
                      ${part.related.map((id) => html`<button @click=${() => this.selectPart(id)}>${exhibitPart(id)?.name}</button>`)}
                    </details>`
                  : nothing
              }`
          : nothing
      }
      ${part?.number ? html`<p class="exhibit-note">Данные для 11DG. Применимость к машине уточняется по BMW ETK/AIR.</p>` : nothing}
      ${state.level !== 'assembly' ? html`<p class="exhibit-note">${state.level === 'interior' ? (this.detailedBody ? 'Отделка салона показана ориентировочно.' : accuracy) : 'Форма, размеры и ревизия внутренних деталей условны.'}</p>` : nothing}
    </aside>`;
  }

  private demoCard(index: number) {
    const step = clutchSteps[index];
    return html`<aside id="exhibit-card" class="exhibit-card" aria-label="Демонстрация" ?hidden=${this.cardClosed}>
      <div class="exhibit-card-head">
        <div>
          <span class="exhibit-note">Шаг ${index + 1} из ${clutchSteps.length}</span>
          <h1 class="exhibit-heading" tabindex="-1">${step.title}</h1>
        </div>
        ${this.closeCardButton()}
      </div>
      <p>${step.text}</p>
      <dl class="exhibit-number">
        <dt>На входе</dt>
        <dd>${step.input}</dd>
        <dt>На выходе</dt>
        <dd>${step.output}</dd>
      </dl>
      <div class="exhibit-card-actions">
        <button class="exhibit-primary" @click=${this.toggleDemo}>${this.playing ? 'Пауза' : 'Пуск'}</button>
        <button @click=${() => this.setStep((index + 1) % clutchSteps.length)}>
          ${index === clutchSteps.length - 1 ? 'Сначала' : 'Шаг вперёд'}
        </button>
      </div>
      <div class="exhibit-demo-steps" role="group" aria-label="Этапы работы">
        ${clutchSteps.map((item, position) => html`<button type="button" aria-pressed=${position === index} @click=${() => this.setStep(position)}>${item.name}</button>`)}
      </div>
      <a href="#mode=simulation">Все сценарии xDrive</a>
    </aside>`;
  }

  private search() {
    const results = findParts(this.query);
    return html`<label for="exhibit-search">Название или номер BMW</label>
      <input
        type="search"
        id="exhibit-search"
        .value=${live(this.query)}
        @input=${(event: InputEvent) => {
          this.query = (event.target as HTMLInputElement).value;
        }}
        @keydown=${(event: KeyboardEvent) => {
          if (event.key === 'Enter' && results.length === 1) this.selectPart(results[0].id);
        }}
      />
      ${
        this.query.trim()
          ? html`<p class="exhibit-note" role="status">
                ${results.length ? `Найдено: ${results.length}` : 'Совпадений нет. Проверьте название или номер.'}
              </p>
              <ul class="exhibit-list">
                ${results.map(
                  (part) =>
                    html`<li>
                      <button @click=${() => this.selectPart(part.id)}>
                        <strong>${part.name}</strong
                        ><span
                          >${part.id === 'door' || part.id === 'heater' ? 'Кузов и салон' : part.group === 'vehicle' ? 'Трансмиссия' : 'Задний привод'}
                          ${part.number ? html`<b>${part.number}</b>` : nothing}</span
                        >
                      </button>
                    </li>`,
                )}
              </ul>`
          : html`<div class="exhibit-examples">
              ${['муфта', '8-871-237', 'печка'].map(
                (example) =>
                  html`<button
                    @click=${() => {
                      this.query = example;
                    }}
                  >
                    ${example}
                  </button>`,
              )}
            </div>`
      }
      <p class="exhibit-note">Номера из RealOEM для 11DG. Применимость к машине требует сверки по BMW ETK/AIR.</p>`;
  }

  private layers() {
    const rear = rearLevels.has(this.state.level);
    return html`<fieldset>
        <legend>Кузов</legend>
        <div class="exhibit-layer-group">
          ${bodyLayers.map(
            (layer) =>
              html`<button aria-pressed=${this.state.body === layer.id} @click=${() => this.patch({ body: layer.id })}>
                ${layer.name}
              </button>`,
          )}
        </div>
      </fieldset>
      ${
        rear
          ? html`<fieldset>
                <legend>Корпус агрегата</legend>
                <div class="exhibit-layer-group">
                  <button
                    aria-pressed=${this.state.casing === 'assembled'}
                    @click=${() => this.patch({ casing: 'assembled' })}
                  >
                    В сборе
                  </button>
                  <button
                    aria-pressed=${this.state.casing === 'cutaway'}
                    @click=${() => this.patch({ casing: 'cutaway' })}
                  >
                    Разрез
                  </button>
                  <button
                    aria-pressed=${this.state.casing === 'transparent'}
                    @click=${() => this.patch({ casing: 'transparent' })}
                  >
                    Прозрачно
                  </button>
                </div>
              </fieldset>
              <label class="exhibit-range"
                >Разборка <output>${Math.round(this.state.exploded * 100)}%</output>
                <input
                  type="range"
                  min="0"
                  max="100"
                  .value=${live(String(Math.round(this.state.exploded * 100)))}
                  @input=${(event: InputEvent) => this.patch({ exploded: Number((event.target as HTMLInputElement).value) / 100 })}
                />
              </label>`
          : nothing
      }
      <div class="exhibit-card-actions">
        <button class="exhibit-primary" @click=${this.reassemble}>Собрать обратно</button>
      </div>`;
  }

  private systems() {
    return html`<ul class="exhibit-list">
        ${systems.map(
          (system) =>
            html`<li>
              ${
                'destination' in system
                  ? html`<button @click=${() => this.selectPart(system.destination)}>
                      <strong>${system.name}</strong>
                    </button>`
                  : html`<span>${system.name}<small>В разработке</small></span>`
              }
            </li>`,
        )}
      </ul>
      <a href="#mode=simulation">Симуляция xDrive</a>`;
  }

  private textView() {
    return html`<p>Муфта регулирует передачу крутящего момента от карданного вала к задней главной передаче.</p>
      <ol class="exhibit-text-steps">
        ${clutchSteps.map(
          (step) =>
            html`<li>
              <strong>${step.title}</strong>
              <p>${step.text}</p>
            </li>`,
        )}
      </ol>`;
  }

  private renderPoster() {
    const failed = this.graphics === 'error';
    if (this.controls) {
      return failed
        ? html`<img
            class="exhibit-poster"
            src=${exteriorPoster}
            alt="BMW X1 F48 xDrive20i, вид спереди в три четверти"
          />`
        : nothing;
    }
    return html`<picture class="exhibit-cover">
        <source media="(min-aspect-ratio: 39/20)" srcset=${panorama} />
        <source media="(min-aspect-ratio: 4/3)" srcset=${landscape} />
        <source media="(min-aspect-ratio: 21/25)" srcset=${tablet} />
        <img
          class=${failed ? 'exhibit-poster' : 'exhibit-preview'}
          src=${portrait}
          fetchpriority="high"
          alt=${failed ? 'BMW X1 F48 xDrive20i в гараже' : ''}
        />
      </picture>
      ${
        failed
          ? nothing
          : html`<div class="exhibit-loading" role="progressbar" aria-label="Загрузка модели BMW X1"></div>`
      }`;
  }

  protected override render() {
    const { dark, level } = this.state;
    return html`<main class="exhibit ${dark ? 'exhibit-dark' : 'exhibit-light'}" data-level=${level}>
      <div id="exhibit-scene" class="exhibit-scene" data-stage=${this.stageVisible}></div>
      ${this.renderPoster()} ${this.controls ? this.renderControls() : nothing}
    </main>`;
  }

  private renderControls() {
    const s = this.state;
    const podium = s.level === 'podium';
    const rear = rearLevels.has(s.level);
    const textOnly = this.graphics === 'error';
    const canInspectUnderbody = this.detailedBody && this.graphics === 'ready';
    const viewingUnderbody = canInspectUnderbody && !this.stageVisible;
    const previous = this.history.at(-1)?.state;
    const back =
      s.level === 'interior'
        ? 'Из салона'
        : s.step !== null
          ? 'К муфте'
          : previous?.level === 'clutch'
            ? 'К муфте'
            : previous?.level === 'assembly'
              ? 'К заднему приводу'
              : 'К автомобилю';
    const dialogTitles = { search: 'Поиск деталей', layers: 'Слои', systems: 'Системы', text: 'Как работает муфта' };
    return html`
      <button id="rear-marker" class="exhibit-marker" hidden @click=${this.rear}>
        <span class="marker-point"></span><span class="marker-label">Задний привод ${icon('right')}</span>
      </button>
      <header class="exhibit-top">
        ${
          podium
            ? html`<div class="exhibit-brand">
                ${icon('disc')}<span>Атлас автомобиля</span
                ><a class="study-entry" href="?study=corner">Переднее крыло</a>
              </div>`
            : html`<button class="exhibit-back" @click=${this.back}>${icon('right')}${back}</button>`
        }
        <div class="exhibit-search-tools">
          ${
            !podium && this.cardClosed
              ? html`<button
                  id="exhibit-show-card"
                  type="button"
                  aria-controls="exhibit-card"
                  aria-expanded="false"
                  @click=${() => this.setCardClosed(false)}
                >
                  ${icon('info')} Информация
                </button>`
              : nothing
          }
          <button
            class="exhibit-find"
            type="button"
            aria-label="Найти деталь"
            @click=${() => {
              this.overlay = 'search';
            }}
          >
            ${icon('search')}<span>Найти деталь</span><kbd>/</kbd>
          </button>
          <button
            class="exhibit-theme"
            type="button"
            aria-label="Тёмная тема"
            aria-pressed=${this.theme === 'dark'}
            title=${this.theme === 'dark' ? 'Использовать системную тему' : 'Включить тёмную тему'}
            @click=${this.toggleTheme}
          >
            ${icon('settings')}
          </button>
        </div>
      </header>
      ${
        podium
          ? html`<div class="exhibit-identity">
              <h1 class="exhibit-heading" tabindex="-1">${vehicleProfile.name}</h1>
              <p>${vehicleProfile.platform} · ${vehicleProfile.trim} · ${vehicleProfile.year}</p>
            </div>`
          : nothing
      }
      ${this.details()}
      ${this.graphics === 'loading' || this.loadingDetail ? html`<p class="exhibit-graphics" role="status">Загружается 3D-модель…</p>` : nothing}
      ${
        textOnly
          ? html`<div class="exhibit-graphics exhibit-error" role="status">
              <p>WebGPU недоступен. Показан статичный вид автомобиля.</p>
              <button @click=${this.mountScene}>Повторить загрузку</button>
              <button
                @click=${() => {
                  this.overlay = 'text';
                }}
              >
                Читать без 3D
              </button>
            </div>`
          : nothing
      }
      <footer class="exhibit-bottom">
        ${
          podium
            ? html`<div class="exhibit-angles" role="group" aria-label="Ракурс">
                <span>${icon('orbit')} Ракурс</span>
                <button
                  aria-pressed=${!viewingUnderbody && s.angle === 'three-quarter'}
                  @click=${() => this.setAngle('three-quarter')}
                >
                  Три четверти
                </button>
                <button
                  aria-pressed=${!viewingUnderbody && s.angle === 'profile'}
                  @click=${() => this.setAngle('profile')}
                >
                  Профиль
                </button>
                ${
                  canInspectUnderbody
                    ? html`<button aria-pressed=${viewingUnderbody} @click=${() => this.setAngle('underside')}>
                        Снизу
                      </button>`
                    : nothing
                }
              </div>`
            : html`<div class="exhibit-angles">
                <button @click=${() => this.patch({}, null)}>${icon('orbit')} Ракурс</button>
                ${s.level === 'interior' ? html`<button @click=${() => this.scene?.focus()}>Осмотреть салон</button>` : nothing}
              </div>`
        }
        <div class="exhibit-travel-help">
          <span>${podium ? 'Потяните, чтобы вращать' : 'Потяните, чтобы осмотреть'}</span
          ><small>${podium && this.detailedBody ? 'Облик по макету xLine' : accuracy}</small>
        </div>
        <div class="exhibit-actions" role="group" aria-label="Осмотр машины">
          ${podium ? html`<button data-enter-cabin @click=${() => this.interior('door')}>В салон</button>` : nothing}
          ${podium && textOnly ? html`<button @click=${this.rear}>Задний привод</button>` : nothing}
          ${
            rear && s.step === null
              ? html`<button aria-pressed=${s.isolated} @click=${() => this.patch({ isolated: !s.isolated })}>
                  Изолировать
                </button>`
              : nothing
          }
          ${rear && s.casing === 'assembled' ? html`<button @click=${() => this.patch({ casing: 'cutaway' })}>Разрез</button>` : nothing}
          <button
            @click=${() => {
              this.overlay = 'layers';
            }}
          >
            ${icon('layers')} Слои
          </button>
          ${podium ? html`<button aria-pressed=${s.labels} @click=${() => this.patch({ labels: !s.labels })}>${icon('pointer')} Метки</button>` : nothing}
          <button
            class="exhibit-systems"
            @click=${() => {
              this.overlay = 'systems';
            }}
          >
            Системы ${icon('right')}
          </button>
        </div>
      </footer>
      <dialog
        class="exhibit-dialog"
        aria-labelledby="exhibit-dialog-title"
        @close=${() => {
          this.overlay = null;
        }}
      >
        <div class="exhibit-dialog-head">
          <h2 id="exhibit-dialog-title">${this.overlay ? dialogTitles[this.overlay] : nothing}</h2>
          <button
            type="button"
            aria-label="Закрыть"
            class="exhibit-dialog-close"
            @click=${() => {
              this.overlay = null;
            }}
          >
            ${icon('close')}
          </button>
        </div>
        ${
          this.overlay === 'search'
            ? this.search()
            : this.overlay === 'layers'
              ? this.layers()
              : this.overlay === 'systems'
                ? this.systems()
                : this.overlay === 'text'
                  ? this.textView()
                  : nothing
        }
      </dialog>
      <div class="exhibit-sr" role="status">${this.announcement}</div>
    `;
  }
}

customElements.define('atlas-exhibit', AtlasExhibit);
